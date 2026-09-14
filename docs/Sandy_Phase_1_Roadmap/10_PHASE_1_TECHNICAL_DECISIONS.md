# Sandy — Phase 1 Technical Decision Record

## Purpose

This document prevents architecture decisions from becoming accidental.

## Decisions to make before coding deeply

### 1. Runtime language
Choose based on:

- developer productivity
- library ecosystem
- async support
- local tooling
- maintainability

### 2. Database
Choose a durable relational store for authoritative state.

Use vector search as a retrieval mechanism, not as the authoritative memory database.

### 3. Model provider
Use an adapter.

The architecture must permit changing models later.

### 4. Embedding/search layer
Treat semantic retrieval as one retrieval signal among several.

### 5. Interface
Start text-first.

### 6. Local vs hosted
Phase 1 can be single-machine.

The architecture should still keep boundaries that allow later always-on/distributed deployment.

### 7. Secrets
Never hardcode API keys in source.

### 8. Observability
Use structured logs and audit events from the beginning.

### 9. Testing
Use three layers:

- unit
- integration
- acceptance

### 10. Data ownership
Sandy's persistent identity, memory, knowledge, goals, and action history must remain portable.

## Principles

### Principle A
Vendor components are replaceable.

### Principle B
Persistent state is more important than prompt text.

### Principle C
Memory requires provenance.

### Principle D
Actions require policy.

### Principle E
Every important action produces an outcome.

### Principle F
Learning must be traceable.

### Principle G
Current explicit user instructions outrank stale contextual assumptions.

### Principle H
Build vertical slices.

## Do not prematurely optimize

Avoid spending Phase 1 on:

- distributed microservices
- custom model training
- elaborate autonomous agent swarms
- complex event infrastructure
- advanced computer vision
- robotics
- massive data pipelines

Build the persistent intelligence core first.
