from tools.ticket_tools import (
    create_support_ticket,
)


result = create_support_ticket.invoke(
    {
        "customer_id": 1,
        "subject": "Damaged laptop",
        "description": (
            "Customer reported that the laptop "
            "arrived with physical damage."
        ),
        "priority": "High",
    }
)


print(result)