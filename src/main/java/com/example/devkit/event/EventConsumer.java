package com.example.devkit.event;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolationException;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class EventConsumer {
    private final ObjectMapper mapper;
    private final Validator validator;
    private final EventRepository repository;

    public EventConsumer(ObjectMapper mapper, Validator validator, EventRepository repository) {
        this.mapper = mapper;
        this.validator = validator;
        this.repository = repository;
    }

    @KafkaListener(topics = "${app.events-topic}")
    public void consume(String payload) throws Exception {
        EventMessage event = mapper.readValue(payload, EventMessage.class);
        if (event == null) throw new IllegalArgumentException("Evenement null");
        var violations = validator.validate(event);
        if (!violations.isEmpty()) throw new ConstraintViolationException(violations);
        repository.store(event);
    }
}
