package com.example.devkit.event;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.kafka.core.KafkaTemplate;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import java.util.concurrent.TimeUnit;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@EnabledIfEnvironmentVariable(named = "DEVKIT_IT_ENABLED", matches = "true")
@ActiveProfiles("test")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class EventFlowIT {

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired KafkaTemplate<String, String> kafkaTemplate;
    @Autowired ObjectMapper mapper;
    @Value("${app.events-topic}") String topic;

    @Test
    void publishesAndConsumesEventIdempotently() throws Exception {
        var event = new EventMessage(UUID.randomUUID(), "integration");
        assertThat(http.postForEntity("/api/v1/events", event, Void.class).getStatusCode()).isEqualTo(HttpStatus.ACCEPTED);
        await().atMost(Duration.ofSeconds(45)).untilAsserted(() ->
                assertThat(http.getForObject("/api/v1/events/" + event.id(), EventMessage.class)).isEqualTo(event));
        assertThat(http.postForEntity("/api/v1/events", event, Void.class).getStatusCode()).isEqualTo(HttpStatus.ACCEPTED);
        // A marker sent with the same Kafka key reaches the same partition after the replay.
        var marker = new EventMessage(UUID.randomUUID(), "marker");
        kafkaTemplate.send(topic, event.id().toString(), mapper.writeValueAsString(marker)).get(20, TimeUnit.SECONDS);
        await().atMost(Duration.ofSeconds(45)).untilAsserted(() ->
                assertThat(http.getForObject("/api/v1/events/" + marker.id(), EventMessage.class)).isEqualTo(marker));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM processed_event WHERE id = ?", Long.class, event.id())).isEqualTo(1L);
    }
}
