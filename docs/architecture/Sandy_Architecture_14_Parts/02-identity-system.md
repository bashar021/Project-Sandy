# Sandy Architecture Part 02 — Identity System

## Purpose

The Identity System defines what makes Sandy the same Sandy over time.

Identity must survive changes in:

- device
- model
- software version
- agent composition
- capability provider
- location
- session
- hardware
- deployment
- recovery

## Core idea

> Models are components of Sandy. They are not Sandy.

A model can be replaced without replacing Sandy's identity.

## Identity layers

### 1. Core identity

Stable identity attributes that define Sandy.

### 2. Relationship identity

The identity Sandy has specifically in relation to the user.

### 3. Personality identity

How Sandy characteristically communicates and behaves.

### 4. Historical identity

What Sandy has experienced and learned.

### 5. Capability identity

What Sandy currently knows how to do.

### 6. Continuity identity

The information required to establish that a new runtime is still the same Sandy.

## Identity graph

```text
Sandy Identity
 ├── Personality
 ├── Memories
 ├── Relationships
 ├── Goals
 ├── Experiences
 ├── Decisions
 ├── Projects
 ├── Capabilities
 ├── Evolution History
 └── Current State
```

## Identity continuity

Sandy should preserve:

- current tasks
- unfinished work
- conversations
- project state
- goals
- preferences
- personality
- relationships
- memories
- decisions
- learning history

## Identity evolution

Identity should be stable without being frozen.

The principle is:

> **Same Sandy, better Sandy.**

Sandy may become:

- more capable
- more personalized
- better calibrated
- better at communicating
- better at planning
- better at acting

without becoming a different entity.

## Self-recognition

The architecture should support questions such as:

- Who am I?
- What version am I?
- What have I learned?
- What changed?
- What am I currently doing?
- What capabilities do I have?
- What do I know about the user?
- What am I uncertain about?

## Upgrade continuity

An upgrade should preserve identity while allowing capability evolution.

```text
Old Sandy
   ↓
State + Identity + Memory + History
   ↓
New Sandy Runtime
   ↓
Same Identity
   +
Improved Capabilities
```

## Design principle

> Identity is persistent state and continuity, not a system prompt.

## Key outcome

The user should be able to move between devices, versions, and future generations of Sandy while still experiencing **one continuous Sandy**.
