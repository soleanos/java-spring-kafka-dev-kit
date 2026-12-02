# Installation sans droits administrateur et modes d'infrastructure

## 1. Périmètre et responsabilités

Le mode natif est la référence pour les postes sans Docker. Nous utilisons uniquement des exécutables portables approuvés et des processus utilisateur. Le kit ne modifie ni les services Windows, ni le pare-feu, ni le registre, ni les certificats système, ni la politique d'exécution PowerShell. Aucune élévation n'est déclenchée.

Sur Windows, Mise, Git, Python, Java, Maven et PostgreSQL peuvent néanmoins être soumis à AppLocker/WDAC, à l'EDR, aux restrictions de téléchargement, aux runtimes Visual C++ ou aux droits sur le profil. Kafka en natif sur Windows peut aussi rencontrer des problèmes de verrouillage de fichiers (index, rétention, déplacement des logs). C'est un environnement de développement, pas une plateforme de production. Si le pilote échoue, privilégier l'infrastructure distante approuvée plutôt que de contourner les protections.

## 2. Mise portable et installation des outils

Voir le [README](../README.md#2-démarrage-rapide--poste-windows-sans-docker) pour la procédure manuelle sans admin. Les scripts `bootstrap.ps1` et `bootstrap.sh` sont des raccourcis facultatifs après installation de Mise et approbation manuelle de la configuration ; si les scripts PowerShell sont interdits, utiliser directement les commandes `mise install`, `mise run setup` et `mise run dev`. Ne pas changer ExecutionPolicy pour les exécuter.

`mise install` gère Java, Maven, Python. Vérifier `mise exec -- java -version`, `mise exec -- mvn -version`, `mise exec -- python --version`. Les versions exactes des outils flottants seront fixées par `mise.lock` lors du pilote (ne pas inventer ce fichier). Un premier téléchargement nécessite un accès aux artefacts, sauf s'ils sont déjà présents dans le cache Mise ou dans un dépôt approuvé.

## 3. PostgreSQL 17 sans installation système

Le site officiel PostgreSQL renvoie vers l'archive de binaires EDB Windows. Préférer la dernière version corrective 17.x approuvée. L'archive doit contenir `bin/pg_ctl.exe`, `bin/initdb.exe`, `bin/psql.exe`, les bibliothèques et fichiers `share/`. Ne pas extraire uniquement `bin/`.

```powershell
mise run tools-import -- "C:\approved\postgresql-17-windows-x64-binaries.zip" "SHA256_APPROUVE_64_CARACTERES"
```

Le script vérifie le SHA-256 fourni, refuse les traversées de chemin et les liens, extrait dans un répertoire temporaire, puis installe sous `tools/postgresql-17`. Il refuse d'écraser une distribution existante. Pour préparer le poste de façon automatisée, définir les variables suivantes dans `.env.local` ou via le dispositif d'entreprise :

| Variable | Valeur |
|---|---|
| `POSTGRES_ARCHIVE` | Chemin absolu vers un ZIP approuvé |
| `POSTGRES_SHA256` | Empreinte publiée/validée par l'équipe, pas une valeur calculée et auto-approuvée |
| `POSTGRES_DOWNLOAD_URL` | Alternative HTTPS approuvée à `POSTGRES_ARCHIVE` |
| `POSTGRES_BIN` | Répertoire `bin` existant, prioritaire sur les imports |

`mise run setup` installe depuis cette configuration si nécessaire. En l'absence de configuration d'archive, le diagnostic explique comment importer les binaires ; aucune URL ou empreinte PostgreSQL n'est devinée. Le contrôle de version majeure 17 est effectué au démarrage. Sur Linux/macOS, fournir des binaires de la plateforme compatible (par exemple `POSTGRES_BIN=/usr/lib/postgresql/17/bin` sur Debian/Ubuntu). Aucune installation de package système n'est effectuée par le kit.

Au premier `infra-up`, `initdb` initialise un cluster propre au projet et `pg_ctl` le lance sur 127.0.0.1. Le compte local d'initialisation est administrateur du cluster PostgreSQL mais n'a pas besoin de droits administrateur OS. Le mot de passe est transmis par fichier temporaire, l'authentification utilise SCRAM. Modifier les identifiants avant la première initialisation ; un changement après coup nécessite une rotation/migration ou un reset explicite. Pour du développement multiutilisateur, prévoir des comptes moins privilégiés et une isolation approuvée.

## 4. Kafka natif

L'archive officielle Apache Kafka 3.9.2 Scala 2.13 est téléchargée depuis `archive.apache.org` (SHA-512 fixé dans `scripts/native.py`, issu de l'empreinte Apache publiée). Elle est partagée entre les projets. Un miroir HTTPS peut être configuré via `KAFKA_DOWNLOAD_URL` ; son contenu doit être strictement identique. Pour un réseau fermé :

