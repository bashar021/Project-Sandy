from src.sandy.interfaces.cli.phase4 import handle_phase4_request


def test_calendar_chat_create_query_update_delete_and_cancel(kernel):
    kernel.start()
    proposal = handle_phase4_request(
        kernel, "add event Project review on 2026-10-10 at 14:00 for 60 minutes"
    )
    assert "approve this exact" in proposal
    assert "clear" in (handle_phase4_request(kernel, "show my calendar") or "")

    assert "completed" in (handle_phase4_request(kernel, "yes") or "")
    listed = handle_phase4_request(kernel, "show my calendar")
    assert "Project review" in listed

    assert "update" in (handle_phase4_request(
        kernel, "move Project review to 2026-10-11 at 15:00"
    ) or "")
    assert "completed" in (handle_phase4_request(kernel, "yes") or "")
    assert "2026-10-11" in (handle_phase4_request(kernel, "show my calendar") or "")

    assert "delete" in (handle_phase4_request(kernel, "cancel event Project review") or "")
    assert "completed" in (handle_phase4_request(kernel, "yes") or "")
    assert "clear" in (handle_phase4_request(kernel, "show my calendar") or "")


def test_calendar_chat_rejects_unconfirmed_mutation(kernel):
    handle_phase4_request(kernel, "add event Private planning on 2026-10-10 at 09:00")
    assert "cancelled" in (handle_phase4_request(kernel, "no") or "")
    assert "clear" in (handle_phase4_request(kernel, "show my calendar") or "")


def test_calendar_chat_reminder_lifecycle(kernel):
    assert "no scheduled" in handle_phase4_request(kernel, "Do I have any reminder?").lower()


def test_operational_health_cli_is_read_only(kernel):
    kernel.start()
    response = handle_phase4_request(kernel, "health")
    assert "Sandy operational health:" in response
    assert "persistence:" in response
    assert "local_calendar:" in response
    assert "agency:" in response
    proposal = handle_phase4_request(
        kernel, "Remind me to submit the report on 2026-10-10 at 14:00"
    )
    assert "approve this exact" in proposal
    assert "completed" in (handle_phase4_request(kernel, "yes") or "")
    reminders = handle_phase4_request(kernel, "Do I have any reminder?")
    assert "submit the report" in reminders
    assert "15 minutes before" in reminders

    proposal = handle_phase4_request(
        kernel, "Add a reminder for submit the report 30 minutes before"
    )
    assert "approve this exact" in proposal
    handle_phase4_request(kernel, "yes")
    reminders = handle_phase4_request(kernel, "Do I have any reminder?")
    assert "30 minutes before" in reminders

    proposal = handle_phase4_request(kernel, "Remove the reminder from submit the report")
    assert "approve this exact" in proposal
    handle_phase4_request(kernel, "yes")
    assert "no scheduled" in handle_phase4_request(kernel, "Do I have any reminder?").lower()
