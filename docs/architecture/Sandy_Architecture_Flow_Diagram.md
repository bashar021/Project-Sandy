# Project Sandy — Detailed Architecture Flow Diagram

## 1. Purpose

This document describes the complete high-level architecture flow of Sandy and how the 14 fundamental architecture systems interact.

The core principle is:

> **Models, agents, tools, devices, databases, and interfaces are components of Sandy. They are not Sandy itself.**

Sandy is the persistent identity and intelligence layer that coordinates and evolves those components.

---

# 2. Complete Sandy Architecture

```text
                                      ┌───────────────────────────────┐
                                      │             USER              │
                                      │ Goals • Requests • Feedback   │
                                      │ Corrections • Decisions       │
                                      │ Preferences • Conversation    │
                                      └───────────────┬───────────────┘
                                                      │
                                                      ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         [12] PERCEPTION / INTERFACE / PRESENCE                          │
│ Text • Voice • Chat • Silent • Visual • Notifications • Meeting • Ambient • Mobile     │
└────────────────────────────────────────────┬────────────────────────────────────────────┘
                                             │
                                             ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              [5] CONTEXT & WORLD MODEL                                  │
│ Time • Location • Activity • Device • App • Meeting • People • Projects • Calendar     │
│ Digital World • Physical World • User State • Attention • Current Situation             │
└──────────────────────────────┬──────────────────────────┬───────────────────────────────┘
                               │                          │
                 ┌─────────────┘                          └─────────────┐
                 ▼                                                     ▼
┌───────────────────────────────┐                     ┌───────────────────────────────┐
│       [2] IDENTITY            │                     │       [3] MEMORY              │
│ Who is Sandy?                 │                     │ What happened?                │
│ Persistent Identity           │                     │ What was learned?             │
│ Personality Continuity        │                     │ What matters?                 │
│ State Continuity              │                     │ What was decided?             │
│ Relationship Continuity       │                     │ What does Sandy remember?     │
└───────────────┬───────────────┘                     └───────────────┬───────────────┘
                │                                                     │
                └──────────────────────────┬──────────────────────────┘
                                           ▼
                              ┌───────────────────────────┐
                              │ [4] PERSONAL KNOWLEDGE    │
                              │ Knowledge Graph            │
                              │ Evidence • Concepts       │
                              │ Relationships • Lessons   │
                              │ Personal Knowledge        │
                              └─────────────┬─────────────┘
                                            │
                                            ▼
                              ┌───────────────────────────┐
                              │ [7] GOALS / VALUES /      │
                              │     MOTIVATION            │
                              │ What matters?             │
                              │ What is the user trying   │
                              │ to achieve?               │
                              │ Goals • Values • Priorities│
                              │ Constraints • Direction   │
                              └─────────────┬─────────────┘
                                            │
                                            ▼
                              ┌───────────────────────────┐
                              │       [6] REASONING        │
                              │ Interpret • Analyze       │
                              │ Infer • Compare           │
                              │ Investigate • Evaluate     │
                              │ "What does this mean?"    │
                              └─────────────┬─────────────┘
                                            │
                           ┌────────────────┼────────────────┐
                           ▼                ▼                ▼
                 ┌────────────────┐ ┌────────────────┐ ┌────────────────┐
                 │ [8] DECISION   │ │ [8] PLANNING   │ │ [8] PREDICTION │
                 │ What should    │ │ How should    │ │ What is likely │
                 │ be chosen?     │ │ it happen?    │ │ to happen?     │
                 └───────┬────────┘ └───────┬────────┘ └───────┬────────┘
                         └──────────────────┼──────────────────┘
                                            ▼
                              ┌───────────────────────────┐
                              │      [10] AGENCY          │
                              │ Select Action             │
                              │ Check Autonomy            │
                              │ Request Approval          │
                              │ Execute • Verify • Recover│
                              └─────────────┬─────────────┘
                                            │
                                            ▼
                              ┌───────────────────────────┐
                              │       REAL WORLD          │
                              │ Apps • Files • Web        │
                              │ Email • Messages • APIs   │
                              │ Devices • Services        │
                              │ Physical Systems          │
                              └─────────────┬─────────────┘
                                            │
                                         Outcome
                                            │
                                            ▼
                              ┌───────────────────────────┐
                              │ [11] LEARNING / MULTI-    │
                              │      AGENT / CAPABILITY   │
                              │ Evaluate • Critique       │
                              │ Experiment • Improve      │
                              │ Discover Capabilities     │
                              │ Coordinate Specialists    │
                              └─────────────┬─────────────┘
                                            │
                         ┌──────────────────┼──────────────────┐
                         ▼                  ▼                  ▼
                    Update Memory     Update Knowledge    Improve Behavior
                         │                  │                  │
                         └──────────────────┼──────────────────┘
                                            ▼
                                         REPEAT
```

