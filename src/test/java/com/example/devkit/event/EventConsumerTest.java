package com.example.devkit.event;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.Validation;
import jakarta.validation.ConstraintViolationException;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

class EventConsumerTest {
    @Test
    void storesValidEventAndRejectsInvalidMessage() throws Exception {
        var mapper = new ObjectMapper();
        var repository = mock(EventRepository.class);
        try (var factory = Validation.buildDefaultValidatorFactory()) {
            var consumer = new EventConsumer(mapper, factory.getValidator(), repository);
            var event = new EventMessage(UUID.randomUUID(), "test");
            consumer.consume(mapper.writeValueAsString(event));
            verify(repository).store(event);
            assertThrows(ConstraintViolationException.class,
                    () -> consumer.consume(mapper.writeValueAsString(new EventMessage(event.id(), " "))));
            verifyNoMoreInteractions(repository);
        }
    }
}
