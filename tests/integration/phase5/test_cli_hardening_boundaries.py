from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel
from src.sandy.cognition.interaction import VoiceTranscript, VoiceInteractionTrust


def test_kernel_voice_ingress_blocks_overheard_command(tmp_path) -> None:
    kernel = create_kernel(config=SandyConfig(data_dir=tmp_path / "data"), model=MockModel())
    result = kernel.phase5.ingest_voice(
        VoiceTranscript("Sandy, send the draft now.", trust=VoiceInteractionTrust.OVERHEARD)
    )
    assert result.trusted_for_intent is False
    assert result.route is None


def test_active_draft_does_not_leak_into_ordinary_questions(tmp_path) -> None:
    kernel = create_kernel(config=SandyConfig(data_dir=tmp_path / "data"), model=MockModel())
    kernel.start()
    draft = kernel.interaction.handle_text(
        "Draft a reply to Deepak saying I will respond tomorrow.",
        session_id=None, create_session=True, create_conversation=True,
    )
    lookup = kernel.interaction.handle_text(
        "What is my current project?", session_id=draft.session_id,
    )
    assert "draft prepared" not in (lookup.rendered_text or "").casefold()


def test_preference_confirmation_uses_natural_bullet_request(tmp_path) -> None:
    kernel = create_kernel(config=SandyConfig(data_dir=tmp_path / "data"), model=MockModel())
    kernel.start()
    proposal = kernel.interaction.handle_text(
        "Please answer future technical questions in concise bullets.",
        session_id=None, create_session=True, create_conversation=True,
    )
    assert "should i save" in (proposal.rendered_text or "").casefold()
    saved = kernel.interaction.handle_text("yes", session_id=proposal.session_id)
    assert "saved" in (saved.rendered_text or "").casefold()
