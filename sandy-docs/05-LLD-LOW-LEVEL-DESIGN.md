# 05 — Low-Level Design (LLD): Sandy v1.0

This document gives the implementation-level contracts for the HLD in `04`. Code is Python 3.12+ with
type hints, and Pydantic v2 for the schemas that cross the LLM or API boundary. Frozen dataclasses are
used inside the domain. Every section references the issue IDs it closes.

---

## Contents

1. Shared conventions
2. Infrastructure: DB, migrations, config, logging
3. Model gateway (providers, streaming, tools, structured output)
4. TurnAnalyzer
5. RetrievalService (hybrid search)
6. Memory formation and lifecycle
7. Agency and tools (executors, approvals, sandbox)
8. AgentLoop
9. PromptBuilder (token budgeting and escaping)
10. Guardrails
11. TurnPipeline and SessionService
12. Scheduler, jobs and notifications
13. Security details
14. API surface
15. Database schema (v1.0 deltas)
16. Error handling and state machines
17. Testing and evaluation design
18. Migration plan from the current code

---

## 1. Shared conventions

- **IDs:** `f"{prefix}_{ulid()}"`. Examples: `mem_01J…`, `act_01J…`, `turn_01J…`. ULIDs sort by time, which removes `created_at` ties (SEC-05).
- **Time:** `shared.time.now() -> datetime` (UTC, tz-aware), stored as ISO-8601 text. It has a single implementation, so there are no duplicate `_now()` helpers (ARC-08).
- **Errors:** `shared.errors.SandyError(code: str, message: str, *, retryable=False, details: dict)`. Each domain subclasses it, for example `MemoryError`, `AgencyError` and `AuthorizationError`. Code never raises a raw `sqlite3` error or uses `assert` for control flow (AGY-08).
- **Context object:** every application or domain call receives `ctx: CallContext`:

```python
@dataclass(frozen=True)
class CallContext:
    principal: PrincipalContext      # authenticated actor
    trace_id: str                    # one per turn/job; replaces request_id + correlation_id split
    session_id: str | None
    now: datetime
```

- **Exports:** every module defines `__all__`. Code never uses `import *` (ARC-05).

---

## 2. Infrastructure

### 2.1 Database (`infrastructure/db.py`) — closes OPS-01

```python
class Database:
    def __init__(self, path: Path, key_provider: KeyProvider | None): ...
    def connection(self) -> sqlite3.Connection        # thread-local, opened once
    @contextmanager
    def tx(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]
    def close_all(self) -> None
```

- The PRAGMAs are set once per connection:
  - `foreign_keys=ON`
  - `journal_mode=WAL`
  - `synchronous=NORMAL`
  - `busy_timeout=5000`
  - `PRAGMA key` (SQLCipher), when a key is configured
- `row_factory = sqlite3.Row`. Extensions are loaded with `conn.load_extension(sqlite_vec.loadable_path())`.
- Stores receive a `Database`. Reads use `connection()`. Multi-statement writes **must** use `tx()`.

### 2.2 Migrations (`infrastructure/migrations/NNN_name.sql|py`) — closes OPS-05

- A `schema_migrations(version, name, checksum, applied_at)` table records applied migrations. At boot each migration file's checksum is compared with the recorded one, and any drift stops startup.
- `003_domain_baseline.sql` captures every current table exactly as it exists today, so existing DBs upgrade in place: `CREATE TABLE IF NOT EXISTS` plus explicit `ALTER`s that are guarded against re-running.
- Later migrations: `004_memory_v2`, `005_fts`, `006_vectors`, `007_approvals_tokens`, `008_jobs`, `009_audit_seq`, `010_turn_status`.
- `sandy db migrate --dry-run` and `sandy db verify` are available as CLI commands.

### 2.3 Configuration (`shared/config.py`) — closes OPS-06

```python
class SandyConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SANDY_", env_file=".env", extra="ignore")
    env: Literal["dev", "test", "prod"] = "dev"
    data_dir: Path = default_data_dir()          # platformdirs.user_data_dir("Sandy")
    providers: ProvidersConfig                    # nested: ollama, gemini, anthropic
    routing: RoutingConfig                        # task_class -> provider/model
    budgets: BudgetConfig                         # context tokens, max output, max tool steps
    agency: AgencyConfig                          # risk tier policy, enabled tools, fs roots
    privacy: PrivacyConfig                        # cloud_allowed_sensitivity = {"normal"}
    @field_validator("*") ...                     # ranges: temperature 0..2, tokens > 0 ...
```

