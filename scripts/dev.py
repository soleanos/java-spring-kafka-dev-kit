"""Commandes locales, sans dépendance Python externe. À lancer via mise run."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import native

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = {"DEV_PROJECT": "java-spring-kafka-kit", "DEV_WORKSPACE": "~/dev-workspace",
            "POSTGRES_PORT": "5432", "POSTGRES_DB": "app", "POSTGRES_USER": "app",
            "POSTGRES_PASSWORD": "local-dev-only", "KAFKA_PORT": "9092",
            "KAFKA_UI_PORT": "8081", "APP_PORT": "8080", "INFRA_MODE": "native",
            "KAFKA_CONTROLLER_PORT": "9093", "POSTGRES_BIN": "", "KAFKA_HOME": "", "KAFKA_ARCHIVE": "",
            "KAFKA_DOWNLOAD_URL": "", "ALLOW_DOWNLOADS": "true", "REMOTE_DB_URL": "", "REMOTE_KAFKA_BOOTSTRAP": "",
            "REMOTE_TOPIC": "", "REMOTE_GROUP": "", "REMOTE_DB_USER": "", "REMOTE_DB_PASSWORD": "",
            "POSTGRES_ARCHIVE": "", "POSTGRES_SHA256": "", "POSTGRES_DOWNLOAD_URL": "", "KAFKA_UI_JAR": "", "KAFKA_UI_JAVA": "", "IT_POSTGRES_PORT": "15432", "IT_KAFKA_PORT": "19092", "IT_KAFKA_CONTROLLER_PORT": "19093"}
DIRS = ("bdd/backups", "bdd/imports", "bdd/scripts", "kafka/messages", "logs", "exchange/in", "exchange/out", "tmp")


def config():
    env = os.environ.copy()
    local = ROOT / ".env.local"
    values = DEFAULTS.copy()
    if local.exists():
        for number, line in enumerate(local.read_text(encoding="utf-8-sig").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, sep, value = line.partition("=")
            if not sep or key not in DEFAULTS or not value.strip():
                raise ValueError(f".env.local ligne {number}: clé inconnue ou valeur vide")
            values[key] = value.strip()
    values.update({key: os.environ[key] for key in DEFAULTS if key in os.environ})
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", values["DEV_PROJECT"]) or values["DEV_PROJECT"].endswith("-it"):
        # Le suffixe -it est réservé aux instances de test.
        raise ValueError("DEV_PROJECT: minuscules, chiffres, tirets et underscores uniquement")
    for key in ("POSTGRES_DB", "POSTGRES_USER"):
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,62}", values[key]):
            raise ValueError(f"{key}: identifiant PostgreSQL simple attendu")
    ports = [int(values[k]) for k in ("POSTGRES_PORT", "KAFKA_PORT", "KAFKA_UI_PORT", "APP_PORT", "KAFKA_CONTROLLER_PORT", "IT_POSTGRES_PORT", "IT_KAFKA_PORT", "IT_KAFKA_CONTROLLER_PORT")]
    if any(not 1024 <= p <= 65535 for p in ports) or len(set(ports)) != len(ports):
        raise ValueError("Les ports doivent être distincts et compris entre 1024 et 65535")
    env.update(values)
    if values["INFRA_MODE"] not in ("native", "docker", "remote"):
        raise ValueError("INFRA_MODE : native, docker ou remote")
    if not Path(values["DEV_WORKSPACE"]).expanduser().is_absolute():
        raise ValueError("DEV_WORKSPACE doit être absolu ou commencer par ~/")
    if values["ALLOW_DOWNLOADS"] not in ("true", "false"):
        raise ValueError("ALLOW_DOWNLOADS : true ou false")
    if any(c in values["POSTGRES_PASSWORD"] for c in "\r\n"):
        raise ValueError("Mot de passe local sur une seule ligne")
    env["SPRING_PROFILES_ACTIVE"] = "remote" if values["INFRA_MODE"] == "remote" else "local"
    if values["INFRA_MODE"] == "remote":
        required = ("REMOTE_DB_URL", "REMOTE_KAFKA_BOOTSTRAP", "REMOTE_TOPIC", "REMOTE_GROUP", "REMOTE_DB_USER", "REMOTE_DB_PASSWORD")
        if any(not values[k] for k in required) or not values["REMOTE_DB_URL"].startswith("jdbc:postgresql://"):
            raise ValueError("Mode remote : renseigner tous les paramètres REMOTE_* ; URL JDBC PostgreSQL attendue.")
        env.update(SPRING_DATASOURCE_URL=values["REMOTE_DB_URL"], SPRING_DATASOURCE_USERNAME=values["REMOTE_DB_USER"],
                   SPRING_DATASOURCE_PASSWORD=values["REMOTE_DB_PASSWORD"], SPRING_KAFKA_BOOTSTRAP_SERVERS=values["REMOTE_KAFKA_BOOTSTRAP"],
                   APP_EVENTS_TOPIC=values["REMOTE_TOPIC"], SPRING_KAFKA_CONSUMER_GROUP_ID=values["REMOTE_GROUP"])
    else:
        # Éviter qu’un environnement IDE ou CI détourne une opération locale vers une base distante.
        env.update(SPRING_DATASOURCE_URL=f"jdbc:postgresql://127.0.0.1:{values['POSTGRES_PORT']}/{values['POSTGRES_DB']}",
                   SPRING_DATASOURCE_USERNAME=values["POSTGRES_USER"], SPRING_DATASOURCE_PASSWORD=values["POSTGRES_PASSWORD"],
                   SPRING_KAFKA_BOOTSTRAP_SERVERS=f"127.0.0.1:{values['KAFKA_PORT']}", SPRING_KAFKA_CONSUMER_GROUP_ID="demo-events-v1", APP_EVENTS_TOPIC="demo.events.v1")
    return env


def workspace(env):
    base = Path(env["DEV_WORKSPACE"]).expanduser()
    if not base.is_absolute():
        raise ValueError("DEV_WORKSPACE doit être un chemin absolu ou commencer par ~/")
    base = base.resolve()
    for folder in ("tools", "cache", "projects", "projects-data", "shared/bdd", "shared/exchange"):
        (base / folder).mkdir(parents=True, exist_ok=True)
    path = native.project(env)
    for name in DIRS:
        (path / name).mkdir(parents=True, exist_ok=True)
    print(f"Workspace : {path}", flush=True)
    return path


def execute(env, *args, **kwargs):
    executable = shutil.which(args[0], path=env.get("PATH"))
    if not executable:
        raise RuntimeError(f"Commande introuvable : {args[0]}. Voir README.md.")
    return subprocess.run([executable, *args[1:]], cwd=ROOT, env=env, check=True, **kwargs)


def compose(env, *args, **kwargs):
    # Refuser un moteur distant : les actions locales ne doivent pas toucher une plateforme partagée.
    host = env.get('DOCKER_HOST', '') if not env.get('DOCKER_CONTEXT') else ''
    if not host:
        host = execute(env, 'docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}', capture_output=True, text=True).stdout.strip()
    if not host.startswith(('unix://', 'npipe://')):
        raise RuntimeError('Contexte Docker non local ou non reconnu; sélectionner un moteur local approuvé.')
    # --env-file évite le chargement implicite d'un autre .env. Les valeurs sont dans env.
    return execute(env, "docker", "compose", "--env-file", ".env.example", "-f", "compose.yaml", *args, **kwargs)


def doctor(env):
    print(f"Mode : {env['INFRA_MODE']}")
    for args in [("git", "--version"), ("java", "-version"), ("mvn", "-version")]:
        execute(env, *args)
    print(f"Python : {sys.version.split()[0]}")
    if env['INFRA_MODE'] == 'docker':
        execute(env, 'docker', 'info', '--format', '{{.ServerVersion}}')
        compose(env, 'config', '--quiet')
    elif env['INFRA_MODE'] == 'native':
        native.run(env, native.pg(env, 'pg_ctl'), '--version')
        print(f"Kafka : {native.kafka_home(env)} (installé : {native.kafka_home(env).exists()})")
    else:
        print('Configuration distante présente; TLS, ACL, migrations et disponibilité à valider avec le fournisseur.')
    for key in ('POSTGRES_PORT', 'KAFKA_PORT', 'KAFKA_CONTROLLER_PORT', 'APP_PORT'):
        print(f"{key}={env[key]} : {'occupé' if native.tcp(env[key]) else 'libre'}")


def infra_up(env):
    workspace(env)
    if env['INFRA_MODE'] == 'native': native.up(env)
    elif env['INFRA_MODE'] == 'docker': compose(env, 'up', '-d', '--wait', '--wait-timeout', '240', 'postgres', 'kafka')
    else: print('Infrastructure distante : aucun service local à démarrer.')


def infra_down(env):
    if env['INFRA_MODE'] == 'native': native.down(env)
    elif env['INFRA_MODE'] == 'docker': compose(env, '--profile', 'tools', 'down')
    else: print('Infrastructure distante : aucun service à arrêter.')


def local_only(env):
    if env['INFRA_MODE'] == 'remote':
        raise RuntimeError('Opération réservée aux infrastructures locales; utiliser le processus approuvé du fournisseur distant.')


def verify(env):
    if env['INFRA_MODE'] == 'remote':
        raise RuntimeError('Pas de tests d’intégration sur une infrastructure distante partagée. Utiliser test ou un mode local.')
    # Instance dédiée persistante, jamais la base du développeur. Ports distincts.
    it = dict(env, DEV_PROJECT=env['DEV_PROJECT'] + '-it', POSTGRES_PORT=env['IT_POSTGRES_PORT'],
              KAFKA_PORT=env['IT_KAFKA_PORT'], KAFKA_CONTROLLER_PORT=env['IT_KAFKA_CONTROLLER_PORT'],
              SPRING_PROFILES_ACTIVE='test', APP_EVENTS_TOPIC='devkit.it.events.v1', SPRING_KAFKA_CONSUMER_GROUP_ID='devkit-it',
              DEVKIT_IT_ENABLED='true')
    it['SPRING_DATASOURCE_URL'] = f"jdbc:postgresql://127.0.0.1:{it['POSTGRES_PORT']}/{it['POSTGRES_DB']}"
    it['SPRING_KAFKA_BOOTSTRAP_SERVERS'] = f"127.0.0.1:{it['KAFKA_PORT']}"
    with native.lock(dict(it, DEV_PROJECT=it['DEV_PROJECT'] + '-verify-lock')):
        try:
            infra_up(it)
            execute(it, 'mvn', '-B', 'verify')
        finally:
            infra_down(it)


def smoke(env):
    base = f"http://127.0.0.1:{env['APP_PORT']}"
    event = {"id": str(uuid.uuid4()), "message": "smoke-test local"}
    # Ne pas utiliser un proxy d'entreprise pour un endpoint loopback.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(base + "/actuator/health", timeout=5) as response:
        if json.load(response).get("status") != "UP":
            raise RuntimeError("Application non saine")
    req = urllib.request.Request(base + "/api/v1/events", json.dumps(event).encode(),
                                 {"Content-Type": "application/json"}, method="POST")
    with opener.open(req, timeout=30) as response:
        if response.status != 202:
            raise RuntimeError("HTTP 202 attendu")
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            with opener.open(base + "/api/v1/events/" + event["id"], timeout=5) as response:
                if json.load(response) == event:
                    print("OK : HTTP → Kafka → PostgreSQL : " + event["id"])
                    return
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
        time.sleep(1)
    raise RuntimeError("Événement non consommé dans le délai imparti")


def backup(env):
    dest = workspace(env) / "bdd/backups" / (dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".dump")
    temp = dest.with_suffix(".partial")
    try:
        with temp.open("xb") as output:
            local_only(env)
            if env['INFRA_MODE'] == 'native':
                assert_native_db(env)
                native.pg_client(env, 'pg_dump', '-d', env['POSTGRES_DB'], '-Fc', stdout=output)
            else:
                compose(env, 'exec', '-T', 'postgres', 'pg_dump', '-U', env['POSTGRES_USER'], '-d', env['POSTGRES_DB'], '-Fc', stdout=output)
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Sauvegarde : {dest}")


def assert_native_db(env):
    if not native.pg_running(env):
        raise RuntimeError('Démarrer PostgreSQL via infra-up.')
    actual = native.pg_client(env, 'psql', '-X', '-d', 'postgres', '-At', '-c', 'SHOW data_directory', capture_output=True, text=True).stdout.strip()
    if Path(actual).resolve() != native.pg_data(env).resolve():
        raise RuntimeError('Cluster PostgreSQL inattendu; opération refusée.')


def restore(env, archive):
    local_only(env)
    source = Path(archive).expanduser().resolve(strict=True)
    # Restauration dans une nouvelle base, sans écraser la base applicative.
    target = 'restore_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d%H%M%S') + '_' + uuid.uuid4().hex[:6]
    if not sys.stdin.isatty() or input(f'Restaurer un dump local de confiance dans {target} ? [oui/non] ') != 'oui':
        raise RuntimeError('Restauration annulée')
    if env['INFRA_MODE'] == 'native':
        assert_native_db(env)
        native.pg_client(env, 'createdb', target)
        native.pg_client(env, 'pg_restore', '-d', target, '--exit-on-error', '--no-owner', '--no-privileges', source)
    else:
        compose(env, 'exec', '-T', 'postgres', 'createdb', '-U', env['POSTGRES_USER'], target)
        with source.open('rb') as f:
            compose(env, 'exec', '-T', 'postgres', 'pg_restore', '-U', env['POSTGRES_USER'], '-d', target, '--exit-on-error', '--no-owner', '--no-privileges', stdin=f)
    print(f'Base restaurée : {target} (la base applicative reste inchangée).')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task', choices='setup doctor dev infra-up infra-down infra-status infra-logs ui build test verify clean smoke db-backup db-restore db-shell kafka-topics workspace reset tools-import tools-install'.split())
    parser.add_argument('args', nargs='*')
    parsed = parser.parse_args(); task = parsed.task
    env = config()
    if task == 'setup':
        workspace(env)
        if env['INFRA_MODE'] == 'native': native.install_postgres_if_configured(env)
        doctor(env)
        infra_up(env)
        execute(env, 'mvn', '-B', '-DskipTests', 'package')
        print('Setup terminé. Lancez mise run dev.')
    elif task == 'doctor': doctor(env)
    elif task == 'workspace': workspace(env)
    elif task == 'tools-import':
        if env['INFRA_MODE'] != 'native': raise RuntimeError('Commande réservée au mode natif.')
        if len(parsed.args) != 2: parser.error('tools-import ARCHIVE_POSTGRES SHA256')
        workspace(env); native.import_postgres(env, *parsed.args)
    elif task == 'tools-install':
        if env['INFRA_MODE'] != 'native': raise RuntimeError('Commande réservée au mode natif.')
        workspace(env); native.install_postgres_if_configured(env); native.install_kafka(env)
    elif task == 'dev':
        path = workspace(env)
        env['LOGGING_FILE_NAME'] = str(path / 'logs/application.log')
        infra_up(env)
        execute(env, 'mvn', 'spring-boot:run')
    elif task == 'infra-up': infra_up(env)
    elif task == 'infra-down': infra_down(env)
    elif task == 'infra-status':
        if env['INFRA_MODE'] == 'docker': compose(env, '--profile', 'tools', 'ps')
        elif env['INFRA_MODE'] == 'native':
            print('PostgreSQL : ' + ('actif' if native.pg_running(env) else 'arrêté'))
            print('Kafka : ' + ('processus identifié' if native.control(env) else 'non identifié/arrêté'))
        else: print('Distant : état géré par le fournisseur.')
    elif task == 'infra-logs':
        if env['INFRA_MODE'] == 'docker': compose(env, '--profile', 'tools', 'logs', '--tail', '100', '-f')
        elif env['INFRA_MODE'] == 'native':
            for name in ('postgresql.log', 'kafka-console.log'):
                path = workspace(env) / 'logs' / name
                print(f'--- {path} ---')
                if path.exists():
                    from collections import deque
                    with path.open(encoding='utf-8', errors='replace') as f: print(''.join(deque(f, maxlen=100)))
        else: print('Consulter les logs auprès du fournisseur distant.')
    elif task == 'ui':
        local_only(env)
        if env['INFRA_MODE'] == 'docker':
            infra_up(env); compose(env, '--profile', 'tools', 'up', '-d', 'kafka-ui')
            print(f"Kafka UI : http://127.0.0.1:{env['KAFKA_UI_PORT']}")
        else:
            if not env['KAFKA_UI_JAR']: raise RuntimeError('Renseigner KAFKA_UI_JAR (JAR approuvé) et éventuellement KAFKA_UI_JAVA. Voir docs/zero-admin.md.')
            jar = Path(env['KAFKA_UI_JAR']).expanduser().resolve(strict=True)
            if not native.control(env): raise RuntimeError('Démarrer Kafka via infra-up.')
            native.free(env['KAFKA_UI_PORT'])
            # Ne pas transmettre les paramètres Spring Boot de l’application à l’UI.
            ui_env = {k:v for k,v in env.items() if not k.startswith(('SPRING_', 'SERVER_', 'KAFKA_CLUSTERS_', 'REMOTE_', 'POSTGRES_'))}
            ui_env.update(SERVER_ADDRESS='127.0.0.1', SERVER_PORT=env['KAFKA_UI_PORT'], KAFKA_CLUSTERS_0_NAME='local',
                          KAFKA_CLUSTERS_0_BOOTSTRAPSERVERS='127.0.0.1:' + env['KAFKA_PORT'], KAFKA_CLUSTERS_0_READONLY='true', DYNAMIC_CONFIG_ENABLED='false')
            print(f"Kafka UI : http://127.0.0.1:{env['KAFKA_UI_PORT']} (Ctrl+C pour quitter)", flush=True)
            native.run(ui_env, env['KAFKA_UI_JAVA'] or 'java', '-jar', jar)
    elif task in ('build', 'test', 'clean'):
        args = {'build': ['-DskipTests', 'package'], 'test': ['test'], 'clean': ['clean']}
        execute(env, 'mvn', '-B', *args[task])
    elif task == 'verify': verify(env)
    elif task == 'smoke': local_only(env); smoke(env)
    elif task == 'db-backup': backup(env)
    elif task == 'db-restore':
        if len(parsed.args) != 1: parser.error('db-restore ARCHIVE.dump')
        restore(env, parsed.args[0])
    elif task == 'db-shell':
        local_only(env)
        if env['INFRA_MODE'] == 'native': assert_native_db(env); native.pg_client(env, 'psql', '-X', '-d', env['POSTGRES_DB'])
        else: compose(env, 'exec', 'postgres', 'psql', '-U', env['POSTGRES_USER'], '-d', env['POSTGRES_DB'])
    elif task == 'kafka-topics':
        local_only(env)
        if env['INFRA_MODE'] == 'native':
            if not native.control(env): raise RuntimeError('Kafka local non identifié.')
            native.topics(env)
        else: compose(env, 'exec', '-T', 'kafka', '/opt/kafka/bin/kafka-topics.sh', '--bootstrap-server', 'kafka:19092', '--list')
    elif task == 'reset':
        local_only(env); project = env['DEV_PROJECT']
        if not sys.stdin.isatty() or input(f'Réinitialisation de {project}. Tapez {project} : ') != project: raise RuntimeError('Reset annulé')
        if env['INFRA_MODE'] == 'native': native.reset(env)
        else: compose(env, '--profile', 'tools', 'down', '--volumes')
        print('Les sauvegardes hors dépôt sont conservées.')


if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: sys.exit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'ERREUR : {exc}', file=sys.stderr); sys.exit(1)
