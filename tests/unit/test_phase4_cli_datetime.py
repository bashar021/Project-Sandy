from src.sandy.interfaces.cli.phase4 import handle_phase4_request


def test_cli_routes_time_date_datetime_and_timezone(kernel):
    assert "current time is" in handle_phase4_request(kernel, "time").casefold()
    assert "today's date is" in handle_phase4_request(kernel, "date").casefold()
    assert "current date and time is" in handle_phase4_request(kernel, "date and time").casefold()
    assert "current timezone is" in handle_phase4_request(kernel, "timezone").casefold()


def test_cli_routes_today_aliases_and_bounded_typo(kernel):
    assert "today's date is" in handle_phase4_request(kernel, "today date").casefold()
    assert "current time is" in handle_phase4_request(kernel, "today time").casefold()
    assert "current time is" in handle_phase4_request(kernel, "todat time").casefold()
    assert "current time is" in handle_phase4_request(kernel, "what is current time").casefold()
    assert "no trusted web capability" in handle_phase4_request(kernel, "look current time online").casefold()