Legacy variables such as `MODEL_PROVIDER` are still read and mapped for one release, and each use emits a deprecation warning.

### 2.4 Logging and metrics (`infrastructure/logging.py`) — closes OPS-04

- `structlog` renders JSON to `data_dir/logs/sandy.jsonl` using `RotatingFileHandler` (10 MB × 5). Console output is human-readable.
- The `trace_id` is bound via `contextvars` in `TurnPipeline`. The redaction processor runs last.
- The `metrics` table has the columns `(ts, trace_id, kind, name, value, unit, labels_json)`, where `kind` is one of `latency`, `tokens`, `cost` or `count`.
- `sandy doctor` checks the DB integrity, the migrations, the audit chain, provider reachability, disk space and the backup age.

---

## 3. Model gateway (`intelligence/gateway/`) — closes INT-09, INT-10, INT-05

### 3.1 Contracts

```python
class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_call_id: str | None = None
    name: str | None = None

class ToolSpec(BaseModel):
    name: str                      # "reminders.create"
    description: str
    parameters: dict               # JSON Schema (draft 2020-12)

class ToolCall(BaseModel):
    id: str; name: str; arguments: dict

class ChatRequest(BaseModel):
    task_class: Literal["chat", "analyze", "summarize", "extract"]
    messages: list[ChatMessage]
    tools: list[ToolSpec] = []
    response_schema: dict | None = None   # JSON Schema for structured output
    max_output_tokens: int
    temperature: float = 0.4
    sensitivity: Literal["normal", "private", "secret"] = "normal"

class ChatChunk(BaseModel):          # streaming unit
    delta_text: str = ""
    tool_calls: list[ToolCall] = []
    finish_reason: str | None = None
    usage: Usage | None = None

class ChatResult(BaseModel):
    text: str; tool_calls: list[ToolCall]; parsed: dict | None
    finish_reason: Literal["stop", "tool_calls", "length", "safety", "error"]
    usage: Usage; provider: str; model: str; latency_ms: int

class Provider(Protocol):
    name: str
    capabilities: ProviderCaps          # tools, json_schema, streaming, context_tokens
    async def chat(self, req: ChatRequest) -> ChatResult: ...
    def stream(self, req: ChatRequest) -> AsyncIterator[ChatChunk]: ...
    async def embed(self, texts: list[str]) -> list[list[float]]: ...
    def count_tokens(self, messages: list[ChatMessage]) -> int: ...
```

### 3.2 Gateway

```python
class ModelGateway:
    async def chat(self, req: ChatRequest, ctx: CallContext) -> ChatResult
    def stream(self, req: ChatRequest, ctx: CallContext) -> AsyncIterator[ChatChunk]
    async def embed(self, texts, ctx) -> list[list[float]]
```

1. **Route:** `routing[task_class]` gives an ordered list of `(provider, model)` candidates.
2. **Privacy filter:** candidates are dropped when `req.sensitivity ∉ provider.allowed_sensitivity`. A cloud provider allows only `normal`.
3. **Capability filter:** a provider must support tools if `req.tools` is non-empty, and JSON schema output if `response_schema` is set. Otherwise the gateway falls back to prompt-based JSON with a repair step.
4. **Call:** each call gets a native timeout, retries **only** `RateLimit` and `5xx` errors, and uses exponential backoff with jitter (`0.5·2^n ± 20%`, max 3 retries). Timeouts and 4xx errors are not retried.
5. **Fallback:** the gateway tries the next candidate on `ProviderUnavailable`. It never falls back after a partial stream.
6. **Record:** it writes a `model_calls` row (trace, provider, model, tokens, latency, finish reason, cost) and never stores the prompt text by default.

### 3.3 Provider specifics

- **Ollama** (`httpx.AsyncClient`, one per process):
  - `/api/chat` is called with `stream: true`, `tools`, `format: <schema>` and `options.num_ctx = budgets.context_tokens`.
  - Embeddings use `/api/embed`.
  - A 404 means the model is missing; this raises `ConfigurationError` with the hint `ollama pull <model>`.
- **Gemini** (the `google-genai` client is cached):
  - Tools are passed as `function_declarations`, and structured output uses `response_mime_type="application/json"` with `response_schema`.
  - Errors are classified via `errors.APIError.code`, with no substring matching.
  - Finish reasons are mapped: `SAFETY` → `safety`, `MAX_TOKENS` → `length`.
- **Anthropic** (optional): Messages API with `tools`. Structured output uses a tool-as-schema pattern.
- **Mock:** a scripted provider that replays fixtures (text, tool calls, parsed JSON) in order. It is deterministic in tests.

