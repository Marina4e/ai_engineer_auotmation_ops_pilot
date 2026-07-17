# ADR 0001: deterministic offline baseline

- Status: accepted
- Date: 2026-07-17

## Context

A reviewer must be able to run the complete workflow without buying API credits or creating cloud infrastructure. At the same time, the repository must demonstrate an asynchronous production-shaped design.

## Decision

Provide `FakeLLMProvider` and transparent sparse retrieval as the default. Support three workflow modes: inline, FastAPI background task and Celery. Docker Compose selects PostgreSQL, Redis and Celery; local configuration selects SQLite and background tasks.

## Consequences

CI is deterministic and the safety behavior is reproducible. The baseline does not measure real-model answer quality and does not claim semantic retrieval quality comparable with dense embeddings. The `LLMProvider` boundary allows those components to be replaced without changing approval or tool execution code.

