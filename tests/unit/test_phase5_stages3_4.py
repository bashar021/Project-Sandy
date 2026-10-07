from src.sandy.cognition.interaction import (
    AttentionState,
    ContextFreshness,
    ContextSignal,
    PresentationResolver,
    StyleProfile,
    StyleSource,
    context_signal_from_snapshot,
    TrustedSituationAdapter,
    PreferenceLifecycleService,
)


def test_stage3_fresh_meeting_context_changes_presentation_only() -> None:
    plan = PresentationResolver().resolve(
        response_mode="normal",
        context=ContextSignal(
            state=AttentionState.MEETING,
            freshness=ContextFreshness.FRESH,
            source_ids=("calendar-1",),
        ),
    )
    assert plan.brevity == "short"
    assert plan.interrupt is False
    assert plan.context.source_ids == ("calendar-1",)
    assert "permission" not in plan.explanation.lower()


def test_stage3_stale_or_conflicting_context_cannot_drive_adaptation() -> None:
    stale = PresentationResolver().resolve(
        context=ContextSignal(
            state=AttentionState.MEETING,
            freshness=ContextFreshness.STALE,
            source_ids=("old-calendar",),
        )
    )
    conflict = PresentationResolver().resolve(
        context=ContextSignal(
            state=AttentionState.FOCUSED,
            freshness=ContextFreshness.FRESH,
            conflicts=("calendar-alpha vs screen-beta",),
        )
    )
    assert stale.brevity == "normal"
    assert stale.uncertainty is True
    assert conflict.uncertainty is True
    assert conflict.interrupt is True


def test_stage3_explicit_detail_overrides_meeting_adaptation() -> None:
    plan = PresentationResolver().resolve(
        response_mode="detailed",
        context=ContextSignal(
            state=AttentionState.MEETING,
            freshness=ContextFreshness.FRESH,
        ),
    )
    assert plan.brevity == "detailed"
    assert plan.interrupt is True


def test_stage3_sensitive_context_is_not_disclosed_on_public_interface() -> None:
    plan = PresentationResolver().resolve(
        context=ContextSignal(
            state=AttentionState.MEETING,
            freshness=ContextFreshness.FRESH,
            sensitive=True,
        ),
        interface="notification",
    )
    assert plan.disclose_context is False


def test_stage4_explicit_style_wins_and_is_scoped() -> None:
    style = StyleProfile(
        brevity="short",
        structure="plain",
        formality="formal",
        tone="direct",
        language="en",
        source=StyleSource.EXPLICIT,
        confirmed=True,
        scope="global",
    )
    plan = PresentationResolver().resolve(style=style)
    assert plan.style.formality == "formal"
    assert plan.style.confirmed is True
    assert plan.style.scope == "global"


def test_stage4_inference_is_not_reported_as_confirmed() -> None:
    inferred = StyleProfile(
        brevity="short", source=StyleSource.INFERRED, confirmed=False, scope="recipient:alex"
    )
    plan = PresentationResolver().resolve(style=inferred)
    assert plan.style.source is StyleSource.INFERRED
    assert plan.style.confirmed is False
    assert plan.style.scope == "recipient:alex"


def test_stage3_snapshot_unknown_values_fail_closed() -> None:
    signal = context_signal_from_snapshot(
        {"state": "teleporting", "freshness": "maybe", "source_ids": ["x"]}
    )
    assert signal.state is AttentionState.UNKNOWN
    assert signal.freshness is ContextFreshness.UNKNOWN


def test_stage3_consumes_trusted_current_situation_claims() -> None:
    class Claim:
        subject = "meeting"
        predicate = "meeting_state"
        value = {"state": "active", "freshness": "fresh"}
        status = "current"
        supporting_observation_ids = ("calendar-1",)
        conflict_observation_ids = ()

    class Situation:
        claims = (Claim(),)

    signal = TrustedSituationAdapter().adapt(Situation())
    assert signal.state is AttentionState.MEETING
    assert signal.freshness is ContextFreshness.FRESH
    assert signal.source_ids == ("calendar-1",)


def test_stage4_preference_propose_confirm_correct_reset_and_precedence() -> None:
    class Preferences:
        verbosity = "medium"
        response_style = "conversational"
        formatting_preference = "structured"
        source = "system"
        def set_interaction_preference(self, **kwargs):
            self.last = kwargs
            return kwargs
        def reset_interaction_preferences(self):
            return {"reset": True}
        def clear_interaction_preference(self, field):
            return {"cleared": field}
    service = PreferenceLifecycleService(Preferences())
    proposal = service.propose("c1", "I prefer concise technical answers")
    assert proposal is not None
    assert service.confirm("c1", True)["verbosity"] == "concise"
    assert service.correct(field="verbosity", value="detailed")["verbosity"] == "detailed"
    assert service.reset("communication_style")["reset"] is True
    resolved = service.resolve(current={"verbosity": "short"}, durable=Preferences(), inferred={"verbosity": "long"})
    assert resolved["verbosity"] == "short"