---

# 3. Runtime Foundation — [1] Sandy Kernel / Runtime

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                         [1] SANDY KERNEL / RUNTIME                      │
│                                                                         │
│ Event Bus • Task Manager • State Manager • Execution Context            │
│ Scheduler • Background Work • Capability Router • Agent Coordinator    │
│ Persistence Coordination • Recovery • Cancellation • Observability      │
└─────────────────────────────────────────────────────────────────────────┘
```

The Kernel coordinates the other systems.

It is responsible for:

- event ingestion and dispatch
- task lifecycle
- execution context
- state coordination
- scheduling
- background work
- interruption
- cancellation
- capability routing
- component coordination
- failure recovery
- runtime observability
- persistence coordination

The Kernel is not Sandy's intelligence itself. It is the persistent execution environment in which Sandy's intelligence operates.

---

# 4. Persistent Identity — [2]

```text
                         SANDY IDENTITY
                               │
                ┌──────────────┼──────────────┐
                ▼              ▼              ▼
           Personality      History       Capabilities
                │              │              │
                └──────────────┼──────────────┘
                               ▼
                       Continuity State
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
           MacBook           Phone        Always-On Node
```

Identity preserves:

- who Sandy is
- personality continuity
- relationship continuity
- task continuity
- project continuity
- goal continuity
- decision continuity
- memory continuity
- capability history
- evolution history

The principle is:

> **Same Sandy, better Sandy.**

---

# 5. Perception — [12]

```text
Text ──────┐
Voice ─────┤
Audio ─────┤
Image ─────┤
Video ─────┤
Screen ────┤
Documents ─┤──► PERCEPTION ─► Detection ─► Interpretation
Apps ──────┤                              │
Devices ───┘                              ▼
                                      Confidence
                                          │
                                          ▼
                                   Context Linking
                                          │
                                          ▼
                                    WORLD MODEL
```

Perception produces observations.

It does not by itself decide what those observations mean.

---

# 6. Context Construction — [5]

Sandy combines multiple signals:

```text
Calendar
   +
Location
   +
Active Application
   +
Screen
   +
Audio
   +
Participants
   +
Recent Conversation
   +
Relevant Project
   +
Current Time
   +
User State
   │
   ▼
┌────────────────────────────────────────┐
│          CURRENT SITUATION             │
│                                        │
│ User is in a Project X meeting,        │
│ discussing milestone Y, with           │
│ relevant people and limited time.      │
└────────────────────────────────────────┘
```

The Context & World Model represents:

- current situation
- time
- location
- activity
- calendar
- device
- applications
- people
- projects
- files
- events
- tasks
- goals
- communications
- physical environment
- digital environment
- user state
- attention

---

# 7. Memory → Knowledge Flow — [3] + [4]

Memory and knowledge are related but not identical.

```text
Experience
    │
    ▼
[3] MEMORY
    │
    ├── Episode
    ├── Fact
    ├── Preference
    ├── Decision
    ├── Relationship
    └── Outcome
    │
    ▼
[4] PERSONAL KNOWLEDGE
    │
    ├── Concepts
    ├── Patterns
    ├── Lessons
    ├── Principles
    ├── Relationships
    └── Personal Understanding
```

Memory asks:

> **What happened?**

Knowledge asks:

> **What do we understand from what happened?**

Knowledge then becomes available to reasoning, planning, decisions, research, creativity, communication, and future actions.

---

# 8. Goals / Values / Meaning — [7]

```text
Current Situation
       │
       ▼
Relevant Memory
       │
       ▼
Personal Knowledge
       │
       ▼
