# Sandy — Phase 1: Foundation & Persistent Identity

## Purpose

Phase 1 is the first buildable version of Sandy. The goal is **not** to build all 6,255 capabilities. The goal is to build the smallest real Sandy that already has the correct identity, memory, context, runtime, interaction, and continuity foundations so later capabilities can grow without rebuilding Sandy from scratch.

### Phase 1 outcome

At the end of Phase 1, Sandy should be able to:

1. Start and remain available as one persistent assistant.
2. Have a stable identity and personality configuration.
3. Hold conversations with the user.
4. Maintain short-term conversational context.
5. Store important long-term memories.
6. Retrieve relevant memories when needed.
7. Maintain a basic personal knowledge layer derived from memories.
8. Build a current situation/context from available signals.
9. Understand projects, tasks, goals, preferences, and important people at a basic level.
10. Use tools through a controlled capability/action layer.
11. Record actions and outcomes.
12. Learn from explicit user corrections.
13. Preserve continuity across restarts.
14. Explain what it knows, remembers, is doing, and why at a useful level.
15. Provide the foundation required for Phase 2 intelligence.

## Phase 1 architecture scope

Phase 1 implements the first usable slice of the 14-part Sandy architecture:

1. Sandy Kernel / Runtime — **core**
2. Identity System — **core**
3. Memory System — **core**
4. Personal Knowledge System — **initial**
5. Context & World Model — **initial**
6. Reasoning System — **basic**
7. Goals, Values & Motivation System — **initial**
8. Planning, Decision & Prediction System — **minimal**
9. Personality, Presence & Relationship System — **initial**
10. Agency / Action System — **controlled**
11. Capability, Multi-Agent & Learning System — **basic capability registry + learning loop**
12. Perception, Interface & Presence System — **text-first**
13. Security, Protection & Trust System — **foundation**
14. Persistence, Distributed Presence & Infrastructure System — **single-machine first**

## Phase 1 philosophy

Build the **spine before the muscles**.

The most important Phase 1 assets are:

- persistent identity
- durable memory
- contextual retrieval
- personal knowledge
- action history
- user corrections
- continuity
- clean capability boundaries
- observable state
- a reliable event/experience loop

Do not spend Phase 1 trying to make Sandy perform every possible task.

## Phase 1 definition of "Sandy"

Sandy is the persistent intelligence layer coordinating:

`User ↔ Interface ↔ Context ↔ Identity ↔ Memory ↔ Knowledge ↔ Reasoning ↔ Action ↔ Outcome ↔ Learning`

The model is replaceable. The interface is replaceable. Individual tools are replaceable. Sandy's identity and continuity are not.

## Phase 1 exit criteria

Phase 1 is complete only when all of these are demonstrably true:

- [ ] Sandy can be started and stopped without losing identity.
- [ ] A new session can continue from previous sessions.
- [ ] Important facts can be saved as memories.
- [ ] Relevant memories can be retrieved without manually naming them.
- [ ] Sandy can distinguish current conversation from durable memory.
- [ ] Sandy can represent people, projects, tasks, goals, preferences, and events at a basic level.
- [ ] Sandy can construct a useful current context.
- [ ] Sandy can call at least a small set of controlled tools.
- [ ] Tool calls are logged.
- [ ] User approval can be required before selected actions.
- [ ] Results/outcomes are recorded.
- [ ] User corrections can update memory/knowledge.
- [ ] The system can explain its current identity, relevant remembered information, and recent actions.
- [ ] Backups/export/restore work.
- [ ] A full restart test passes.
- [ ] A representative multi-day continuity test passes.
