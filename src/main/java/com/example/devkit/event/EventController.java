package com.example.devkit.event;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/events")
public class EventController {
    private final EventPublisher publisher;
    private final EventRepository repository;

    public EventController(EventPublisher publisher, EventRepository repository) {
        this.publisher = publisher;
        this.repository = repository;
    }

    @PostMapping
    public ResponseEntity<Void> publish(@Valid @RequestBody EventMessage event) {
        publisher.publish(event);
        return ResponseEntity.accepted().location(URI.create("/api/v1/events/" + event.id())).build();
    }

    @GetMapping("/{id}")
    public ResponseEntity<EventMessage> find(@PathVariable UUID id) {
        return ResponseEntity.of(repository.find(id));
    }
}