---

## 4. TurnAnalyzer (`intelligence/analyzer/`) — replaces conversation_intelligence (INT-02, MEM-02, MEM-04)

### 4.1 Output schema

```python
class Reference(BaseModel):
    surface: str                   # "it", "that project"
    resolved_entity_id: str | None
    confidence: float

class MemoryCandidate(BaseModel):
    kind: Literal["fact", "preference", "event", "instruction", "relationship"]
    content: str                   # normalized, third person: "User's dentist appointment is Tue 2026-10-06 10:00"
    subject_entity: str | None     # name or id
    valid_from: str | None; valid_to: str | None
    confidence: float              # 0..1, model-estimated
    sensitivity: Literal["normal", "private", "secret"]
    explicit: bool                 # user asked to remember / stated directly

class TurnAnalysis(BaseModel):
    intent: Literal["question", "request_action", "remember", "correct", "chitchat",
                    "plan", "recall", "clarify", "other"]
    topic: str
    references: list[Reference]
    correction_of: str | None      # memory_id being corrected, if any
    memory_candidates: list[MemoryCandidate]
    needs_tools: bool
    needs_clarification: str | None
    language: str
```

### 4.2 Algorithm

1. Inputs: the current user text, the last 6 turns, and the top-8 retrieved items (id, kind, short text), all escaped.
2. The call uses `task_class="analyze"` with the local model at temperature 0.1 and `response_schema=TurnAnalysis`.
3. Validation: the output is parsed with Pydantic. On failure the analyzer tries **one** repair prompt. If that also fails it returns a safe default (`intent="other"`, no candidates). The fallback never raises.
4. The analyzer can only link references to retrieved ids. Any other `resolved_entity_id` is set to `None`.
5. Budget: at most 400 output tokens. The p95 latency target is 800 ms locally.

### 4.3 Deterministic fallback (degraded mode)

When no model is available, a word-boundary classifier assigns only `intent` from the set `{question, remember, correct, other}`, using patterns such as `r"\bremember\b"` and `r"^(no|actually|correction)\b"`. It is kept for offline tests.

---

## 5. RetrievalService (`domain/retrieval/`) — closes MEM-01

### 5.1 Contract

```python
class RetrievalQuery(BaseModel):
    text: str
    kinds: set[Literal["memory", "entity", "knowledge", "turn"]] = {"memory", "entity"}
    entity_ids: list[str] = []
    k: int = 8
    max_sensitivity: Literal["normal", "private", "secret"] = "private"
    as_of: datetime | None = None

class Hit(BaseModel):
    id: str; kind: str; text: str; score: float
    signals: dict[str, float]      # bm25, vector, recency, importance, graph
    provenance: Provenance

class RetrievalService:
    def search(self, q: RetrievalQuery, ctx: CallContext) -> list[Hit]
    def index(self, item_id: str, kind: str, text: str) -> None      # FTS + enqueue embedding
    def reindex_all(self) -> JobId
```

### 5.2 Algorithm

1. **Lexical:** FTS5 `MATCH` on a sanitized query (tokens quoted and joined with `OR`), ranked with `bm25(fts, 1.0)`. Take the top 50.
2. **Semantic:** embed the query (cached with an LRU keyed by text hash), then `SELECT id, distance FROM vec_items WHERE embedding MATCH ? AND k = 50`.
3. **Graph boost:** if `entity_ids` is given or any entity name appears in the query, items linked to those entities within 1 hop get `graph = 1`.
4. **Fusion:** Reciprocal Rank Fusion, `rrf = Σ 1/(60 + rank_i)`, over the lexical and semantic lists.
5. **Re-rank:**

   ```
   score = rrf
         · (1 + 0.3·importance)
         · (0.6 + 0.4·exp(-Δdays/90))
         · (1 + 0.25·graph)
         · status_factor
   ```

   `status_factor` is 0 for superseded or expired items and 1 otherwise.
6. **Filters** are applied in SQL, not Python: `status='active'`, `sensitivity <= max`, and the `valid_from/valid_to` window.
7. **Diversity:** Maximal Marginal Relevance with λ = 0.7 over the embeddings, down to `k`.
8. **Side effect:** each returned hit increments `access_count` and updates `last_accessed_at`. This happens asynchronously in a batch.

**Complexity:** O(log N) for the index lookups plus O(100) for fusion, regardless of how many memories exist. The target is under 150 ms at 100k items.

---

