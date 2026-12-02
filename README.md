# Developer Kit — Java / Spring Boot / Kafka

> Socle de développement local · V2 · Docker optionnel · Windows sans élévation

## 1. Pourquoi ce socle ?

Je souhaite que chaque développeur puisse cloner un projet, retrouver l'environnement attendu, lancer ses dépendances et travailler depuis son IDE sans devoir solliciter systématiquement le support informatique. Le poste de développement doit être reproductible, mais il ne doit pas devenir une contrainte supplémentaire.

Le principe retenu est simple : **Mise gère les outils et les commandes, les services techniques sont interchangeables**. Nous privilégions une installation dans l'espace utilisateur. Docker reste disponible lorsque le poste le permet ; il ne fait pas partie des prérequis obligatoires du projet. Les outils sont mutualisés, les données restent isolées par application.

Ce dépôt est un modèle, pas un framework interne ni une infrastructure de production. Les conventions doivent rester stables d'un projet à l'autre ; les besoins métier ne doivent pas être couplés au mode d'installation local.

## 2. Démarrage rapide — poste Windows sans Docker

**Prérequis :** un poste Windows x64, Git approuvé, Mise autorisé, accès aux artefacts approuvés et droits d'écriture dans son profil. Pas de WSL, pas de Docker, pas de service Windows, pas d'élévation demandée par le kit. Des politiques de sécurité, un runtime Visual C++ manquant, des ACL ou un proxy peuvent néanmoins bloquer les exécutables ; dans ce cas, utiliser la procédure IT ou le mode distant. Ne pas contourner les règles de sécurité.

### 2.1 Installer Mise dans son espace utilisateur

Télécharger l'archive Windows x64 officielle de [Mise](https://github.com/jdx/mise/releases), selon la version validée par l'équipe. Vérifier la provenance et l'empreinte publiée ou celle du dépôt interne. Extraire `mise.exe` dans `%LOCALAPPDATA%\dev-tools\mise` (ou un chemin utilisateur approuvé). Dans PowerShell :

```powershell
$miseDir = Join-Path $env:LOCALAPPDATA 'dev-tools\mise'
$env:Path = "$miseDir;$env:Path"
mise --version
```

