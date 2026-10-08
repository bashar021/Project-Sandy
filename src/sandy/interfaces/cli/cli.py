from __future__ import annotations

import atexit

from src.sandy.core.kernel.kernel import create_kernel
from src.sandy.cognition.memory.memory import tokenize
from src.sandy.interfaces.cli.phase4 import handle_phase4_request
from src.sandy.operations.observability import new_correlation_id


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
    print("Commands: /remember <text> | /memories | /search <query> | exit")
    print()

    session_id = None

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue

        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye.")
            break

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

    sandy.shutdown()
    print("Sandy shutdown: clean")


if __name__ == "__main__":
    main()
