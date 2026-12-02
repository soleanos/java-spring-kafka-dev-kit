# Adoption et maintien du socle

## Sur un projet existant

1. Identifier les versions Java/Maven supportées, les dépendances techniques, les ports, les profils Spring et les commandes existantes. Ne pas remplacer un parent Maven d'entreprise sans analyse.
2. Copier `mise.toml`, `scripts/`, `.env.example`, les exclusions Git et les conventions de répertoires. Adapter `compose.yaml`, les variables et les tâches au projet. Ne pas recopier le code métier de démonstration ni ses migrations dans une application existante.
3. Choisir un `DEV_PROJECT` unique et modifier sa valeur par défaut dans `scripts/dev.py`, `.env.example` et `compose.yaml`. Adapter également les ports et le smoke test à l'API réelle. Si plusieurs projets cohabitent, utiliser des ports distincts ; ne pas faire pointer deux projets indépendants sur les mêmes volumes.
4. Tester une installation native sur un poste vierge Windows sans élévation et sur le système utilisé par la CI. Faire valider les binaires, images et dépôts par l'équipe sécurité.
5. Réaliser une PR dédiée, documenter les exceptions et obtenir une validation collective. Conserver les commandes communes tant que leur sens reste identique.

## Verrouillage des versions

Le dépôt initial ne fournit pas de `mise.lock` généré artificiellement. Depuis un poste autorisé avec une version récente de Mise :

```sh
mise trust
mise install
mise lock
mise install --locked
git add mise.toml mise.lock
```

Vérifier les versions et enregistrer dans le lockfile les plateformes utilisées (voir `mise lock --help` et la documentation ; les artefacts et sommes de contrôle peuvent dépendre de la plateforme). Versionner le lockfile. En CI, l'action Mise récente sait utiliser un lockfile présent ; imposer en complément `mise install --locked` si souhaité. Pour mettre à jour : modifier les pins si nécessaire, régénérer le lockfile, relancer les tests et ouvrir une PR. Dependabot ne maintient pas automatiquement le lockfile Mise. Ne pas confondre reproductibilité des outils et immutabilité des images Docker : les tags d'images restent modifiables ; figer les digests approuvés lorsque requis.

## CI / dépendances

Le workflow GitHub Actions exécute la validation de Compose, les tests du toolkit Python et `mise run verify`. Le job Docker démarre PostgreSQL et Kafka dédiés via Compose ; le job natif Linux démarre des processus locaux. PostgreSQL peut être installé avec sudo sur le runner CI uniquement, jamais par le bootstrap développeur. Les tests Java ne dépendent plus de Testcontainers. Une erreur de test doit bloquer la PR via les règles de protection de branche. Le fichier Dependabot déclare Maven, GitHub Actions et Docker Compose. Les mises à jour restent à valider : pas d'auto-merge. Pour un dépôt d'entreprise, préférer des références d'actions figées par SHA validé, des runners approuvés, des registres internes et les contrôles de sécurité obligatoires.

## Proxy, certificats et dépôts internes

Configurer les proxies du système, Mise, Python, Docker si disponible et Maven selon la politique d'entreprise. Maven lit notamment `~/.m2/settings.xml` pour les mirrors et serveurs ; ne jamais versionner un fichier avec des secrets. Les autorités de certification internes doivent être reconnues par les outils utilisés. Vérifier séparément les accès Mise, Maven Central ou miroir, Apache/EDB (ou miroir interne), Docker Hub et GHCR si Docker est retenu ; en cas de réseau fermé, répliquer les artefacts approuvés en interne et adapter les sources. Ce kit n'inclut aucun proxy, certificat, compte ou URL propre à une organisation.

## Critères d'acceptation du pilote

- Installation sans configuration manuelle de Java/Maven/Python hors procédure Mise.
- Démarrage de l'infrastructure et de l'API, smoke test réussi, logs accessibles.
- Un test unitaire et le test d'intégration exécutés avec succès.
- Arrêt/redémarrage sans perte de données ; sauvegarde restaurée dans une base distincte.
- Coexistence avec un deuxième projet utilisant des ports et un nom différents.
- CI verte et lockfile commité pour les plateformes supportées.
