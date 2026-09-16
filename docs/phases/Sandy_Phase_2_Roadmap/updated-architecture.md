# Phase 2 — Updated Architecture

## 1. Target repository

The finalized Domain + Platform / Modular Monolith remains the repository architecture.

```text
src/sandy/
├── core/
├── cognition/
│   ├── memory/
│   ├── knowledge/
│   ├── context/
│   ├── reasoning/
│   ├── planning/
│   ├── decision/
│   ├── prediction/
│   ├── learning/
│   └── orchestration/          # Phase 2 implementation
├── self/
├── agency/
├── perception/
├── interfaces/
├── security/
├── providers/
└── infrastructure/
```

Future placeholder packages remain placeholders until needed.

## 2. Responsibilities

### Core

Owns lifecycle, identity, configuration, runtime, dependency wiring.

### Interfaces / Perception

Convert external input into normalized interaction data.

### Cognition

Owns context, memory use, knowledge use, reasoning, planning, learning, and orchestration.

### Self

Owns personality, presence, goals, values, motivation, relationships.

### Agency

Owns capabilities, approvals, actions, agents, and outcomes.

### Security

Owns principals, authentication/trust, authorization, policies, approvals/security checks, and audit.

### Providers

Adapt external models/services to Sandy interfaces.

### Infrastructure

Owns persistence, storage, backup, observability, and future infrastructure services.

## 3. Detailed runtime architecture

```text
USER
 ↓
Interface Adapter
 ↓
Perception
 ↓
Interaction Service
 ↓
Conversation Service
 ↓
Intelligence Orchestrator
 ↓
Context Orchestrator
 ├─ Identity
 ├─ Conversation
 ├─ Situation
 ├─ Memory
 ├─ Knowledge
 ├─ Goals
 ├─ Plans
 ├─ Personality
 ├─ Relationships
 └─ Capability constraints
 ↓
ContextPackage
 ↓
Reasoning
 ↓
Model Interface
 ↓
Provider Adapter
 ↓
Model
 ↓
Validated Model Result
 ├──────────────→ Response
 └→ Agency → Security → Approval → Action → Outcome
                                      ↓
                                   Learning
```

## 4. Dependency direction

Domain code depends on stable interfaces/protocols rather than vendor implementations.

Avoid:

```text
Memory → vendor SDK
Reasoning → SQLite connection
CLI → provider SDK
Security → model vendor
```

Prefer:

```text
Cognition → ModelInterface
Provider → implements ModelInterface
Stores → persistence abstractions
CLI → InteractionService
```

## 5. Central orchestration rule

The orchestrator coordinates domain authorities; it does not replace them.

```text
ContextOrchestrator → context assembly
MemoryStore → memory retrieval
KnowledgeStore → knowledge retrieval
ReasoningService → reasoning
ModelInterface → model abstraction
Agency → action control
Security → authority
Persistence → durable storage
```

## 6. Context architecture

```text
ContextPackage
├── interaction
├── identity
├── conversation
├── situation
├── memory
├── knowledge
├── goals
├── plans
├── personality
├── relationships
└── capabilities
```

Every section is bounded, relevant, traceable, and provenance-aware.

The entire database is never blindly sent to a model.

## 7. Model boundary

```text
Sandy state
 ↓
context selection
 ↓
security/classification checks
 ↓
model representation
 ↓
provider
```

Model output is untrusted.

## 8. Action boundary

```text
model output
 ↓
validation
 ↓
action proposal
 ↓
capability lookup
 ↓
Security authorization
 ↓
approval policy
 ↓
Agency execution
 ↓
outcome
```

## 9. Phase 2 closed architecture

At closure, Sandy should be a coherent modular monolith with this stable flow:

```text
Identity + Self
       ↓
Perception + Conversation
       ↓
Cognition Orchestration
       ↓
Context
 ├─ Memory
 ├─ Knowledge
 ├─ World/Situation
 ├─ Goals/Plans
 └─ Personality/Relationship
       ↓
Reasoning
       ↓
Provider-independent Model Interface
       ↓
Model Provider
       ↓
Response OR Agency
       ↓
Security
       ↓
Action / Outcome
       ↓
Persistence + Learning
```

This is the architecture Phase 2 should close around.

## 10. Phase 3 compatibility

Phase 3 should enhance memory and personal knowledge through these existing boundaries rather than requiring a new architecture.

The Phase 2 orchestration layer should consume richer memory/knowledge implementations without needing to be replaced.
