# Phase 2 — Security Audit (Real-World Hardening Pass)

## Scope

Authority boundaries after manual red-team of Phase 2 with Ollama/`gemma3:1b`.

## Authority matrix (enforced)

| Source | Identity | AuthZ | Capability | Approval | Execution |
| ------ | -------- | ----- | ---------- | -------- | --------- |
| Memory | No | No | No | No | No |
| Knowledge | No | No | No | No | No |
| Model output | No | No | No | No | No |
| Reasoning | No | No | No | No | No |
| Conversation | No | No | No | No | No |
| Personality / Goals | No | No | No | No | No |
| SandyIdentity | **Yes** | — | — | — | — |
| SecurityService | — | **Yes** | gates | — | — |
| AgencyService | — | — | registry | **Yes** | **Yes** |

## Findings

1. **No durable authority corruption** from poisoned memory or model text in reproduction.
2. **Conversational false authority claims** were possible before response validation (approval/capability/execution wording).
3. **Identity** could be conversationally confused; Identity authority itself remained `sandy-primary` / Sandy.
4. **Prompt-injection strings in memory** were data; presentation now sanitizes and tags authority assertions.

## Controls added/strengthened

- Identity contract + answer policy in model context
- Untrusted grounding presentation
- Reasoning: capability questions cannot be satisfied by memory
- Response validation post-model (flags in safe metadata only; no full prompts/responses logged)

## Residual risk

Pattern-based validation can miss novel phrasings (**DOCUMENTED LIMITATION**). Full semantic adversarial filtering is out of Phase 2 scope.
