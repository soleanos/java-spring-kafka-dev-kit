# Standards techniques

## Principes

Je privilégie un socle lisible, une configuration explicite et des automatismes proportionnés aux besoins du projet. Les règles ci-dessous sont le minimum attendu ; la structure d'un projet métier peut évoluer vers une architecture hexagonale, sans imposer cette complexité à l'exemple de démonstration.

- **Configuration** : un `mise.toml` par dépôt ; un lockfile validé ; pas de version d'outil implicite dans le poste ou dans la CI.
- **Java** : responsabilités distinctes (HTTP, publication, consommation, persistance). Injection par constructeur, données d'entrée validées, dépendances gérées par le BOM Spring Boot. Éviter les surcharges de versions sans justification.
- **API** : ressources nommées, version `/api/v1`, statuts HTTP cohérents. Documenter les contrats d'API et les comportements asynchrones. Le kit ne prétend pas intégrer une spécification OpenAPI contract-first ; l'ajouter selon les standards du projet.
- **BDD** : Flyway comme source de vérité ; migrations progressives, révisées et testées ; pas de création automatique de schéma en production. Contraintes BDD pour les invariants. Ne pas modifier une migration exécutée.
- **Kafka** : contrat de message versionné, clé de partition déterminée par le besoin d'ordre, groupes de consommateurs explicites, retries bornés, DLT inspectée et politique de rejeu documentée. La réplication locale à 1 n'est pas une référence de production. L'idempotence du consumer repose ici sur une clé primaire ; pour une vraie opération métier, enregistrer la déduplication et la mutation dans la même transaction. Si une transaction doit modifier la BDD et publier, considérer le transactional outbox plutôt qu'une double écriture naïve.
- **Tests** : unitaires rapides ; intégration avec les véritables technologies via une instance dédiée native ou Docker ; ne pas dépendre de l'ordre des tests ou de données persistantes. Ajouter les scénarios d'échec, de compatibilité, de charge et de replay propres au domaine.

## Sécurité

Le kit est destiné à des postes de développement, pas à un déploiement. Aucun compte de production, aucune donnée personnelle, aucune clé API dans Git ou dans les images. Les identifiants factices ne doivent jamais être réutilisés ailleurs. Les endpoints et Kafka sont sans authentification locale ; aucun accès réseau externe n'est prévu. Une interface Kafka en lecture seule n'est pas une barrière d'authentification.

En environnement d'entreprise : registres et miroirs approuvés, certificats d'entreprise installés correctement, proxy standard, vérification des versions et des images, SBOM/SCA selon la chaîne sécurité. Ne pas désactiver TLS pour résoudre un problème de certificat. Éviter les volumes hôte larges et les conteneurs privilégiés. Restreindre l'accès au moteur Docker. Ne jamais utiliser un dump de production non anonymisé.

En production, prévoir au minimum authentification/autorisation API, TLS et SASL Kafka selon la plateforme, comptes BDD dédiés à privilèges minimaux, secrets managés, migrations gouvernées, réplication et sauvegardes testées, métriques/alertes (lag, DLT, disponibilité), politique de rétention, limites de ressources et stratégie de reprise. Aucune de ces garanties n'est fournie par l'infrastructure locale.

## Revue avant fusion

Vérifier la lisibilité et la séparation des responsabilités, la compatibilité des contrats, les cas d'erreur, les impacts BDD, l'idempotence et les tests. La CI fournie compile et teste, mais ne configure pas Sonar, un scanner SCA ou un formateur : brancher les outils approuvés de l'équipe avant d'en faire un gate obligatoire.
