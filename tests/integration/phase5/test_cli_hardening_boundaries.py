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
