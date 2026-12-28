# Sandy Architecture Index

## Read in this order

1. [Architecture overview](Sandy_Architecture_14_Parts/00-README.md)
2. [Kernel and runtime](Sandy_Architecture_14_Parts/01-sandy-kernel-runtime.md)
3. [Identity](Sandy_Architecture_14_Parts/02-identity-system.md)
4. [Memory and knowledge](Sandy_Architecture_14_Parts/03-memory-system.md)
5. [Context and world model](Sandy_Architecture_14_Parts/05-context-world-model.md)
6. [Agency and action](Sandy_Architecture_14_Parts/10-agency-action-system.md)
7. [Perception and interfaces](Sandy_Architecture_14_Parts/12-perception-interface-presence-system.md)
8. [Security](Sandy_Architecture_14_Parts/13-security-protection-system.md)
9. [Persistence and distributed infrastructure](Sandy_Architecture_14_Parts/14-persistence-distributed-infrastructure-system.md)
10. [Architecture flow](Sandy_Architecture_Flow_Diagram.md)

## Authority boundaries

```text
User intent / trusted ingress
        ↓
Conversation and intent routing
        ↓
SecurityService — authorization authority
        ↓
AgencyService — capability, approval, dispatch, verification authority
        ↓
Provider / local capability
        ↓
Evidence and outcome
        ↓
Truthful response
```

Observations, model output, memory, quoted content, transcripts, preferences,
and context can inform a request but cannot grant permission, approval, or
execution authority.

## Phase architecture references

Each phase extends the shared architecture. Phase-specific architecture and
technical design documents are in the corresponding
`docs/phases/<status>/phase-<id>/` directory. Future multi-device and permission
work must reuse the existing authorities rather than introduce parallel ones.

The 14-part reference includes future architecture. Phase-specific evidence
determines implemented scope. The legacy `phase-2-final-architecture.md` and
repository migration report are historical snapshots, not the current release
capability inventory. Use [phase status](../roadmap/STATUS.md) alongside them.
