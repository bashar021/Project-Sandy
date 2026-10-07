from pathlib import Path

from src.sandy.interfaces.cli.phase4 import handle_phase4_request


def test_phase4_cli_routes_time_and_files(kernel):
    assert "current time" in handle_phase4_request(kernel, "system time").casefold()
    (kernel.state.database_path.parent / "readme.txt").write_text("hello", encoding="utf-8")
    listing = handle_phase4_request(kernel, "files.list")
    assert "readme.txt" in listing
    assert handle_phase4_request(kernel, "files.read readme.txt") == "hello"
    assert "readme.txt" in handle_phase4_request(kernel, "files.search readme")


def test_phase4_cli_rejects_path_escape_and_does_not_route_mutation(kernel):
    response = handle_phase4_request(kernel, "files.read ../secret")
    assert "failed safely" in response
    assert handle_phase4_request(kernel, "create a file") is None


def test_phase4_cli_routes_screen_request_to_service(kernel):
    response = handle_phase4_request(kernel, "Take a screenshot.")
    assert "Screen capture" in response or "Screenshot captured" in response


def test_phase4_cli_handles_bare_commands_and_mutation_boundary(kernel):
    assert "requires a query" in handle_phase4_request(kernel, "files.search").casefold()
    assert "requires a query" in handle_phase4_request(kernel, "files.search.").casefold()
    assert "exact agency authorization" in handle_phase4_request(kernel, "files.write report.md").casefold()
    assert "exact agency authorization" in handle_phase4_request(kernel, "files.delete report.md.").casefold()


def test_phase4_cli_audio_fails_closed_without_real_provider(kernel):
    response = handle_phase4_request(kernel, "Listen to this audio.")
    assert "will not claim to have heard audio" in response
    assert "will not claim to have heard audio" in handle_phase4_request(kernel, "Speak: The meeting starts at three.").casefold()


def test_phase4_cli_situation_questions_do_not_fall_through_to_model(kernel):
    response = handle_phase4_request(kernel, "What appears to be happening right now?")
    assert "no fresh trusted context evidence" in response
    response = handle_phase4_request(kernel, "Which meeting am I attending?")
    assert "no fresh trusted context evidence" in response
