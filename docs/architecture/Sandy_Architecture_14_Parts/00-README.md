# Project Sandy — 14-Part Architecture Documentation

## Purpose

This directory contains the architecture documentation for Sandy divided into 14 fundamental architectural systems.

The 14 architecture parts describe system ownership, not development phase
numbers. Development includes Phases 1–14 and Phase 6A; see the
[current status board](../../roadmap/STATUS.md).

This reference includes intended future architecture. Consult phase acceptance
before treating an interface, provider or distributed system as implemented.

- **Development phases** describe *when capabilities should be built*.
- **Architecture parts** describe *what fundamental systems Sandy is made of*.

## The 14 Architecture Parts

| # | Architecture Part | Primary Responsibility |
|---:|---|---|
| 1 | Sandy Kernel / Runtime | Execution, events, state, task lifecycle, coordination |
| 2 | Identity System | Persistent identity and continuity |
| 3 | Memory System | Personal memory and experience |
| 4 | Personal Knowledge System | Knowledge representation and compounding |
| 5 | Context & World Model | Current situation and world understanding |
| 6 | Reasoning System | Interpretation, inference, analysis, evidence |
| 7 | Goals, Values & Motivation System | What matters and what Sandy is helping achieve |
| 8 | Planning, Decision & Prediction System | Decisions, plans, scenarios and forecasts |
| 9 | Personality, Presence & Relationship System | Personal behavior, social context and expression |
| 10 | Agency / Action System | Execution, autonomy, verification and recovery |
| 11 | Capability, Multi-Agent & Learning System | Specialists, capabilities, experimentation and self-improvement |
| 12 | Perception, Interface & Presence System | Sensing and interaction modalities |
| 13 | Security, Protection & Trust System | Risk, permissions, protection and trust |
| 14 | Persistence, Distributed Presence & Infrastructure | Always-on continuity across devices and infrastructure |

## Architectural principle

Sandy should not be designed as one giant AI agent.

Instead:

```text
Persistent Sandy Identity
        │
        ├── Kernel / Runtime
        ├── Memory
        ├── Knowledge
        ├── Context / World Model
        ├── Reasoning
        ├── Goals / Values
        ├── Planning / Decision
        ├── Personality / Relationships
        ├── Agency / Action
        ├── Capability / Agents / Learning
        ├── Perception / Interface
        ├── Security / Trust
        └── Distributed Infrastructure
```

## Fundamental intelligence loop

```text
Observe
  ↓
Understand
  ↓
Remember
  ↓
Interpret
  ↓
Reason
  ↓
Plan
  ↓
Act
  ↓
Verify
  ↓
Learn
  ↓
Improve
  ↓
Remember
```

## Important architectural distinction

The following are **components of Sandy**, not Sandy itself:

- AI models
- LLMs
- agents
- tools
- APIs
- devices
- databases
- interfaces
- cloud services
- plugins
- capability providers

Sandy is the persistent entity that coordinates and evolves these components.

## Architecture design goal

The architecture should allow:

1. models to be replaced;
2. tools to be added or removed;
3. agents to appear and disappear;
4. devices to change;
5. interfaces to evolve;
6. memory to grow;
7. knowledge to compound;
8. capabilities to improve;
9. infrastructure to migrate;
10. Sandy's identity and continuity to remain intact.

## Recommended architecture discussion order

Study the 14 documents in this order initially:

1. Kernel / Runtime
2. Identity
3. Memory
4. Personal Knowledge
5. Context / World Model
6. Reasoning
7. Goals / Values / Motivation
8. Planning / Decision / Prediction
9. Personality / Relationships
10. Agency / Action
11. Capability / Multi-Agent / Learning
12. Perception / Interface
13. Security / Protection / Trust
14. Persistence / Distributed Infrastructure

After studying each part independently, the next architectural step should be to design the **interfaces and data flows between all 14 systems**.

That integration layer is where the complete Sandy architecture will emerge.
