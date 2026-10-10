from __future__ import annotations

import atexit
import select
import sys
import threading

from src.sandy.core.kernel.kernel import create_kernel
from src.sandy.cognition.context.audio import AudioError
from src.sandy.cognition.memory.memory import tokenize
from src.sandy.interfaces.cli.phase4 import handle_phase4_request
from src.sandy.cognition.interaction.voice_trust import VoiceInteractionBoundary
from src.sandy.operations.observability import new_correlation_id
from src.sandy.providers.voice.shortcut import MacOSGlobalPushToTalk


def main() -> None:
    try:
        sandy = create_kernel()
        sandy.start()
    except Exception as exc:  # noqa: BLE001
        # Bootstrap diagnostics must remain useful even when the normal
        # persistence/event path could not initialize. Do not print raw errors.
        print(
            "Sandy startup blocked safely: "
            f"{type(exc).__name__} (correlation={new_correlation_id()})"
        )
        return
    atexit.register(sandy.shutdown)

    print()
    print("Sandy is ready.")
    print("Commands: /remember <text> | /memories | /search <query> | /voice | exit")
    shortcut = None
    if sandy.config.local_voice_enabled:
        candidate = sandy.config.project_root / "runtime" / "voice" / "SandyVoice.app" / "Contents" / "MacOS" / "SandyVoiceShortcut"
        try:
            shortcut = MacOSGlobalPushToTalk(candidate)
            shortcut.start()
            print("Push-to-talk: Control + Option + Space (max 5 seconds; local microphone only)")
        except Exception as exc:  # /voice remains usable without a hotkey.
            shortcut = None
            print(f"Push-to-talk shortcut unavailable: {exc}")
        # Pre-warm the TTS worker in the background so the ML model is already
        # loaded by the time the user triggers voice for the first time.
        speaker = getattr(sandy.local_voice, "speaker", None)
        if speaker is not None and speaker.available():
            def _prewarm() -> None:
                try:
                    speaker._ensure_worker()
                except Exception:  # noqa: BLE001
                    pass
            threading.Thread(target=_prewarm, daemon=True).start()
    print()

    session_id = None

    while True:
        try:
            if shortcut is None or shortcut.stream is None:
                user_input = input("You: ").strip()
            else:
                sys.stdout.write("You: ")
                sys.stdout.flush()
                user_input = ""
                while True:
                    ready, _, _ = select.select([sys.stdin, shortcut.stream], [], [], 0.25)
                    if shortcut.stream in ready and shortcut.consume_line():
                        sys.stdout.write("\n")
                        user_input = "/voice"
                        break
                    if sys.stdin in ready:
                        user_input = sys.stdin.readline().strip()
                        break
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue

        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye.")
            break

        if user_input.casefold() in {"/voice", "/push-to-talk"}:
            # One physical push-to-talk gesture starts a bounded local voice
            # session.  Each successful spoken answer may accept one further
            # five-second reply, up to this cap; silence ends it.  This is not
            # background listening and does not persist beyond the session.
            for voice_turn in range(12):
                try:
                    if voice_turn == 0:
                        print("Sandy: Listening… speak now (up to 5 seconds).")
                    else:
                        print("Sandy: Listening for your reply… (up to 5 seconds; silence ends voice mode).")
                    turn = sandy.local_voice.push_to_talk(
                        "macos.local.microphone",
                        "whisper.cpp.local",
                        scope=sandy.identity.identity_id,
                        authenticated_user_gesture=True,
                        on_stage=lambda stage: print("Sandy: Transcribing locally…") if stage == "transcribing" else None,
                    )
                except AudioError as exc:
                    if voice_turn and "no usable transcript" in str(exc):
                        print("Sandy: No further speech detected. Voice mode ended.")
                    else:
                        print(f"Sandy: Voice input failed safely: {exc}")
                    break
                except Exception as exc:  # Never claim that audio was captured.
                    print(f"Sandy: Voice input failed safely: {exc}")
                    break

                ingress = VoiceInteractionBoundary().ingest(turn.transcript)
                if not ingress.trusted_for_intent:
                    print("Sandy: Voice input remained untrusted and was not used as an instruction.")
                    break
                transcript = turn.transcript.text.strip()
                # A voice transcript may request ordinary work, but cannot be
                # the exact confirmation for a pending mutation or approval.
                if transcript.casefold() in {"yes", "yes save it", "confirm", "approve", "approve it"}:
                    print("Sandy: Voice input cannot confirm an approval. Please type the exact confirmation in the CLI.")
                    break
                print(f"You (voice): {transcript}")
                result = sandy.interaction.handle_text(
                    transcript,
                    session_id=session_id,
                    create_session=session_id is None,
                    create_conversation=True,
                )
                session_id = result.session_id
                if result.status == "responded":
                    speaker = getattr(sandy.local_voice, "speaker", None)
                    # Start synthesis in background so it runs while the user reads
                    # the text response, minimising the gap between text and audio.
                    synth_path: list = []
                    synth_error: list = []
                    synth_thread: threading.Thread | None = None
                    if speaker is not None and result.rendered_text:
                        def _synthesize() -> None:
                            try:
                                synth_path.append(speaker.synthesize(result.rendered_text))
                            except Exception as exc:  # noqa: BLE001
                                synth_error.append(exc)
                        synth_thread = threading.Thread(target=_synthesize, daemon=True)
                        synth_thread.start()
                    print(f"Sandy: {result.rendered_text}")
                    if speaker is not None:
                        if synth_thread is not None:
                            synth_thread.join()
                        if synth_error:
                            print(f"Sandy: Spoken reply unavailable: {synth_error[0]}")
                            break
                        if synth_path:
                            try:
                                speaker.play_path(synth_path[0])
                            except Exception as exc:  # Text response remains valid.
                                print(f"Sandy: Spoken reply unavailable: {exc}")
                                break
                    else:
                        # A follow-up capture is meaningful only after a
                        # spoken answer, never after text-only output.
                        break
                else:
                    print(f"Sandy: [interaction {result.status}]")
                    if result.error:
                        print(f"Error: {result.error}")
                    break
            else:
                print("Sandy: Voice mode reached its 12-turn limit. Press Control + Option + Space to continue.")
            continue

        if user_input.startswith("/remember "):
            content = user_input[len("/remember "):].strip()

            if not content:
                print("Sandy: Please provide something to remember.")
                continue

            memory = sandy.memory.remember(
                memory_type="fact",
                content=content,
                source="user",
            )

            print(f"Sandy: Memory saved ({memory.memory_id}).")
            continue

        if user_input == "/memories":
            memories = sandy.memory.recall_all(include_superseded=False)

            if not memories:
                print("Sandy: I have no active memories.")
                continue

            print("Sandy: My active memories:")
            for memory in memories:
                print(f"- [{memory.memory_id}] {memory.content}")

            continue

        if user_input.startswith("/search "):
            query = user_input[len("/search "):].strip()

            if not query:
                print("Sandy: Please provide a search query.")
                continue

            # Interactive search should not display a record merely because it
            # shares one generic word with a multi-term query.
            query_terms = tokenize(query)
            matches = sandy.memory.search_relevant(
                query,
                limit=5,
                min_matched_terms=2 if len(query_terms) > 1 else 1,
            )

            if not matches:
                print("Sandy: I found no relevant memories.")
                continue

            print("Sandy: Relevant memories:")
            for match in matches:
                print(
                    f"- [{match.memory.memory_id}] "
                    f"{match.memory.content} "
                    f"(score={match.score}, "
                    f"matched={', '.join(match.matched_terms)})"
                )

            continue

        try:
            phase4_response = handle_phase4_request(sandy, user_input)
        except Exception as exc:
            phase4_response = f"Phase 4 capability request failed safely: {exc}"
        if phase4_response is not None:
            print(f"Sandy: {phase4_response}")
            continue

        try:
            result = sandy.interaction.handle_text(
                user_input,
                session_id=session_id,
                create_session=session_id is None,
                create_conversation=True,
            )

            session_id = result.session_id

            if result.status == "responded":
                print(f"Sandy: {result.rendered_text}")
            else:
                print(f"Sandy: [interaction {result.status}]")
                if result.error:
                    print(f"Error: {result.error}")

        except Exception as exc:
            print(f"Sandy: [error] {exc}")

    if shortcut is not None:
        shortcut.stop()
    sandy.shutdown()
    print("Sandy shutdown: clean")


if __name__ == "__main__":
    main()
