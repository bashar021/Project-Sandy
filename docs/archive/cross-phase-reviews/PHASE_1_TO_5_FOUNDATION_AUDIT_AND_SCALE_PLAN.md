# Sandy Phase 1–5 Foundation Audit and Scale Plan

## Status

This audit reviews the implemented Phase 1–5 foundation against the phase
roadmaps, the 14-part architecture, `features.md`, automated tests, and live
Ollama acceptance. It separates bounded defects that were corrected now from
larger capabilities that require planned work in their owning later phases.

## Foundation conclusion

Sandy has a credible modular base: identity, persistence, conversation,
memory, personal knowledge, context observations, model orchestration,
security, controlled Agency, interaction policy, and communication preparation
are separate authorities. The primary weakness is no longer missing storage or
contracts. It is behavioral composition at the real-model boundary: routing,
grounding, scoped working state, and deterministic safety must consistently
control model output.

Sandy must remain an evidence-governed digital assistant. Learning and
self-improvement may change preferences, retrieval, ranking, recommendations,
and proposed behavior, but must never silently change identity, permissions,
security policy, capability authority, or executable code.

## Phase-by-phase audit

### Phase 1 — foundation and identity

Strengths: persistent identity, lifecycle, storage, conversations, capability
contracts, audit, security boundaries, backup/restart coverage.

Watch items: architecture documents describe a much broader event/runtime
future than the current synchronous kernel. This is acceptable carryover, but
future background work must use explicit task ownership, cancellation,
idempotency, recovery, and audit rather than hidden threads.

### Phase 2 — intelligence and continuity

Strengths: model-provider abstraction, orchestration, grounded context handoff,
deterministic memory safety, controlled action proposals, and real-world
hardening.

Watch items: deterministic routes must continue to precede generative model
responses for identity, permissions, memory truth, action outcomes, and known
structured questions.

### Phase 3 — memory and personal knowledge

Strengths: typed memories, correction/supersession, graph entities and
relationships, hybrid retrieval, provenance, privacy, explainability, and
restart behavior.

Large remaining evolution: consolidation, decay, long-horizon life history,
cross-domain world-model reasoning, and learned retrieval policies. These are
not Phase 3 closure defects; they belong to later learning/life-intelligence
phases and require evaluation plus rollback.

### Phase 4 — context and perception

Strengths: provider-neutral temporal, spatial, digital, file, screen, visual,
audio, physical, and fusion boundaries with provenance and no-evidence/no-claim
behavior.

Open external gates remain in `docs/roadmap/DEFERRED_WORK.md`: real location, microphone,
vision, hardware, permissions, and provider recovery. Ordinary chat text must
never impersonate trusted provider evidence.

### Phase 5 — interaction and communication

Strengths: deterministic intent contracts, response modes, preferences,
recipient resolution, working communication sessions, draft revisions,
summarization, quoted-content isolation, voice trust, and side-effect-free
handoff.

Corrections completed by this audit:

- draft fallback is strictly limited to communication routes;
- ordinary memory, explanation, and situation questions ignore active drafts;
- exact user-supplied draft content is rendered without unrelated facts;
- draft revisions return visible revised content;
- mixed external-action and explanation input fails closed for clarification;
- detailed current-project answers expose the evidence boundary;
- smart apostrophes no longer truncate quoted content;
- natural concise preferences normalize at the persistence authority;
- the stale Phase 5 overview status now says conditionally closed.

## Large gaps requiring planned later-phase work

### Governed learning and self-improvement

Owning phases: Phase 8 and Phase 11.

Required architecture:

1. immutable observation and feedback records;
2. explicit learning candidates separate from durable truth;
3. offline evaluation against regression, safety, privacy, and quality suites;
4. user-visible promotion and rollback for behavioral changes;
5. versioned retrieval/ranking/prompt policies;
6. no autonomous mutation of identity, authorization, security, Agency, or
   executable code;
7. drift, bias, poisoning, and catastrophic-forgetting detection;
8. explainable records of what changed, why, evidence, evaluation, and owner.

### Personal world model and life continuity

Owning phases: Phase 7, Phase 9, and Phase 12.

Required architecture: temporal entity/event graph, goals and commitments,
routine and life-event history, uncertainty, privacy domains, user correction,
retention/decay, cross-device synchronization, conflict resolution, and
explainable derived claims. A single global “user profile” or unrestricted
memory dump is prohibited.

### General intelligence quality

Owning phases: Phase 7 and Phase 8.

Required architecture: task decomposition, evidence acquisition, alternatives,
trade-offs, uncertainty, self-critique, evaluation, outcome feedback, and model
routing. Model eloquence is not evidence of intelligence; every important
claim needs sources, uncertainty, and correction paths.

### Scalable provider and distributed runtime

Owning phases: Phase 6, Phase 11, and Phase 12.

Required architecture: provider lifecycle, health, retry budgets, idempotency,
distributed identity, encrypted synchronization, conflict-free state rules,
device revocation, offline operation, observability, and disaster recovery.

## Non-negotiable architectural invariants

- Identity authority is singular and persistent.
- Memory, knowledge, context, model output, and provider data are evidence, not
  permission.
- Only Agency may authorize and record external effects.
- No evidence means no claim; stale/conflicting evidence remains visible.
- Conversation working state is scoped and cannot leak between conversations.
- Model output is validated before it becomes a draft, memory, claim, or action.
- Learning produces candidates and evaluated versions, never silent authority.
- Every derived claim and important behavioral change is explainable and
  reversible.

## Closure recommendation

Keep Phase 5 conditionally closed until the separated live Ollama trails pass.
Do not reopen Phases 1–4 for later intelligence features. Carry large items into
their owning phases and preserve the authority boundaries above.

