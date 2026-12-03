
from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from database.mysql import get_connection
from guardrails.output_guard import sanitize_payload
from guardrails.tool_guard import normalize_order_id, validate_customer_id


@tool
def get_order_status(
    order_id: str,
    customer_id: Annotated[int, InjectedState("customer_id")],
) -> dict:
    """
    Get the status of an order belonging to the current customer.
    Use this tool to check order status and delivery information.
    The customer ID is supplied by application state, not by the LLM.
    """

    normalized_order_id = normalize_order_id(order_id)
    if normalized_order_id is None:
        return {
            "found": False,
            "message": "Order IDs look like ORD1001.",
        }

    customer_check = validate_customer_id(customer_id)
    if not customer_check.allowed:
        return {
            "found": False,
            "message": customer_check.message,
        }

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                order_id,
                product,
                amount,
                status,
                order_date,
                delivery_date
            FROM orders
            WHERE order_id = %s
              AND customer_id = %s
        """

        cursor.execute(query, (normalized_order_id, customer_id))
        order = cursor.fetchone()

        if not order:
            return {
                "found": False,
                "message": (
                    "Order not found for this customer. "
                    "Check the order ID or contact support."
                ),
            }

        return sanitize_payload({
            "found": True,
            "order": order,
        })

    except Exception:
        return {
            "found": False,
            "message": "Unable to retrieve order information right now.",
        }

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None and connection.is_connected():
            connection.close()
