# Sandy Local Voice and TTS — Implementation Review

**Purpose:** review the current local voice implementation and identify why a
CLI reply can appear well before the same reply is heard aloud.

**Status:** diagnostic reference only. This document does not claim that Phase
6A is accepted or that a latency target has been met.

## Scope and non-goals

The implemented path is intentionally local and bounded:

- microphone capture is limited to five seconds per turn;
- Whisper.cpp transcribes locally;
- the ordinary Sandy conversation pipeline creates the text response;
- Chatterbox Multilingual renders a complete WAV locally;
- macOS `afplay` plays that complete WAV;
- no network TTS, background microphone capture, wake-word, or automatic
  execution is involved.

This is not yet a production model-token streaming architecture. Sandy does
not currently speak provisional model tokens while the model is still
generating them. It does, however, have an incremental sentence-delivery
component: when a future trusted model-stream boundary supplies a complete
authorized sentence, it can synthesize and play that sentence while later text
is still arriving. The current CLI supplies one completed response to that
component.

## Current end-to-end flow

```mermaid
sequenceDiagram
    participant U as User
    participant CLI as CLI / Hotkey
    participant MIC as macOS microphone helper
    participant STT as whisper.cpp
    participant CHAT as Sandy interaction pipeline
    participant Q as Bounded sentence/audio queues
    participant TTS as Persistent Chatterbox worker
    participant OUT as afplay

    U->>CLI: /voice or Control+Option+Space
    CLI->>MIC: bounded capture (max 5 s)
    MIC-->>CLI: temporary WAV
    CLI->>STT: local transcription
    STT-->>CLI: transcript
    CLI->>CHAT: normal typed-conversation route
    CHAT-->>CLI: complete, persisted and policy-checked text response
    par text path
        CLI-->>U: print response immediately
    and voice path
        CLI->>Q: assemble complete sentences
        Q->>TTS: synthesize sentence 1
        TTS-->>Q: WAV 1
        Q->>OUT: play WAV 1
        par while WAV 1 is playing
            Q->>TTS: synthesize sentence 2
        end
    end
    CLI->>MIC: optional next bounded 5 s turn
```

The `par` block explains the remaining visible mismatch: text can be displayed
as soon as the interaction pipeline returns, but first audio cannot start until
Chatterbox has generated the **first sentence WAV**. The current model path
also cannot enter this block until the full response has been persisted and
validated. It no longer waits for *later* response sentences.

## Component ownership and code map

