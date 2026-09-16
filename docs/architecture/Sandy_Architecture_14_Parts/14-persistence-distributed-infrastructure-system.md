# Sandy Architecture Part 14 — Persistence, Distributed Presence & Infrastructure

## Purpose

This system provides the infrastructure that allows Sandy to remain continuously available across devices, services, locations, and time.

It is the physical and distributed foundation underneath the persistent entity.

## Presence model

Sandy may exist across:

- primary computer
- mobile devices
- dedicated Sandy device
- always-online node
- cloud resources
- remote systems
- connected services
- future physical/robotic devices

These should be treated as different bodies/interfaces of the same Sandy.

## Distributed architecture

```text
                     SANDY IDENTITY
                           │
              ┌────────────┼────────────┐
              │            │            │
           Desktop       Mobile      Always-on
              │            │            │
              └────────────┼────────────┘
                           │
                    Shared State
                           │
                 Memory / Knowledge
                           │
                    Task Continuity
```

## Persistence

Persist:

- identity
- memory
- knowledge
- goals
- projects
- tasks
- decisions
- relationships
- personality
- preferences
- current state
- capability state
- evolution history

## Synchronization

Support:

- state synchronization
- memory synchronization
- task synchronization
- presence handoff
- conflict resolution
- offline operation
- reconnect
- eventual consistency where appropriate

## Device handoff

Sandy should be able to move from:

```text
Mac
 ↓
Phone
 ↓
Tablet
 ↓
Remote computer
 ↓
Always-online node
```

while preserving continuity.

## Availability

Support:

- background operation
- remote access
- wake-up
- failover
- recovery
- degraded mode
- offline mode
- reconnection

## Hardware independence

The architecture should avoid making identity dependent on one physical machine.

The principle is:

> Hardware hosts Sandy. Hardware does not define Sandy.

## Recovery

The system should support:

- backup
- restore
- state reconstruction
- component replacement
- capability replacement
- version migration
- identity preservation

## Infrastructure relationship

This system supports the other architecture parts but should not own their intelligence.

For example:

- infrastructure stores memory; Memory Intelligence decides what memory means.
- infrastructure runs agents; Agent Intelligence decides which agents to use.
- infrastructure connects devices; Identity defines whether they represent the same Sandy.

## Design principle

> Sandy should be able to lose a machine without losing itself.

## Key outcome

Sandy becomes a continuously available, hardware-independent personal intelligence rather than software trapped inside one computer.
