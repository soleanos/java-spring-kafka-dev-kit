"""Infrastructure native, sans droits élevés ni services système."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
KAFKA_VERSION = '3.9.2'
KAFKA_ARCHIVE = f'kafka_2.13-{KAFKA_VERSION}.tgz'
KAFKA_URL = f'https://archive.apache.org/dist/kafka/{KAFKA_VERSION}/{KAFKA_ARCHIVE}'
KAFKA_SHA = '01186a5086b5ae753811ee71808a797baec1303d4e0d4b1c0acf42c489654a7b8988136f8469d0b66f0be439f8e3e9b816171ea0b0d7a36462b07aa2d3ef0023'


def base(env):
    return Path(env['DEV_WORKSPACE']).expanduser().resolve()


def project(env):
    return base(env) / 'projects-data' / env['DEV_PROJECT']


def tools(env):
    return base(env) / 'tools'


def digest(path, algorithm):
    with path.open('rb') as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def download(url, dest, expected, algorithm="sha512"):
    if not url.startswith('https://'):
        raise ValueError('URL HTTPS obligatoire (ou fournir une archive locale).')
    if dest.exists() and digest(dest, algorithm) == expected:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        partial = Path(f.name)
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                if not response.url.startswith('https://'):
                    raise ValueError('Redirection non HTTPS refusée')
                shutil.copyfileobj(response, f)
            f.close()
            if digest(partial, algorithm) != expected:
                raise ValueError(f'Empreinte {algorithm} incorrecte; téléchargement refusé')
            partial.replace(dest)
        finally:
            f.close()
            partial.unlink(missing_ok=True)


def safe_extract(archive, dest):
    # Pas de liens, chemins absolus, traversal ou périphériques dans les archives.
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                path = Path(item.filename.replace('\\', '/'))
                if path.is_absolute() or '..' in path.parts or ':' in item.filename or (item.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError(f'Entrée ZIP refusée : {item.filename}')
            z.extractall(dest)
    else:
        with tarfile.open(archive, 'r:*') as t:
            for item in t.getmembers():
                if not (item.isfile() or item.isdir()):
                    raise ValueError(f'Entrée TAR refusée : {item.name}')
            t.extractall(dest, filter='data')


def install_archive(archive, dest, expected, algorithm, kind):
    archive = Path(archive).expanduser().resolve(strict=True)
    if digest(archive, algorithm) != expected.lower():
        raise ValueError(f'Empreinte {algorithm} incorrecte : {archive.name}')
    if dest.exists():
        raise RuntimeError(f'{dest} existe déjà; ne pas écraser les outils en cours d’utilisation.')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staging = Path(tmp) / 'extract'
        staging.mkdir()
        safe_extract(archive, staging)
        if kind == 'postgres':
            exe = 'pg_ctl.exe' if os.name == 'nt' else 'pg_ctl'
            candidates = [p.parent.parent for p in staging.rglob(exe) if p.parent.name == 'bin']
        else:
            candidates = [p.parent for p in staging.rglob('libs') if p.is_dir() and list(p.glob('kafka_2.13-*.jar'))]
        if len(candidates) != 1:
            raise ValueError(f'Archive {kind} non reconnue (structure attendue unique).')
        candidates[0].rename(dest)
    print(f'Outil installé : {dest}')


def import_postgres(env, archive, sha):
    if not re.fullmatch(r'[0-9a-fA-F]{64}', sha):
        raise ValueError('SHA-256 approuvé (64 caractères hexadécimaux) obligatoire.')
    install_archive(archive, tools(env) / 'postgresql-17', sha, 'sha256', 'postgres')


def install_postgres_if_configured(env):
    if env.get('POSTGRES_BIN') or (tools(env) / 'postgresql-17').exists():
        return
    archive = env.get('POSTGRES_ARCHIVE')
    sha = env.get('POSTGRES_SHA256', '').lower()
    url = env.get('POSTGRES_DOWNLOAD_URL')
    if not archive and not url:
        return  # Le diagnostic affichera la procédure d'import.
    if not re.fullmatch(r'[0-9a-f]{64}', sha):
        raise ValueError('POSTGRES_SHA256 approuvé obligatoire pour l’installation automatique.')
    if not archive:
        if env['ALLOW_DOWNLOADS'] != 'true':
            raise RuntimeError('Téléchargements désactivés : renseigner POSTGRES_ARCHIVE.')
        archive = base(env) / 'cache' / ('postgresql-17-' + sha[:16] + '.zip')
        download(url, archive, sha, 'sha256')
    import_postgres(env, archive, sha)


def pg(env, name):
    folder = env.get('POSTGRES_BIN') or str(tools(env) / 'postgresql-17' / 'bin')
    exe = Path(folder).expanduser() / (name + ('.exe' if os.name == 'nt' else ''))
    if not exe.is_file():
        raise RuntimeError('PostgreSQL 17 introuvable. Importer le ZIP approuvé avec mise run tools-import, ou définir POSTGRES_BIN. Voir docs/zero-admin.md.')
    return str(exe.resolve())


def kafka_home(env):
    return Path(env.get('KAFKA_HOME') or tools(env) / f'kafka-{KAFKA_VERSION}').expanduser().resolve()


def install_kafka(env):
    home = kafka_home(env)
    if home.exists():
        if not (home / 'libs' / f'kafka_2.13-{KAFKA_VERSION}.jar').is_file():
            raise RuntimeError(f'Distribution Kafka {KAFKA_VERSION} invalide : {home}')
        return
    if env.get('KAFKA_HOME'):
        raise RuntimeError('KAFKA_HOME fourni mais inexistant')
    archive = env.get('KAFKA_ARCHIVE')
    if not archive:
        if env['ALLOW_DOWNLOADS'] != 'true':
            raise RuntimeError('Téléchargements désactivés : renseigner KAFKA_ARCHIVE (archive Apache approuvée).')
        archive = base(env) / 'cache' / KAFKA_ARCHIVE
        download(env.get('KAFKA_DOWNLOAD_URL') or KAFKA_URL, archive, KAFKA_SHA)
    install_archive(archive, home, KAFKA_SHA, 'sha512', 'kafka')


def run(env, *args, **kwargs):
    return subprocess.run([str(a) for a in args], cwd=ROOT, env=env, check=True, **kwargs)


def kafka_java(env, *args):
    home = kafka_home(env)
    return ['java', '-Xms128m', '-Xmx512m', '-Dkafka.logs.dir=' + str(project(env) / 'logs'),
            '-Dlog4j.configuration=' + (home / 'config' / 'log4j.properties').as_uri(), '-cp', str(home / 'libs' / '*'), *map(str, args)]


def tcp(port):
    try:
        with socket.create_connection(('127.0.0.1', int(port)), timeout=0.5):
            return True
    except OSError:
        return False


def free(port):
    if tcp(port):
        raise RuntimeError(f'Port {port} occupé par un service non géré; choisir un autre port.')


@contextlib.contextmanager
def lock(env):
    # Verrou OS libéré même en cas de crash; un seul cycle start/stop/reset par projet.
    p = project(env) / 'tmp' / 'native.lock'
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a+b') as f:
        if f.tell() == 0:
            f.write(b'0'); f.flush()
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def pg_data(env):
    return project(env) / 'bdd' / 'data'


def pg_running(env):
    data = pg_data(env)
    if not (data / 'PG_VERSION').exists():
        return False
    p = subprocess.run([pg(env, 'pg_ctl'), 'status', '-D', str(data)], env=env, capture_output=True)
    if p.returncode not in (0, 3):
        raise RuntimeError('Impossible de déterminer l’état PostgreSQL : ' + p.stderr.decode(errors='replace'))
    return p.returncode == 0


def pg_client(env, tool, *args, **kwargs):
    child = dict(env, PGPASSWORD=env['POSTGRES_PASSWORD'], PGCONNECT_TIMEOUT='5')
    return run(child, pg(env, tool), '-h', '127.0.0.1', '-p', env['POSTGRES_PORT'], '-U', env['POSTGRES_USER'], *args, **kwargs)


def postgres_up(env):
    data = pg_data(env)
    version = run(env, pg(env, 'pg_ctl'), '--version', capture_output=True, text=True).stdout
    if not re.search(r'\b17\.', version):
        raise RuntimeError('PostgreSQL majeur 17 attendu : ' + version)
    if not (data / 'PG_VERSION').exists():
        if data.exists() and any(data.iterdir()):
            raise RuntimeError('Répertoire PostgreSQL incomplet; diagnostic manuel requis.')
        data.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=project(env) / 'tmp') as tmp:
            pw = Path(tmp) / 'pw'; pw.write_text(env['POSTGRES_PASSWORD'] + '\n', encoding='utf-8'); pw.chmod(0o600)
            run(env, pg(env, 'initdb'), '-D', data, '-U', env['POSTGRES_USER'], '--pwfile=' + str(pw), '--auth=scram-sha-256', '--encoding=UTF8', '--locale=C')
    if (data / 'PG_VERSION').read_text().strip() != '17':
        raise RuntimeError('Version du cluster incompatible; migration requise.')
    if not pg_running(env):
        free(env['POSTGRES_PORT'])
        opts = '-h 127.0.0.1 -p ' + env['POSTGRES_PORT']
        run(env, pg(env, 'pg_ctl'), '-D', data, '-l', project(env) / 'logs/postgresql.log', '-o', opts, '-w', '-t', '60', 'start')
    # Vérifier que le port correspond bien au cluster attendu avant toute écriture.
    actual = pg_client(env, 'psql', '-X', '-d', 'postgres', '-At', '-c', 'SHOW data_directory', capture_output=True, text=True).stdout.strip()
    if Path(actual).resolve() != data.resolve():
        raise RuntimeError('Le port PostgreSQL ne correspond pas au cluster attendu.')
    db = env['POSTGRES_DB']
    exists = pg_client(env, 'psql', '-X', '-d', 'postgres', '-At', '-c', f"SELECT 1 FROM pg_database WHERE datname = '{db}'", capture_output=True, text=True).stdout.strip()
    if not exists:
        pg_client(env, 'createdb', db)


def control(env, action='STATUS'):
    directory = project(env) / 'kafka'
    try:
        token = (directory / 'control.token').read_text().strip()
        port = int((directory / 'control.port').read_text().split()[0])
        with socket.create_connection(('127.0.0.1', port), timeout=2) as sock:
            sock.sendall(f'{token} {action}\n'.encode())
            return sock.makefile('rb').readline(16).strip() == b'OK'
    except (OSError, ValueError, IndexError):
        return False


def broker_process_alive(env):
    marker = project(env) / 'kafka/control.port'
    if not marker.exists():
        return False
    try:
        pid = int(marker.read_text().split()[1])
    except (ValueError, IndexError):
        raise RuntimeError('Marqueur Kafka incomplet; vérifier manuellement les processus avant de le retirer.')
    if pid <= 0:
        raise RuntimeError('Marqueur Kafka invalide.')
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE, aucune permission de tuer
        if not handle:
            if ctypes.get_last_error() == 87: return False  # ERROR_INVALID_PARAMETER: PID absent
            return True  # incertitude: refuser le reset
        try:
            return kernel.WaitForSingleObject(handle, 0) != 0
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)  # Unix uniquement, aucune livraison de signal
        stat = Path(f'/proc/{pid}/stat')
        if stat.exists():
            try:
                if stat.read_text().rsplit(')', 1)[1].split()[0] == 'Z': return False
            except FileNotFoundError:
                return False
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def topics(env, quiet=False):
    return run(env, *kafka_java(env, 'org.apache.kafka.tools.TopicCommand', '--bootstrap-server', '127.0.0.1:' + env['KAFKA_PORT'], '--list'), timeout=20, **({'capture_output': True} if quiet else {}))


def kafka_up(env):
    install_kafka(env)
    path = project(env) / 'kafka'
    data = path / 'data'
    data.mkdir(parents=True, exist_ok=True)
    if not control(env):
        if broker_process_alive(env):
            raise RuntimeError('Ancien processus Kafka encore présent ou PID réutilisé; diagnostic manuel requis.')
        free(env['KAFKA_PORT']); free(env['KAFKA_CONTROLLER_PORT'])
        # Un port de contrôle obsolète est inoffensif si les ports du broker sont libres.
        (path / 'control.port').unlink(missing_ok=True)
        token = secrets.token_hex(32)
        tokenfile = path / 'control.token'
        tokenfile.write_text(token, encoding='ascii'); tokenfile.chmod(0o600)
        settings = {'process.roles':'broker,controller','node.id':'1',
            'controller.quorum.voters':'1@127.0.0.1:' + env['KAFKA_CONTROLLER_PORT'],
            'listeners':'PLAINTEXT://127.0.0.1:' + env['KAFKA_PORT'] + ',CONTROLLER://127.0.0.1:' + env['KAFKA_CONTROLLER_PORT'],
            'advertised.listeners':'PLAINTEXT://127.0.0.1:' + env['KAFKA_PORT'],
            'controller.listener.names':'CONTROLLER','inter.broker.listener.name':'PLAINTEXT',
            'listener.security.protocol.map':'CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT',
            'log.dirs':data.as_posix(), 'offsets.topic.replication.factor':'1','transaction.state.log.replication.factor':'1',
            'transaction.state.log.min.isr':'1','group.initial.rebalance.delay.ms':'0','auto.create.topics.enable':'false',
            'log.retention.hours':'24','log.retention.bytes':'268435456','num.partitions':'3'}
        props = path / 'server.properties'
        # Java Properties : échappement Unicode et des antislashs.
        def escape(value):
            return ''.join(c if 32 <= ord(c) < 127 and c != '\\' else ('\\\\' if c == '\\' else ''.join('\\u%04x' % int.from_bytes(c.encode('utf-16-be')[i:i+2], 'big') for i in range(0, len(c.encode('utf-16-be')), 2))) for c in value)
        props.write_text(''.join(f'{k}={escape(v)}\n' for k,v in settings.items()), encoding='ascii')
        if not (data / 'meta.properties').exists():
            import base64
            cluster = base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip('=')
            run(env, *kafka_java(env, 'kafka.tools.StorageTool', 'format', '-t', cluster, '-c', props))
        with (project(env) / 'logs/kafka-console.log').open('ab') as log:
            flags = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS} if os.name == 'nt' else {'start_new_session': True}
            process = subprocess.Popen(kafka_java(env, ROOT / 'scripts/java/KafkaProcess.java', props, path / 'control.port'), cwd=ROOT,
                env=dict(env, DEVKIT_CONTROL_TOKEN=token), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **flags)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline and not control(env):
            if process.poll() is not None:
                raise RuntimeError('Kafka s’est arrêté; consulter logs/kafka-console.log')
            time.sleep(.5)
        if not control(env):
            process.terminate(); process.wait(timeout=20)
            raise RuntimeError('Contrôle Kafka indisponible après 40 secondes.')
    for _ in range(6):
        if control(env) and tcp(env['KAFKA_PORT']):
            try:
                topics(env, quiet=True); return
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                pass
        time.sleep(2)
    raise RuntimeError('Kafka ne répond pas; consulter les logs et lancer infra-down.')


def up(env):
    with lock(env):
        install_postgres_if_configured(env)
        postgres_up(env)
        kafka_up(env)


def down_unlocked(env):
    if control(env):
        if not control(env, 'STOP'):
            raise RuntimeError('Arrêt Kafka non confirmé.')
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and (tcp(env['KAFKA_PORT']) or tcp(env['KAFKA_CONTROLLER_PORT']) or control(env) or broker_process_alive(env)):
            time.sleep(.5)
        if tcp(env['KAFKA_PORT']) or tcp(env['KAFKA_CONTROLLER_PORT']) or control(env) or broker_process_alive(env):
            raise RuntimeError('Kafka toujours actif; aucun processus tiers ne sera tué.')
    elif tcp(env['KAFKA_PORT']) or tcp(env['KAFKA_CONTROLLER_PORT']) or broker_process_alive(env):
        raise RuntimeError('Kafka non identifié; aucun processus tiers ne sera arrêté.')
    (project(env) / 'kafka/control.port').unlink(missing_ok=True)
    if pg_running(env):
        run(env, pg(env, 'pg_ctl'), '-D', pg_data(env), '-m', 'fast', '-w', '-t', '60', 'stop')


def down(env):
    with lock(env):
        down_unlocked(env)


def reset(env):
    with lock(env):
        down_unlocked(env)
        # Renommer dans une quarantaine plutôt que supprimer de manière irréversible.
        trash = project(env) / 'tmp' / ('reset-' + uuid.uuid4().hex)
        trash.mkdir()
        for name, source in [('postgresql', pg_data(env)), ('kafka', project(env) / 'kafka/data')]:
            if source.exists():
                source.rename(trash / name)
        print(f'Anciennes données déplacées dans {trash}; suppression manuelle après validation.')