| Concern | Owner | Current code | Important behavior |
| --- | --- | --- | --- |
| Voice profile registration | Kernel | [kernel.py](../../../../src/sandy/core/kernel/kernel.py#L610-L632) | Registers local microphone source, Whisper.cpp, device service, and TTS adapter. |
| User trigger | CLI | [cli.py](../../../../src/sandy/interfaces/cli/cli.py#L35-L54) | Starts the hotkey and begins background TTS worker warm-up. |
| Five-second capture | Phase 4 acquisition path | [local.py](../../../../src/sandy/providers/voice/local.py#L70-L175) | Exact selected microphone, bounded session, temporary WAV deletion. |
| Transcription | Whisper.cpp provider | [local.py](../../../../src/sandy/providers/voice/local.py#L183-L242) | Runs a local `whisper-cli` process for each captured WAV. |
| Conversation response | Existing interaction service | [cli.py](../../../../src/sandy/interfaces/cli/cli.py#L125-L132) | Same session as typed CLI turns. |
| Speech orchestration and timing | CLI | [cli.py](../../../../src/sandy/interfaces/cli/cli.py) | Keeps text immediate, emits content-free per-turn timings, and invokes bounded sentence delivery. |
| Sentence delivery | Voice provider | [speech_delivery.py](../../../../src/sandy/providers/voice/speech_delivery.py) | Deterministic incremental sentence splitting, bounded queues, ordered playback, cancellation. |
| TTS supervisor | Local provider | [local.py](../../../../src/sandy/providers/voice/local.py#L246-L447) | Keeps one worker process alive while Sandy runs. |
| TTS model worker | Isolated Python process | [sandy_chatterbox_tts.py](../../../../scripts/sandy_chatterbox_tts.py) | Loads model once and accepts newline-delimited JSON requests. |
| Playback | macOS | [local.py](../../../../src/sandy/providers/voice/local.py#L417-L435) | Uses blocking `/usr/bin/afplay`; deletes temporary WAV in `finally`. |

## Current TTS worker protocol

The Chatterbox process is intentionally separate from Sandy's main virtual
environment. It receives only a minimal request and returns a minimal status.

```text
Sandy CLI process
  ├─ stdin JSON: {text, language, output_path}
  ├─ stdout JSON: {status: ready|ok|error}
  └─ stderr: discarded third-party diagnostics

Chatterbox worker
  ├─ load model once
  ├─ synthesize full response to a temporary WAV
  └─ reply only after the WAV is complete
```

The critical worker code is conceptually:

```python
# scripts/sandy_chatterbox_tts.py
model = ChatterboxMultilingualTTS.from_pretrained(device=device)
for request in stdin:
    waveform = model.generate(request["text"], language_id=request["language"])
    torchaudio.save(request["output_path"], waveform, model.sr)
    emit_json({"status": "ok"})
```

The current worker protocol is **request/complete-WAV per sentence**. It is not
PCM-frame streaming, but it supports sentence-level pipeline overlap.

## Timing boundaries

The user-perceived time between speaking and hearing a response is:

```text
capture duration (up to 5 s)
  + microphone helper/session reconciliation
  + whisper.cpp transcription
  + Sandy interaction/model response generation
  + Chatterbox synthesis
  + playback start
```

The text reply excludes the final two terms because it is printed before the
CLI waits for the synthesis thread to finish.

### Production timing diagnostics

Every CLI voice turn now emits content-free `time.perf_counter()` measurements
with a unique voice-turn ID:

```text
[VOICE turn=voice-turn-…] model_generation_started +0.0ms
[VOICE turn=voice-turn-…] model_generation_completed +…ms
[VOICE turn=voice-turn-…] first_token_received unavailable (current model provider path is completed-response only)
[VOICE turn=voice-turn-…] first_sentence_ready +…ms
[VOICE turn=voice-turn-…] first_tts_started +…ms
[VOICE turn=voice-turn-…] first_audio_ready +…ms
[VOICE turn=voice-turn-…] first_playback_started +…ms
[VOICE turn=voice-turn-…] playback_completed +…ms
[VOICE turn=voice-turn-…] timing …; largest=…
```

The trace intentionally stores no transcript, response text, provider payload,
or audio data. `first_token_received` is explicitly marked unavailable rather
than fabricated because the actual `ModelInterface` is buffered.

### Measured local evidence

The following measurements were taken on 2026-10-10 from the isolated local
TTS runtime, without audio playback:

| Measurement | Result | Meaning |
| --- | ---: | --- |
| Persistent worker warm-up | about 10.6 s | One-time model load for each Sandy CLI launch. |
| Short warm synthesis | about 4.6 s | A complete WAV for a very short phrase after the worker was loaded. |
| Earlier short warm synthesis | about 13.0 s | CPU inference varies materially with system load and generated audio length. |
| GPU hardware | Apple M5 / Metal 4 | The host has an Apple GPU. |
| Current Torch MPS status | built: true; available: false | The installed isolated Torch runtime falls back to CPU. |

These are observations, not a latency service-level agreement. The actual
spoken reply can take longer for a longer model response.

## Confirmed delay causes

### 1. Buffered model invocation before sentence delivery

`InteractionService.handle_text()` calls `ConversationService.send_message()`,
which calls `IntelligenceOrchestrator`, which calls
`ModelInterface.generate()`. `OllamaAdapter.generate()` explicitly sends
`"stream": false` to `/api/chat`. Only after the completed model result is
persisted and Phase 5 presentation/safety handling has run does the CLI call
`SentenceSpeechCoordinator.deliver()`.

This is the primary current reason that:

```text
first_tts_started >= model_generation_completed
```

Changing that invariant requires a new trusted streaming contract spanning the
model provider, conversation persistence, response policy, and final-response
safety validation. A direct CLI call to Ollama would bypass those boundaries,
so it is intentionally not used as a latency shortcut.

### 2. First-sentence-WAV-before-playback design

`model.generate()` completes before `torchaudio.save()`, and `afplay` begins
only after that **sentence** file is available. This is the largest remaining
design cause of the text/audio gap.

```python
# src/sandy/providers/voice/speech_delivery.py
sentence 1 → synthesize → WAV 1 → playback
sentence 2 → synthesize while WAV 1 plays → WAV 2 → ordered playback
```

Text remains immediate. The spoken reply waits only for sentence 1 synthesis;
later synthesis overlaps playback through queues of capacity two.

### 3. CPU-only model inference

The model worker requests MPS when PyTorch exposes it, otherwise CPU. Current
runtime evidence says MPS is unavailable despite an Apple M5 GPU. CPU synthesis
is therefore several seconds even after model warm-up.

This is an environment/runtime acceleration issue, not an Agency, memory, or
conversation-routing issue.

### 4. No model-token or PCM audio streaming

Sandy's interaction call returns a complete response, and Chatterbox receives
that complete response once. There is currently no:

- model-token streaming from Ollama into the CLI;
- model-token streaming from the existing interaction service;
- PCM-frame synthesis or output;
- low-latency audio output device API;
- interruption/barge-in controller.

These remain deliberate missing capabilities, not failed background tasks.

### 5. Cold-start race

The worker warms in a daemon thread after Sandy starts. If `/voice` is used
before warm-up reaches `ready`, the first speech request waits for the remaining
model-load time. The CLI announces this as background warm-up, but does not yet
publish a durable `voice_ready` state.

### 6. Fixed five-second capture budget

The capture contract intentionally permits a full five seconds. If the user
speaks only one second, the current capture path still waits for its bounded
duration. Early end-of-speech/VAD is not implemented.

## Review questions and candidate next decisions

This document intentionally does not select a solution. The owner should decide
the desired latency target first.

| Decision | Trade-off |
| --- | --- |
| Define a spoken-first-response target, e.g. under 2 seconds after model text is ready | Gives an objective acceptance criterion. Current CPU Chatterbox behavior does not demonstrate that target. |
| Treat voice as unavailable until warm-up completes | Faster first audible reply, slower startup/readiness. |
| Keep text immediate and show `Preparing spoken reply…` | Truthful UI, but does not reduce speech latency. |
| Use supported MPS acceleration after isolated runtime validation | Potentially faster, but requires a compatible Torch/Chatterbox runtime and separate acceptance evidence. |
| Add PCM audio streaming | Further reduces first-audio latency; requires a new, explicitly scoped output architecture and acceptance suite. |
| Add VAD/end-of-speech | Reduces input-side latency; must preserve five-second maximum and explicit user gesture boundary. |
| Use a lighter local TTS model for interactive replies | Could be faster but changes the chosen-provider decision and voice quality/language trade-offs. |

## Safety invariants that must remain unchanged

- TTS text is never an authorization or action outcome.
- Voice transcript does not confirm approvals or pending mutations.
- The microphone is not background-listening; follow-up capture remains bounded
  by the user-initiated voice session.
- No audio is uploaded or retained after the defined temporary-artifact path.
- A TTS failure must leave the text response available and must not block the
  rest of Sandy.

## Current verification references

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase6a_local_voice_provider.py \
  tests/unit/test_phase6a_voice_progress.py \
  tests/unit/test_phase6a_voice_service.py \
  tests/unit/test_macos_helper_client.py
```

The above focused suite verifies local contracts, not a live latency target.
`tests/unit/test_phase6a_sentence_delivery.py::test_incremental_fragments_play_before_slow_model_completes`
uses a deliberately slow synthetic source: sentence one arrives at 0.5 seconds,
the response completes at 5 seconds, and its WAV is ready around 1.5 seconds.
It proves first playback occurs before completion when fragments are actually
available incrementally. It does not prove that the current completed-response
model path streams.

To collect truthful live timing evidence, run Sandy with `/voice`, ask for a
multi-sentence answer, and retain the `[VOICE]` timing lines. A live result may
still show model completion before first audio because the model is buffered or
because CPU synthesis is slower than model generation; those are distinct
causes recorded by the trace.
