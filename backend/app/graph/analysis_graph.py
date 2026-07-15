import structlog
from langgraph.graph import END, StateGraph

from app.agents.data_cleaning_agent import run_data_cleaning_agent
from app.agents.data_understanding_agent import run_data_understanding_agent
from app.graph.state import AnalysisState

logger = structlog.get_logger()


def understanding_node(state: AnalysisState) -> AnalysisState:
    try:
        summary = run_data_understanding_agent(state["row_count"], state["columns"])
        state["understanding_summary"] = summary
    except Exception as e:
        logger.error("understanding_node_failed", error=str(e))
        state["errors"].append(f"Data Understanding Agent failed: {str(e)}")
        state["understanding_summary"] = None
    return state


def cleaning_node(state: AnalysisState) -> AnalysisState:
    try:
        recommendations = run_data_cleaning_agent(state["row_count"], state["columns"])
        state["cleaning_recommendations"] = recommendations
    except Exception as e:
        logger.error("cleaning_node_failed", error=str(e))
        state["errors"].append(f"Data Cleaning Agent failed: {str(e)}")
        state["cleaning_recommendations"] = None
    return state


def build_analysis_graph():
    graph = StateGraph(AnalysisState)

    graph.add_node("understanding", understanding_node)
    graph.add_node("cleaning", cleaning_node)

    graph.set_entry_point("understanding")
    graph.add_edge("understanding", "cleaning")
    graph.add_edge("cleaning", END)

    return graph.compile()


# Compiled once at import time, reused across requests
analysis_graph = build_analysis_graph()