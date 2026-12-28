# Sandy Phase 6A — Live Voice Latency Diagnostic Report

**Status:** awaiting manual live measurements  
**Date:** 2026-10-10  
**Scope:** local macOS CLI voice path only; no provider, permission, or
security behavior was changed for this diagnostic.

## Evidence classification

| Evidence | Status | Notes |
| --- | --- | --- |
| Code-path inspection | COMPLETE | References below are from the current repository. |
| Automated incremental-delivery test | PASS | Synthetic model fragments prove that the TTS pipeline can play sentence one before a later fragment arrives. |
| Live short response | NOT_TESTED | Requires the owner to speak and hear the reply. |
| Live medium response | NOT_TESTED | Requires the owner to speak and hear the reply. |
| Live long response | NOT_TESTED | Requires the owner to speak and hear the reply. |

No timing values in this document are presented as live measurements until the
CLI output from a real voice turn is attached.

## Actual production path

```text
bounded microphone capture (≤5 s)
  -> whisper.cpp transcription
  -> InteractionService.handle_text()
  -> ConversationService / IntelligenceOrchestrator
  -> OllamaAdapter.generate(stream=false)
  -> persisted + policy-checked complete response
  -> CLI renders complete text
  -> SentenceSpeechCoordinator
  -> persistent Chatterbox worker writes first WAV
  -> afplay starts playback
```

Important consequence: production model-token streaming is **not active**.
`OllamaAdapter.generate()` sends `"stream": false` in
[`ollama.py`](../../../../src/sandy/providers/models/providers/ollama.py). The
CLI receives a completed `InteractionResult` before it calls
`SentenceSpeechCoordinator.deliver()`.

This is intentional for the current architecture: a direct streaming call from
the CLI would bypass message persistence, Phase 5 response handling, and final
response safety validation.

## Timing instrumentation audit

All measured CLI-event timestamps use `time.perf_counter()` and are emitted to
the active terminal only. They contain a generated turn ID but no transcript,
response text, provider payload, or audio data.

| Event | Real location | Meaning | Status |
| --- | --- | --- | --- |
| `model_generation_started` | [`cli.py`](../../../../src/sandy/interfaces/cli/cli.py) before `handle_text()` | Start of the normal conversation/model path | measured |
| `first_token_received` | [`cli.py`](../../../../src/sandy/interfaces/cli/cli.py) | Explicitly prints `unavailable`; no buffered-model token exists | N/A |
| `model_generation_completed` | [`cli.py`](../../../../src/sandy/interfaces/cli/cli.py) immediately after `handle_text()` | Complete response/persistence/policy path returned | measured |
| `first_sentence_ready` | [`speech_delivery.py`](../../../../src/sandy/providers/voice/speech_delivery.py) feeder | First speech sentence entered the bounded TTS queue | measured |
| `first_tts_started` | [`speech_delivery.py`](../../../../src/sandy/providers/voice/speech_delivery.py) synthesizer | Worker request begins | measured |
| `first_audio_ready` | [`speech_delivery.py`](../../../../src/sandy/providers/voice/speech_delivery.py) after `synthesize()` | First WAV exists and passed worker protocol validation | measured |
| `first_playback_started` | [`speech_delivery.py`](../../../../src/sandy/providers/voice/speech_delivery.py) before `afplay` call | macOS playback process launch begins; audible-output timing still needs human confirmation | measured / audible start unverified |
| `playback_completed` | [`speech_delivery.py`](../../../../src/sandy/providers/voice/speech_delivery.py) after workers join | Ordered playback pipeline ended | measured |

Capture and Whisper transcription durations are **not currently instrumented**;
they must be reported as N/A in this diagnostic rather than inferred.

## Sentence delivery assessment

`SentenceSpeechCoordinator` uses bounded queues (capacity two) and independent
feeder, synthesis, and playback threads. It starts the next synthesis while
the previous WAV is playing. `deliver()` waits only after playback has already
started, so that final join protects the next microphone turn from overlapping
stale audio; it is not the cause of first playback delay.

Automated evidence:

```text
tests/unit/test_phase6a_sentence_delivery.py::
  test_incremental_fragments_play_before_slow_model_completes
```

The test supplies a first sentence at 0.5 seconds and a final fragment at 5
seconds. Its fake TTS makes the first WAV at roughly 1.5 seconds and asserts
that first playback starts before model completion. This proves component-level
sentence overlap, not live Ollama streaming.

## Manual live diagnostic procedure

Use a new CLI process and wait until the background Chatterbox warm-up has
finished before the first measured turn. Do not include the first turn if it
contains worker model loading.

```bash
cd /Users/basharalam/Desktop/my-apps/project-sandy

export SANDY_RELEASE_PROFILE=personal-local-voice-v1
export SANDY_DATA_DIR="$HOME/Library/Application Support/Sandy/production"

MODEL_PROVIDER=ollama \
MODEL_NAME=llama3:8b \
MODEL_TEMPERATURE=0.7 \
MODEL_MAX_TOKENS=1024 \
MODEL_TIMEOUT=30 \
MODEL_MAX_RETRIES=0 \
./.venv/bin/python -m src.sandy.interfaces.cli
```

Wait for the local spoken-response warm-up to finish, then use `/voice` for
each separate test below. Speak the exact prompt and wait for `playback_completed`
before starting the next one.

| Test | Spoken prompt |
| --- | --- |
| A — short | `Hello Sandy, how are you?` |
| B — medium | `Explain artificial intelligence in four short sentences.` |
| C — long | `Explain how learning, memory, and reasoning work together in an artificial intelligence system. Give me a detailed explanation.` |

For each turn, copy every `[VOICE ...]` line and the rendered Sandy reply.
Also record whether the first spoken sound was heard shortly after the
`first_playback_started` line; this audible confirmation cannot be automated by
the CLI.

## Live timing table — pending owner execution

| Metric (ms) | A: short | B: medium | C: long |
| --- | ---: | ---: | ---: |
| Model generation | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| Delay before TTS | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| First-chunk synthesis | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| Playback start after WAV ready | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| Response-to-audio | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| Post-model speech delay | NOT_TESTED | NOT_TESTED | NOT_TESTED |
| Audible playback confirmed by owner | NOT_TESTED | NOT_TESTED | NOT_TESTED |

Calculate from a single turn only:

```text
model generation       = completed - started
delay before TTS       = first_tts_started - completed
first WAV synthesis    = first_audio_ready - first_tts_started
playback startup       = first_playback_started - first_audio_ready
response to audio      = first_playback_started - started
post-model audio delay = first_playback_started - completed
```

## Preliminary, code-supported diagnosis

There are two distinct latency categories:

1. **Architectural waiting:** the whole Ollama response is generated,
   persisted, and policy-checked before first sentence TTS can begin. Therefore
   current production must show `first_tts_started >= model_generation_completed`.
2. **Local CPU work:** Chatterbox creates and saves a complete WAV before
   `afplay` can start. The worker is persistent, so model loading should occur
   once per Sandy process, but each first sentence still incurs local synthesis
   and WAV-save time.

The live runs are required to rank those two delays. Queue scheduling cannot be
identified as the dominant delay without those timestamps.

## Safe next implementation, after evidence review

If model generation dominates, the smallest safe architectural candidate is a
new trusted streaming contract that preserves conversation persistence and only
releases text to sentence delivery after response-policy validation. It must
not be implemented as a direct CLI-to-Ollama shortcut.

If first-WAV synthesis dominates, optimize the local Chatterbox execution path
or its supported acceleration separately. That would not require weakening
Sandy's interaction security boundaries.

No change should be selected until the three live timing traces identify the
larger measured bottleneck.