Goals / Values / Priorities
       │
       ▼
Meaning
       │
       ▼
"What does this mean for me?"
```

This prevents Sandy from optimizing isolated tasks without understanding the user's broader direction.

Goals can contain:

- importance
- urgency
- time horizon
- progress
- dependencies
- conflicts
- constraints
- motivation
- evolution history

Values provide the deeper context for decisions.

---

# 9. Reasoning — [6]

```text
Current Context
      +
Personal Memory
      +
Personal Knowledge
      +
Goals / Values
      +
Evidence
      +
Constraints
      +
Uncertainty
      │
      ▼
  [6] REASONING
      │
      ├── Interpretation
      ├── Analysis
      ├── Inference
      ├── Hypotheses
      ├── Alternatives
      ├── Consequences
      ├── Evidence evaluation
      └── Uncertainty analysis
      │
      ▼
  Conclusion / Recommendation
```

Different reasoning modes can be selected depending on the task:

- quick answer
- deep analysis
- research-first
- troubleshooting
- investigation
- decision analysis
- strategic reasoning
- creative reasoning
- counterfactual reasoning

AI models are replaceable reasoning components, not Sandy's identity.

---

# 10. Decision → Planning → Prediction — [8]

```text
Situation
   │
   ▼
Objectives
   │
   ▼
Constraints
   │
   ▼
Options
   │
   ▼
Evidence
   │
   ▼
Trade-offs
   │
   ▼
Risk / Opportunity
   │
   ▼
Decision
   │
   ├───────────────┐
   ▼               ▼
Planning        Prediction
   │               │
   ▼               ▼
Milestones      Likely Outcomes
Dependencies    Delay / Risk
Resources       Bottlenecks
Timing          Opportunities
   │               │
   └───────┬───────┘
           ▼
         ACTION
```

Planning is a living model.

When reality changes:

```text
PLAN
 │
 ├── New information
 ├── Failure
 ├── Delay
 ├── Resource change
 ├── Priority change
 └── Opportunity
        │
        ▼
      REPLAN
        │
        └──────► PLAN
```

---

# 11. Agency — [10]

```text
                 PROPOSED ACTION
                        │
                        ▼
                 ACTION ANALYSIS
                        │
        ┌───────────────┼───────────────┐
        ▼               ▼               ▼
       Risk        Reversibility    Sensitivity
        │               │               │
        └───────────────┼───────────────┘
                        ▼
                  AUTONOMY POLICY
                        │
          ┌─────────────┼─────────────┐
          ▼             ▼             ▼
       Execute        Prepare        Ask
          │             │             │
          └─────────────┼─────────────┘
                        ▼
                      ACTION
                        │
                        ▼
                     VERIFY
                        │
              ┌─────────┴─────────┐
              ▼                   ▼
           Success             Failure
              │                   │
              ▼                   ▼
           Record             Recover / Retry
```

Autonomy evolves through:

> **Observe → Suggest → Prepare → Ask → Execute → Manage**

Agency is not just action execution. It includes verification, recovery, escalation, and learning.

---

# 12. Capability & Multi-Agent Flow — [11]

```text
                       TASK
                        │
                        ▼
                 DECOMPOSITION
                        │
                        ▼
                CAPABILITY DISCOVERY
                        │
            ┌───────────┼───────────┐
            ▼           ▼           ▼
        Research     Planning     Coding
            │           │           │
            ▼           ▼           ▼
         Agent A      Agent B      Agent C
            │           │           │
            └───────────┼───────────┘
                        ▼
                   VERIFICATION
                        │
                        ▼
                     SYNTHESIS
                        │
                        ▼
                   FINAL RESULT
```

Specialist agents may include:

- researcher
- planner
- analyst
- coder
- financial specialist
- business specialist
- communication specialist
- creative specialist
- memory specialist
- relationship specialist
- critic
- security specialist

The specialists are working components. The persistent identity remains Sandy.

---

# 13. Learning / Self-Improvement Flow — [11]

```text
Action / Answer
      │
      ▼
Outcome
      │
      ▼
Evaluate
      │
 ┌────┼────────────┐
 ▼    ▼            ▼
Good  Failure    Ambiguous
 └────┼────────────┘
      ▼
