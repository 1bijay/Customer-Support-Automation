
from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from database.mysql import get_connection
from guardrails.output_guard import sanitize_payload
from guardrails.tool_guard import normalize_order_id, validate_customer_id


def lookup_order_for_customer(order_id: str, customer_id: int) -> dict:
    """Look up an order only if it belongs to the specified customer."""

    normalized_order_id = normalize_order_id(order_id)
    if normalized_order_id is None:
        return {
            "status": "not_found",
            "message": "Order IDs look like ORD1001.",
        }

    customer_check = validate_customer_id(customer_id)
    if not customer_check.allowed:
        return {
            "status": "not_found",
            "message": customer_check.message,
        }

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT order_id, product, amount, status,
                   order_date, delivery_date
            FROM orders
            WHERE order_id = %s AND customer_id = %s
            """,
            (normalized_order_id, customer_id),
        )

        order = cursor.fetchone()

        if order is None:
            return {
                "status": "not_found",
                "message": "Order not found under this customer's account.",
            }

        return sanitize_payload({
            "status": "found",
            "order": order,
        })

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            try:
                if connection.is_connected():
                    connection.close()
            except Exception:
                pass


@tool
def check_refund_eligibility(
    order_id: str,
    customer_id: Annotated[int, InjectedState("customer_id")],
) -> dict:
    """Check order ownership and retrieve order information.
    This tool does not approve or issue refunds."""

    try:
        return lookup_order_for_customer(order_id, customer_id)
    except Exception:
        return {
            "status": "error",
            "message": "The order lookup could not be completed.",
        }
