"""Local, explicitly invoked voice providers for Phase 6A."""

from .local import (
    BoundedMacOSMicrophoneSource,
    LocalVoiceError,
    VoiceDeviceService,
    WhisperCppSpeechProvider,
)
from .shortcut import MacOSGlobalPushToTalk, LocalShortcutError
from .speech_delivery import SentenceAssembler, SentenceSpeechCoordinator, SpeechDeliveryResult
from .authorized_fragments import AcousticFragmentBuilder, AuthorizedSpeechFragment
from .continuity import SpeechContinuityController, SpeechContinuityState
from .pcm import ContinuousPcmBuffer, PcmFrame, PcmProtocolError
from .pcm_player import LocalContinuousPcmPlayer, PcmPlaybackError
from .kokoro_onnx import LocalKokoroSpeaker, KokoroVoiceError

__all__ = [
    "BoundedMacOSMicrophoneSource",
    "LocalKokoroSpeaker",
    "KokoroVoiceError",
    "LocalVoiceError",
    "VoiceDeviceService",
    "WhisperCppSpeechProvider",
    "MacOSGlobalPushToTalk",
    "LocalShortcutError",
    "SentenceAssembler",
    "SentenceSpeechCoordinator",
    "SpeechDeliveryResult",
    "AcousticFragmentBuilder",
    "AuthorizedSpeechFragment",
    "SpeechContinuityController",
    "SpeechContinuityState",
    "ContinuousPcmBuffer",
    "PcmFrame",
    "PcmProtocolError",
    "LocalContinuousPcmPlayer",
    "PcmPlaybackError",
]
