# Sandy Phase 1 — Perception / Interface / Presence — Text-First Report

## 1. Layer

**Perception / Interface / Presence — Text-First**

## 2. Objective

Provide a clean, persistent, observable text-first boundary between external interaction and Sandy’s internal Conversation / Context / Personality / Agency systems without collapsing those concepts.

## 3. Existing architecture inspected

Reused (not redesigned):

1. Kernel / Runtime
2. Identity
3. Memory
4. Knowledge
5. Context / World Model
6. Reasoning
7. Goals / Values / Motivation
8. Planning / Decision / Prediction
9. Personality / Presence / Relationship (`PresenceState` remains authoritative)
10. Agency / Action
11. Capability / Multi-Agent / Learning
12. Conversation (`ConversationService` remains authoritative for history)

## 4. Implementation

### Interface abstraction

`InterfaceDefinition` with types `cli | text | test` and statuses `active | disabled | archived`.

Built-in: `interface-text`.

### Adapters

- `TextInputAdapter` — external text → normalized string
- `TextOutputAdapter` — `PerceptionOutput` → external text

Adapters do not reason, store memory, execute actions, or mutate personality.

### Perception input/output

- `PerceptionInput` / `PerceptionOutput` with correlation IDs
- Output statuses: `created | rendered | delivered | failed`
- Delivery is never claimed on create

### Sessions

`InteractionSession` with `active | paused | ended | failed` and legal transitions.

Session creation does **not** create Memory, WorldEntity, Goal, or RelationshipFact.

### Events + correlation

`PerceptionEvent` types include session/input/output lifecycle events. Correlation IDs link input → conversation → response → output.

### Interaction lifecycle

```text
interface → session → normalize → PerceptionInput
→ ConversationService → response → PerceptionOutput
→ render → deliver
```

States remain distinct: received ≠ processed ≠ responded ≠ rendered ≠ delivered.

### Context integration

Additive snapshot fields: `interface`, `interaction_session`, `perception_input`, `interaction_metadata`.

### Personality / Presence

Existing `PresenceState` unchanged and conversation-scoped. Interface metadata does not rewrite personality.

### Kernel integration

Exposes `perception`, `interfaces` / `interface_service` / `session_service`, `interaction` / `interaction_service`.

## 5. Database changes

Tables:

- `interfaces`
- `interaction_sessions`
- `perception_inputs`
- `perception_outputs`
- `perception_events`

Indexes on session/conversation/correlation/interface/created_at as applicable. Foreign key: sessions → interfaces.

## 6. API surface

- `InterfaceService` — registry, sessions, explain/inspect
- `PerceptionService` — normalize, outputs, events, correlation lookup
- `InteractionService.handle_text(...)` — full text turn orchestration
- Adapters: `TextInputAdapter`, `TextOutputAdapter`

## 7. Interaction lifecycle

Implemented by `InteractionService.handle_text`:

1. validate interface/session
2. adapt + normalize input
3. ensure conversation via ConversationService
4. `send_message`
5. create/render/deliver output
6. record events under one correlation ID

Failures remain observable without fabricated responses/delivery.

## 8. Safety boundaries

- no arbitrary host execution
- no approval / Agency bypass
- no automatic memory / knowledge / goal / relationship promotion
- no intent invention into actions
- no autonomous listening/loops
- no hidden chain-of-thought

## 9. Tests

| Item       | Result                            |
| ---------- | --------------------------------- |
| Baseline   | 217 passed                        |
| Final      | **230 passed**                    |
| Failed     | 0                                 |
| Restart    | PASS (`test_restart_persistence`) |
| Regression | PASS                              |

Added: `tests/test_interface_perception.py`

## 10. Kernel launch

```bash
.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

PASS

## 11. Known limitations

Deferred by design:

- voice / STT / TTS / vision / video / multimodal
- GUI / web / mobile / browser / device interfaces
- camera/microphone, external messaging
- real-time streaming / distributed sessions / cloud buses
- emotional/biometric perception
- autonomous interface discovery

## 12. Assessment

**COMPLETE** for Phase 1 Perception / Interface / Presence — Text-First.

| Check                                          | Status |
| ---------------------------------------------- | ------ |
| Interface + adapters                           | ✓      |
| Perception I/O + events + correlation          | ✓      |
| Sessions + lifecycle                           | ✓      |
| Conversation authoritative                     | ✓      |
| PresenceState reused                           | ✓      |
| Context integration                            | ✓      |
| Isolation (memory/learning/agency/personality) | ✓      |
| Persistence + restart                          | ✓      |
| Kernel + full regression                       | ✓      |
| Report                                         | ✓      |
