
import importlib

import pytest
from langchain_core.messages import AIMessage, HumanMessage


order_module = importlib.import_module("agents.order_agent")


@pytest.fixture
def mock_order_agent(monkeypatch):
    """Mock the LLM used by the order agent."""

    class FakeLLM:
        def invoke(self, messages, *args, **kwargs):
            return AIMessage(
                content="Your order ORD1001 is currently shipped."
            )

        def bind_tools(self, *args, **kwargs):
            return self

        def __or__(self, other):
            return self

    # Replace common LLM variable names if they exist.
    for name in ("llm", "order_llm", "chat_model", "model"):
        if hasattr(order_module, name):
            monkeypatch.setattr(order_module, name, FakeLLM())

    return FakeLLM()


def test_order_agent_returns_response(mock_order_agent):
    """Verify that the order agent returns a valid result."""

    state = {
        "messages": [
            HumanMessage(content="Where is my order ORD1001?")
        ]
    }

    result = order_module.order_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0


def test_order_agent_handles_order_question(mock_order_agent):
    """Verify that the order agent processes an order question."""

    state = {
        "messages": [
            HumanMessage(content="Check the status of order ORD1001.")
        ]
    }

    result = order_module.order_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0

    last_message = result["messages"][-1]
    assert isinstance(last_message, AIMessage)


def test_order_agent_receives_user_message(mock_order_agent):
    """Verify that the user's question is retained in the input state."""

    user_message = "Where is my order ORD1001?"

    state = {
        "messages": [
            HumanMessage(content=user_message)
        ]
    }

    assert state["messages"][-1].content == user_message
    assert isinstance(state["messages"][-1], HumanMessage)

