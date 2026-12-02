package com.example.devkit.event;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;

public record EventMessage(@NotNull UUID id, @NotBlank @Size(max = 200) String message) {}
