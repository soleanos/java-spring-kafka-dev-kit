# Base de données
Les migrations versionnées sont dans `src/main/resources/db/migration`. Aucun DDL métier dans les scripts Docker. Les requêtes d'aide non destructives sont dans `queries/`. Les dumps et imports locaux vont dans le workspace externe (`mise run workspace`). Ne jamais committer de données réelles.
