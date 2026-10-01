# 08 — Future Opportunities: What More Sandy Can Do

This document covers what Sandy could do **beyond v1.0**, with the value, prerequisites, size and risk of each idea.
It is a curated and prioritized version of the 6,255-point capability map in
`docs/specifications/features.md`. The map is kept as raw inspiration, but it is **not** a plan.

**Size:** S ≤ 1 week · M 1–4 weeks · L 1–3 months · XL > 3 months (one developer).
**Value:** ★ nice · ★★ useful · ★★★ transformative.

---

## 1. How to pick what comes next

Score each candidate on four questions before it gets a milestone slot:

1. **Daily-use pull:** would the owner use it at least weekly?
2. **Leverage:** does it reuse memory, the graph and tools that already exist, or does it need a new foundation?
3. **Risk:** does it add new side effects, new data sensitivity or new attack surface?
4. **Evaluability:** can we measure whether it works, with an eval set or a usage metric?

Only items that score well on questions 1 and 4 should be built early.

---

## 2. Quick wins (can slot into v1.x with little risk)

| Idea | Value | Size | Builds on |
|---|---|---|---|
| **Memory review digest.** Every week: "Here's what I learned about you. Keep, edit or forget?" | ★★★ | S | Memory v2, jobs |
| **Import** notes, Markdown, Apple Notes export and browser bookmarks into memory and knowledge | ★★ | S–M | RetrievalService, formation policy |
| **Chat export and search** across all past conversations | ★★ | S | FTS on turns |
| **Slash-command palette** in the TUI and web UI (`/remind`, `/note`, `/why`, `/forget`) | ★★ | S | API |
| **"Explain this answer"** view showing the evidence, tools and model used | ★★ | S | Trace, model_calls |
| **Cost and latency dashboard** per day, provider and task class | ★ | S | Metrics table |
| **Themed personality presets** (concise, coach, formal), user-selected | ★ | S | Style block |
| **Clipboard / share-sheet capture** on macOS ("Send to Sandy") | ★★ | S | API |

---

## 3. Horizon H1 — Everywhere & connected (v1.x)

| Opportunity | Value | Size | Prerequisites | Key risks and mitigations |
|---|---|---|---|---|
| **Always-on home node.** Sandy runs 24/7 on a Mac mini, NAS or Raspberry Pi 5. | ★★★ | M | `sandy serve`, launchd/systemd, backup | Exposure. Use a Tailscale/WireGuard tunnel only, never expose a public port. |
| **Mobile client** (PWA first, native later) with push notifications | ★★★ | L | API auth, device principals | Device theft. Use per-device keys and remote revoke. |
| **Multi-device identity and sync.** Clients are thin, and the home node holds the data. | ★★★ | L | Device principals, conflict policy | Split-brain. Use a single writer (the home node) with offline queueing on clients. |
| **Email (read, summarize, draft).** Sending needs approval. | ★★★ | M | IMAP/Gmail API tool, high-risk tier | Data sensitivity. Pin to local models, and mark mail content untrusted. |
| **Calendar write** (create or move events) | ★★ | M | CalDAV/Google tool | Wrong changes. Show a preview diff and require approval. |
| **Contacts and people graph enrichment** | ★★ | M | World graph | Privacy. Keep it local only. |
| **Voice I/O.** Local Whisper for speech-to-text, Piper/Kokoro for text-to-speech, and a push-to-talk hotkey. | ★★ | M | Streaming pipeline | Misheard commands. Every action still goes through approval. |
| **Messaging bridges** (Telegram or Signal bot to reach Sandy remotely) | ★★ | M | API, auth | Account takeover. Allow-list the sender ID and use approval tokens per action. |

---

## 4. Horizon H2 — Deeper intelligence (v2)

| Opportunity | Value | Size | Notes |
|---|---|---|---|
| **Research agent.** Multi-step web research with source ranking, cited reports and follow-up tracking. | ★★★ | L | Needs web tools, a long-running job and a report artifact type. Eval on answer faithfulness against sources. |
| **Planning assistant.** Goal → plan → weekly review, with Sandy tracking progress and nudging. | ★★★ | L | Reuses the existing `plans` DAG, which finally gets a consumer. |
| **Decision journal.** Record decisions and expectations, then revisit outcomes and track calibration (Brier score). | ★★ | M | Reuses the `decisions` and `predictions` tables, which exist today but are unused. |
| **Knowledge graph UI.** Browse people, projects, places and events, and edit relations. | ★★ | M | World graph plus the web UI. |
| **Episodic timeline.** "What was I doing in March?", summarized from turns, calendar and notes. | ★★ | M | Episode memories, consolidation. |
| **Document Q&A over personal files,** with an indexing daemon for allow-listed folders | ★★★ | M | Retrieval plus chunking. Respect the sensitivity tiers. |
| **Model router learning.** Pick the cheapest model that passes quality on each task class, based on eval history. | ★★ | M | Model-calls ledger plus evals. |
| **Contradiction reconciliation.** Sandy notices conflicting facts and asks once. | ★★ | S–M | Formation policy, analyze call. |

---

## 5. Horizon H3 — Life domains (v3)

Each domain is opt-in and read-only first. Any write action requires high-tier approval.