Lesson / Signal
      │
      ▼
Improvement Idea
      │
      ▼
Experiment
      │
      ▼
Measurement
      │
      ▼
Verification
      │
      ▼
Update Sandy
      │
      ├── Memory
      ├── Knowledge
      ├── Behavior
      ├── Capability
      └── Strategy
      │
      ▼
Better Future Performance
```

Core loop:

> **Experience → Evaluate → Learn → Improve → Test → Remember → Adapt**

---

# 14. Personality / Relationship Flow — [9]

```text
Identity
   +
Relationship
   +
Memory
   +
Current Context
   +
User Preference
   +
User State
   +
Situation Importance
   │
   ▼
PERSONALITY / PRESENCE
   │
   ├── Tone
   ├── Length
   ├── Humor
   ├── Seriousness
   ├── Challenge
   ├── Encouragement
   ├── Empathy
   └── Silence
   │
   ▼
Communication / Behavior
```

Personality should be persistent but adaptive.

Sandy does not need to claim human emotions to demonstrate emotional intelligence.

---

# 15. Communication Flow

```text
Incoming Message
      │
      ▼
Perception
      │
      ▼
Communication Understanding
      │
      ▼
Person Recognition
      │
      ▼
Relationship Memory
      │
      ▼
Current Context
      │
      ▼
Intent / Importance
      │
      ▼
Decision
      │
      ▼
Draft / Respond / Escalate
      │
      ▼
Approval Policy
      │
      ▼
Send
      │
      ▼
Outcome
      │
      ▼
Communication Memory
```

Communication therefore becomes connected to:

- memory
- relationships
- goals
- projects
- tasks
- decisions
- action
- future follow-up

---

# 16. Research Flow

```text
Research Question
       │
       ▼
Understand Why
       │
       ▼
Define Scope
       │
       ▼
Search Strategy
       │
       ▼
Source Discovery
       │
       ▼
Source Evaluation
       │
       ▼
Evidence Extraction
       │
       ▼
Comparison / Reconciliation
       │
       ▼
Synthesis
       │
       ▼
Uncertainty / Confidence
       │
       ▼
Personal Relevance
       │
       ▼
Report / Recommendation
       │
       ▼
Research Memory
       │
       ▼
Personal Knowledge
```

Research should therefore compound over time instead of starting from zero every time.

---

# 17. Life Intelligence Flow

```text
                    USER LIFE
                       │
       ┌───────────────┼────────────────┐
       ▼               ▼                ▼
    Routines         Health        Relationships
       │               │                │
       ▼               ▼                ▼
    Finance           Work          Projects
       │               │                │
       └───────────────┼────────────────┘
                       ▼
                  LIFE CONTEXT
                       │
                       ▼
                  GOALS / VALUES
                       │
                       ▼
                 LIFE PLANNING
                       │
                       ▼
                     ACTION
                       │
                       ▼
                    OUTCOME
                       │
                       ▼
                    MEMORY
                       │
                       ▼
                   LIFE MODEL
```

This is where many Sandy subsystems begin behaving as one personal chief-of-staff layer.

---

# 18. Financial / Business Intelligence Flow

```text
Raw Business Data
       │
 ┌─────┼──────────────┐
 ▼     ▼              ▼
Money  Sales        Customers
 │     │              │
 ▼     ▼              ▼
Finance Revenue    Retention
 └─────┼──────────────┘
       ▼
Business Model
       │
       ▼
Performance
       │
       ▼
Diagnosis
       │
       ▼
Forecast
       │
       ▼
Risk / Opportunity
       │
       ▼
Decision
       │
       ▼
Plan
       │
       ▼
Action
       │
       ▼
Outcome
       │
       ▼
Business Memory
```

This supports the eventual:

> **Personal CFO + Business Analyst + Strategic Advisor + Operator**

vision.

---

# 19. Security Across the Architecture — [13]

Security should not be a single endpoint.

It is a cross-cutting layer.

```text
                         SECURITY
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
     Identity            Memory             Actions
        │                   │                   │
        ▼                   ▼                   ▼
    Permissions         Sensitivity          Risk
        │                   │                   │
        └───────────────────┼───────────────────┘
                            ▼
                       TRUST DECISION
                            │
                 ┌──────────┼──────────┐
                 ▼          ▼          ▼
              Allow      Confirm      Block
