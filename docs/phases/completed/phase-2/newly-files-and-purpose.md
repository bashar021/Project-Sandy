# Phase 2 — Newly Added Files and Purpose

## Principle

Add files only when they create a genuine responsibility. Do not split the repository merely to make it look more modular.

## 1. Cognition orchestration

Recommended:

```text
src/sandy/cognition/orchestration/
├── __init__.py
├── interaction_orchestrator.py
├── context_orchestrator.py
├── reasoning_orchestrator.py
└── response_orchestrator.py
```

### interaction_orchestrator.py

Coordinates the complete intelligent interaction. It does not own memory, security, or reasoning business rules.

### context_orchestrator.py

Coordinates context construction and retrieval from existing stores.

### reasoning_orchestrator.py

Connects ContextPackage/evidence to the existing reasoning service and model-facing request.

### response_orchestrator.py

Validates/normalizes model results and routes action proposals to Agency.

## 2. Model provider layer

Recommended:

```text
src/sandy/providers/models/
├── interface.py
├── messages.py
├── responses.py
├── configuration.py
└── providers/
    └── <provider_adapter>.py
```

### interface.py

Stable provider-neutral model contract.

### messages.py

Normalized Sandy message types.

### responses.py

Normalized model response types.

### configuration.py

Provider/model configuration without secrets in source code.

### provider adapter

Only place that knows vendor-specific SDK/API behavior.

## 3. Context structures

Possible additions:

```text
src/sandy/cognition/context/
├── package.py
└── selection.py
```

`package.py` defines ContextPackage.

`selection.py` contains deterministic, inspectable inclusion/prioritization rules.

Do not create a second context store.

## 4. Retrieval

Extend the existing:

```text
cognition/memory/
cognition/knowledge/
```

Do not create parallel `smart_memory` or `ai_knowledge` systems.

If retrieval becomes large enough to warrant files, use focused modules such as `retrieval.py`.

## 5. Reasoning integration

Keep the existing reasoning implementation authoritative.

Only add focused modules such as evidence/grounding if they represent real domain responsibilities.

Do not create a second reasoning engine.

## 6. Learning integration

Keep the existing controlled learning/application pathway.

Only add interaction-specific signal generation if the code becomes substantial enough to justify a module.

## 7. Observability

Use:

```text
src/sandy/infrastructure/observability/
```

for interaction/context/model/action/learning traces.

Avoid logging sensitive prompts/responses by default.

## 8. Tests

Recommended organization:

```text
tests/
├── unit/
├── integration/
├── security/
├── persistence/
├── end_to_end/
├── evaluation/
└── performance/
```

Add Phase 2-specific tests inside those categories rather than creating a new unrelated test hierarchy.

## 9. Documentation

Recommended:

```text
docs/phases/completed/phase-2/evidence/
├── overview.md
├── build order stage.md
├── data-model.md
├── updated-architecture.md
├── eixit-criteria-checklist.md
├── acceptance.md
├── security-checks.md
├── real-life-usecase.md
└── newly-files-and-purpose.md
```

The requested filename `eixit-criteria-checklist.md` is preserved. It can be renamed to `exit-criteria-checklist.md` later if desired.

## 10. Files that should NOT be created

Avoid duplicate concepts such as:

```text
smart_memory.py
advanced_memory.py
ai_reasoning.py
ai_context.py
agent_brain.py
```

Use existing domain boundaries.

## 11. Stable Phase 1 areas

Phase 2 should preserve the role of:

```text
core/kernel
core/identity
infrastructure/persistence
security
agency
memory
knowledge
reasoning
planning
goals
personality
learning
conversation
```

Extend them only when required by Phase 2 behavior.

## 12. Final responsibility map

```text
Core
    lifecycle + identity

Interfaces / Perception
    external interaction

Cognition
    context + memory use + knowledge use +
    reasoning + planning + learning + orchestration

Self
    personality + goals + values + relationships

Agency
    capabilities + approvals + actions + outcomes

Security
    authority + trust + authorization + audit

Providers
    external model/service adapters

Infrastructure
    persistence + storage + observability

Shared
    genuinely cross-cutting primitives
```

The responsibility map is more important than the exact filename.
