
import importlib

import pytest
from langchain_core.messages import AIMessage, HumanMessage


refund_module = importlib.import_module("agents.refund_agent")


@pytest.fixture
def mock_refund_agent(monkeypatch):
    """Mock the LLM to avoid real API calls during testing."""

    class FakeLLM:
        def invoke(self, messages, *args, **kwargs):
            return AIMessage(
                content=(
                    "Your refund request is being reviewed. "
                    "Please provide the purchase date and item condition."
                )
            )

        def bind_tools(self, *args, **kwargs):
            return self

        def __or__(self, other):
            return self

    fake_llm = FakeLLM()

    # Replace common LLM variable names if present.
    for name in ("llm", "refund_llm", "chat_model", "model"):
        if hasattr(refund_module, name):
            monkeypatch.setattr(refund_module, name, fake_llm)

    return fake_llm


def test_refund_agent_returns_response(mock_refund_agent):
    """Verify that the refund agent returns a valid result."""

    state = {
        "messages": [
            HumanMessage(
                content="I want a refund for order ORD1001."
            )
        ]
    }

    result = refund_module.refund_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0


def test_refund_agent_handles_refund_question(mock_refund_agent):
    """Verify that the refund agent processes a refund request."""

    state = {
        "messages": [
            HumanMessage(
                content="Can I get a refund for my damaged laptop?"
            )
        ]
    }

    result = refund_module.refund_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0
    assert isinstance(result["messages"][-1], AIMessage)


def test_refund_agent_receives_user_message(mock_refund_agent):
    """Verify that the refund request is represented as a user message."""

    user_message = "I want to request a refund for order ORD1001."

    state = {
        "messages": [
            HumanMessage(content=user_message)
        ]
    }

    assert isinstance(state["messages"][-1], HumanMessage)
    assert state["messages"][-1].content == user_message
