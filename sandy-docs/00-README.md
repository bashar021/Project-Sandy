# Sandy — Authoritative Project Documentation

**Status date:** 2026-09-30
**Codebase snapshot:** commit `9628c5e` ("issues fixed"), 35 commits, 2026-09-14 → 2026-09-17
**Author:** Engineering review (independent re-analysis of source, tests and prior docs)

---

## Why this folder exists

The existing `docs/` folder contains ~2.4 MB of material written stage by stage, much of it generated
during AI-assisted build sessions. It has two conflicting phase definitions, three overlapping gap
registers, stale file paths, unchecked exit checklists next to "PASS" claims, and no single statement
of *what Sandy is today*.

This folder replaces that with **one coherent, current set of documents** derived from reading the
actual code (122 Python files, ~24.7k lines), running the test suite, and cross-checking every claim
in the old docs. The old docs were used as *reference input only*; nothing here is copied from them
without verification.

> **Rule going forward:** `sandy-docs/` is the source of truth. `docs/` should be moved to
> `docs/archive/` (see `03-ISSUES-AND-FIXES.md` §9) and never cited as current.

---

## Document map

| # | Document | Question it answers | Primary reader |
|---|---|---|---|
| 01 | [PROJECT-STATUS-REPORT](01-PROJECT-STATUS-REPORT.md) | Where are we right now? What really works? | Everyone — read first |
| 02 | [DETAILED-TECHNICAL-REPORT](02-DETAILED-TECHNICAL-REPORT.md) | How does each subsystem actually work, and how mature is it? | Engineers |
| 03 | [ISSUES-AND-FIXES](03-ISSUES-AND-FIXES.md) | What was done wrong, and exactly how do we fix it? | Engineers, tech lead |
| 04 | [HLD — High-Level Design](04-HLD-HIGH-LEVEL-DESIGN.md) | What is the target architecture of Sandy v1.0? | Architects, engineers |
| 05 | [LLD — Low-Level Design](05-LLD-LOW-LEVEL-DESIGN.md) | Module-by-module contracts, schemas, algorithms, sequences | Implementers |
| 06 | [ROADMAP-AND-GOALS](06-ROADMAP-AND-GOALS.md) | What are our goals, and in what order do we build? | Owner, planning |
| 07 | [DEFINITION-OF-DONE](07-DEFINITION-OF-DONE.md) | What does "Sandy is finished (v1.0)" mean, measurably? | Owner, QA |
| 08 | [FUTURE-OPPORTUNITIES](08-FUTURE-OPPORTUNITIES.md) | What else could Sandy do after v1.0? | Owner, product |

Suggested reading order: **01 → 03 → 06 → 07**, then 04/05 when implementing, 02 as reference, 08 for vision.

---

## Five-line summary

1. Sandy is a **well-structured, security-conscious foundation** (SQLite persistence, default-deny
   authorization, approval state machine, 743 passing tests) — but its "intelligence" is mostly
   **keyword and regex heuristics**, and several of them actively misfire on normal sentences.
2. **Nothing Sandy can "do" touches the real world yet** — the only action executors are `echo`, `fail`
   and `timeout`. Memory retrieval is lexical-only, and personality never reaches the model.
3. There are **5 critical engineering defects** to fix before any new feature: broken packaging
   (`src.sandy` imports), the test suite writing to the real database, AI self-approval, agent
   escalation checks running *after* execution, and prompt truncation that drops the newest context.
4. The strategic correction is to **make the LLM the understanding engine** (structured outputs +
   tool calling) and demote the hand-written heuristics to guardrails and evidence retrieval.
5. A realistic **Sandy v1.0** ("a private personal assistant that remembers, understands and safely
   acts") is ~6 milestones away. The 6,255-capability map is a long-term backlog, not a v1 scope.

---

## Conventions used in these documents

- **Severity:** `P0` critical (fix before any feature work) · `P1` high · `P2` medium · `P3` low.
- **Issue IDs** (`ARC-`, `SEC-`, `INT-`, `MEM-`, `AGY-`, `TST-`, `PER-`, `OPS-`, `DOC-`) are defined in
  document 03 and referenced everywhere else.
- **File references** use `path:line` relative to the repository root, valid at commit `9628c5e`.
- **Effort** is given in *ideal engineer-days for one developer*; treat as ±50% estimates.
- **"Implemented"** means code exists, runs in production wiring, and is tested. **"Heuristic"** means it
  runs but uses keyword/regex logic. **"Stub"** means a name/package exists with no working behavior.