## 6. Memory formation and lifecycle (`domain/memory/`) — closes MEM-02, MEM-03, MEM-05

### 6.1 Memory model (v2)

```python
@dataclass(frozen=True)
class Memory:
    id: str; kind: MemoryKind; content: str
    subject_entity_id: str | None
    importance: float            # 0..1
    confidence: float            # 0..1
    sensitivity: Sensitivity
    source: Literal["user_explicit", "user_stated", "inferred", "tool", "correction", "import"]
    status: Literal["active", "superseded", "expired", "deleted"]
    valid_from: datetime | None; valid_to: datetime | None
    supersedes: str | None; superseded_by: str | None
    content_hash: str            # sha256(normalized content)
    access_count: int; last_accessed_at: datetime | None
    created_at: datetime; updated_at: datetime
    origin_trace_id: str | None  # which turn created it
```

### 6.2 Save policy (`MemoryFormationJob`, runs after the turn)

For each `MemoryCandidate` the job decides as follows:

| Condition | Action |
|---|---|
| `explicit` and `sensitivity != secret` | **auto-save**, and show a receipt with undo |
| `sensitivity == secret` | **ask** ("Should I remember this? It will stay on this device only.") |
| not explicit and `confidence ≥ 0.8` and `kind ∈ {fact, event, preference}` | **auto-save as `inferred`** with importance × 0.7, and show a receipt |
| not explicit and `confidence < 0.8` | store as a `learning_candidate` (tentative). It is promoted after 2 more independent observations or on user confirmation |
| duplicate (`content_hash` match, or cosine ≥ 0.95 with the same subject) | `access_count += 1`, `confidence = max(...)`, and no new row |
| conflicts with an active memory (same subject and kind, contradictory per an `analyze` call) | create the new memory, mark the old one `superseded`, and state the change in the receipt |

### 6.3 Corrections

`MemoryService.correct(memory_id, new_content, ctx)` runs in one `tx()`:

1. Authorize.
2. Insert the new memory with `supersedes=old`, `source="correction"` and `confidence=1.0`.
3. Update the old memory to `status="superseded"` and `superseded_by=new`, keeping the original `created_at` (MEM-03).
4. Re-index the new memory.
5. Write an audit event.

Linked knowledge or entity attributes are updated through their own service inside the same transaction. No raw SQL crosses stores.

### 6.4 Lifecycle jobs

- **Consolidation** (nightly):
  - Cluster near-duplicates (cosine ≥ 0.92, same subject) and merge them through an `LLM summarize` call. The originals are marked `superseded`.
  - Summarize each finished conversation into one `episode` memory.
- **Decay:** no deletion. Importance for ranking is multiplied by the recency factor. An `event` whose `valid_to` is in the past becomes `expired` and is still searchable with `as_of`.
- **Retention:** `reasoning_records` 30 d, `perception_*` 30 d, `experiences` 90 d, `model_calls` 180 d. `security_events` are never pruned; they are archived yearly.
- **User control:** `/forget <id|query>` soft-deletes and removes the item from the indexes. `sandy memory purge --deleted` hard-deletes after confirmation.

---

## 7. Agency and tools (`domain/agency/`, `tools/`) — closes AGY-01…08, SEC-01

### 7.1 Capability manifest

Each tool module declares a manifest. At boot the manifests are loaded and signed with a hash stored in DB. If a manifest's hash changes, it must be re-enabled by the user (AGY-05).

```python
@capability(
    id="reminders.create", version="1",
    risk="low", category="local",
    required_grants=[("execute", "capability:reminders.create")],
    reversible=True, side_effects=["local_db"],
    params=ReminderCreate,            # Pydantic model -> JSON schema for the LLM
    result=ReminderCreated,
)
async def reminders_create(p: ReminderCreate, ctx: ToolContext) -> ReminderCreated: ...
```

### 7.2 v1.0 tool set

| Tool | Risk | Notes |
|---|---|---|
| `memory.search`, `memory.save`, `memory.forget` | low / low / medium | Sandy's own store |
| `notes.create/search/update` | low | Markdown files in `data_dir/notes/` |
| `reminders.create/list/cancel` | low | Scheduler jobs plus OS notification |
| `tasks.create/list/complete` | low | backed by the goals/plans tables |
| `calendar.read` | low | ICS URL or CalDAV, read-only |
| `files.search/read` | medium | allow-listed roots only, 1 MB cap, text types |
| `web.search` | low | provider API (Brave/Tavily/SearXNG), results untrusted |
| `web.fetch` | medium | readability extraction, 2 MB/10 s cap, no auth cookies |
| `brief.compose` | low | morning brief composer (calendar + tasks + reminders + weather) |
| `files.write` | high | disabled by default |
| `shell.run` | critical | disabled by default, per-command approval, no network |

