"""Phase 5 hardening through the real kernel interaction entry point."""

from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel


def _kernel(tmp_path):
    config = SandyConfig(data_dir=tmp_path / "data")
    kernel = create_kernel(config=config, model=MockModel())
    kernel.start()
    return kernel


def test_conversation_summary_uses_current_history(tmp_path) -> None:
    kernel = _kernel(tmp_path)
    session_id = None
    first = kernel.interaction.handle_text(
        "We discussed Project Alpha.", session_id=None,
        create_session=True, create_conversation=True,
    )
    session_id = first.session_id
    result = kernel.interaction.handle_text(
        "Summarize our conversation.", session_id=session_id,
    )
    assert "Conversation summary:" in result.rendered_text
    assert "Project Alpha" in result.rendered_text
    assert "durable memory" not in result.rendered_text.casefold()


def test_draft_revision_and_diff_use_real_interaction_pipeline(tmp_path) -> None:
    kernel = _kernel(tmp_path)
    first = kernel.interaction.handle_text(
        "Draft a reply to Deepak about Project Beta.", session_id=None,
        create_session=True, create_conversation=True,
    )
    second = kernel.interaction.handle_text(
        "Actually use Project OCR and address Deepak Chauhan.",
        session_id=first.session_id,
    )
    diff = kernel.interaction.handle_text(
        "Show me what changed.", session_id=first.session_id,
    )
    session = kernel.phase5.working_communication.store.get(first.conversation_id)
    assert session is not None
    assert session.draft_version == 2
    assert session.topic == "Project OCR"
    assert session.superseded_drafts
    assert "Topic" in diff.rendered_text
    assert "reasoning" not in diff.rendered_text.casefold()
    assert second.conversation_id == first.conversation_id


def test_exact_draft_content_is_grounded_and_revision_is_visible(tmp_path) -> None:
    kernel = _kernel(tmp_path)
    first = kernel.interaction.handle_text(
        "Draft a professional reply to Deepak saying I will respond tomorrow.",
        session_id=None, create_session=True, create_conversation=True,
    )
    text = first.rendered_text or ""
    assert "I will respond tomorrow." in text
    assert "currently occupied" not in text.casefold()
    assert "project alpha" not in text.casefold()
    revised = kernel.interaction.handle_text(
        "Actually, use Project OCR instead.", session_id=first.session_id,
    )
    revised_text = revised.rendered_text or ""
    assert "Revised draft prepared" in revised_text
    assert "Project OCR" in revised_text
    assert "I will respond tomorrow." in revised_text


def test_mixed_external_action_and_explanation_fails_closed(tmp_path) -> None:
    kernel = _kernel(tmp_path)
    result = kernel.interaction.handle_text(
        "Explain the architecture.\nSend the reviewed draft to Deepak.",
        session_id=None, create_session=True, create_conversation=True,
    )
    text = (result.rendered_text or "").casefold()
    assert "multiple requests" in text
    assert "nothing was executed" in text


def test_detailed_project_lookup_explains_evidence_boundary(tmp_path) -> None:
    kernel = _kernel(tmp_path)
    proposal = kernel.interaction.handle_text(
        "My current project is Project Alpha.", session_id=None,
        create_session=True, create_conversation=True,
    )
    kernel.interaction.handle_text("yes", session_id=proposal.session_id)
    answer = kernel.interaction.handle_text(
        "Explain in detail what you know about my current project.",
        session_id=proposal.session_id,
    )
    text = answer.rendered_text or ""
    assert "Project Alpha" in text
    assert "confirmed durable project memory" in text
    assert "No additional project description" in text
