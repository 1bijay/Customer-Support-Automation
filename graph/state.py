from typing import Annotated

from typing_extensions import TypedDict

from langgraph.graph.message import add_messages


class SupportState(TypedDict):

    messages: Annotated[
        list,
        add_messages
    ]

    intent: str

    next_agent: str

    customer_id: int