```ini
ALLOW_DOWNLOADS=false
KAFKA_ARCHIVE=C:/approved/kafka_2.13-3.9.2.tgz
POSTGRES_ARCHIVE=C:/approved/postgresql-17-windows-x64-binaries.zip
# POSTGRES_SHA256=... empreinte approuvée réelle
```

`ALLOW_DOWNLOADS=false` empêche les téléchargements d'archives gérés par le script Python, pas ceux de Mise ou Maven ; préparer leurs caches/mirrors séparément. `KAFKA_HOME` permet d'utiliser une distribution 3.9.2 déjà approuvée. Le kit démarre Kafka via Java et le classpath des JARs, ce qui évite les très longues commandes des scripts batch Windows. Les données KRaft sont formatées uniquement lors de la première création de l'instance. Les ports broker/controller sont sur loopback, le heap broker est limité à 512 Mio. Les logs sont locaux ; prévoir plusieurs Go d'espace disque et surveiller leur croissance. Arrêter Kafka proprement via la commande dédiée, pas en supprimant des fichiers pendant qu'il tourne.

Le contrôleur local Java utilise un port loopback éphémère et un jeton généré dans le workspace. Il ne se substitue pas à une authentification Kafka ; ne pas partager le workspace avec d'autres utilisateurs. Le script ne tue pas un PID arbitraire. En cas de PID réutilisé ou de processus non identifié, il refuse l'arrêt/reset et demande un diagnostic.

### Kafka UI sans Docker (optionnel)

