# Kafka local
Broker KRaft mono-nœud, topics `demo.events.v1` et `demo.events.v1.DLT` créés par Spring Kafka au démarrage (3 partitions, réplication 1). `mise run kafka-topics` les liste ; `mise run ui` démarre un outil d’inspection facultatif (Docker ou JAR approuvé). Le schéma JSON est dans `contracts/`. La configuration est réservée au développement.
