SELECT id, message, processed_at FROM processed_event ORDER BY processed_at DESC LIMIT 20;
SELECT version, description, success FROM flyway_schema_history ORDER BY installed_rank;
