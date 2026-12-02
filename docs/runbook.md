# Runbook développeur

## Démarrage et diagnostic

```powershell
mise run doctor
mise run infra-up
mise run infra-status
mise run dev
```

Dans un second terminal : `mise run smoke`. Pour arrêter, Ctrl+C sur l'API, puis `mise run infra-down`. En natif, `infra-logs` affiche les 100 dernières lignes des logs PostgreSQL et Kafka dans `projects-data/<projet>/logs` ; pour suivre un fichier sous PowerShell : `Get-Content <chemin> -Tail 100 -Wait`. En Docker, `infra-logs` suit les logs Compose (Ctrl+C pour sortir). Les logs Spring Boot sont écrits dans le workspace via `dev`.

| Symptôme | Action |
|---|---|
| `mise` introuvable | Vérifier le PATH utilisateur, `mise --version` |
| PG introuvable | Importer ZIP approuvé ou définir POSTGRES_BIN ; ne pas lancer d'installateur système |
| DLL Visual C++ manquante | Demander un runtime approuvé à IT, ou passer en remote |
| Téléchargement bloqué | Miroir/caches approuvés, procédure [zero-admin](zero-admin.md) |
| SHA non conforme | Ne pas exécuter l'archive ; vérifier la provenance et demander l'empreinte approuvée |
| Port déjà utilisé | Arrêter son propre service ou modifier les ports du projet et de l'IDE ; jamais tuer un PID inconnu |
| Kafka ne démarre pas | Vérifier `kafka-console.log`, le chemin (court, sans synchronisation), le heap, les ports, les ACL et le JDK 21 |
| Kafka Windows : fichier verrouillé | Arrêter proprement, vérifier antivirus/ACL selon politique, tester un nouveau workspace ; utiliser remote si récurrent |
| PostgreSQL data directory différent | Refus volontaire : corriger le port/identifiant, ne pas forcer |
| Mot de passe PostgreSQL invalide | Valeurs d'initialisation existantes ; effectuer une rotation approuvée, ne pas changer les variables au hasard |
| Flyway migration en échec | Lire les logs et l'historique, corriger via nouvelle migration ; pas de `repair` automatique |
| Tests d'intégration ignorés | Utiliser `mise run verify` ; `mvn verify` seul n'active pas le test d'intégration |
| IT : conflit de ports | Régler `IT_POSTGRES_PORT`, `IT_KAFKA_PORT`, `IT_KAFKA_CONTROLLER_PORT` |
| Broker non identifié / PID réutilisé | Consulter les processus et fichiers `control.*` ; ne retirer un marqueur obsolète qu'après confirmation que le processus correspondant est arrêté |

## Base de données

`mise run db-shell` ouvre psql sur le cluster local attendu (sortir avec `\q`). Les requêtes d'inspection non destructives sont dans `infra/bdd/queries`.

```powershell
mise run db-backup
# Sélectionner le dump affiché, puis :
mise run db-restore -- "C:\Users\me\dev-workspace\projects-data\java-spring-kafka-kit\bdd\backups\fichier.dump"
```

La sauvegarde est un `pg_dump -Fc` horodaté. Le fichier partiel est supprimé en cas d'échec. La restauration demande confirmation puis crée une nouvelle base `restore_<timestamp>_<suffixe>` ; elle ne remplace pas la base applicative. Vérifier les tables et données fictives via un client SQL. En cas d'échec, la base de restauration partielle reste à examiner/nettoyer manuellement. Restaurer uniquement des dumps fiables et approuvés : un dump peut contenir des instructions SQL. Ne jamais importer un dump de production non anonymisé. Les sauvegardes sont stockées hors Git ; appliquer la politique de rétention de l'équipe.

## Kafka

`mise run kafka-topics` liste les topics du broker local. Le broker KRaft est mono-nœud. Les topics de l'exemple sont créés par l'application avec trois partitions et réplication 1. Les messages en erreur sont dirigés vers la DLT après retries. Avant tout rejeu, corriger la cause et examiner les messages ; ne pas déclencher un rejeu automatique. La politique de rejeu appartient à l'application métier.

## Reset local

1. Arrêter l'application. Effectuer un dump si nécessaire.
2. Vérifier `INFRA_MODE`, `DEV_PROJECT` et le workspace.
3. Lancer `mise run reset` et saisir exactement le nom du projet.
4. En natif, les données sont déplacées dans `tmp/reset-...` après arrêt ; supprimer cette quarantaine manuellement une fois le redémarrage validé. En Docker, les volumes du projet sont supprimés.
5. Relancer `mise run setup` puis `mise run smoke` après démarrage de l'API.

Le kit ne supprime pas les sauvegardes et refuse les opérations destructrices en mode remote. Le changement de mode n'effectue pas de migration des données. Ne pas modifier les ports pendant que les services tournent.

## Tests et hygiène locale

`mise run test` n'a pas besoin de BDD/Kafka. `mise run verify` utilise `<DEV_PROJECT>-it`, des ports spécifiques et un topic dédié, puis arrête l'instance. Les données IT persistent pour éviter une réinitialisation destructive automatique ; les tests utilisent des UUID uniques. Pour un nettoyage IT, arrêter cette instance, inspecter les répertoires/volumes suffixés `-it`, puis utiliser la procédure d'équipe de nettoyage ciblé. Ne jamais supprimer la totalité de `dev-workspace` pour résoudre un problème local.
