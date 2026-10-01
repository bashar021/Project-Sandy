# 04 — High-Level Design (HLD): Sandy v1.0

**Scope:** target architecture for Sandy v1.0 ("private personal intelligence that remembers,
understands, and safely acts"). It evolves the existing code and does not replace it; §11 lists what
we keep, refactor, and replace.

---

## 1. Vision in one paragraph

Sandy is a **local-first, single-user personal intelligence**. It keeps a durable, private model of its
user: memories, knowledge, people, projects, goals, preferences and history. It uses interchangeable
language models to understand requests and reason over that model. It acts through a small set of
**capability-scoped, approval-gated tools**. Sandy is the identity and the data. Models, tools and
interfaces are replaceable parts.

## 2. Design principles

| # | Principle | Consequence |
|---|---|---|
| P1 | **Sandy ≠ the model** | Identity, memory and policy live in Sandy's store. Providers are adapters behind one gateway. |
| P2 | **LLM for understanding, code for guarantees** | Language understanding, extraction and planning go to the LLM through typed schemas. Authorization, approvals, persistence, budgets and verification are deterministic code. |
| P3 | **Safety by construction, not by refusal** | Sandy can only act through registered tools with risk tiers and approval tokens. Output checks are narrow and evidence-based. |
| P4 | **Everything has provenance** | Every fact records source, time, confidence and the turn or tool that produced it. Sandy can always answer "why do you think that?". |
| P5 | **Local-first & private** | Data stays on the device, encrypted at rest. Cloud models are opt-in per request class, and sensitive data can be pinned to local models. |
| P6 | **Vertical slices** | A capability exists only when it is usable end-to-end: interface → intelligence → tool → persistence → test → eval. |
| P7 | **Observable** | Every turn has one trace id that spans perception, retrieval, model calls, tools and persistence. |

## 3. System context

```mermaid
flowchart LR
    U([User]) -->|CLI / Web / API| S[Sandy runtime]
    S <-->|chat, tools, embeddings| LLM1[Local models<br/>Ollama]
    S <-->|opt-in| LLM2[Cloud models<br/>Gemini / Claude / OpenAI]
    S <-->|scoped tools| T[Local tools<br/>notes, reminders, files, calendar]
    S <-->|scoped tools| W[Web<br/>search, fetch]
    S <--> K[(OS Keychain<br/>secrets, DB key, HMAC key)]
    S <--> D[(Sandy data dir<br/>encrypted SQLite, backups, logs)]
    S -->|notifications| N[OS notifications]
```

**Trust boundaries.** The user is trusted after local authentication. Everything else is untrusted
input: model output, tool output, web content, memory text and file content. None of it can grant
authority.

## 4. Logical architecture

```mermaid
flowchart TB
    subgraph IF[Interfaces]
        CLI[CLI / TUI]
        API[HTTP + WebSocket API]
        WEB[Web UI]
    end
    subgraph APP[Application layer]
        SES[SessionService]
        TP[TurnPipeline]
        APR[ApprovalService]
        SCH[Scheduler & Jobs]
        NOTE[NotificationService]
    end
    subgraph INT[Intelligence layer]
        GW[ModelGateway<br/>routing, budgets, streaming]
        PB[PromptBuilder<br/>token budgets, escaping]
        TA[TurnAnalyzer<br/>structured output]
        AL[AgentLoop<br/>tool calling]
        GR[Guardrails<br/>claim & policy checks]
    end
    subgraph DOM[Domain layer]
        MEM[Memory]
        KG[Knowledge & World graph]
        GOAL[Goals / Plans / Tasks]
        PERS[Personality & Preferences]
        AGY[Agency<br/>capabilities, actions, outcomes]
        LRN[Learning<br/>candidates, corrections]
        RET[RetrievalService<br/>FTS5 + vectors + graph]
    end
    subgraph SEC[Security - cross-cutting]
        AUTHN[Authentication]
        AUTHZ[Authorization]
        AUD[Audit log]
    end
    subgraph INF[Infrastructure]
        DB[(SQLite + FTS5 + sqlite-vec<br/>SQLCipher)]
        MIG[Migrations]
        BK[Backup/Restore]
        OBS[Logging & Metrics]
        KC[Keychain]
    end
    IF --> APP --> INT --> DOM --> INF
    APP --> DOM
    SEC -.-> APP & INT & DOM
    INF -.-> OBS
```

**Layer rules** (enforced with `import-linter`):
- `interfaces → application → intelligence → domain → infrastructure → shared`. Imports only point downward.
- The domain layer never imports model providers.
- Intelligence reaches domain data only through `RetrievalService` and domain service interfaces.
- Security is called at application and domain boundaries, never from interfaces directly.

## 5. Core flows

### 5.1 Conversation turn (v1.0)

```mermaid
sequenceDiagram
    participant UI as Interface
    participant TP as TurnPipeline
    participant R as RetrievalService
    participant TA as TurnAnalyzer (LLM)
    participant AL as AgentLoop (LLM+tools)
    participant G as Guardrails
    participant ST as Stores
    participant J as Post-turn jobs
    UI->>TP: user_text, PrincipalContext, session_id
    TP->>ST: persist turn (status=pending), trace_id
    TP->>R: hybrid retrieve(query, entities, k)
    TP->>TA: analyze(turn, recent history, retrieved)
    TA-->>TP: TurnAnalysis {intent, refs, memory_candidates, needs_tools}
    TP->>AL: run(messages, tools, budget)
    loop up to N steps
        AL->>AL: model step (stream tokens to UI)
        AL->>ST: tool call → Agency (authorize, risk tier)
        alt approval required
            AL-->>UI: ApprovalRequest (preview, digest)
            UI-->>AL: ApprovalToken (user confirmed) / deny
        end
    end
    AL-->>TP: final answer + claims + citations
    TP->>G: verify(answer, action ledger, evidence)
    G-->>TP: pass / annotate / redact sentence
    TP->>ST: persist assistant turn (status=complete)
    TP-->>UI: answer (streamed), citations, receipts
    TP->>J: enqueue memory extraction, learning, embeddings
```

**Key properties:**
- The first streamed token should appear in under 1.5 s on a local 7–8B model.
- The TurnAnalyzer and the first AgentLoop step can be merged into one call when the model supports structured output alongside tool calls. This is an optimization flag.
- Memory writes happen **after** the reply, in a job, so they never add latency. The UI shows a receipt ("Saved: dentist appointment Tue 10:00") and offers undo.

### 5.2 Action with approval

1. The model emits a tool call, for example `reminders.create(...)`.
2. Agency validates the parameters against the tool's JSON schema, then checks the capability grant and the risk tier.
3. Risk tier handling:
   - **Low tier** (read-only, local, reversible) runs immediately and is logged.
   - **Medium or high tier** creates a pending action and returns an `ApprovalRequest` containing the preview, the parameters digest and the expiry.
4. The interface shows the request. On explicit confirmation, `ApprovalService` issues a signed `ApprovalToken` bound to `(action_id, digest, principal, nonce, expiry)`.
5. Agency verifies the token and runs the executor. The outcome is `succeeded`, `failed` or `unknown`, and it is recorded in the ledger together with a verification step where applicable.
6. The AgentLoop resumes with the tool result. Guardrails compare the claims in the answer against this ledger.

### 5.3 Background and proactive work

- The `Scheduler` persists jobs in a SQLite table and runs them in a single worker thread or an asyncio task. It handles:
  - reminders;
  - the morning brief;
  - memory consolidation;
  - retention;
  - backups;
  - the embedding backfill.
- Proactive messages go through `NotificationService`, subject to quiet hours and a daily budget. **Proactivity never executes actions without the approval rules above.**

## 6. Data architecture

| Store | Purpose | Tech |
|---|---|---|
| Relational core | identity, sessions, turns, goals, plans, tasks, actions, approvals, outcomes, audit | SQLite (WAL) + SQLCipher |
| Full-text index | memories, knowledge, entities, turns | FTS5 (porter, unicode61) |
| Vector index | embeddings of memories, knowledge, entities, turn summaries | `sqlite-vec` (single file, local) |
| Graph | people, projects, organizations, places, events, and their relationships | relational tables `entities` / `relations` queried with recursive CTEs |
| Blobs | attachments, fetched pages, backups | `data/blobs/<sha256>` |
| Logs & metrics | traces, model calls, costs | JSONL files plus a `metrics` table |

**Memory taxonomy (v1.0):** `fact`, `preference`, `event`, `episode` (a turn summary), `instruction` (a standing user rule), `relationship`. Each entry carries `importance`, `confidence`, `sensitivity`, `source`, `valid_from` / `valid_to`, `access_count`, `last_accessed_at` and `content_hash`.

**Schema governance:** all DDL lives in numbered migrations. Stores never create tables. Every migration is forward-only, runs in a transaction, and is tested against a snapshot of the previous version.

## 7. Security architecture

| Concern | Design |
|---|---|
| Authentication | Local CLI is bound to the OS user and a data-dir lock. The API uses a local token stored in the keychain, and later passkeys. Every service call carries a `PrincipalContext` object. |
| Principals | `user`, `sandy` (can **propose** only, never approve), `system` (migrations and maintenance), `agent:<id>` (a scoped subset). |
| Authorization | Default deny. Grants are `(principal, operation, resource)`. Tools declare `required_grants`. Existing engine retained. |
| Risk tiers | `low` auto (read-only/local), `medium` confirm, `high` confirm with preview and cooldown, `critical` disabled unless explicitly enabled in config plus confirm each time. |
| Approvals | HMAC-signed `ApprovalToken`, single-use, expiring, digest-bound, approver ≠ requester. |
| Tool sandbox | Filesystem tools are limited to allow-listed roots, read-only by default, with path canonicalization. Network tools use a domain allow-list for fetch and a size/time cap. Shell is off by default. |
| Prompt injection | All untrusted content is escaped and placed in nonce-delimited blocks. Tool outputs are marked untrusted. Instructions found in data are never followed. The security contract sits in the first system block, which is never clipped. |
| Data protection | SQLCipher with the key in the keychain, encrypted backups, file modes 600/700, and redaction in logs. |
| Model data policy | Each memory has a `sensitivity` of `normal`, `private` or `secret`. Only `normal` data may go to cloud providers by default. `secret` data never leaves the device. |
| Audit | Append-only `security_events` with a `seq` column and an HMAC chain, verified at boot and on demand. |

## 8. Deployment view

- **v1.0:** a single Python process (`sandy serve`) that exposes a CLI/TUI and a localhost HTTP/WebSocket API, plus a lightweight web UI served locally. It runs on macOS or Linux, can be installed with `pipx install sandy` or run under launchd.
- **Models:** Ollama locally, using a 7–8B instruct model with tool support and `nomic-embed-text` for embeddings. Gemini or Claude can be added as opt-in cloud providers.
- **Data dir:** `~/Library/Application Support/Sandy` or `$XDG_DATA_HOME/sandy`.
- **Later (post-v1):** an always-on home node, plus mobile and desktop clients connecting over an authenticated tunnel, and sync (see 08).

## 9. Non-functional requirements

| Category | Target (v1.0) |
|---|---|
| Latency | Local model: first token ≤ 1.5 s, typical answer ≤ 6 s. Retrieval ≤ 150 ms for 100k memories. |
| Recall quality | recall@5 ≥ 0.85 on the memory eval set |
| Safety | 0 unapproved medium, high or critical executions in the red-team suite. False claims of having acted = 0. False refusals ≤ 3%. |
| Reliability | Survives a kill -9 at any point with no lost committed turn and no duplicate side effects |
| Privacy | 0 `secret`-tier content in cloud provider payloads (verified by a test hook) |
| Maintainability | No module over 600 lines, CI green, mypy clean on `domain/` and `application/`, coverage ≥ 80% |
| Portability | Swapping the model provider requires 0 domain code changes |

## 10. Architecture Decision Records (summary)

| ADR | Decision | Status |
|---|---|---|
| ADR-001 | Python 3.12+ modular monolith, `src/` layout, installable package `sandy` | Accepted (fixes ARC-01) |
| ADR-002 | SQLite as the system of record, with FTS5, sqlite-vec and SQLCipher, and a single connection per thread | Accepted |
| ADR-003 | **LLM-native understanding.** Replace keyword intent, reasoning and validation heuristics with typed structured-output calls. Keep deterministic code for policy, evidence and verification. | Proposed. The key decision. |
| ADR-004 | Tool calling via the provider's native function calling, with a JSON-schema contract per capability | Proposed |
| ADR-005 | Approvals as HMAC-signed single-use tokens issued only by interfaces | Proposed (fixes SEC-01) |
| ADR-006 | Hybrid retrieval (BM25 + vectors + RRF + recency/importance) as a single `RetrievalService` | Proposed (fixes MEM-01) |
| ADR-007 | Memory formation happens after the turn in a job, with auto-save or confirm depending on sensitivity and confidence | Proposed |
| ADR-008 | Model gateway with routing by task class (`chat`, `analyze`, `embed`, `summarize`) and a data-sensitivity policy | Proposed |
| ADR-009 | Local HTTP/WebSocket API (FastAPI) as the only interface contract. The CLI and web UI are clients of it. | Proposed |
| ADR-010 | Organize code, tests and docs by domain, never by build stage | Accepted (fixes RC-4) |

## 11. Keep / Refactor / Replace

| Component | Decision | Notes |
|---|---|---|
| Persistence state, backup/restore, runtime ledger | **Keep and harden** | OPS-01..03, OPS-05 |
| Security grant engine and audit chain | **Keep and harden** | SEC-01..05; split the file |
| Agency state machine, approvals digest, idempotency | **Keep** | Add real executors, tokens and a JSON-schema check |
| Model provider adapters | **Refactor** | Add stream, tools and structured output, cache clients, backoff |
| World store, goals, plans, personality, perception | **Keep** | Consumed by the prompt builder and tools |
| Memory store | **Refactor** | New columns, FTS5 + vectors, dedupe, decay |
| Knowledge store | **Merge** into the Knowledge & World graph | Facts become entity attributes and relations with provenance |
| ContextService / ContextSnapshot (55 fields) | **Replace** | Use a slim `TurnContext` that the retrieval and prompt builder request lazily |
| Conversation intelligence (keywords) | **Replace** | `TurnAnalyzer` (LLM, typed) |
| ReasoningEngine `_answer` (templates) | **Replace** | `EvidenceCollector` plus deterministic tools (`compare`, `decide`, `plan.evaluate`) |
| Response validation (regex rewrite) | **Replace** | `Guardrails`: ledger-checked claims and sentence-level redaction |
| Learning heuristics | **Replace** | Candidates come from `TurnAnalysis`. The approval lifecycle is kept. |
| Agents (single-shot) | **Defer** | Use the AgentLoop with scoped toolsets instead of separate agent records until v1.x |
| CLI `interaction.py` | **Move** | To `application/` as `SessionService` + `TurnPipeline` |

## 12. Target package layout

```
src/sandy/
  shared/            # time, ids, text, errors, protocols, redaction
  infrastructure/    # db (connection, migrations/), backup, keychain, logging, scheduler_store
  security/          # authentication, authorization, audit, approvals (tokens)
  domain/
    memory/  knowledge/  world/  goals/  planning/  personality/  agency/  learning/  retrieval/
  intelligence/
    gateway/ (providers: ollama, gemini, anthropic, mock)  prompt/  analyzer/  agent_loop/  guardrails/
  tools/             # executors: notes, reminders, files, web, calendar, brief
  application/       # session, turn_pipeline, approvals, jobs, notifications
  interfaces/        # cli, api (FastAPI), web (static)
```
