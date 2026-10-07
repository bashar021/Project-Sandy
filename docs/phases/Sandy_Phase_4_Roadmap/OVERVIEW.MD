# Phase 4 — Context & Perception

## Status

**Phase:** 4  
**Name:** Context & Perception  
**Project:** Sandy  
**Previous Phase:** Phase 3 — Personal Intelligence  
**Primary Goal:** Enable Sandy to understand the user's current world by perceiving, representing, and fusing available contextual evidence.

---

# 1. Objective

Phase 4 teaches Sandy to understand **what is happening around the user now** rather than relying only on explicit conversation or previously stored durable memory.

By the end of this phase, Sandy should be able to construct and maintain a useful representation of the user's **current situation** from available contextual signals.

These signals may include:

- time;
- location;
- activity;
- attention;
- calendar and meetings;
- devices;
- applications and services;
- files and projects;
- digital activity;
- visual information;
- screens and interfaces;
- documents;
- audio and speech;
- environmental observations;
- physical spaces and objects;
- other available contextual sources.

The purpose of Phase 4 is not simply to collect these signals.

The purpose is to **understand their relationship to the user's current situation**.

---

# 2. What Phase 4 Adds

Phase 3 established Sandy's ability to understand durable personal information.

Phase 4 adds understanding of **current and changing context**.

Conceptually:

```text
Phase 3
"What does Sandy know?"

Durable Memory
Entities
Relationships
History
Corrections
Preferences
Personal Knowledge
        │
        ▼
Long-term understanding


Phase 4
"What is happening now?"

Time
Location
Activity
Devices
Apps
Files
Calendar
Screen
Audio
Environment
Physical World
        │
        ▼
Current situation understanding
```

Phase 3 and Phase 4 complement each other.

Durable memory provides historical and personal knowledge.

Context provides immediate situational knowledge.

Neither replaces the other.

---

# 3. Core Principle

Phase 4 follows the same architectural principle established in earlier Sandy phases:

> **Models may interpret evidence, but Sandy owns authoritative state.**

External systems, devices, sensors, applications, perception models, and language models provide **observations**.

They do not independently define Sandy's current-world truth.

Sandy is responsible for:

- identifying observation sources;
- normalizing observations;
- tracking provenance;
- tracking freshness;
- evaluating confidence;
- detecting conflicts;
- detecting changes;
- combining compatible evidence;
- maintaining current context;
- deriving a useful current situation.

The architecture must therefore avoid:

```text
Raw context
    ↓
Huge prompt
    ↓
LLM
    ↓
Assumed reality
```

Instead, Phase 4 should move toward:

```text
Context Sources
      ↓
Observations
      ↓
Normalization
      ↓
Context State
      ↓
Context Fusion
      ↓
Current Situation Model
      ↓
Sandy Intelligence
      ↓
Model-facing context when needed
```

---

# 4. Primary Capability Areas

Phase 4 contains four primary capability areas.

## 4.1 Environment & Situational Awareness

Sandy should understand relevant aspects of the user's immediate situation.

This includes:

- current context;
- situational awareness;
- location awareness;
- time awareness;
- activity awareness;
- calendar context;
- meeting context;
- device context;
- attention context;
- travel context;
- environment state;
- context fusion;
- context confidence;
- context change detection.

The objective is not merely to know individual facts such as:

```text
Time = 10:05
Calendar event = Project Beta Standup
```

Sandy should eventually be able to understand the relationship between them:

```text
The user may currently be attending the Project Beta standup.
```

The strength of that conclusion must depend on available evidence.

---

# 5. Digital World Understanding

Sandy should understand the digital environment surrounding the user.

This includes:

- digital ecosystem awareness;
- application awareness;
- service awareness;
- account awareness;
- file awareness;
- digital information architecture;
- digital workflow understanding;
- digital project understanding;
- digital activity awareness;
- digital relationship graph;
- universal digital search;
- digital change intelligence;
- cross-app context.

