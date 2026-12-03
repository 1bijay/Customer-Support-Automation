from graph.state import SupportState


def route_from_supervisor(state: SupportState):
    return state["next_agent"]