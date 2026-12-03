
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from graph.state import SupportState
from graph.router import route_from_supervisor

# Agents
from agents.supervisor import supervisor
from agents.order_agent import order_agent
from agents.knowledge_agent import knowledge_agent
from agents.refund_agent import refund_agent
from agents.ticket_agent import ticket_agent

# Tools
from tools.order_tools import get_order_status
from tools.knowledge_tools import search_company_knowledge
from tools.refund_tools import check_refund_eligibility
from tools.ticket_tools import create_support_ticket


# ==========================================
# 1. DEFINE TOOL LISTS
# ==========================================

order_tools = [
    get_order_status,
]

knowledge_tools = [
    search_company_knowledge,
]

refund_tools = [
    check_refund_eligibility,
    search_company_knowledge,
]

ticket_tools = [
    create_support_ticket,
]


# ==========================================
# 2. CREATE TOOL NODES
# ==========================================

order_tool_node = ToolNode(order_tools)

knowledge_tool_node = ToolNode(knowledge_tools)

refund_tool_node = ToolNode(refund_tools)

ticket_tool_node = ToolNode(ticket_tools)


# ==========================================
# 3. CREATE GRAPH
# ==========================================

graph = StateGraph(SupportState)


# ==========================================
# 4. REGISTER AGENT NODES
# ==========================================

graph.add_node("supervisor", supervisor)

graph.add_node("order_agent", order_agent)

graph.add_node("rag_agent", knowledge_agent)

graph.add_node("refund_agent", refund_agent)

graph.add_node("ticket_agent", ticket_agent)


# ==========================================
# 5. REGISTER TOOL NODES
# ==========================================

graph.add_node("order_tools", order_tool_node)

graph.add_node("knowledge_tools", knowledge_tool_node)

graph.add_node("refund_tools", refund_tool_node)

graph.add_node("ticket_tools", ticket_tool_node)


# ==========================================
# 6. START EDGE
# ==========================================

graph.add_edge(START, "supervisor")


# ==========================================
# 7. SUPERVISOR ROUTING
# ==========================================

graph.add_conditional_edges(
    "supervisor",
    route_from_supervisor,
    {
        "order": "order_agent",
        "rag": "rag_agent",
        "refund": "refund_agent",
        "ticket": "ticket_agent",
    },
)


# ==========================================
# 8. ORDER AGENT AND TOOLS
# ==========================================

graph.add_conditional_edges(
    "order_agent",
    tools_condition,
    {
        "tools": "order_tools",
        "__end__": END,
    },
)

graph.add_edge("order_tools", "order_agent")


# ==========================================
# 9. KNOWLEDGE AGENT AND TOOLS
# ==========================================

graph.add_conditional_edges(
    "rag_agent",
    tools_condition,
    {
        "tools": "knowledge_tools",
        "__end__": END,
    },
)

graph.add_edge("knowledge_tools", "rag_agent")


# ==========================================
# 10. REFUND AGENT AND TOOLS
# ==========================================

graph.add_conditional_edges(
    "refund_agent",
    tools_condition,
    {
        "tools": "refund_tools",
        "__end__": END,
    },
)

graph.add_edge("refund_tools", "refund_agent")


# ==========================================
# 11. TICKET AGENT AND TOOLS
# ==========================================

graph.add_conditional_edges(
    "ticket_agent",
    tools_condition,
    {
        "tools": "ticket_tools",
        "__end__": END,
    },
)

graph.add_edge("ticket_tools", "ticket_agent")


# ==========================================
# 12. COMPILE GRAPH
# ==========================================

app = graph.compile()
