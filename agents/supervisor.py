
from typing import Literal

from pydantic import BaseModel, Field
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from config import settings

llm = ChatGroq(
    model=settings.LLM_MODEL,
    temperature=settings.LLM_TEMPERATURE,
)


class RoutingDecision(BaseModel):
    destination: Literal["order", "rag", "refund", "ticket"] = Field(
        description="The agent that should handle the request"
    )
    reason: str = Field(
        description="Short explanation for why this agent was selected"
    )


structured_llm = llm.with_structured_output(RoutingDecision)


def supervisor(state):
    """Choose which specialized agent handles the latest user message."""

    latest_user_message = next(
        (
            message
            for message in reversed(state["messages"])
            if isinstance(message, HumanMessage)
        ),
        None,
    )

    if latest_user_message is None:
        return {
            "intent": "rag",
            "next_agent": "rag",
        }

    decision = structured_llm.invoke(
        [
            SystemMessage(
                content="""
You are the supervisor of an enterprise customer support system.

Choose exactly one destination for the customer's latest message.

- order: order status, tracking, delivery status, existing orders
- rag: company policies, FAQs, general knowledge, conversational
  follow-up questions
- refund: a specific refund request requiring an order eligibility check
- ticket: complaints, unresolved problems, or requests to create a ticket

Return the structured routing decision. Do not answer the customer.
"""
            ),
            HumanMessage(content=str(latest_user_message.content)),
        ]
    )

    return {
        "intent": decision.destination,
        "next_agent": decision.destination,
    }
