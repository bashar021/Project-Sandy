# Sandy Architecture Part 01 — Sandy Kernel / Runtime

## Purpose

The Sandy Kernel is the execution and coordination foundation of Sandy. It is the layer that keeps Sandy running as one persistent system while allowing models, tools, agents, memory stores, interfaces, and capabilities to change independently.

## Architectural role

The Kernel should answer:

- What is Sandy currently doing?
- What state is Sandy in?
- What task is active?
- What events are arriving?
- Which subsystem should handle an event?
- Which capability should be invoked?
- What work is running in the background?
- What needs to continue after interruption?
- What should happen when a component fails?
- How does Sandy maintain one coherent identity across components?

## Core responsibilities

1. Runtime lifecycle
2. Event ingestion and dispatch
3. Task lifecycle management
4. Execution context
5. State coordination
6. Background work
7. Scheduling
8. Cancellation and interruption
9. Component coordination
10. Failure recovery
11. Capability routing
12. Resource-aware execution
13. Observability
14. Persistence coordination
15. Cross-device continuity hooks

## Conceptual model

```text
Events
  ↓
Kernel
  ├── Context
  ├── Task Manager
  ├── State Manager
  ├── Capability Router
  ├── Scheduler
  ├── Agent Coordinator
  ├── Persistence
  └── Recovery
```

## Event-driven foundation

Sandy should be able to react to:

- user messages
- voice input
- notifications
- calendar events
- application events
- device events
- task completion
- tool results
- background timers
- incoming communication
- environmental changes
- memory events
- goal changes
- failures
- approvals

The Kernel turns these into coherent internal events rather than allowing every subsystem to communicate arbitrarily.

## Task model

Every meaningful piece of work should have a task identity and lifecycle.

Example:

```text
Created
  ↓
Understood
  ↓
Planned
  ↓
Waiting / Running
  ↓
Blocked / Needs Approval / Paused
  ↓
Completed / Failed / Cancelled
  ↓
Verified
  ↓
Learned
```

## Execution context

A task should carry relevant context such as:

- user intent
- active conversation
- current user state
- relevant memories
- current project
- goals
- permissions
- autonomy level
- deadlines
- resources
- active devices
- required capabilities
- confidence
- uncertainty
- expected outcome

## Background execution

The Kernel should support work that continues after the user leaves.

Examples:

- research
- file processing
- monitoring
- waiting for an event
- scheduled work
- long-running projects
- periodic checks
- follow-ups

## Cancellation and interruption

Sandy needs first-class interruption handling.

Examples:

- user changes their mind
- higher-priority work arrives
- meeting starts
- resource becomes unavailable
- approval expires
- task becomes irrelevant

## Recovery

The Kernel should preserve enough state to resume interrupted work rather than restarting blindly.

## Relationship with other architecture parts

- Identity defines **who** is running.
- Memory defines **what is remembered**.
- Context defines **what is happening**.
- Reasoning defines **what should happen**.
- Agency defines **what actions can be taken**.
- Kernel coordinates **how the system actually runs**.

## Design principle

> The Kernel is not Sandy's intelligence. It is the persistent execution environment in which Sandy's intelligence operates.

## Key outcome

The Kernel should make Sandy feel like **one continuous system**, even when many models, agents, devices, tools, and services participate.
