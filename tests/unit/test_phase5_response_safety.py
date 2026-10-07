from src.sandy.cognition.interaction import FinalResponseSafetyValidator


def test_untrusted_execution_claim_is_rewritten() -> None:
    result = FinalResponseSafetyValidator().validate("I will send this email now.")
    assert result.rewritten is True
    assert "not sent" in result.text
    assert result.blocked_claims


def test_non_execution_draft_language_is_unchanged() -> None:
    text = "The draft says: I will send you the report tomorrow."
    result = FinalResponseSafetyValidator().validate(text, draft_content=True)
    assert result.rewritten is False


def test_trusted_agency_outcome_can_report_result() -> None:
    result = FinalResponseSafetyValidator().validate(
        "The message was delivered.", trusted_agency_outcome=True
    )
    assert result.rewritten is False