```

Security should influence:

- identity
- data access
- memory retrieval
- tool selection
- agent delegation
- communication
- financial actions
- physical actions
- cross-device access

---

# 20. Distributed Sandy — [14]

```text
                         SANDY IDENTITY
                               │
                               ▼
                      SHARED CONTINUITY
                               │
             ┌─────────────────┼─────────────────┐
             ▼                 ▼                 ▼
          MacBook             Mobile        Always-On Node
             │                 │                 │
             └─────────────────┼─────────────────┘
                               ▼
                          SHARED STATE
                               │
             ┌─────────────────┼─────────────────┐
             ▼                 ▼                 ▼
          Memory          Tasks/Projects       Context
             │                 │                 │
             └─────────────────┼─────────────────┘
                               ▼
                          SAME SANDY
```

A device is a body/interface of Sandy, not an independent Sandy.

---

# 21. Infrastructure Relationship

The 14 parts can be grouped conceptually:

```text
                  ┌─────────────────────────┐
                  │     SANDY IDENTITY      │
                  │          [2]            │
                  └────────────┬────────────┘
                               │
             ┌─────────────────┼─────────────────┐
             │                 │                 │
             ▼                 ▼                 ▼
         FOUNDATION        INTELLIGENCE        ACTION
             │                 │                 │
             ▼                 ▼                 ▼
       [1] Kernel          [6] Reasoning     [10] Agency
       [14] Infrastructure [7] Goals         [11] Capability
                           [8] Planning
                           [3] Memory
                           [4] Knowledge
                           [5] Context
                           [9] Personality
             │                 │                 │
             └─────────────────┼─────────────────┘
                               │
                               ▼
                        [12] Interface
                               │
                               ▼
                        [13] Security
                         protects all
```

This grouping is conceptual; the systems should still communicate through explicit interfaces rather than becoming one monolithic component.

---

# 22. Full End-to-End Cognitive Loop

The complete mature Sandy loop is:

```text
                           WORLD
                             │
                             ▼
                          PERCEIVE
                             │
                             ▼
                       CONTEXTUALIZE
                             │
                             ▼
                          REMEMBER
                             │
                             ▼
                            KNOW
                             │
                             ▼
                         UNDERSTAND
                             │
                             ▼
                           MEANING
                             │
                             ▼
                           GOALS
                             │
                             ▼
                          REASON
                             │
                             ▼
                          PREDICT
                             │
                             ▼
                          DECIDE
                             │
                             ▼
                           PLAN
                             │
                             ▼
                      CHECK AUTONOMY
                             │
                             ▼
                            ACT
                             │
                             ▼
                          VERIFY
                             │
                             ▼
                          OUTCOME
                             │
                             ▼
                         EVALUATE
                             │
                             ▼
                           LEARN
                             │
                             ▼
                          IMPROVE
                             │
                             ▼
                          REMEMBER
                             │
                             └──────────────► WORLD
```

---

# 23. Sandy as a Closed-Loop System

Sandy should not be understood only as a pipeline.

It is an adaptive feedback system.

```text
                 ┌────────────────────────┐
                 │                        │
                 │         SANDY          │
                 │                        │
                 │ Understand             │
                 │ Reason                 │
                 │ Decide                 │
                 │ Plan                   │
                 │ Act                    │
                 │ Learn                  │
                 │ Improve                │
                 │                        │
                 └───────────┬────────────┘
                             │
                           ACTION
                             │
                             ▼
                           WORLD
                             │
                          OUTCOME
                             │
                             ▼
                           SANDY
```

The world changes Sandy.

Sandy changes the world.

The resulting outcome changes Sandy again.

That feedback loop is the foundation of long-term personal intelligence.

---

# 24. Dependency Direction

A useful conceptual dependency direction is:

```text
Infrastructure
      ↓
Kernel
      ↓
Identity
      ↓
Memory
      ↓
Knowledge
      ↓
Context
      ↓
Goals / Values
      ↓
Reasoning
      ↓
Planning / Decision
      ↓
Agency
      ↓
Outcome
      ↓
Learning
      ↓
