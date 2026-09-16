from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.sandy.interfaces.cli import (
    DEFAULT_TEXT_INTERFACE_ID,
    InterfaceError,
    InteractionService,
    InterfaceService,
    TextInputAdapter,
    TextOutputAdapter,
)
from src.sandy.perception.text import PerceptionError, PerceptionOutput, PerceptionService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_default_interface_and_lifecycle(interface_service: InterfaceService):
    iface = interface_service.get_interface(DEFAULT_TEXT_INTERFACE_ID)
    assert iface is not None
    assert iface.interface_type == "text"
    assert iface.status == "active"
    listed = interface_service.list_interfaces()
    assert any(item.interface_id == DEFAULT_TEXT_INTERFACE_ID for item in listed)
    disabled = interface_service.disable_interface(DEFAULT_TEXT_INTERFACE_ID)
    assert disabled.status == "disabled"
    with pytest.raises(InterfaceError, match="not active"):
        interface_service.create_session(DEFAULT_TEXT_INTERFACE_ID)
    interface_service.enable_interface(DEFAULT_TEXT_INTERFACE_ID)
    session = interface_service.create_session(DEFAULT_TEXT_INTERFACE_ID)
    assert session.status == "active"
    paused = interface_service.pause_session(session.session_id)
    assert paused.status == "paused"
    resumed = interface_service.resume_session(session.session_id)
    assert resumed.status == "active"
    ended = interface_service.end_session(session.session_id)
    assert ended.status == "ended"
    with pytest.raises(InterfaceError, match="Illegal session transition"):
        interface_service.pause_session(session.session_id)


def test_input_validation_and_adapters(
    interface_service: InterfaceService,
    perception_service: PerceptionService,
):
    session = interface_service.create_session(DEFAULT_TEXT_INTERFACE_ID)
    adapter = TextInputAdapter()
    with pytest.raises(InterfaceError):
        adapter.receive("   ")
    with pytest.raises(InterfaceError):
        adapter.receive(123)
    text = adapter.receive("  hello  ")
    assert text == "hello"
    with pytest.raises(PerceptionError, match="usable text"):
        perception_service.normalize_text_input(
            interface_id=DEFAULT_TEXT_INTERFACE_ID,
            session_id=session.session_id,
            content=" \n\t ",
        )
    perception_input = perception_service.normalize_text_input(
        interface_id=DEFAULT_TEXT_INTERFACE_ID,
        session_id=session.session_id,
        content="hello",
        metadata={"channel": "test"},
    )
    assert perception_input.correlation_id
    assert perception_input.metadata["channel"] == "test"


def test_output_render_and_delivery(perception_service: PerceptionService):
    output = perception_service.create_output(
        interface_id=DEFAULT_TEXT_INTERFACE_ID,
        session_id="session-x",
        content="reply",
        correlation_id="corr-x",
    )
    assert output.status == "created"
    assert output.delivered_at is None
    rendered = TextOutputAdapter().render(output)
    updated = perception_service.mark_rendered(output.output_id, rendered)
    assert updated.status == "rendered"
    delivered = perception_service.mark_delivered(output.output_id)
    assert delivered.status == "delivered"
    assert delivered.delivered_at is not None


def test_handle_text_full_flow(interaction_service: InteractionService):
    result = interaction_service.handle_text(
        "Hello Sandy",
        create_session=True,
    )
    assert result.status == "responded"
    assert result.output is not None
    assert result.output.status == "delivered"
    assert result.rendered_text == "Mock response: Hello Sandy"
    assert result.conversation_id is not None
    events = [
        e.event_type
        for e in interaction_service.perception.get_events_by_correlation_id(
            result.correlation_id
        )
    ]
    assert "input_received" in events
    assert "input_normalized" in events
    assert "conversation_message_created" in events
    assert "response_created" in events
    assert "output_rendered" in events
    assert "output_delivered" in events


def test_empty_input_rejected(interaction_service: InteractionService):
    with pytest.raises(InterfaceError):
        interaction_service.handle_text("   ", create_session=True)


def test_conversation_integration(
    interaction_service: InteractionService,
    conversation_service,
):
    result = interaction_service.handle_text("Ping", create_session=True)
    history = conversation_service.get_history(result.conversation_id)
    assert len(history) == 2
    assert history[0].role == "user"
    assert history[0].content == "Ping"
    assert history[1].role == "assistant"


