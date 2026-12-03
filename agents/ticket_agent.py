from langchain_groq import ChatGroq

from config import settings
from tools.ticket_tools import (
    create_support_ticket,
)


llm = ChatGroq(
    model=settings.LLM_MODEL,
    temperature=settings.LLM_TEMPERATURE,
)


tools = [
    create_support_ticket
]


llm_with_tools = llm.bind_tools(
    tools
)


def ticket_agent(state):

    response = llm_with_tools.invoke(
        state["messages"]
    )

    return {
        "messages": [response]
    }