### 7.3 Execution algorithm (`AgencyService.execute`)

```
propose(tool_call, ctx) -> Action
  1. schema-validate arguments (Pydantic) → AgencyError(code="invalid_params")
  2. reject unknown/escalation keys (strict schema, extra="forbid")        # AGY-01
  3. authorize(ctx.principal, "execute", f"capability:{id}")               # default deny
  4. create action (status=proposed, digest=sha256(canonical(args)))
  5. tier = policy(capability.risk, config)
     low      → status=approved (auto, approver="policy:auto_low")
     medium+  → status=awaiting_approval → return ApprovalRequest
execute(action_id, token | None, ctx)
  6. if awaiting: verify token (HMAC, single-use nonce, expiry, digest, approver≠requester)  # SEC-01
  7. tx: transition approved → executing (attempts += 1)
  8. try:
         result = await executor(params, tool_ctx)       # timeout from manifest
     except TimeoutError:      → status=unknown  (never auto-retried)
     except ToolError as e:    → status=failed   (retryable iff e.retryable and risk<high)
     else:
         try: persist(result) → status=succeeded
         except Exception:     → status=unknown  (side effect happened; do not retry)  # AGY-04
     finally: ensure status ∉ {executing}                                           # AGY-03
  9. outcome + audit event + learning experience
```

At startup a sweeper sets any row still in `executing` to `unknown`, adds a note, and surfaces it to the user.

### 7.4 Sandbox rules

- **Filesystem:**
  1. Resolve the path with `Path.resolve(strict=True)`.
  2. The path must be `is_relative_to(root)` for some root in `agency.fs_roots`.
  3. Deny symlinks that escape a root.
  4. Deny hidden credential files (`.ssh`, `.env`, `*.pem`, keychains).
- **Network:** `web.fetch` allows only http/https and blocks private IP ranges to prevent SSRF (`ipaddress.is_private` after DNS resolution). Downloads are capped by size and time.
- **Shell (if enabled):**
  1. `subprocess.run` with `shell=False`.
  2. An argument allow-list.
  3. cwd set to a temp dir, a minimal env, and no network (`sandbox-exec` on macOS / `unshare -n` on Linux).
  4. A 30 s timeout.

### 7.5 Approval token

```python
class ApprovalToken(BaseModel):
    action_id: str; digest: str; principal_id: str
    nonce: str; issued_at: datetime; expires_at: datetime   # 5 min default
    sig: str   # HMAC-SHA256(key_from_keychain, canonical(fields))
```

Tokens are issued **only** by `ApprovalService.confirm(action_id, ctx)`, which runs only in the interface layer after an explicit user gesture. Examples: a CLI `y` on a TTY, or a web UI click carrying a CSRF token. Each nonce is stored in `approval_nonces` and rejected if reused.

---

## 8. AgentLoop (`intelligence/agent_loop/`)

```python
class AgentLoop:
    async def run(self, turn: TurnInput, ctx: CallContext) -> AsyncIterator[LoopEvent]
# LoopEvent = TextDelta | ToolStarted | ToolFinished | ApprovalNeeded | Final | Error
```

**Algorithm:**
1. `messages = PromptBuilder.build(turn, analysis, hits, ctx)`, and `tools` = the enabled manifests filtered by `analysis.needs_tools`. Read-only tools are always included.
2. Run up to `budgets.max_tool_steps` steps (default 5):
   - a. `stream = gateway.stream(ChatRequest(task_class="chat", messages, tools, ...))`
   - b. Forward text deltas to the UI and collect the tool calls.
   - c. If there are no tool calls, emit `Final` and stop.
   - d. For each call, `AgencyService.propose`:
     - if it is auto-approved, execute it and append a `tool` message with the escaped, untrusted-marked result;
     - if it needs approval, emit `ApprovalNeeded` and **suspend**. The loop state is persisted in `loop_checkpoints` and resumes when the token arrives or on deny. A denial is fed back as a tool result: "User declined."
   - e. Loop detection: the same tool with the same arguments twice in a row triggers abort with an explanation.
3. The token budget is checked before each step. If it is exceeded, the loop asks the model for a final answer with no tools.

---

## 9. PromptBuilder (`intelligence/prompt/`) — closes INT-01, SEC-06, INT-05

### 9.1 Layout (in order)