def test_isolation_no_memory_learning_agency(
    interaction_service: InteractionService,
    learning_service,
    agency_service,
    personality_service,
    state,
):
    before_personality = personality_service.get_personality().to_dict()
    before_memory_count = state.fetch_one("SELECT COUNT(*) FROM memories")
    result = interaction_service.handle_text(
        "I like blue. Maybe I should email John.",
        create_session=True,
    )
    assert result.status == "responded"
    assert agency_service.store.list_actions() == []
    assert learning_service.list_experiences() == []
    assert learning_service.list_learning_signals() == []
    after_personality = personality_service.get_personality().to_dict()
    assert before_personality == after_personality
    after_memory_count = state.fetch_one("SELECT COUNT(*) FROM memories")
    assert before_memory_count == after_memory_count
    # Presence remains conversation-scoped and unchanged by interface alone.
    assert personality_service.get_presence(result.conversation_id) is None


def test_context_includes_interface(
    interaction_service: InteractionService,
    context_service,
):
    result = interaction_service.handle_text("Context check", create_session=True)
    snapshot = context_service.build_context_snapshot(
        conversation_id=result.conversation_id,
        session_id=result.session_id,
    )
    assert snapshot.interface is not None
    assert snapshot.interaction_session is not None
    assert snapshot.perception_input is not None
    assert snapshot.interaction_metadata["session_id"] == result.session_id
    payload = snapshot.to_dict()
    assert "interface" in payload
    assert "interaction_session" in payload


def test_session_isolation(interaction_service: InteractionService):
    a = interaction_service.handle_text("A", create_session=True)
    b = interaction_service.handle_text("B", create_session=True)
    assert a.session_id != b.session_id
    assert a.conversation_id != b.conversation_id
    assert a.correlation_id != b.correlation_id
    a_inputs = interaction_service.perception.list_inputs(session_id=a.session_id)
    b_inputs = interaction_service.perception.list_inputs(session_id=b.session_id)
    assert all(item.session_id == a.session_id for item in a_inputs)
    assert all(item.session_id == b.session_id for item in b_inputs)


def test_disabled_interface_rejected(
    interface_service: InterfaceService,
    interaction_service: InteractionService,
):
    interface_service.create_interface(
        "interface-test",
        "Test",
        "test",
        status="active",
    )
    interface_service.disable_interface("interface-test")
    with pytest.raises(InterfaceError, match="not active"):
        interaction_service.handle_text(
            "hi",
            interface_id="interface-test",
            create_session=True,
        )


def test_explain_apis(interface_service: InterfaceService, interaction_service: InteractionService):
    result = interaction_service.handle_text("Explain me", create_session=True)
    explanation = interface_service.explain_session(result.session_id)
    assert explanation["session"]["session_id"] == result.session_id
    interaction = interaction_service.explain_interaction(result.correlation_id)
    assert interaction["correlation_id"] == result.correlation_id
    assert "chain_of_thought" not in interaction


def test_no_false_delivery_on_created_only(perception_service: PerceptionService):
    output = perception_service.create_output(
        interface_id=DEFAULT_TEXT_INTERFACE_ID,
        session_id="s1",
        content="x",
        correlation_id="c1",
    )
    assert output.status == "created"
    assert output.delivered_at is None
    loaded = perception_service.get_output(output.output_id)
    assert loaded is not None
    assert loaded.status != "delivered"


def test_restart_persistence(tmp_path: Path):
    data_dir = tmp_path / "iface-data"
    data_dir.mkdir()
    process_one = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
k.start()
result = k.interaction.handle_text("Persist hello", create_session=True)
open(Path({str(data_dir)!r}) / "ids.txt", "w").write(
    result.session_id + "\\n" + result.conversation_id + "\\n" + result.correlation_id
)
print("PROCESS_ONE_OK")
"""
    process_two = f"""
from pathlib import Path
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.kernel import create_kernel
from src.sandy.providers.models import MockModel

config = SandyConfig(data_dir=Path({str(data_dir)!r}))
k = create_kernel(config=config, model=MockModel())
k.start()
session_id, conversation_id, correlation_id = (
    Path({str(data_dir)!r}) / "ids.txt"
).read_text().splitlines()
assert k.interfaces.get_interface("interface-text") is not None
session = k.interfaces.get_session(session_id)
assert session is not None
assert session.conversation_id == conversation_id
history = k.conversation.get_history(conversation_id)
assert any(m.content == "Persist hello" for m in history)
events = k.perception.get_events_by_correlation_id(correlation_id)
assert events
print("PROCESS_TWO_OK")
"""
    env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT)}
    first = subprocess.run(
        [sys.executable, "-c", process_one],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert first.returncode == 0, first.stderr
    assert "PROCESS_ONE_OK" in first.stdout
    second = subprocess.run(
        [sys.executable, "-c", process_two],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert second.returncode == 0, second.stderr
    assert "PROCESS_TWO_OK" in second.stdout
