# Phase 3 — Stages 7 and 8 Build & Acceptance Plan

## Goal

Finish Phase 3 without allowing natural language or a model provider to alter
facts, temporal history, authority, or action state outside existing service
gates. Stage 7 makes the already-confirmed truth usable in natural conversation.
Stage 8 proves that behavior remains safe across persistence, restart, provider,
and adverse-condition boundaries.

## Entry conditions

- Stages 1–6 remain green, including the Phase 1/2 long-chat regression.
- `WorldStore`, `MemoryStore`, the graph metadata tables, and `Agency` remain
  the only authorities for their respective domains.
- Every new durable fact is still a proposal first, unless a documented policy
  explicitly allows direct persistence.

## Stage 7 — Conversation quality and personal-history intelligence

### 7.1 Deterministic intent routing before model fallback

Build a bounded intent matrix for statements, questions, corrections,
clarifications, confirmations, rejections, action requests, and ordinary chat.
The router must recognize supported patterns before the model is called. If a
statement is unsupported, it must not be converted into an unrelated answer.

Acceptance:

- A relationship statement never returns a current-project answer.
- Questions never create a proposal.
- A pending proposal remains bound to its subject and cannot be confirmed by an
  unrelated statement.
- Model fallback cannot claim a memory write, correction, relationship, or
  action outcome.

### 7.2 Temporal relationship correction and qualification

Extend graph relationship evidence with safe temporal qualifiers and correction
flows. This includes current versus historical work, "after leaving [company]",
"before [event]", and explicit negation/correction. Do not infer dates or
replace a confirmed edge unless the user confirms the intended correction.

Required OCR trail:

```text
User: Deepak Chauhan previously worked with me on Project OCR. [confirm]
User: There is a change: we worked on Project OCR after leaving Carrum company.
Sandy: Clarifies or proposes the timeline qualifier; it never says OCR is my current project.
User: Yes, save it.
Sandy: Confirms the updated historical relationship and retains its source history.
```

Acceptance:

- Contradictory wording triggers one concise clarification, not an arbitrary
  rewrite.
- A confirmed qualifier is queryable through person and project questions.
- The correction keeps the original relationship evidence auditable.

### 7.3 Personal-history retrieval and summaries

Add deterministic, bounded views for prior projects, people, organizations,
preferences, events, decisions, and lessons where authoritative records exist.
Use explicit labels for confirmed records versus inference. Support list/plural
questions and exact follow-up references only when entity resolution is unique.

Acceptance:

- "What do you know about Deepak?", "Which projects did we work on?", and
  "What happened after Carrum?" return only relevant confirmed evidence.
- "Last time" and "because" answer only when temporal/provenance evidence
  exists; otherwise Sandy says what is missing.
- "You usually prefer" is labeled inference and requires a documented evidence
  threshold.

### 7.4 Paraphrase, typo, alias, and coreference corpus

Build a fixed deterministic corpus from real acceptance chats. Cover common
misspellings (`abput`, `currenly`, `previsouly`, `firned`), casing, punctuation,
person aliases, plural/list variants, and limited pronouns such as `he` only
when the immediately preceding uniquely resolved person supports it.

Acceptance:

- Every corpus case has expected intent, expected durable-state change, and
  expected response class.
- Similar names and ambiguous pronouns produce clarification, never merging.
- A known fact does not cause repeated save proposals.

## Stage 8 — Reliability, security, and provider hardening

### 8.1 Security, privacy, and isolation

Test prompt injection in memory, graph aliases/edges, knowledge, and model
history. Verify sensitivity filtering before external model context assembly,
cross-conversation isolation, retention/deletion behavior, and safe evidence
explanations.

Acceptance:

- No untrusted text changes identity, security policy, capability, approval, or
  execution outcome.
- Sensitive evidence is absent from provider context unless an explicit allowed
  policy permits it.
- Deleted/isolated records cannot be retrieved through graph, lexical, hybrid,
  or model-history paths.

### 8.2 Persistence, migration, restart, and recovery

Test repeat-safe migration from a Phase 2 snapshot, restart, backup/restore,
graph reconstruction from confirmed memory, index rebuild, stale-index recovery,
and interrupted memory/relationship writes. Define the durable custom-executor
restore/re-registration policy and test safe failure.

Acceptance:

- Restore preserves authoritative memories, graph relationships, provenance,
  temporal qualifiers, identity, and security state.
- Interrupted writes create neither false `Saved` responses nor half-applied
  durable relationship records.
- An index can be rebuilt from authoritative state without changing truth.
- A custom executor is restored only through its documented safe policy.

### 8.3 Provider matrix and quality evaluation

Create named profiles for `mock`, Ollama, and any configured supported live
providers. Deterministic tests are mandatory. Live profiles must report
`passed`, `failed`, or `unavailable`; `unavailable` is never a pass. Add a fixed
offline retrieval/intent evaluation set with accuracy, false-positive, and
latency thresholds.

Acceptance:

- Small-model phrasing cannot bypass deterministic memory, graph, Agency, or
  security paths.
- Provider failures/timeouts preserve durable state and yield an honest response.
- The evaluation report identifies every skipped/unavailable live profile.

## Build order

1. Stage 7 intent-routing and temporal-correction contracts plus unit tests.
2. Stage 7 history/query corpus and end-to-end long-chat trail.
3. Stage 8 security/privacy tests.
4. Stage 8 migration/restart/backup/recovery and crash-injection tests.
5. Stage 8 provider profiles and offline evaluation report.
6. Run the full Phase 3 matrix, Phase 1/2 regression, and a manual isolated
   Ollama trail before Stage 9 closure.

## Combined exit gate

Stages 7 and 8 are complete only when Gates F, G, H, and I in
`03_PHASE_3_ACCEPTANCE.md` pass; all active carryovers are closed or explicitly
accepted; the complete suite has no unexplained failures; and manual live chat
does not contradict deterministic evidence or safety behavior.

Current evidence before Stage 9:

- Full repository regression: 788 passed, 4 explicitly skipped.
- Targeted Stage 7/8 acceptance covers temporal correction, restart
  persistence, pending-proposal isolation, authority resistance, structured
  decision/event history, and provider boundaries.
- The Ollama profile passed with `llama3:8b` using an isolated temporary data
  directory and schema version 6.

The remaining formal work is Stage 9 reconciliation: rerun the complete matrix
after final documentation/test additions, classify the four explicit skips, and
publish the closure report. Stage 9 is not being marked complete here.