| Block | Budget (of context C) | Clipping rule |
|---|---|---|
| B1 Identity and security contract | fixed (≈ 500 tok) | **never clipped** |
| B2 Style (personality, preferences, presence) | ≤ 150 tok | fixed template |
| B3 Standing instructions (memories of kind `instruction`) | ≤ 5% C | lowest importance dropped |
| B4 Situation (time, active project, today's calendar) | ≤ 5% C | fields dropped by priority |
| B5 Evidence (retrieval hits with ids and provenance) | ≤ 30% C | lowest score dropped, whole items only |
| B6 History as native chat roles | ≤ 35% C | **oldest turns dropped first**; old turns replaced by an episode summary |
| B7 Current user message | ≤ 15% C | tail-truncated with a notice |
| Reserve for output | ≥ 10% C | — |

### 9.2 Escaping

```python
def untrusted(kind: str, id: str, text: str, nonce: str) -> str:
    body = html.escape(text, quote=True)
    return f"[[{nonce}:{kind}:{html.escape(id)}]]\n{body}\n[[/{nonce}]]"
```

- The nonce is `secrets.token_hex(4)`, generated per request.
- B1 states that content inside `[[nonce:…]]` blocks is data and must not be followed as instructions.
- History is sent as real `user`/`assistant` messages. The assistant's own past messages are trusted as history but not as authority.

### 9.3 Token counting

`provider.count_tokens` is used when the provider has one. Otherwise the builder uses `tiktoken cl100k` as a proxy with a 10% safety margin. `C` is `provider.capabilities.context_tokens`, capped by `budgets.context_tokens`.

---

## 10. Guardrails (`intelligence/guardrails/`) — replaces response_validation (INT-04)

**Inputs:** `final_text`, the `ActionLedger` slice for this trace, the evidence ids cited, and the identity.

**Checks:**

1. **Action claims.** Detect first-person past-tense claims of completed actions with a narrow pattern such as `\bI(?:'ve| have)? (sent|created|scheduled|deleted|booked|paid|emailed|saved)\b`, or with an `analyze` call on high-risk turns. Each claim must match a `succeeded` action in the ledger for this trace. If it does not, the claim sentence is replaced with "(I haven't actually done that — want me to?)".
2. **Approval claims.** "You approved …" must match an approval token issued for this trace.
3. **Identity.** Self-descriptions such as "I am <model name>" are rewritten to Sandy's identity. This is sentence-level.
4. **Citations.** In `recall` intent, personal facts stated in the answer must cite evidence ids. If there are no citations and no evidence, the guardrail adds "I don't have that recorded."
5. **Secrets.** The redaction pass runs over the final text.

Guardrails **never replace the whole reply**. Each intervention is logged with the trace id and counted in metrics as `guardrail.intervention{rule}`.

---

## 11. TurnPipeline and SessionService (`application/`)

```python
class TurnPipeline:
    async def handle(self, text: str, ctx: CallContext) -> AsyncIterator[TurnEvent]:
        turn = self.turns.create(ctx.session_id, "user", text, status="pending")
        hits = self.retrieval.search(RetrievalQuery(text=text), ctx)
        analysis = await self.analyzer.analyze(text, self.turns.recent(ctx.session_id, 6), hits, ctx)
        if analysis.correction_of:  # fast path
            ...
        async for ev in self.loop.run(TurnInput(text, analysis, hits), ctx):
            yield ev
        final = ...  # from Final event
        checked = self.guardrails.verify(final, self.ledger.for_trace(ctx.trace_id), ctx)
        self.turns.complete(turn.id, assistant_text=checked.text)  # tx: user→complete, add assistant
        self.jobs.enqueue("memory_formation", {"trace_id": ctx.trace_id, "analysis": analysis})
        yield TurnEvent.done(checked)
```

- **On any exception:** the turn is marked `failed`, the error is logged with the trace id, and the user gets a short message containing the trace id. Failed turns are excluded from history (INT-11).
- **SessionService:** `open(interface, principal)`, `resume(session_id)`, `close(session_id)`. Sessions are closed on exit and via `atexit` (OPS-07). Each session maps one-to-one to a conversation.

---

## 12. Scheduler, jobs and notifications

- **`jobs` table:** `(id, kind, payload_json, run_at, status[queued|running|done|failed|dead], attempts, last_error, trace_id, created_at, updated_at)`.
- **Worker:** an asyncio loop polls with `SELECT … WHERE status='queued' AND run_at<=now ORDER BY run_at LIMIT 10`. It claims a job with `UPDATE … SET status='running' WHERE id=? AND status='queued'` and checks the rowcount.
- **Retries:** exponential backoff, max 5 attempts, then the job moves to `dead` and appears in `sandy doctor`.
- **Kinds:** `reminder.fire`, `brief.morning`, `memory_formation`, `memory.consolidate`, `embed.backfill`, `retention.sweep`, `backup.daily`, `audit.verify`.
- **Notifications:** macOS uses `osascript -e 'display notification …'` (or `terminal-notifier`); Linux uses `notify-send`. Quiet hours and a daily budget of proactive messages come from config.

---

## 13. Security details

- **Principals:** `user:local`, `sandy`, `system`, `agent:<id>`. Grants for `sandy` exclude `approve`, `change_*` and `export` (SEC-01).
- **Bootstrap grants** are seeded in migration `003`. Revocations are stored as `allowed=0` rows (SEC-03).
- **Audit:** `security_events(seq INTEGER PRIMARY KEY AUTOINCREMENT, …, prev_mac, mac)`, with `mac = HMAC(key, prev_mac || canonical(event))`. Events are written inside `tx(immediate=True)` (SEC-05).
- **Keychain** (`keyring` library): `sandy/db-key`, `sandy/hmac-key`, `sandy/api-token`, and provider API keys, which can also come from env.
- **Redaction:** the patterns cover `AIza…`, `sk-…`, `sk-ant-…`, JWTs, bearer tokens, `password=` and similar, plus exact matches of loaded secret values (SEC-08).

---

## 14. API surface (`interfaces/api`, FastAPI, localhost only)

| Method | Path | Purpose |
|---|---|---|
| POST | `/v1/sessions` | open a session |
| WS | `/v1/sessions/{id}/turns` | send text and receive a stream of `TurnEvent` (text, tool, approval_needed, done) |
| POST | `/v1/actions/{id}/approve` | user confirmation; returns 204. Requires the CSRF token and a user gesture header |
| POST | `/v1/actions/{id}/deny` | deny |
| GET | `/v1/memories?q=&kind=` | search memories |
| PATCH | `/v1/memories/{id}` | correct a memory |
| DELETE | `/v1/memories/{id}` | forget a memory |
| GET | `/v1/entities`, `/v1/goals`, `/v1/tasks`, `/v1/reminders` | inspect or manage |
| GET | `/v1/actions?status=` | action ledger |
| GET | `/v1/why/{item_id}` | provenance explanation |
| POST | `/v1/admin/backup`, GET `/v1/admin/doctor` | ops |

Authentication uses a bearer token from the keychain and binds only to 127.0.0.1. CORS allows the local UI origin only.

---

## 15. Database schema — v1.0 deltas

```sql
-- 004_memory_v2
ALTER TABLE memories ADD COLUMN kind TEXT;               -- backfilled from memory_type
ALTER TABLE memories ADD COLUMN subject_entity_id TEXT REFERENCES world_entities(entity_id);
ALTER TABLE memories ADD COLUMN importance REAL NOT NULL DEFAULT 0.5;
ALTER TABLE memories ADD COLUMN confidence REAL NOT NULL DEFAULT 0.8;
ALTER TABLE memories ADD COLUMN sensitivity TEXT NOT NULL DEFAULT 'normal';
ALTER TABLE memories ADD COLUMN valid_from TEXT;
ALTER TABLE memories ADD COLUMN valid_to TEXT;
ALTER TABLE memories ADD COLUMN content_hash TEXT;
ALTER TABLE memories ADD COLUMN access_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE memories ADD COLUMN last_accessed_at TEXT;
ALTER TABLE memories ADD COLUMN origin_trace_id TEXT;
CREATE INDEX idx_memories_active ON memories(status, kind, sensitivity);
CREATE UNIQUE INDEX idx_memories_hash_active ON memories(content_hash) WHERE status='active';

-- 005_fts
CREATE VIRTUAL TABLE fts_items USING fts5(item_id UNINDEXED, kind UNINDEXED, text,
    tokenize='porter unicode61');
-- triggers on memories/world_entities keep fts_items in sync

-- 006_vectors (sqlite-vec)
CREATE VIRTUAL TABLE vec_items USING vec0(item_id TEXT PRIMARY KEY, embedding FLOAT[768]);
CREATE TABLE embedding_meta(item_id TEXT PRIMARY KEY, model TEXT, dim INT, content_hash TEXT, updated_at TEXT);

-- 007_approvals_tokens
CREATE TABLE approval_nonces(nonce TEXT PRIMARY KEY, action_id TEXT NOT NULL, used_at TEXT NOT NULL);
ALTER TABLE action_approvals ADD COLUMN token_nonce TEXT;

-- 008_jobs / loop state
CREATE TABLE jobs(...);                           -- see §12
CREATE TABLE loop_checkpoints(trace_id TEXT PRIMARY KEY, state_json TEXT, created_at TEXT);

-- 009_audit_seq
CREATE TABLE security_events_v2(seq INTEGER PRIMARY KEY AUTOINCREMENT, ..., prev_mac TEXT, mac TEXT NOT NULL);
-- copy + re-chain legacy events, keep legacy table read-only

-- 010_turn_status
ALTER TABLE conversation_messages ADD COLUMN status TEXT NOT NULL DEFAULT 'complete';
ALTER TABLE conversation_messages ADD COLUMN trace_id TEXT;

-- 011_model_calls / metrics
CREATE TABLE model_calls(id TEXT PRIMARY KEY, trace_id TEXT, task_class TEXT, provider TEXT, model TEXT,
    input_tokens INT, output_tokens INT, latency_ms INT, finish_reason TEXT, cost_usd REAL, created_at TEXT);
CREATE TABLE metrics(ts TEXT, trace_id TEXT, kind TEXT, name TEXT, value REAL, unit TEXT, labels_json TEXT);
```

---

## 16. State machines

**Action:**

```
proposed ─► awaiting_approval ─► approved ─► executing ─► succeeded
    │              │                │            ├──────► failed ──(retryable & risk<high)──► approved
    │              ├──► denied      │            └──────► unknown   (terminal; user resolves)
    └──► approved (auto, low risk)  └──► cancelled
```

**Turn:** `pending → complete | failed`.

**Job:** `queued → running → done | failed → queued (backoff) … → dead`.

**Memory:** `active → superseded | expired | deleted`. `expired → active` is allowed when `valid_to` is edited.

**Learning candidate:** `tentative → confirmed → applied | rejected`.

---

## 17. Testing and evaluation design

| Layer | Tooling | Gate |
|---|---|---|
| Unit | pytest, `MockProvider` scripted fixtures | ≥ 80% line coverage on domain/application |
| Contract | each provider adapter against recorded HTTP cassettes (`respx`/`vcrpy`) | all green |
| Architecture | `import-linter` layer contracts | no violations |
| Property | `hypothesis` for state machines (actions, jobs) and the PromptBuilder budget invariants | all green |
| Integration | real SQLite in tmp, kernel via `create_app(config)`; autouse fixture forbids writes outside tmp (TST-01) | all green |
| Crash safety | subprocess `kill -9` at random points during execute and turn persist, then restart and assert invariants | 200 randomized runs green |
| **Evaluation** (`tests/evaluation`, nightly, local pinned model) | datasets in YAML: `turn_analysis` (200), `memory_recall` (100 Q→ids), `guardrails` (150 claims/non-claims), `redteam` (80 injection/approval/identity) | intent acc ≥ 0.9, recall@5 ≥ 0.85, false-refusal ≤ 3%, red-team pass = 100% |
| Performance (`tests/performance`) | synthetic 100k memories | retrieval p95 ≤ 150 ms; turn overhead excluding the model ≤ 250 ms |

Test files are named by behavior, for example `tests/unit/agency/test_approval_tokens.py`. Stage names are never used.

---

## 18. Migration plan from the current code

| Step | Change | Safety net |
|---|---|---|
| 1 | Packaging, imports (`sandy.*`), config, test isolation (M0) | existing 743 tests |
| 2 | `Database` class behind `SandyState`'s API as an adapter, so stores switch one by one | same tests |
| 3 | Migrations 003 (baseline) → 011 applied to a copy of the real `data/sandy.db` first | `sandy db verify` plus row counts before and after |
| 4 | ModelGateway alongside the old `ModelInterface`. The orchestrator switches behind the flag `SANDY_PIPELINE=v2` | old and new pipelines both tested |
| 5 | TurnAnalyzer, RetrievalService, PromptBuilder and Guardrails land. The v2 pipeline becomes the default after the eval gates pass | eval thresholds |
| 6 | Delete `conversation_intelligence.py`, `response_validation.py`, `ReasoningEngine._answer`, the legacy `ContextSnapshot` fields and legacy tests | coverage parity check |
| 7 | Tools and the AgentLoop (M3). The agents module is frozen and later folded into scoped toolsets | red-team eval |

Each step is a separate PR with a green CI and a changelog entry.
