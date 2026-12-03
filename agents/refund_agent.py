
import re

from langchain_groq import ChatGroq
from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
)

from config import settings
from tools.refund_tools import lookup_order_for_customer
from rag.retriever import search_knowledge_base

llm = ChatGroq(
    model=settings.LLM_MODEL,
    temperature=settings.LLM_TEMPERATURE,
)


def extract_order_id(message: str) -> str | None:
    """
    Extract order IDs such as ORD1001 or ORD-1001.
    Avoid matching the ordinary word ORDER.
    """
    match = re.search(
        r"\bORD[- ]?\d+\b",
        message,
        flags=re.IGNORECASE,
    )

    if not match:
        return None

    # Normalize ORD-1001 or ORD 1001 to ORD1001.
    return re.sub(r"[- ]", "", match.group(0)).upper()


def refund_agent(state):
    print("\n### REFUND AGENT RUNNING ###")

    # Find the latest customer message.
    user_message = next(
        (
            message
            for message in reversed(state.get("messages", []))
            if isinstance(message, HumanMessage)
        ),
        None,
    )

    if user_message is None:
        return {
            "messages": [
                AIMessage(
                    content="Please provide your refund request."
                )
            ]
        }

    user_text = str(user_message.content)

    # STEP 1: Extract the order ID.
    order_id = extract_order_id(user_text)

    if order_id is None:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "Please provide a valid order ID, such as "
                        "ORD1001, so I can check your order."
                    )
                )
            ]
        }

    customer_id = state.get("customer_id")

    if customer_id is None:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "I couldn't verify your customer account. "
                        "Please sign in or contact customer support."
                    )
                )
            ]
        }

    # STEP 2: Verify order existence and customer ownership.
    try:
        lookup = lookup_order_for_customer(
            order_id=order_id,
            customer_id=customer_id,
        )
    except Exception as error:
        print(f"Refund database lookup failed: {error}")

        return {
            "messages": [
                AIMessage(
                    content=(
                        "I couldn't verify your order right now. "
                        "Please try again later. No refund decision "
                        "has been made."
                    )
                )
            ]
        }

    status = lookup.get("status")
    print(f"Refund ownership check: {status}")

    if status != "found":
        return {
            "messages": [
                AIMessage(
                    content=(
                        f"I couldn't verify order {order_id} "
                        "under your account. Please check the order "
                        "ID or contact customer support."
                    )
                )
            ]
        }

    order = lookup.get("order")

    if not order:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "Your order lookup returned incomplete "
                        "information. Please try again later."
                    )
                )
            ]
        }

    # STEP 3: Retrieve the official refund policy.
    try:
        policy_results = search_knowledge_base(
            query=(
                "Official refund eligibility requirements, "
                "refund request deadline after receiving a product, "
                "product condition, original packaging, damaged items, "
                "and refund processing time."
            ),
            top_k=3,
        )
    except Exception as error:
        print(f"Refund policy retrieval failed: {error}")
        policy_results = []

    if not policy_results:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "Your order was verified, but I couldn't "
                        "retrieve the official refund policy. "
                        "Please try again later. No refund decision "
                        "has been made."
                    )
                )
            ]
        }

    policy_context = "\n\n".join(
        (
            f"Source: {item.get('source', 'Unknown')}\n"
            f"Content: {item.get('text', '')}"
        )
        for item in policy_results
    )

    # STEP 4: Explain the policy without inventing missing facts.
    system_message = SystemMessage(
        content=f"""
You are the ShopEase Refund Agent.

The database has verified that the requested order belongs
to the current customer.

VERIFIED ORDER INFORMATION:
{order}

RETRIEVED OFFICIAL REFUND POLICY:
{policy_context}

Instructions:
1. Use the retrieved policy as the source of truth.
2. Explain the requirements clearly and politely.
3. Do not invent policy rules or deadlines.
4. Do not assume the order date is the date the customer received
   the product.
5. If the receipt date, product condition, or packaging condition
   is unknown and relevant, ask the customer or explain what
   needs to be verified.
6. Never claim that a refund has been approved, processed, or paid.
7. Do not reveal internal customer IDs or private information.
8. If eligibility cannot be determined from the available evidence,
   clearly explain what information is missing.
"""
    )

    try:
        response = llm.invoke(
            [
                system_message,
                HumanMessage(content=user_text),
            ]
        )

        return {
            "messages": [
                AIMessage(content=str(response.content))
            ]
        }

    except Exception as error:
        print(f"Refund LLM error: {error}")

        return {
            "messages": [
                AIMessage(
                    content=(
                        "Your order was verified, but I couldn't "
                        "complete the refund policy assessment right "
                        "now. Please try again later. No refund decision "
                        "has been made."
                    )
                )
            ]
        }
