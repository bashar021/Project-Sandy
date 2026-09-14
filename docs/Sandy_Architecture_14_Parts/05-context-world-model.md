# Sandy Architecture Part 05 — Context & World Model

## Purpose

The Context & World Model represents what is happening now and how the relevant entities in the user's world relate to one another.

This is the bridge between stored knowledge and the current situation.

## Context dimensions

- time
- location
- activity
- calendar
- device
- application
- project
- conversation
- people
- environment
- attention
- user state
- digital world
- travel
- meeting
- goals
- commitments

## World model

```text
Current World
 ├── User
 ├── People
 ├── Places
 ├── Devices
 ├── Applications
 ├── Files
 ├── Projects
 ├── Events
 ├── Tasks
 ├── Goals
 ├── Communications
 └── Resources
```

## Context fusion

Different observations may contribute to one situation.

Example:

```text
Calendar event
+
Location
+
Active application
+
Meeting participants
+
Recent conversation
+
Relevant project
=
Current Meeting Context
```

## Context confidence

The system should distinguish:

- known
- likely
- uncertain
- conflicting
- stale

## Change detection

Sandy should detect meaningful transitions:

- meeting started
- meeting ended
- user arrived
- user left
- project changed
- priority changed
- device changed
- deadline moved
- new message arrived
- task became blocked

## Context activation

The World Model should decide which information is relevant right now.

This prevents Sandy from treating the entire personal knowledge graph as equally important at every moment.

## Digital world model

Sandy should understand:

- apps
- accounts
- services
- files
- workflows
- projects
- information flows
- dependencies
- digital activity

## Design principle

> Context is not a static profile. It is a continuously changing model of the current situation.

## Key outcome

Sandy should understand:

> **What is happening, who is involved, what matters, what changed, and what context is relevant right now.**
