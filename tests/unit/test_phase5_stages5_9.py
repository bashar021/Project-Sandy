from src.sandy.cognition.interaction import (
    CommunicationIntent,
    CommunicationRequest,
    DraftStatus,
    HandoffStatus,
    CommunicationItem,
    Sensitivity,
    analyze_communication,
    create_draft,
    prepare_phase6_handoff,
    Phase5InteractionService,
    WorkingCommunicationService,
    GroundingContext,
    GroundedCommunicationComposer,
    CommunicationError,
)


def test_stage5_analysis_preserves_source_and_separates_facts() -> None:
    item = CommunicationItem(
        "We agreed to review the report tomorrow. What time works?",
        channel="email", source_id="message-1", sensitivity=Sensitivity.SENSITIVE,
    )
    result = analyze_communication(item)
    assert result.source_id == "message-1"
    assert result.questions
    assert result.commitments
    assert not result.inferred_points


def test_stage5_supports_prepare_operations_and_ambiguous_recipients() -> None:
    request = CommunicationRequest(
        intent=CommunicationIntent.REPLY,
        channel="message",
        recipient_candidates=("John Smith", "John Chen"),
        unresolved=("recipient",),
    )
    assert request.intent is CommunicationIntent.REPLY
    assert len(request.recipient_candidates) == 2
    assert request.unresolved == ("recipient",)


def test_stage5_draft_never_claims_send_and_requires_explicit_recipient() -> None:
    draft = create_draft(
        channel="email", body="I will review the document tomorrow.",
        unresolved=("recipient",), source_ids=("message-1",),
    )
    assert draft.status is DraftStatus.DRAFTED
    assert draft.unresolved == ("recipient",)
    handoff = prepare_phase6_handoff(
        draft, capability="email.send", capability_registered=True
    )
    assert handoff.status is HandoffStatus.INVALID


def test_stage6_notification_can_be_suppressed_without_loss_of_provenance() -> None:
    from src.sandy.cognition.interaction import NotificationProposal
    notification = NotificationProposal(
        title="Sensitive update", body="Details withheld in public mode.",
        channel="public", sensitivity=Sensitivity.HIGH,
        suppressed=True, source_ids=("message-2",),
    )
    assert notification.suppressed is True
    assert notification.source_ids == ("message-2",)


def test_stage7_draft_supersession_is_explicit() -> None:
    old = create_draft(channel="message", body="Old draft", recipients=("Deepak",))
    new = create_draft(
        channel="message", body="Corrected draft", recipients=("Deepak Chauhan",),
        supersedes=old.draft_id,
    )
    assert new.supersedes == old.draft_id


def test_stage8_registered_capability_creates_handoff_without_execution() -> None:
    draft = create_draft(
        channel="email", body="Reviewed message", recipients=("alex@example.com",)
    )
    reviewed = draft.__class__(**{**draft.__dict__, "status": DraftStatus.REVIEWED})
    handoff = prepare_phase6_handoff(
        reviewed, capability="email.send", capability_registered=True
    )
    assert handoff.status is HandoffStatus.READY
    assert handoff.parameters["draft_id"] == draft.draft_id
    assert "no action was executed" in handoff.explanation.lower()


def test_stage8_missing_capability_is_truthful() -> None:
    draft = create_draft(channel="email", body="Reviewed message", recipients=("a",))
    reviewed = draft.__class__(**{**draft.__dict__, "status": DraftStatus.REVIEWED})
    handoff = prepare_phase6_handoff(
        reviewed, capability="email.send", capability_registered=False
    )
    assert handoff.status is HandoffStatus.BLOCKED
    assert "unsent" in handoff.explanation


def test_phase5_facade_is_runtime_usable() -> None:
    service = Phase5InteractionService()
    plan = service.plan("Explain this in detail")
    assert plan.response_mode == "detailed"
    request = CommunicationRequest(intent=CommunicationIntent.DRAFT, channel="message")
    prepared = service.prepare(request, body="A reviewable draft")
    assert prepared.external_effect is False
    assert prepared.draft.status is DraftStatus.DRAFTED


def test_working_communication_session_revises_and_isolates(tmp_path) -> None:
    from src.sandy.infrastructure.persistence.state import SandyState
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    service = WorkingCommunicationService(state)
    service.initialize()
    first = service.start(
        "conversation-a", operation="reply", recipient={"display_name": "Deepak"},
        channel="email", topic="Project Beta", draft="I will review it tomorrow.",
    )
    second = service.revise("conversation-a", draft="I will review it Friday.", topic="Project OCR")
    assert second.draft_version == 2
    assert second.topic == "Project OCR"
    assert service.diff("conversation-a")
    assert service.store.get("conversation-b") is None
    assert first.session_id == second.session_id


def test_draft_revision_diff_is_user_facing_and_not_internal_metadata(tmp_path) -> None:
    from src.sandy.infrastructure.persistence.state import SandyState
    state = SandyState(tmp_path / "diff.db")
    state.initialize()
    service = WorkingCommunicationService(state)
    service.initialize()
    service.start("c1", operation="reply", topic="Project Beta", draft="I will review it tomorrow.")
    service.revise("c1", draft="I will review it Friday.", topic="Project OCR", revision_reason="user correction")
    diff = service.diff("c1")
    explanation = diff.explain()
    assert "Topic: Project Beta → Project OCR" in explanation
    assert "reasoning" not in explanation.lower()
    assert "confidence" not in explanation.lower()


def test_grounded_composer_preserves_intent_and_provenance() -> None:
    draft = GroundedCommunicationComposer().compose(
        GroundingContext(
            user_intent="I will review the report tomorrow.",
            supported_facts=("I will review the report tomorrow.",),
            source_references=("user-turn-1",),
            recipient={"display_name": "Deepak Chauhan"},
            channel="email", tone="professional",
        ),
        body="I will review the report tomorrow.",
        recipients=("Deepak Chauhan",),
    )
    assert draft.source_ids == ("user-turn-1",)
    assert draft.unresolved == ()
    assert draft.channel == "email"


def test_grounded_composer_rejects_invented_completed_action_and_time() -> None:
    context = GroundingContext(
        user_intent="I will review the report tomorrow.",
        supported_facts=("I will review the report tomorrow.",),
        channel="email",
    )
    try:
        GroundedCommunicationComposer().compose(
            context, body="I have reviewed the report and will deliver it at 2 PM."
        )
    except CommunicationError as exc:
        assert "grounding validation failed" in str(exc)
    else:
        raise AssertionError("unsupported material claim was accepted")
