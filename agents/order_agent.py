from langchain_groq import ChatGroq

from config import settings
from tools.order_tools import get_order_status


llm = ChatGroq(
    model=settings.LLM_MODEL,
    temperature=settings.LLM_TEMPERATURE,
)


tools = [
    get_order_status
]


llm_with_tools = llm.bind_tools(tools)


def order_agent(state):

    response = llm_with_tools.invoke(
        state["messages"]
    )

    return {
        "messages": [response]
    }