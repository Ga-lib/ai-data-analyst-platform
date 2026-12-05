import structlog
from langgraph.graph import END, StateGraph

from app.agents.data_cleaning_agent import run_data_cleaning_agent
from app.agents.data_understanding_agent import run_data_understanding_agent
from app.agents.eda_agent import run_eda_agent
from app.agents.visualization_agent import run_visualization_agent
from app.graph.state import AnalysisState
from app.utils.data_profiling import load_dataframe
from app.utils.eda_stats import compute_eda_stats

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


def eda_node(state: AnalysisState) -> AnalysisState:
    # Step 1: compute the statistics (pure pandas). Keep them even if the AI step fails.
    try:
        df = load_dataframe(state["storage_path"], state["file_type"])
        state["eda_stats"] = compute_eda_stats(df, state["columns"])
    except Exception as e:
        logger.error("eda_stats_failed", error=str(e))
        state["errors"].append(f"EDA statistics failed: {str(e)}")
        state["eda_stats"] = None
        state["eda_summary"] = None
        return state

    # Step 2: ask the AI to explain the numbers.
    try:
        state["eda_summary"] = run_eda_agent(state["eda_stats"])
    except Exception as e:
        logger.error("eda_summary_failed", error=str(e))
        state["errors"].append(f"EDA Agent failed: {str(e)}")
        state["eda_summary"] = None
    return state


def visualization_node(state: AnalysisState) -> AnalysisState:
    try:
        df = load_dataframe(state["storage_path"], state["file_type"])
        correlations = (state.get("eda_stats") or {}).get("correlations", [])
        state["charts"] = run_visualization_agent(df, state["columns"], correlations)
    except Exception as e:
        logger.error("visualization_node_failed", error=str(e))
        state["errors"].append(f"Visualization Agent failed: {str(e)}")
        state["charts"] = None
    return state


def build_analysis_graph():
    graph = StateGraph(AnalysisState)

    graph.add_node("understanding", understanding_node)
    graph.add_node("cleaning", cleaning_node)
    graph.add_node("eda", eda_node)
    graph.add_node("visualization", visualization_node)

    graph.set_entry_point("understanding")
    graph.add_edge("understanding", "cleaning")
    graph.add_edge("cleaning", "eda")
    graph.add_edge("eda", "visualization")
    graph.add_edge("visualization", END)

    return graph.compile()


analysis_graph = build_analysis_graph()