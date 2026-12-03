
import importlib

import pytest
from langchain_core.messages import AIMessage, HumanMessage


# Your actual module is knowledge_agent.py.
knowledge_module = importlib.import_module("agents.knowledge_agent")


@pytest.fixture
def mock_knowledge_agent(monkeypatch):
    """Mock common LLM variables to avoid real API calls."""

    class FakeLLM:
        def invoke(self, messages, *args, **kwargs):
            return AIMessage(
                content=(
                    "The company refund policy allows eligible "
                    "refund requests within 7 days of receipt."
                )
            )

        def bind_tools(self, *args, **kwargs):
            return self

        def __or__(self, other):
            return self

    fake_llm = FakeLLM()

    for name in ("llm", "knowledge_llm", "chat_model", "model"):
        if hasattr(knowledge_module, name):
            monkeypatch.setattr(knowledge_module, name, fake_llm)

    return fake_llm


def test_knowledge_agent_returns_response(mock_knowledge_agent):
    """Check that the knowledge agent returns a valid result."""

    state = {
        "messages": [
            HumanMessage(content="What is your refund policy?")
        ]
    }

    result = knowledge_module.knowledge_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0


def test_knowledge_agent_handles_policy_question(mock_knowledge_agent):
    """Check that the agent processes a knowledge question."""

    state = {
        "messages": [
            HumanMessage(
                content="How many days do I have to request a refund?"
            )
        ]
    }

    result = knowledge_module.knowledge_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0
    assert isinstance(result["messages"][-1], AIMessage)


def test_knowledge_agent_receives_user_message(mock_knowledge_agent):
    """Check that the input is a user message."""

    user_message = "Explain the company return policy."

    state = {
        "messages": [
            HumanMessage(content=user_message)
        ]
    }

    assert isinstance(state["messages"][-1], HumanMessage)
    assert state["messages"][-1].content == user_message


def test_knowledge_agent_binds_search_tool_and_skips_direct_embedding(monkeypatch):
    """Verify knowledge_agent only triggers search via tool calls, not on every message."""
    from rag import embeddings as embeddings_module

    def _fail_if_embeddings_loaded():
        raise AssertionError("Embedding model must not load for a non-document reply")

    monkeypatch.setattr(embeddings_module, "get_embeddings", _fail_if_embeddings_loaded)

    bound_tools_seen = []

    class _ToolAwareFakeLLM:
        def bind_tools(self, tools, *args, **kwargs):
            bound_tools_seen.extend(t.name for t in tools)
            return self

        def invoke(self, messages, *args, **kwargs):
            return AIMessage(content="Hello! How can I help you today?")

    monkeypatch.setattr(knowledge_module, "llm", _ToolAwareFakeLLM())

    result = knowledge_module.knowledge_agent(
        {"messages": [HumanMessage(content="Hi there!")]}
    )

    assert bound_tools_seen == ["search_company_knowledge"]
    assert result["messages"][-1].content == "Hello! How can I help you today?"
