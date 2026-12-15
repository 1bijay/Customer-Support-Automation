from fastapi import APIRouter, HTTPException

from database.mysql import get_connection
from guardrails.output_guard import json_ready, sanitize_payload
from guardrails.tool_guard import validate_customer_id

router = APIRouter(prefix="/api/v1/customer", tags=["Customer"])


@router.get("/{customer_id}/orders")
def get_customer_orders(customer_id: int):
    """Fetch orders for a customer from MySQL."""
    decision = validate_customer_id(customer_id)
    if not decision.allowed:
        raise HTTPException(status_code=400, detail=decision.message)

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT order_id, status, total_amount, created_at "
            "FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20",
            (customer_id,),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return {"orders": sanitize_payload(json_ready(rows))}
    except Exception as exc:
        print(f"Orders fetch error: {exc}")
        raise HTTPException(status_code=500, detail="Could not load orders.") from exc


@router.get("/{customer_id}/tickets")
def get_customer_tickets(customer_id: int):
    """Fetch support tickets for a customer from MySQL."""
    decision = validate_customer_id(customer_id)
    if not decision.allowed:
        raise HTTPException(status_code=400, detail=decision.message)

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT ticket_id, issue_summary, priority, status, created_at "
            "FROM support_tickets WHERE customer_id = %s ORDER BY created_at DESC LIMIT 20",
            (customer_id,),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return {"tickets": sanitize_payload(json_ready(rows))}
    except Exception as exc:
        print(f"Tickets fetch error: {exc}")
        raise HTTPException(status_code=500, detail="Could not load tickets.") from exc