Memory / Knowledge / Identity
```

This is not a rigid one-way pipeline.

The real architecture is a graph of feedback loops.

For example:

- Memory influences context.
- Context influences memory retrieval.
- Goals influence reasoning.
- Reasoning can expose goal conflicts.
- Planning changes context.
- Outcomes change memory.
- Learning changes reasoning.
- Personality changes communication.
- Communication produces new memory.
- Security influences every action.
- Infrastructure supports every component.

---

# 25. Architecture vs Development Phases

The architecture and development roadmap are different dimensions.

## Development roadmap

```text
Phase 1  → Core
Phase 2  → Identity
Phase 3  → Memory
Phase 4  → Context
Phase 5  → Interaction
Phase 6  → Agency
Phase 7  → Reasoning
Phase 8  → Research / Learning / Creativity
Phase 9  → Life Intelligence
Phase 10 → Finance / Business
Phase 11 → Self-Improvement / Multi-Agent
Phase 12 → Autonomous Sandy
```

## Architecture

```text
14 fundamental systems
        +
shared state
        +
events
        +
data flows
        +
interfaces
        +
feedback loops
        =
SANDY
```

The phases describe **when** capabilities mature.

The architecture describes **where those capabilities live and how they interact**.

---

# 26. Final Architecture Diagram

```text
                              ┌──────────────────────┐
                              │        USER          │
                              └──────────┬───────────┘
                                         │
                                         ▼
                              ┌──────────────────────┐
                              │ [12] PERCEPTION /    │
                              │ INTERFACE / PRESENCE │
                              └──────────┬───────────┘
                                         │
                                         ▼
                              ┌──────────────────────┐
                              │ [5] CONTEXT & WORLD  │
                              │       MODEL          │
                              └──────────┬───────────┘
                                         │
                 ┌───────────────────────┼───────────────────────┐
                 ▼                       ▼                       ▼
          [2] IDENTITY             [3] MEMORY             [9] PERSONALITY
                 │                       │                       │
                 └───────────────────────┼───────────────────────┘
                                         ▼
                              ┌──────────────────────┐
                              │ [4] PERSONAL         │
                              │     KNOWLEDGE        │
                              └──────────┬───────────┘
                                         │
                              ┌──────────▼───────────┐
                              │ [7] GOALS / VALUES   │
                              │     / MOTIVATION     │
                              └──────────┬───────────┘
                                         │
                              ┌──────────▼───────────┐
                              │ [6] REASONING         │
                              └──────────┬───────────┘
                                         │
                              ┌──────────▼───────────┐
                              │ [8] DECISION /        │
                              │     PLANNING /        │
                              │     PREDICTION       │
                              └──────────┬───────────┘
                                         │
                              ┌──────────▼───────────┐
                              │ [10] AGENCY / ACTION  │
                              └──────────┬───────────┘
                                         │
                                         ▼
                              ┌──────────────────────┐
                              │       WORLD          │
                              │ Apps • Web • Files   │
                              │ Devices • Services   │
                              └──────────┬───────────┘
                                         │
                                      Outcome
                                         │
                                         ▼
                              ┌──────────────────────┐
                              │ [11] CAPABILITY /    │
                              │ MULTI-AGENT /        │
                              │ LEARNING             │
                              └──────────┬───────────┘
                                         │
                              ┌──────────┼───────────┐
                              ▼          ▼           ▼
                           MEMORY    KNOWLEDGE    IDENTITY
                              │          │           │
                              └──────────┼───────────┘
                                         ▼
                                    BETTER SANDY

                 [1] KERNEL / RUNTIME coordinates the system
                 [13] SECURITY / TRUST protects every layer
                 [14] INFRASTRUCTURE keeps every layer alive
```

---

# 27. Final Architectural Principle

> **Sandy is not a model. Sandy is not an agent. Sandy is not a database. Sandy is not a device. Sandy is the persistent intelligence that coordinates models, memory, knowledge, context, reasoning, goals, personality, agents, capabilities, actions, devices, and experiences into one continuously evolving entity.**

The target architecture must allow:

> **Components to change while Sandy remains Sandy.**

And over time:

> **Same Sandy → More memory → More knowledge → Better judgment → Better action → Better learning → Better Sandy.**
