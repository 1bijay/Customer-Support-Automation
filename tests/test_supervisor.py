
import importlib

from langchain_core.messages import HumanMessage
import pytest


# Import the supervisor module directly.
supervisor_module = importlib.import_module("agents.supervisor")


@pytest.mark.parametrize(
    "user_message, expected_destination",
    [
        ("Where is my order ORD1001?", "order"),
        ("Explain the company return policy.", "rag"),
        ("I want to request a refund.", "refund"),
        ("Create a support ticket for my damaged laptop.", "ticket"),
    ],
)
def test_supervisor_routing(
    monkeypatch,
    user_message,
    expected_destination,
):
    # Fake the structured LLM response so no real API call is made.
    class FakeRoutingDecision:
        def __init__(self, destination):
            self.destination = destination
            self.reason = "Mocked decision for testing"

    class FakeStructuredLLM:
        def invoke(self, messages):
            return FakeRoutingDecision(expected_destination)

    monkeypatch.setattr(
        supervisor_module,
        "structured_llm",
        FakeStructuredLLM(),
    )

    # Run the supervisor with a simulated user message.
    state = {
        "messages": [
            HumanMessage(content=user_message)
        ]
    }

    result = supervisor_module.supervisor(state)

    # Verify that the supervisor selected the expected agent.
    assert result["intent"] == expected_destination
    assert result["next_agent"] == expected_destination


def test_supervisor_without_user_message():
    # If there is no HumanMessage, the supervisor should use
    # its default RAG route.
    state = {"messages": []}

    result = supervisor_module.supervisor(state)

    assert result["intent"] == "rag"
    assert result["next_agent"] == "rag"