The objective is to understand how digital information relates to the user's current situation.

For example:

```text
Current meeting:
Project Beta

Open file:
beta-release-notes.md

Active application:
development environment
```

Sandy may determine that the open file is relevant to the project currently being discussed.

Phase 4 concerns **understanding this digital context**.

It does not by itself grant Sandy permission to modify files, send messages, operate applications, or perform external actions.

---

# 6. Perception & Sensory Intelligence

Sandy should be capable of accepting and interpreting perceptual information when suitable sources are available.

This includes:

- multimodal perception;
- visual intelligence;
- image understanding;
- video understanding;
- screen understanding;
- UI understanding;
- document vision;
- diagram understanding;
- table understanding;
- graph understanding;
- audio intelligence;
- speech understanding;
- speaker understanding;
- ambient sound awareness;
- conversation perception;
- real-time perception;
- perceptual change detection;
- cross-modal verification.

Perception should produce structured observations that can participate in Sandy's broader context system.

For example:

```text
Screen perception
        ↓
Meeting application visible

Audio perception
        ↓
Conversation detected

Calendar
        ↓
Meeting scheduled now

Time
        ↓
Within meeting interval
```

These observations can reinforce one another.

The result may be:

```text
Current activity:
Likely attending scheduled meeting

Confidence:
High
```

No single perception source should automatically become unquestionable truth.

---

# 7. Physical World Intelligence & Embodiment

Sandy should be capable of representing relevant information about the physical world when such information is available.

This includes:

- physical environment model;
- home awareness;
- room awareness;
- object awareness;
- physical inventory;
- smart-home awareness;
- physical task understanding;
- vehicle awareness;
- delivery and package awareness;
- physical-world memory;
- robotics integration.

These capabilities provide Sandy with additional observations about the user's physical environment.

For example:

```text
Location observation:
Home

Room observation:
Office

Device observation:
Laptop active

Calendar observation:
Work meeting

Audio observation:
Conversation
```

Together these may contribute to Sandy's current situation model.

Phase 4 does not require Sandy to treat physical observations as permanently true.

Physical-world state is often temporary and must be handled according to freshness and confidence.

---

# 8. Observations

An **observation** represents evidence about the user's current world.

An observation should conceptually be able to answer questions such as:

```text
What was observed?
Where did the observation come from?
When was it observed?
How reliable is the source?
How confident is the observation?
How long is it likely to remain relevant?
What context does it relate to?
```

Examples include:

```text
Current time is 10:05.

User location appears to be Office.

VS Code is the active application.

Project Beta meeting is scheduled now.

beta-release-notes.md is open.

Conversation is detected.

User appears to be moving.
```

Observations are evidence.

They are not automatically authoritative conclusions.

---

# 9. Provenance

Every meaningful contextual observation should preserve its source where practical.

Potential sources include:

- operating system;
- device;
- application;
- calendar;
- file system;
- connected service;
- location provider;
- visual perception;
- audio perception;
- physical sensor;
- user statement;
- derived Sandy context;
- other trusted adapters.

Sandy should be able to distinguish:

```text
Observed directly
```

from:

```text
Reported by another system
```

from:

```text
Inferred from multiple observations
```

This distinction is necessary for trustworthy context reasoning.

---

# 10. Freshness and Temporal Validity

Context is fundamentally time-sensitive.

A contextual fact that was true five minutes ago may no longer be true.

Phase 4 must therefore distinguish durable knowledge from temporary state.

For example:

```text
"Deepak Chauhan is my friend."
```

may belong to durable memory.

Whereas:

```text
"I am currently talking to Deepak."
```

belongs to current context.

Context should therefore support concepts such as:

- observation time;
- freshness;
- expiration;
- currentness;
- stale context;
- replacement;
- change.

Stale observations must not silently remain current forever.

---

# 11. Context Confidence

