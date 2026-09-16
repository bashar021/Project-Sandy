# Phase 2 — Stage 2E

# Reasoning + Model Integration

## Purpose

Connect existing `ReasoningEngine` to the intelligence pipeline.

```text
ContextSnapshot
        ↓
ReasoningEngine.reason(ReasoningRequest)
        ↓
ReasoningResult
        ↓
ModelMessage(s)  [minimal transformation]
        ↓
ModelInterface.generate()
        ↓
ModelResponse
        ↓
IntelligenceResult
```

## Authorities preserved

| Authority    | Component                |
| ------------ | ------------------------ |
| Reasoning    | ReasoningEngine          |
| Model        | ModelInterface           |
| Coordination | IntelligenceOrchestrator |

## Behavior

- Reasoning mode for conversation turns: `answer`
- `request_id` correlated via `constraints` / `reasoning_id`
- Reasoning status `failed` or raised errors → intelligence `FAILURE`, model not called
- Model input uses a short SYSTEM summary from reasoning conclusion + identity label,
  then recent conversation turns from the snapshot (or a single USER message)
- Exact model content is preserved on success (no rewriting)

## Metadata

```text
pipeline = "intelligence"
stage = "2e" | "2f"  # 2f when both context and reasoning are injected
request_id, provider, model when known
```

Never includes prompt, context dump, reasoning output body, or secrets.

## Deferred

Chain-of-thought storage, autonomous loops, tool execution, planning loops.
