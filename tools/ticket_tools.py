from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from typing import Annotated

from database.mysql import get_connection
from guardrails.tool_guard import prepare_ticket, validate_customer_id


@tool
def create_support_ticket(
    subject: str,
    description: str,
    priority: str = "Medium",
    customer_id: Annotated[int, InjectedState("customer_id")] = 0,
) -> dict:
    """
    Create a support ticket for the authenticated customer.

    The customer_id comes from trusted application state.
    The LLM cannot choose the customer ID.
    """

    customer_check = validate_customer_id(customer_id)
    if not customer_check.allowed:
        return {
            "success": False,
            "message": customer_check.message,
        }

    decision, fields = prepare_ticket(subject, description, priority)
    if not decision.allowed:
        return {
            "success": False,
            "message": decision.message,
        }

    connection = get_connection()
    cursor = connection.cursor()

    query = """
        INSERT INTO support_tickets
        (
            customer_id,
            subject,
            description,
            priority
        )
        VALUES (%s, %s, %s, %s)
    """

    cursor.execute(
        query,
        (
            customer_id,
            fields["subject"],
            fields["description"],
            fields["priority"],
        ),
    )

    connection.commit()

    ticket_id = cursor.lastrowid

    cursor.close()
    connection.close()

    return {
        "success": True,
        "ticket_id": ticket_id,
        "status": "Open",
        "priority": fields["priority"],
    }