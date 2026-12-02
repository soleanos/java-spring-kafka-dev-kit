package com.example.devkit.event;

import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.http.HttpStatus;

@ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
public class EventUnavailableException extends RuntimeException {
    public EventUnavailableException(Throwable cause) { super("Publication non confirmee", cause); }
}
