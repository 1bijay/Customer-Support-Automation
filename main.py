from graph.workflow import app
from guardrails.input_guard import screen_input
from guardrails.output_guard import redact_sensitive, screen_output
from guardrails.rate_limit import allow_session

from memory.chat_service import (
    load_chat_history,
    save_user_message,
    save_assistant_message,
)


session_id = "customer-001"

# Temporary authenticated customer
customer_id = 2


while True:

    question = input("\nCustomer: ")

    if question.lower() == "exit":
        break

    decision = screen_input(question, customer_id=customer_id)
    if not decision.allowed:
        print(f"\nAssistant: {decision.message}")
        continue

    if not allow_session(session_id):
        print(
            "\nAssistant: Too many messages. "
            "Please wait a minute and try again."
        )
        continue

    question = redact_sensitive(question)

    # Save user message to Redis
    save_user_message(
        session_id,
        question,
    )

    # Load previous conversation
    history = load_chat_history(
        session_id
    )

    # Run LangGraph
    result = app.invoke(
        {
            "messages": history,
            "intent": "",
            "next_agent": "",
            "customer_id": customer_id,
        }
    )

    # Get latest assistant message
    assistant_message = result["messages"][-1]

    answer = screen_output(assistant_message.content)

    print(f"\nAssistant: {answer}")

    # Save assistant response to Redis
    save_assistant_message(
        session_id,
        answer,
    )