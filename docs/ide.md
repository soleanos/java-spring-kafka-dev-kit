# IDE et exécution locale

## IntelliJ IDEA

1. Ouvrir le `pom.xml` en tant que projet Maven. Exécuter `mise install` depuis un terminal à la racine.
2. Obtenir le chemin du JDK avec `mise where java` ; sélectionner ce JDK dans Project Structure > Project SDK et configurer le JDK du Maven Runner sur ce même SDK.
3. Choisir le Maven installé par Mise (`mise where maven`) dans Build Tools > Maven > Maven home path.
4. Créer une configuration Spring Boot ou Application pour `com.example.devkit.DevKitApplication`. Définir `SPRING_PROFILES_ACTIVE=local`. Reporter les éventuelles valeurs personnalisées de `.env.local` (ports, identifiants locaux) dans les variables d'environnement de cette configuration, sans versionner les valeurs privées. Si souhaité, définir `LOGGING_FILE_NAME` vers le workspace.
5. Lancer `mise run infra-up` puis démarrer l'application depuis l'IDE ; poser des breakpoints dans le contrôleur, le producteur ou le consumer. Les requêtes `requests/events.http` sont utilisables via le client HTTP de l'IDE s'il est disponible.
6. Pour PostgreSQL, créer une connexion JDBC dans le client BDD choisi avec les valeurs du README. L'édition d'IntelliJ utilisée peut limiter les fonctionnalités SQL ; `mise run db-shell` reste disponible.

Pour le mode distant, utiliser `SPRING_PROFILES_ACTIVE=remote`, renseigner directement les variables Spring `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD`, `SPRING_KAFKA_BOOTSTRAP_SERVERS`, `SPRING_KAFKA_CONSUMER_GROUP_ID`, `APP_EVENTS_TOPIC` et la configuration TLS/SASL approuvée. Les variables `REMOTE_*` de `.env.local` sont traduites par le script, pas par IntelliJ. Ne pas versionner les run configurations contenant des secrets. Voir [zero-admin](zero-admin.md).

## VS Code / Eclipse

Configurer le JDK et Maven retournés par `mise where`. Pour VS Code, utiliser les extensions Java/Spring approuvées par l'entreprise ; pour Eclipse, importer comme projet Maven existant. Configurer le profil et les variables comme ci-dessus. Il n'est pas nécessaire de modifier globalement `JAVA_HOME` : `mise exec -- java -version` permet de vérifier le JDK du projet.

## Debug sans dépendre de l'IDE

Démarrer les services, puis `mise run dev`. Les logs Spring Boot sont visibles dans le terminal et dans le workspace. Les logs natifs ou Docker sont accessibles via `mise run infra-logs`. `mise run smoke` valide le flux depuis un deuxième terminal.