Pour le rendre disponible dans les autres terminaux, ajouter ce répertoire au PATH **utilisateur**, via les paramètres Windows autorisés. Aucune modification du PATH système n'est nécessaire. Si Git n'est pas fourni, demander une distribution portable approuvée. Pour Linux/macOS, suivre la [documentation Mise](https://mise.jdx.dev/installing-mise.html).

### 2.2 Préparer le projet

```powershell
# Après clonage, dans la racine du dépôt
Copy-Item .env.example .env.local
# Lire mise.toml et les scripts avant d'autoriser leur exécution
mise trust
mise install
mise run workspace
```

Les valeurs par défaut conviennent à l'exemple. Sur un nouveau projet, définir un `DEV_PROJECT` unique dans `.env.local`. Si les ports sont occupés, en choisir d'autres (y compris les ports de test).

### 2.3 Installer PostgreSQL portable (une seule fois par workspace)

Récupérer l'archive **binaire ZIP**, pas l'installateur EXE, depuis [PostgreSQL / EDB](https://www.postgresql.org/download/windows/) ou un dépôt interne. Utiliser PostgreSQL 17 x64 avec le dernier correctif validé. Le ZIP n'est pas fourni dans ce dépôt. Obtenir le SHA-256 attendu auprès d'une source approuvée (le calcul local seul ne prouve pas l'authenticité).

```powershell
# Remplacer les deux valeurs par le chemin et l'empreinte approuvés
mise run tools-import -- "C:\approved\postgresql-17-windows-x64-binaries.zip" "SHA256_APPROUVE_64_CARACTERES"
```

Alternative : si les binaires PostgreSQL 17 sont déjà disponibles, définir `POSTGRES_BIN=C:/chemin/postgresql/bin` dans `.env.local`. Sur Linux/macOS, utiliser des binaires compatibles déjà installés ou fournis par l'équipe ; le kit n'installe pas de paquet système.

Pour automatiser cette étape sur tous les postes, renseigner dans `.env.local` (ou injecter par le bootstrap approuvé) `POSTGRES_ARCHIVE` + `POSTGRES_SHA256`, ou `POSTGRES_DOWNLOAD_URL` + `POSTGRES_SHA256` pour un miroir HTTPS approuvé. Le `setup` importera automatiquement l'archive si nécessaire. Aucun SHA-256 fictif ni URL privée n'est fourni.

### 2.4 Démarrer

```powershell
mise run setup
mise run dev
```

`setup` crée les répertoires, vérifie les outils, installe Kafka 3.9.2 (archive Apache avec SHA-512 fixé), démarre PostgreSQL/Kafka et construit le JAR. `dev` démarre l'API Spring Boot. Dans un deuxième terminal à la racine :

```powershell
mise run smoke
mise run verify
```

Le smoke test envoie un événement à l'API, puis vérifie sa consommation et sa persistance. `verify` démarre une **instance d'intégration dédiée** sans Docker en mode natif, exécute les tests et arrête cette instance. Les données de développement ne sont pas utilisées.

Pour travailler depuis IntelliJ, lancer `mise run infra-up`, ouvrir `pom.xml`, sélectionner le JDK retourné par `mise where java`, configurer le profil `local`, puis démarrer `DevKitApplication` en debug. Voir [IDE](docs/ide.md).

Pour arrêter : Ctrl+C dans le terminal Spring Boot, puis `mise run infra-down`. Les données sont conservées. Pour le détail des erreurs, voir [le runbook](docs/runbook.md).

## 3. Trois modes d'infrastructure

| Mode | Prérequis | Usage |
|---|---|---|
| `native` (défaut) | JDK/Maven/Python via Mise, binaires PostgreSQL 17 et Kafka | Poste d'entreprise, sans Docker ni élévation |
| `docker` | Docker Engine/Desktop et Compose v2 déjà autorisés | Poste équipé, isolation par conteneurs |
| `remote` | BDD et Kafka de développement approuvés, TLS/ACL | Poste verrouillé, services mutualisés côté entreprise |

Changer `INFRA_MODE` dans `.env.local` **après avoir arrêté l'ancien mode**. Les données natives et Docker ne sont pas synchronisées. Voir [installation zero-admin et modes](docs/zero-admin.md). Les services distants ne sont ni démarrés ni arrêtés par le kit ; les migrations et la création de topics y sont désactivées par défaut, et les opérations locales destructrices sont refusées. Ne jamais utiliser un environnement de production.

## 4. Architecture et versions

```mermaid
flowchart LR
    Dev[Développeur / IDE] --> Mise[Mise : outils et tâches]
    Mise --> App[API Spring Boot locale]
    Mise --> Mode{Mode infrastructure}
    Mode --> Native[Processus natifs]
    Mode --> Docker[Docker Compose]
    Mode --> Remote[Services de dev distants]
    App --> Kafka[Kafka]
    Kafka --> Consumer[Consumer]
    Consumer --> DB[(PostgreSQL)]
```

| Composant | Version du modèle | Rôle |
|---|---|---|
| Java Temurin | 21 LTS | API et Kafka |
| Maven | 3.9.16 | Build |
| Python | 3.13 | Orchestration, bibliothèque standard uniquement |
| Spring Boot | 3.5.16 | API existante de la V1 |
| Kafka | 3.9.2 | KRaft mono-nœud, sans ZooKeeper |
| PostgreSQL | 17.x (Docker : 17.12) | Persistance, Flyway |
| Kafka UI | Facultatif (JAR approuvé ou Docker 1.5.1) | Inspection |

La ligne Spring Boot 3.5 a atteint sa dernière release OSS avec 3.5.16. Elle est conservée pour la compatibilité de l'exemple V1 ; pour un nouveau projet, prévoir une migration vers une ligne maintenue et validée par l'équipe. De même, Kafka et PostgreSQL doivent faire l'objet d'une revue régulière des versions et correctifs. Ce kit ne prétend pas figer la dernière version de chaque composant. Générer et commiter le véritable `mise.lock` sur un poste autorisé (`mise lock`, `mise install --locked`) avant généralisation.

## 5. Workspace commun

Par défaut `%USERPROFILE%\dev-workspace` sur Windows et `~/dev-workspace` ailleurs. Configurable par `DEV_WORKSPACE` (chemin absolu). Préférer un chemin court, hors OneDrive et hors dépôt Git, accessible au seul développeur.

```text
dev-workspace/
├── tools/                     # binaires mutualisés, installés une fois
│   ├── postgresql-17/
│   └── kafka-3.9.2/
├── cache/                     # archives vérifiées
├── projects/                  # espace proposé pour les clones (pas de déplacement automatique)
├── shared/
│   ├── bdd/                   # scripts/données fictives partagés par choix
│   └── exchange/              # échanges inter-projets explicites
└── projects-data/
    ├── java-spring-kafka-kit/
    │   ├── bdd/
    │   │   ├── data/           # cluster natif créé au démarrage
    │   │   ├── backups/
    │   │   ├── imports/
    │   │   └── scripts/
    │   ├── kafka/
    │   │   ├── data/           # stockage KRaft natif
    │   │   ├── messages/
    │   │   └── server.properties
    │   ├── logs/
    │   ├── exchange/{in,out}/
    │   └── tmp/
    └── java-spring-kafka-kit-it/ # infrastructure dédiée aux tests
```

Les répertoires de données et de configuration sont créés au besoin par les services natifs ; `workspace` crée les répertoires d'organisation. En Docker, les données des services sont dans leurs volumes propres. Un identifiant de projet ne doit pas être partagé par deux clones indépendants. Le suffixe `-it` est réservé aux tests. Les dumps restent des données sensibles même s'ils ne sont pas versionnés ; utiliser uniquement des jeux fictifs ou anonymisés.

## 6. Commandes communes

Toutes s'exécutent à la racine via `mise run <commande>`. Les arguments supplémentaires suivent `--`.

| Commande | Fonction | Modes |
|---|---|---|
| `setup` | Préparer outils, workspace, services et build | tous |
| `doctor` | Contrôler prérequis et ports | tous |
| `workspace` | Créer les répertoires | tous |
| `tools-import` | Importer PostgreSQL portable (archive, SHA-256) | natif |
| `tools-install` | Installer Kafka et PostgreSQL si configuré | natif |
| `infra-up` | Démarrer les services locaux | natif/Docker (no-op distant) |
| `infra-down` | Arrêt sans perte de données | natif/Docker (no-op distant) |
| `infra-status` | État des services | tous |
| `infra-logs` | Logs (100 dernières lignes en natif) | local |
| `dev` | Démarrer l'application | tous |
| `build` | Construire le JAR | tous |
| `test` | Tests unitaires sans services | tous |
| `verify` | Tests unitaires + intégration sur instance dédiée | natif/Docker |
| `smoke` | Vérification du flux complet | natif/Docker |
| `db-backup` | Dump PostgreSQL local | natif/Docker |
| `db-restore -- fichier.dump` | Restauration dans une nouvelle base | natif/Docker |
| `db-shell` | Console SQL | natif/Docker |
| `kafka-topics` | Lister les topics | natif/Docker |
| `ui` | UI Kafka facultative | natif (JAR)/Docker |
| `clean` | Nettoyer `target/` | tous |
| `reset` | Réinitialiser après confirmation | natif/Docker |

`reset` déplace les données natives dans une quarantaine locale (à purger manuellement) ; en Docker, supprime les volumes du projet après confirmation. Les sauvegardes hors volumes restent présentes. `db-restore` ne remplace jamais la base applicative. Aucun script ne tue un processus inconnu ou n'installe un service système.

## 7. Application de démonstration

- API `POST /api/v1/events` : accepte un UUID et un message ; HTTP 202 après publication Kafka confirmée.
- Topic `demo.events.v1` (3 partitions, réplication 1 en local). Consumer avec retries bornés, DLT `demo.events.v1.DLT`, idempotence via la clé primaire PostgreSQL.
- API `GET /api/v1/events/{id}` : vérifie la persistance asynchrone.
- Flyway gère le schéma local, Actuator expose la santé. Contrat JSON dans `infra/kafka/contracts` ; requêtes dans `requests/events.http`.

| Service local | Adresse par défaut |
|---|---|
| API | http://127.0.0.1:8080 |
| Health | http://127.0.0.1:8080/actuator/health |
| PostgreSQL | 127.0.0.1:5432, base `app`, utilisateur `app`, mot de passe fictif `local-dev-only` |
| Kafka | 127.0.0.1:9092 (controller natif 9093) |
| Kafka UI facultative | http://127.0.0.1:8081 |
| Intégration | PostgreSQL 15432, Kafka 19092, controller 19093 |

Le code est volontairement simple, pour montrer le comportement technique plutôt que figer une architecture métier. Les garanties locales (absence d'authentification Kafka, réplication 1, compte PostgreSQL de développement) ne sont pas des garanties de production.

## 8. Organisation du dépôt

| Chemin | Responsabilité |
|---|---|
| `mise.toml` | Outils et tâches communes |
| `.env.example` | Configuration de référence, copier en `.env.local` ignoré par Git |
| `scripts/dev.py` | Orchestration et interface commune |
| `scripts/native.py` | Import d'archives vérifiées, processus natifs, sécurité des opérations |
| `scripts/java/KafkaProcess.java` | Contrôle d'arrêt local du JVM Kafka |
| `compose.yaml` | Alternative Docker |
| `src/` | Exemple API, Kafka, BDD et tests |
| `infra/` | Contrats Kafka, requêtes d'aide BDD |
| `.github/` | CI et Dependabot |
| `docs/` | Guides opérationnels et standards |

## 9. Documentation et maintien

- [Zero Admin : Windows, proxy, installation hors ligne et modes](docs/zero-admin.md)
- [IDE et debug](docs/ide.md)
- [Runbook : dépannage, arrêt, sauvegarde, restauration](docs/runbook.md)
- [Standards techniques](docs/standards.md)
- [Adoption, CI et mise à jour des versions](docs/adoption.md)
- [Vérifications effectuées et limites](docs/validation.md)

Le workflow GitHub prévoit des tests sur un runner Linux Docker et un runner Linux natif ; l'installation de PostgreSQL sur ce dernier peut utiliser `sudo` **sur le runner CI uniquement**, jamais dans le bootstrap développeur. Dependabot propose des mises à jour Maven, Actions et Compose ; les versions natives et le lockfile doivent être maintenus par l'équipe. Nous ne fusionnons pas automatiquement une mise à jour d'outillage non testée.

**Critère d'adoption :** un pilote sur un vrai poste Windows d'entreprise sans droits administrateur, puis un smoke test, une exécution `verify`, un arrêt/redémarrage et une restauration de sauvegarde réussis. L'exécution Windows réelle n'a pas encore été certifiée. Ne pas imposer le socle à l'équipe avant cette validation.