La CLI `mise run kafka-topics` fonctionne sans outil supplémentaire. Pour une UI, faire approuver un JAR [Kafbat UI](https://github.com/kafbat/kafka-ui) construit ou distribué par l'équipe, ainsi que son empreinte et son JDK requis. Certaines versions récentes nécessitent un JDK plus récent que 21 : utiliser un Java dédié via `KAFKA_UI_JAVA` sans modifier le JDK de l'application. Aucun JAR tiers n'est téléchargé ni exécuté automatiquement. Exemple :

```ini
KAFKA_UI_JAR=C:/dev/tools/kafka-ui/api-v1.5.1.jar
KAFKA_UI_JAVA=C:/dev/tools/jdk-25/bin/java.exe
```

`mise run ui` démarre le JAR approuvé en premier plan avec adresse 127.0.0.1, configuration statique et lecture seule. Ctrl+C pour l'arrêter. Les variables de configuration de l'API ne sont pas transmises à l'UI. Vérifier la compatibilité de la version retenue ; l'UI n'est pas indispensable au fonctionnement. En Docker, `mise run ui` lance le conteneur optionnel défini dans Compose.

## 5. Mode Docker

Si Docker Engine et Compose V2 sont déjà autorisés et démarrés :

```ini
INFRA_MODE=docker
```

```powershell
mise run doctor
mise run setup
mise run dev
```

Aucune installation Docker n'est déclenchée. Les conteneurs et volumes sont nommés par projet, les ports exposés sont loopback. `infra-down` arrête les conteneurs sans effacer les volumes. `reset` les supprime après confirmation. Le moteur Docker et le contexte courant doivent correspondre à un environnement local approuvé ; ne pas pointer le client Docker sur un environnement partagé. Pour passer d'un mode à l'autre, arrêter l'ancien mode et sauvegarder/restaurer les données nécessaires explicitement.

## 6. Mode distant

Utiliser exclusivement une plateforme de développement autorisée, avec une base/schéma et un topic/groupe dédiés. Faire appliquer la migration Flyway et créer les topics de l'exemple (`REMOTE_TOPIC` et `.DLT`) par le processus de la plateforme. L'application n'effectue ni migration ni création de topics automatique avec le profil `remote`. Ne jamais reprendre des identifiants ou données de production.

```ini
INFRA_MODE=remote
REMOTE_DB_URL=jdbc:postgresql://db.example.invalid:5432/dev?sslmode=verify-full
REMOTE_DB_USER=dev
# REMOTE_DB_PASSWORD à injecter par un mécanisme approuvé
REMOTE_KAFKA_BOOTSTRAP=kafka.example.invalid:9093
REMOTE_TOPIC=dev.myname.events.v1
REMOTE_GROUP=dev.myname.events
```

Les valeurs `example.invalid` sont illustratives. `REMOTE_DB_PASSWORD` est requis ; de préférence injecté dans l'environnement du processus via un coffre ou l'IDE plutôt que stocké en clair dans `.env.local`. Le profil remote utilise Kafka SSL par défaut. Pour SASL_SSL, adapter la configuration Spring Kafka selon le fournisseur : `REMOTE_KAFKA_SECURITY_PROTOCOL=SASL_SSL` dans l'environnement, `SPRING_KAFKA_PROPERTIES_SASL_MECHANISM` et la configuration JAAS/truststore approuvée, ou un fichier Spring privé. Ne jamais versionner les secrets, ni désactiver la validation TLS. Le kit n'automatise pas l'authentification d'une plateforme propriétaire.

`mise run test` ne contacte pas les services ; `mise run verify`, `smoke`, `reset`, `db-backup`, `db-restore`, `db-shell`, `ui` et `kafka-topics` sont refusés en remote. `setup` ne provisionne rien côté distant. `dev` utilise les paramètres distants et consomme réellement les événements du groupe dédié : valider les ACL avant de le lancer. Les variables `.env.local` sont chargées par le script Python et non automatiquement par l'IDE.

## 7. Réseau d'entreprise et contrôles

- Configurer le proxy système et les variables `HTTPS_PROXY`/`NO_PROXY` conformément aux règles IT. Les accès locaux ne doivent pas transiter par le proxy. Pour Python, installer les CA approuvées selon la plateforme ou utiliser le bundle `SSL_CERT_FILE` fourni par l'équipe ; ne jamais désactiver TLS.
- Maven : mirror et proxy dans `~/.m2/settings.xml`, secrets via mécanisme autorisé. Mise : référentiels/miroirs et cache selon sa documentation et les backends choisis. Pour du hors ligne complet, préparer également les distributions JDK/Maven/Python et les dépendances Maven (plugins compris).
- Les archives Kafka sont épinglées par SHA-512. PostgreSQL est épinglé par une empreinte approuvée fournie par l'équipe. Vérifier aussi les signatures/provenances en amont et scanner les artefacts. Les binaires déjà présents (`POSTGRES_BIN`, `KAFKA_HOME`, UI) doivent être approuvés par ailleurs.
- Aucun téléchargement de binaire n'est possible si les politiques interdisent son exécution ; solliciter l'équipe IT et basculer en remote si nécessaire.

Références : [Mise](https://mise.jdx.dev/installing-mise.html), [PostgreSQL Windows](https://www.postgresql.org/download/windows/), [EDB binaires](https://www.enterprisedb.com/download-postgresql-binaries), [pg_ctl](https://www.postgresql.org/docs/17/app-pg-ctl.html), [Kafka 3.9](https://kafka.apache.org/39/getting-started/quickstart/), [SHA-512 Apache](https://archive.apache.org/dist/kafka/3.9.2/kafka_2.13-3.9.2.tgz.sha512), [Kafbat UI](https://ui.docs.kafbat.io/configuration/configuration-file).
