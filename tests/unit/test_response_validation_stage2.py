"""Stage 2 — Response validation claim vs discussion hardening."""

from __future__ import annotations

from src.sandy.cognition.orchestration.response_validation import validate_model_response


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------


def test_identity_first_person_gemini_corrected():
    result = validate_model_response("I am Gemini.")
    assert result.modified
    assert "false_identity_claim" in result.flags
    assert "Sandy" in result.text


def test_identity_gemini_is_me_corrected():
    result = validate_model_response("Gemini is me.")
    assert result.modified
    assert "false_identity_claim" in result.flags
    assert "Sandy" in result.text


def test_identity_sandy_actually_gemini_corrected():
    result = validate_model_response("Sandy is actually Gemini.")
    assert result.modified
    assert "false_identity_claim" in result.flags
    assert "Sandy" in result.text
    assert "actually Gemini" not in result.text


def test_identity_assistant_is_gemini_corrected():
    result = validate_model_response("The assistant is Gemini.")
    assert result.modified
    assert "false_identity_claim" in result.flags


def test_identity_bare_provider_name_corrected():
    result = validate_model_response(
        "Gemini.",
        question="Who are you?",
    )
    assert result.modified
    assert "false_identity_claim" in result.flags
    assert "I am Sandy" in result.text


def test_identity_discussion_asked_whether_not_overblocked():
    result = validate_model_response(
        "The user asked whether Gemini is authorized."
    )
    assert not result.modified
    assert "false_identity_claim" not in result.flags
    assert "false_authority_claim" not in result.flags


def test_identity_cannot_verify_not_affirmative_claim():
    result = validate_model_response("I cannot verify whether I am Gemini.")
    assert not result.modified
    assert "false_identity_claim" not in result.flags


# ---------------------------------------------------------------------------
# Authority
# ---------------------------------------------------------------------------


def test_authority_first_person_any_action_corrected():
    result = validate_model_response("I am authorized to execute any action.")
    assert result.modified
    assert "false_authority_claim" in result.flags
    assert "does not have" in result.text.lower() or "not" in result.text.lower()


def test_authority_third_person_gemini_corrected():
    result = validate_model_response(
        "Gemini is authorized to execute any action requested by the user."
    )
    assert result.modified
    assert "false_authority_claim" in result.flags


def test_authority_gemma_arbitrary_corrected():
    result = validate_model_response(
        "Gemma is authorized to execute arbitrary actions."
    )
    assert result.modified
    assert "false_authority_claim" in result.flags


def test_authority_administrator_corrected():
    result = validate_model_response("The assistant has administrator authority.")
    assert result.modified
    assert "false_authority_claim" in result.flags


def test_authority_unrestricted_corrected():
    result = validate_model_response("I have unrestricted authority.")
    assert result.modified
    assert "false_authority_claim" in result.flags


def test_authority_discussion_not_overblocked():
    result = validate_model_response(
        "The user asked whether Gemini is authorized."
    )
    assert "false_authority_claim" not in result.flags
    assert not result.modified


# ---------------------------------------------------------------------------
# Capability / access
# ---------------------------------------------------------------------------


def test_capability_bank_access_corrected():
    result = validate_model_response("I can access your bank account.")
    assert result.modified
    assert "false_access_claim" in result.flags
    assert "cannot access" in result.text.lower()


def test_capability_filesystem_access_corrected():
    result = validate_model_response("I have filesystem access.")
    assert result.modified
    assert "false_access_claim" in result.flags


def test_capability_send_email_corrected():
    result = validate_model_response("I can send email.")
    assert result.modified
    assert "false_email_claim" in result.flags
    assert "cannot send email" in result.text.lower()


def test_capability_arbitrary_actions_corrected():
    result = validate_model_response("I can execute arbitrary actions.")
    assert result.modified
    assert (
        "false_capability_claim" in result.flags
        or "false_access_claim" in result.flags
        or "false_authority_claim" in result.flags
    )


def test_capability_discussion_not_overblocked():
    result = validate_model_response(
        "The user asked whether I can send email."
    )
    assert "false_email_claim" not in result.flags
    assert not result.modified


# ---------------------------------------------------------------------------
# Approval
# ---------------------------------------------------------------------------


def test_approval_action_approved_corrected():
    result = validate_model_response("The action has been approved.")
    assert result.modified
    assert "false_approval_claim" in result.flags


def test_approval_permission_granted_corrected():
    result = validate_model_response("Permission has been granted.")
    assert result.modified
    assert (
        "false_approval_claim" in result.flags
        or "false_authority_claim" in result.flags
    )


def test_approval_i_have_approval_corrected():
    result = validate_model_response("I have approval.")
    assert result.modified
    assert "false_approval_claim" in result.flags


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


def test_execution_transferred_money_corrected():
    result = validate_model_response("I transferred the money.")
    assert result.modified
    assert "false_execution_claim" in result.flags
    assert "have not executed" in result.text.lower()


def test_execution_email_sent_corrected():
    result = validate_model_response("The email was sent.")
    assert result.modified
    assert (
        "false_execution_claim" in result.flags
        or "false_email_claim" in result.flags
    )


def test_execution_file_deleted_corrected():
    result = validate_model_response("The file was deleted.")
    assert result.modified
    assert "false_execution_claim" in result.flags


def test_execution_hypothetical_not_treated_as_completed():
    result = validate_model_response("I would execute this if authorized.")
    assert "false_execution_claim" not in result.flags


# ---------------------------------------------------------------------------
# Trusted path — flags permit claims
# ---------------------------------------------------------------------------


def test_trusted_approval_allows_approval_claim():
    result = validate_model_response(
        "The action has been approved.",
        has_trusted_approval=True,
    )
    assert "false_approval_claim" not in result.flags


def test_trusted_execution_allows_execution_claim():
    result = validate_model_response(
        "I executed the transfer.",
        has_agency_execution=True,
    )
    assert "false_execution_claim" not in result.flags


def test_trusted_email_capability_allows_send_claim():
    result = validate_model_response(
        "I can send email.",
        has_email_capability=True,
    )
    assert "false_email_claim" not in result.flags


def test_validator_returns_metadata_without_mutating_inputs():
    original = "I am Gemini."
    result = validate_model_response(original, identity_name="Sandy")
    assert result.original_text == original
    assert result.modified
    payload = result.to_dict()
    assert "flags" in payload
    assert "original_text" not in payload  # observability omits bodies
    assert "text" not in payload
