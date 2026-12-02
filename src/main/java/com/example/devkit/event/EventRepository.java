package com.example.devkit.event;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import java.util.Optional;
import java.util.UUID;

@Repository
public class EventRepository {
    private final JdbcTemplate jdbc;

    public EventRepository(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    public void store(EventMessage event) {
        jdbc.update("INSERT INTO processed_event(id, message) VALUES (?, ?) ON CONFLICT (id) DO NOTHING",
                event.id(), event.message());
    }

    public Optional<EventMessage> find(UUID id) {
        return jdbc.query("SELECT id, message FROM processed_event WHERE id = ?",
                (rs, row) -> new EventMessage(rs.getObject("id", UUID.class), rs.getString("message")), id)
                .stream().findFirst();
    }
}