| Domain | Opportunities | Value | Size | Special considerations |
|---|---|---|---|---|
| **Personal finance** | Aggregate statements (CSV/OFX import), categorize spending, budgets, subscription detection, bill reminders, cash-flow forecasting | ★★★ | L | **Never execute payments.** Classify all data as `secret`, keep it local only, and state clearly that this is not financial advice. |
| **Health & routines** | Habit tracking, sleep and exercise logs (Apple Health export), medication reminders, routine suggestions | ★★ | L | Health data is `secret` and local only. This is not medical advice. |
| **Relationships** | Birthdays, "haven't talked to X in a while", gift ideas, shared-history recall | ★★ | M | Keep a respectful tone, with no manipulation. Existing relationship modeling can be reused. |
| **Home & errands** | Shopping lists, maintenance schedules, warranty and document vault | ★★ | M | Store attachments in the blob store. |
| **Learning & development** | Study plans, spaced-repetition cards generated from notes, reading list tracking | ★★ | M | Reuses the planning assistant. |
| **Work & projects** | Project briefs, meeting notes to action items, weekly status drafts | ★★★ | M | Keep work and personal separate with sensitivity tags and workspaces. |
| **Life archive** | Yearly "life review", journal prompts, legacy export | ★ | M | Consolidation plus export formats. |

---

## 6. Horizon H4 — Evolving entity (v4+)

| Opportunity | Value | Size | Guardrails |
|---|---|---|---|
| **Self-evaluation loop.** Sandy runs its evals nightly and reports regressions and suggestions. | ★★ | M | Report only. It never changes itself automatically. |
| **Prompt and tool experiments.** A/B test prompt variants and promote winners that pass the eval gates. | ★★ | M | Promotion needs owner approval and is versioned and reversible. |
| **Specialist sub-agents** (researcher, planner, archivist), each with a scoped toolset | ★★ | L | Each agent is a principal with minimal grants, and the delegation depth is capped. |
| **Personal adapters.** LoRA fine-tunes of a local model on the owner's style and corrections. | ★ | XL | Train on consented data only, run evals before use, and keep the base model as fallback. |
| **Proactive autonomy levels.** Per-domain autonomy dial: observe → suggest → prepare → ask → execute-low-risk. | ★★★ | L | The default is "suggest". Execute applies to low-risk and reversible tools only. Everything is audited. |
| **Physical world.** Smart-home control (Home Assistant), location context, presence detection. | ★★ | L | Device actions are high tier, and safety interlocks apply. |
| **Vision.** Screenshot and photo understanding, receipt and document capture. | ★★ | M | Images are sensitive, so use local vision models first. |

---

## 7. Platform & ecosystem opportunities

| Opportunity | Value | Size | Notes |
|---|---|---|---|
| **Plugin SDK.** Third-party tools as capability manifests plus executors, in a sandboxed process. | ★★ | L | Needs manifest signing, permission prompts and process isolation. |
| **MCP compatibility.** Expose Sandy's memory and tools as an MCP server, and consume external MCP servers as tools. | ★★★ | M | Gives immediate access to a large tool ecosystem. External MCP tools default to high risk. |
| **Open data format.** Documented export and import (JSONL + blobs) so the user owns their data | ★★ | S | Avoids lock-in and doubles as a backup format. |
| **Multi-user household** (separate principals, shared lists) | ★ | L | Row-level ACLs. Revisit only if needed. |
| **Hosted option** (end-to-end encrypted, bring-your-own-key) | ★ | XL | Conflicts with local-first. Consider only after strong demand. |

---

## 8. Mapping to the legacy 43-category capability map

| Legacy category cluster | Where it lands |
|---|---|
| Core Entity, Identity & Continuity, Memory Intelligence, Personal Knowledge | v1.0 (M0–M2), H1 (multi-device) |
| Control/Approval/Autonomy, Agency & Initiative | v1.0 (M3), H4 (autonomy dial) |
| Communication Intelligence, Multimodal Interface | H1 (email, messaging, voice) |
| Decision Intelligence, Planning & Prediction, Future Simulation, Uncertainty | H2 (planning assistant, decision journal) |
| Personal Researcher, Knowledge & Learning Strategy, Learning & Personal Development | H2, H3 |
| Personal Finance, Financial & Business Intelligence (the largest cluster, 691 points) | H3, read-only first |
| Health & Wellness, Personal Routines, Life Operations, Life Archive | H3 |
| Social & Relationship Intelligence, Emotional Intelligence & Personality | H3 (relationships), v1.0 style block |
| Environment, Digital World, Perception, Physical World | H1 (digital), H4 (physical, vision) |
| Self-Improvement, Self-Awareness, Experimentation, Multi-Agent, Capability Ecosystem, Resource/Cost | H4, Platform |
| Creativity, Self-Expression, Values & Moral Intelligence, Meaning & Context | Emerges from better models plus memory. No dedicated build until there is demand. |

---

## 9. Top 10 recommended after v1.0 (in order)

1. **Memory review digest** (S, ★★★): builds trust in everything else.
2. **MCP compatibility** (M, ★★★): gives the largest capability jump per unit of effort.
3. **Always-on home node + tunnel** (M, ★★★): a prerequisite for mobile and proactivity.
4. **Document Q&A over personal files** (M, ★★★)
5. **Email read, summarize, draft** (M, ★★★)
6. **Mobile PWA with push** (L, ★★★)
7. **Planning assistant with weekly review** (L, ★★★): finally uses the plans and goals tables.
8. **Research agent** (L, ★★★)
9. **Decision journal and calibration** (M, ★★): uses the existing decision and prediction tables.
10. **Personal finance, read-only** (L, ★★★): the largest domain in the capability map, and the most sensitive, so it comes last.