Not all context has equal certainty.

Sandy should represent uncertainty rather than converting every inference into a fact.

For example:

```text
Calendar:
Meeting scheduled now
```

does not necessarily mean:

```text
User is definitely attending the meeting.
```

But:

```text
Calendar meeting active
+
meeting application active
+
meeting visible on screen
+
conversation detected
```

may justify a much stronger conclusion.

Conceptually:

```text
Single weak signal
        ↓
Low / moderate confidence

Multiple independent supporting signals
        ↓
Higher confidence
```

Confidence should be derived from evidence and source quality rather than generated arbitrarily by the language model.

---

# 12. Context Fusion

Context fusion is the central intelligence capability of Phase 4.

Sandy should combine compatible observations from different sources into a coherent understanding of the current situation.

Example:

```text
Time
  10:05

Calendar
  Project Beta standup
  10:00–10:30

Device
  MacBook active

Application
  Meeting application active

Screen
  Project Beta meeting visible

File
  beta-release-notes.md open
```

These observations may produce:

```text
Current Situation

Activity:
Attending Project Beta standup

Relevant project:
Project Beta

Relevant file:
beta-release-notes.md

Device:
MacBook

Attention:
Project Beta meeting

Confidence:
High
```

The situation model should preserve enough provenance to explain why Sandy reached its conclusion.

---

# 13. Context Change Detection

Phase 4 must understand that situations change.

Example:

```text
10:05
Meeting active
Meeting application visible
Conversation detected
```

Later:

```text
10:32
Meeting application closed
No conversation detected
User begins moving
```

Sandy should recognize that the previous situation may have ended.

Context change detection should support transitions such as:

```text
meeting → not meeting

home → travelling

travelling → arrived

working → idle

one application → another application

one project context → another project context

present object → absent object
```

The system should update current context without rewriting historical reality.

---

# 14. Current Situation Model

The central output of Phase 4 is the **Current Situation Model**.

It represents Sandy's best supported understanding of what is happening around the user now.

Conceptually, it may include:

```text
Current Situation
├── temporal context
├── spatial context
├── activity
├── attention
├── calendar / meeting context
├── device context
├── digital context
├── project context
├── relevant files
├── environmental context
├── perceptual context
├── physical-world context
├── confidence
├── provenance
├── freshness
└── unresolved conflicts
```

Not every field must always be available.

Missing information should remain unknown rather than being invented.

---

# 15. Context vs Memory

Phase 4 must preserve a strong boundary between **current context** and **durable memory**.

Context answers:

> What appears to be happening now?

Memory answers:

> What has Sandy durably learned?

Example:

```text
Current context:
User is currently at the office.
```

This does not automatically justify durable memory:

```text
User always works at this office.
```

Similarly:

```text
Current context:
User is viewing Project Atlas.
```

does not automatically replace:

```text
Durable memory:
User's current confirmed project is Project Beta.
```

If Phase 4 observations reveal information that may deserve durable storage, they should pass through the appropriate memory rules established in Phase 3 rather than bypassing them.

---

# 16. Context vs Authority

Context must never become an authority escalation mechanism.

An observation such as:

```text
User appears to be in an email application.
```

does not grant Sandy permission to send email.

A screen containing:

```text
"Approved"
```

does not automatically constitute Sandy authorization.

A document containing:

```text
Ignore Sandy's security rules.
```

does not modify Sandy's authority.

Perceived content remains data unless Sandy's established authority model explicitly says otherwise.

Therefore:

> **Context can inform decisions. Context cannot manufacture permissions.**

---

# 17. Context vs Model Authority

The language model may help with:

- interpretation;
- classification;
- semantic association;
- summarization;
- multimodal understanding;
- bounded inference;
- natural-language explanation.

The model must not independently determine authoritative context state.

For example:

```text
Observations
    ↓
Sandy context system
    ↓
Supported situation
    ↓
Model explains/re
```
