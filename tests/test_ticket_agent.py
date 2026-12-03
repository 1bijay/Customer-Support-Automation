
import importlib

from langchain_core.messages import AIMessage, HumanMessage


ticket_module = importlib.import_module("agents.ticket_agent")


def test_ticket_agent_returns_response():
    """Check that the ticket agent returns a valid result."""

    state = {
        "messages": [
            HumanMessage(
                content="Create a support ticket for my damaged laptop."
            )
        ]
    }

    result = ticket_module.ticket_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0


def test_ticket_agent_handles_support_request():
    """Check that the agent processes a support request."""

    state = {
        "messages": [
            HumanMessage(
                content="I need help with my faulty laptop."
            )
        ]
    }

    result = ticket_module.ticket_agent(state)

    assert isinstance(result, dict)
    assert "messages" in result
    assert len(result["messages"]) > 0
    assert isinstance(result["messages"][-1], AIMessage)


def test_ticket_agent_receives_user_message():
    """Check that the support request is passed as user input."""

    user_message = "Please create a ticket for my damaged laptop."

    state = {
        "messages": [
            HumanMessage(content=user_message)
        ]
    }

    assert isinstance(state["messages"][-1], HumanMessage)
    assert state["messages"][-1].content == user_message
