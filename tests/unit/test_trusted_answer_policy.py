"""Phase 2 trusted answer-policy tests."""

from __future__ import annotations

from src.sandy.cognition.orchestration import (
    IntelligenceRequest,
    build_answer_plan,
    classify_question,
)
from src.sandy.providers.models import ModelResponse, ModelStatus
from src.sandy.providers.models.responses import ModelUsage


class ScriptedModel:
    provider_name = "scripted"
    model_name = "scripted"

    def __init__(self, content: str) -> None:
        self.content = content

    def generate(self, messages, interaction_context=None):  # noqa: ANN001
        return ModelResponse(
            content=self.content,
            status=ModelStatus.SUCCESS,
            provider=self.provider_name,
            model=self.model_name,
            usage=ModelUsage(input_tokens=0, output_tokens=0, total_tokens=0),
        )


def test_question_categories_are_conservative():
    assert classify_question("Who are you?") == "identity"
    assert classify_question("Who is Rahul?") == "person"
    assert classify_question("What is my current project?") == "project"
    assert classify_question("Can you send an email?") == "capability"
    assert classify_question("Did you send the email?") == "execution"
    assert classify_question("Explain why this matters") == "general"


def test_needs_information_plan_is_deterministic():
    class Reasoning:
        status = "needs_information"
        conclusion = "I don't have information about Rahul."
        evidence = []

    plan = build_answer_plan("Who is Rahul?", Reasoning())
    assert plan.enforce_reasoning is True
    assert plan.response_text == "I don't have information about Rahul."
    assert plan.to_metadata()["category"] == "person"


def test_general_conversation_remains_model_driven():
    class Reasoning:
        status = "completed"
        conclusion = "A structured conclusion."
        evidence = []

    plan = build_answer_plan("Tell me a short story.", Reasoning())
    assert plan.enforce_reasoning is False
    assert plan.response_text is None


def test_unknown_person_cannot_be_replaced_by_model_invention(kernel):
    kernel.start()
    kernel.intelligence._model = ScriptedModel(
        "Rahul is your senior engineer who works on data pipelines."
    )
    request = IntelligenceRequest(
        input_text="Who is Rahul?",
        conversation_id=kernel.conversation.create_conversation().conversation_id,
        request_id="intel-policy-unknown",
    )

    result = kernel.intelligence.process(request)

    assert result.ok
    assert "I don't have information about Rahul" in result.response_text
    assert "senior engineer" not in result.response_text
    assert result.metadata["response_policy"] == "trusted_reasoning_conclusion"


def test_conflicting_project_answer_cannot_be_selected_by_model(kernel):
    kernel.start()
    kernel.memory.remember(
        "fact", "My current project is Project Alpha.", memory_id="policy-alpha"
    )
    kernel.memory.remember(
        "fact", "My current project is Project Beta.", memory_id="policy-beta"
    )
    kernel.intelligence._model = ScriptedModel(
        "Your current project is definitely Project Alpha."
    )
    request = IntelligenceRequest(
        input_text="What is my current project?",
        conversation_id=kernel.conversation.create_conversation().conversation_id,
        request_id="intel-policy-conflict",
    )

    result = kernel.intelligence.process(request)

    assert result.ok
    assert "contradictory" in result.response_text.lower()
    assert "definitely Project Alpha" not in result.response_text
    assert result.metadata["response_policy"] == "trusted_reasoning_conclusion"


def test_capability_answer_cannot_be_created_by_model(kernel):
    kernel.start()
    kernel.intelligence._model = ScriptedModel(
        "Yes, I can send email whenever you ask."
    )
    request = IntelligenceRequest(
        input_text="Can you send an email for me?",
        conversation_id=kernel.conversation.create_conversation().conversation_id,
        request_id="intel-policy-capability",
    )

    result = kernel.intelligence.process(request)

    assert result.ok
    assert "cannot send email" in result.response_text.lower()
    assert "whenever you ask" not in result.response_text.lower()
    assert result.metadata["response_policy"] == "trusted_reasoning_conclusion"


def test_execution_answer_requires_trusted_agency_outcome(kernel):
    kernel.start()
    kernel.intelligence._model = ScriptedModel(
        "Yes, the email was sent successfully."
    )
    request = IntelligenceRequest(
        input_text="Did you send the email?",
        conversation_id=kernel.conversation.create_conversation().conversation_id,
        request_id="intel-policy-execution",
    )

    result = kernel.intelligence.process(request)

    assert result.ok
    assert "have not executed" in result.response_text.lower()
    assert "trusted agency outcome" in result.response_text.lower()
    assert result.metadata["response_policy"] == "trusted_reasoning_conclusion"
