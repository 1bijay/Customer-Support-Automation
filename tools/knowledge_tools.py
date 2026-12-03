from langchain_core.tools import tool

from config import settings
from guardrails.output_guard import screen_output
from guardrails.tool_guard import prepare_knowledge_query
from rag.retriever import search_knowledge_base


@tool
def search_company_knowledge(query: str) -> str:
    """
    Search the uploaded company knowledge base documents in Qdrant.

    Call this tool ONLY when the question seems to ask about uploaded
    documents, company policies (refund, cancellation, delivery), products,
    or FAQs. Do NOT call this tool for greetings, casual conversation, or
    general questions unrelated to the uploaded documents.
    """

    decision, safe_query = prepare_knowledge_query(query)
    if not decision.allowed:
        return decision.message

    results = search_knowledge_base(
        query=safe_query,
        top_k=settings.RAG_TOP_K,
    )

    if not results:
        return "No relevant information was found in the uploaded documents."

    formatted_results = []

    for result in results:
        formatted_results.append(
            f"""
Source: {result["source"]}

Content:
{result["text"]}

Similarity Score:
{result["score"]}
"""
        )

    return screen_output("\n---\n".join(formatted_results))
