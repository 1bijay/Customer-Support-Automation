from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_groq import ChatGroq

from config import settings
from rag.index_documents import list_documents
from tools.knowledge_tools import search_company_knowledge

llm = ChatGroq(
    model=settings.LLM_MODEL,
    temperature=settings.LLM_TEMPERATURE,
)


def _available_document_names() -> list[str]:
    try:
        docs = list_documents()
        return [doc["filename"] for doc in docs]
    except Exception:
        return []


def knowledge_agent(state):
    messages = state.get("messages", [])

    latest_user_message = next(
        (
            message
            for message in reversed(messages)
            if isinstance(message, HumanMessage)
        ),
        None,
    )

    if latest_user_message is None:
        return {
            "messages": [
                AIMessage(content="Please provide a question.")
            ]
        }

    doc_names = _available_document_names()
    docs_summary = (
        ", ".join(doc_names)
        if doc_names
        else "No documents uploaded yet."
    )

    system_prompt = f"""
You are the ShopEase AI customer support assistant.

Available uploaded knowledge base documents: {docs_summary}

Rules:
1. If the customer's question seems to be about the uploaded documents, company policies, delivery, cancellations, refunds, products, or FAQs, call `search_company_knowledge` and answer from the Qdrant results.
2. If the customer's message is a greeting, small talk, a follow-up about previous conversation messages, or a general question unrelated to the uploaded documents, do NOT call `search_company_knowledge` — reply directly on your own.
3. Never invent company policies if `search_company_knowledge` returns no relevant information; explain what is missing clearly and politely.
4. Keep responses concise, accurate, and helpful.
"""

    recent_messages = [
        message
        for message in messages[-12:]
        if isinstance(message, (HumanMessage, AIMessage, ToolMessage))
    ]

    llm_with_tools = llm.bind_tools([search_company_knowledge])
    response = llm_with_tools.invoke(
        [
            SystemMessage(content=system_prompt),
            *recent_messages,
        ]
    )

    if not isinstance(response, AIMessage):
        response = AIMessage(content=str(response))

    return {"messages": [response]}
