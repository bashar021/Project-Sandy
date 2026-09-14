# Sandy — Phase 1 Suggested Project Structure

The exact language/framework is intentionally left open. The structure below is conceptual and can be implemented in the stack you choose.

```text
sandy/
│
├── README.md
├── .env.example
├── config/
│   ├── development.*
│   └── production.*
│
├── docs/
│   └── phase-1/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── acceptance/
│
├── migrations/
│
├── src/
│   └── sandy/
│       ├── kernel/
│       │   ├── runtime
│       │   ├── lifecycle
│       │   ├── events
│       │   └── configuration
│       │
│       ├── identity/
│       │   ├── identity
│       │   ├── personality
│       │   └── relationship
│       │
│       ├── memory/
│       │   ├── models
│       │   ├── admission
│       │   ├── retrieval
│       │   ├── conflict
│       │   └── persistence
│       │
│       ├── knowledge/
│       │   ├── entities
│       │   ├── relationships
│       │   ├── inference
│       │   └── updates
│       │
│       ├── context/
│       │   ├── assembler
│       │   ├── ranking
│       │   └── situation
│       │
│       ├── reasoning/
│       │   ├── orchestrator
│       │   ├── intent
│       │   └── uncertainty
│       │
│       ├── goals/
│       │   ├── goals
│       │   ├── values
│       │   └── priorities
│       │
│       ├── planning/
│       │   └── basic
│       │
│       ├── agency/
│       │   ├── capabilities
│       │   ├── permissions
│       │   ├── approval
│       │   ├── execution
│       │   └── verification
│       │
│       ├── learning/
│       │   ├── experiences
│       │   ├── corrections
│       │   └── updates
│       │
│       ├── interface/
│       │   └── chat
│       │
│       ├── integrations/
│       │   └── local
│       │
│       ├── persistence/
│       │   ├── database
│       │   ├── backup
│       │   └── restore
│       │
│       └── observability/
│           ├── logs
│           ├── audit
│           └── metrics
│
└── scripts/
    ├── dev
    ├── migrate
    ├── backup
    ├── restore
    └── test
```

## Important boundary

The model provider should be behind an adapter.

Conceptually:

```text
Sandy Reasoning
      ↓
Model Interface
      ↓
Provider Adapter
      ↓
Model
```

This prevents Sandy's identity and memory architecture from becoming dependent on one model.

## Database boundary

Similarly:

```text
Memory/Knowledge
      ↓
Repository Interface
      ↓
Database Adapter
      ↓
Database
```

## Tool boundary

```text
Agency
   ↓
Capability Registry
   ↓
Capability Adapter
   ↓
External/local tool
```

This keeps Sandy's core independent of specific vendors.
