# État de validation — V2

## Contrôles effectués à la livraison

- 10 tests Python réussis (`python -m unittest discover -s scripts/tests -v`) : paramètres, ports, workspace isolé, mode natif par défaut, interdictions du mode distant, absence d'appel Docker en mode natif, import et intégrité des archives, protection contre la traversée de chemin, quarantaine des données et séparation de l'infrastructure de test.
- Compilation de `scripts/java/KafkaProcess.java` avec Java 21 ; lancement réel en mode source Java avec une classe Kafka **factice** empaquetée en JAR (classpath wildcard). Vérification du refus d'un mauvais jeton, de STATUS, de STOP et de l'exécution d'un shutdown hook. Ce contrôle n'est pas un test de Kafka réel.
- Validation de syntaxe Python, TOML, XML, JSON et YAML ; cohérence des 21 commandes Mise et des liens locaux du README.
- Intégrité de l'archive ZIP.

## Limites de cette livraison

Le runtime utilisé pour les contrôles ne dispose pas de Mise, Maven, Docker ni de la distribution PostgreSQL/Kafka. Il ne s'agit pas d'un vrai poste Windows. L'application Spring Boot, les services natifs réels, la CI, la configuration Compose, l'installation des distributions, le smoke test et les tests d'intégration de bout en bout n'ont donc pas été exécutés. Le contrôle YAML n'est pas une validation du schéma GitHub Actions/Compose. Aucun `mise.lock` n'a été généré artificiellement. Les archives de binaires ne sont pas incluses. Le SHA-512 Kafka a été relevé dans l'empreinte officielle Apache ; le SHA-256 PostgreSQL doit être fourni par le processus d'approbation de l'équipe.

## Recette du pilote avant adoption

| Test | Résultat attendu |
|---|---|
| Windows x64, compte standard, sans Docker ni WSL | Mise portable et outils accessibles dans le profil sans UAC |
| Archive PostgreSQL approuvée + SHA256 | Import valide ; empreinte erronée refusée |
| `mise run setup`, `mise run dev` | PostgreSQL, Kafka, API locaux opérationnels |
| `mise run smoke` | HTTP 202, consommation et lecture de l'événement en BDD |
| `mise run verify` | Tests unitaires + intégration exécutés, instance IT arrêtée |
| `mise run db-backup`, `mise run db-restore` | Dump présent, nouvelle base restaurée, base applicative intacte |
| `mise run infra-down`, `infra-up` | Arrêt propre puis persistance des données |
| Deux projets aux ports différents | Aucune collision de données/ports ; outils mutualisés |
| Proxy/CA, cache, archives internes | Aucun contournement de sécurité ; accès approuvé ou erreur explicite |
| Mode Docker sur poste équipé | Mêmes commandes et même smoke test |
| Mode remote sur plateforme de dev dédiée | TLS/ACL corrects, migrations/topics gérés par la plateforme ; opérations locales interdites |
| CI Linux native et Docker | Jobs verts, tests réellement exécutés |
| `mise lock`, `mise install --locked` | Lockfile généré et commité pour les plateformes de l'équipe |

Le pilote doit être validé avant diffusion en tant que standard d'entreprise. Le mode distant reste le repli pour un poste dont les politiques interdisent les exécutables natifs.
