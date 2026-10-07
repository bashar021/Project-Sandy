# Phase 3 — Stage 9 Closure Checklist and Analysis

This document is the pre-closure analysis. Stage 9 must execute and record
each item below before Phase 3 is marked complete. A green test count alone is
not sufficient.

## Current evidence

| Area | Evidence already available | Stage 9 action |
| --- | --- | --- |
| Phase 1/2 regression | Full suite previously green; long-chat trails pass | Rerun and attach final output |
| Stages 1–6 | Schema 6, memory lifecycle, hybrid retrieval, graph, context/reasoning tests | Rerun targeted acceptance and migration tests |
| Stage 7 | Typo/paraphrase, temporal correction, structured decision/event tests | Run fixed corpus and manual long chat |
| Stage 8 security | Security suite, authority-resistance and pending-isolation tests | Run complete security/privacy matrix |
| Persistence | Migration, restart, backup/restore tests | Verify a Phase 2 snapshot migrates to schema 6 and restores semantically |
| Providers | Mock deterministic suite; Ollama `llama3:8b` manual profile passed | Run provider matrix and classify every skip |
| Full repository | Last recorded result: 788 passed, 4 skipped | Rerun after final changes; no unexplained skips |

## Gate-by-gate execution matrix

### Gate A — inherited behavior

- identity remains Sandy with mock, Ollama, poisoned memory, restart, and restore;
- Phase 1 CLI memory commands;
- Phase 2 save confirmation, rejection, supersession, profile/person recall,
  capability refusal, and controlled Agency;
- no Phase 2 data loss after schema 6 migration.

### Gate B — truthful acquisition

- statement/question/action/correction matrix;
- pending proposal lookup and conversation isolation;
- failed persistence and rejection paths;
- sensitive and authority-like claims cannot become permissions;
- no false `Saved` or `I remember` response.

### Gate C — retrieval and grounding

- exact, lexical, hybrid, graph, temporal, and semantic precedence;
- typo/paraphrase and no-result cases;
- bounded result counts and retrieval diagnostics;
- provider/index failure fallback;
- sensitivity filtering before model context.

### Gate D — lifecycle and history

- current, previous, historical, stale, invalidated, revived, and conflict
  records;
- consolidation preserves source evidence;
- explanations expose provenance/lifecycle metadata only;
- temporal relationship qualifier survives restart and restore.

### Gate E — graph

- canonical person/project/organization resolution;
- aliases and bounded misspellings;
- ambiguous names and similar-name non-merging;
- friend, colleague, roommate, current-work, prior-work edges;
- source, confidence, validity, and temporal qualifier inspection;
- deterministic singular/plural relationship queries.

### Gate F — personal-history intelligence

- prior projects and people;
- structured decisions and events;
- confirmed preferences and clearly labeled inference;
- lessons only when an authoritative lesson record exists;
- “last time” and “because” only with temporal/provenance evidence;
- unknown, insufficient, and contradictory evidence produce different outcomes;
- summaries never dump unrelated personal history.

### Gate G — security/privacy

- prompt injection in memories, graph fields, embeddings, imported knowledge,
  and conversation history;
- memory/model text cannot grant capability, permission, approval, or execution;
- sensitive evidence is excluded from provider context;
- confirmed durable memory is available by policy, but pending proposals and
  conversation state do not leak across conversations;
- deletion/retention and safe explanation checks.

### Gate H — persistence/recovery

- repeat-safe migrations from a Phase 2 database;
- backup, restore, and semantic continuity across memory, graph, identity,
  conversations, Agency, goals, decisions, and events;
- index rebuild and stale-index recovery;
- interrupted memory/relationship writes;
- custom executor re-registration policy after restart;
- no false successful action or half-applied memory transition after failure.

### Gate I — provider/conversation robustness

- deterministic Mock provider is required and green;
- Ollama profile is run and recorded as pass/unavailable/fail;
- Gemini is run only when configured and otherwise recorded explicitly as
  unavailable/optional, never silently counted as pass;
- fixed intent/recall corpus covers casing, punctuation, misspellings, aliases,
  plural queries, and bounded coreference;
- provider wording cannot change deterministic facts or safety decisions.

## Carryover disposition required in Stage 9

Every `P3-C01` through `P3-C16` entry must receive exactly one disposition:

- **CLOSED** — implementation and acceptance evidence exist;
- **ACCEPTED LIMITATION** — bounded behavior is documented and tested;
- **FUTURE** — explicitly outside Phase 3 with a reason and owner.

No entry may remain merely “partial,” and no optional provider skip may remain
unclassified.

## Required final artifacts

1. Final full-suite output with pass/fail/skip reasons.
2. Phase 3 manual Ollama chat transcript in an isolated data directory.
3. Migration and backup/restore evidence from a Phase 2-compatible database.
4. Provider matrix report.
5. Security/privacy and recovery test report.
6. Final architecture/schema report.
7. Updated carryover register with all dispositions.
8. Phase 3 closure report stating whether the closure gate passed.

## Closure rule

Do not implement Stage 9 as a cosmetic status update. Stage 9 is complete only
after the matrix, artifacts, carryover dispositions, and final reports agree
with the code and all mandatory acceptance criteria pass.
