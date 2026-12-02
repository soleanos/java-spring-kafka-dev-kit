import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;

// Contrôle local du processus sans service Windows, PID arbitraire ou taskkill.
class KafkaProcess {
    public static void main(String[] args) throws Exception {
        Path control = Path.of(args[1]);
        String token = System.getenv("DEVKIT_CONTROL_TOKEN");
        if (token == null || token.length() < 32) throw new IllegalStateException("Missing control token");
        ServerSocket server = new ServerSocket(0, 10, InetAddress.getByName("127.0.0.1"));
        Thread listener = new Thread(() -> {
            while (!server.isClosed()) {
                try (Socket client = server.accept()) {
                    client.setSoTimeout(2000);
                    var reader = new BufferedReader(new InputStreamReader(client.getInputStream(), StandardCharsets.UTF_8));
                    var writer = new PrintWriter(client.getOutputStream(), true, StandardCharsets.UTF_8);
                    String line = reader.readLine();
                    if (line == null || line.length() > 200) continue;
                    String[] parts = line.split(" ", 2);
                    if (parts.length != 2 || !MessageDigest.isEqual(token.getBytes(StandardCharsets.UTF_8), parts[0].getBytes(StandardCharsets.UTF_8))) continue;
                    if (parts[1].equals("STATUS")) writer.println("OK");
                    if (parts[1].equals("STOP")) { writer.println("OK"); System.exit(0); }
                } catch (IOException ignored) { /* Un client déconnecté ne doit pas arrêter Kafka. */ }
            }
        }, "devkit-control");
        listener.setDaemon(true);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try { server.close(); } catch (IOException ignored) {}
        }));
        // Le fichier est préparé par le parent avec un jeton aléatoire; seul le port est publié.
        Files.writeString(control, server.getLocalPort() + " " + ProcessHandle.current().pid(), StandardOpenOption.CREATE_NEW);
        listener.start();
        Class.forName("kafka.Kafka").getMethod("main", String[].class).invoke(null, (Object) new String[]{args[0]});
    }
}
