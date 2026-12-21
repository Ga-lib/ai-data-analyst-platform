from datetime import datetime, timezone

import structlog
from langgraph.graph import END, StateGraph

from app.agents.anomaly_agent import run_anomaly_agent
from app.agents.data_cleaning_agent import run_data_cleaning_agent
from app.agents.data_understanding_agent import run_data_understanding_agent
from app.agents.eda_agent import run_eda_agent
from app.agents.forecast_agent import run_forecast_agent
from app.agents.insights_agent import run_insights_agent
from app.agents.visualization_agent import run_visualization_agent
from app.graph.state import AnalysisState
from app.utils.anomaly_detection import detect_anomalies
from app.utils.data_profiling import load_dataframe
from app.utils.eda_stats import compute_eda_stats
from app.utils.forecasting import forecast_dataset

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


def anomaly_node(state: AnalysisState) -> AnalysisState:
    # Step 1: statistical detection (pure pandas). Keep it even if the AI step fails.
    try:
        df = load_dataframe(state["storage_path"], state["file_type"])
        state["anomalies"] = detect_anomalies(df, state["columns"])
    except Exception as e:
        logger.error("anomaly_detection_failed", error=str(e))
        state["errors"].append(f"Anomaly detection failed: {str(e)}")
        state["anomalies"] = None
        state["anomaly_summary"] = None
        return state

    # Step 2: ask the AI to explain what was flagged.
    try:
        state["anomaly_summary"] = run_anomaly_agent(state["anomalies"])
    except Exception as e:
        logger.error("anomaly_summary_failed", error=str(e))
        state["errors"].append(f"Anomaly Agent failed: {str(e)}")
        state["anomaly_summary"] = None
    return state


def forecast_node(state: AnalysisState) -> AnalysisState:
    # Step 1: statistical forecast (pure numpy/pandas). Keep it even if the AI step fails.
    try:
        df = load_dataframe(state["storage_path"], state["file_type"])
        state["forecast"] = forecast_dataset(df, state["columns"])
    except Exception as e:
        logger.error("forecast_failed", error=str(e))
        state["errors"].append(f"Forecast failed: {str(e)}")
        state["forecast"] = None
        state["forecast_summary"] = None
        return state

    # Data without dates is normal, not an error: nothing to explain.
    if not state["forecast"]["possible"]:
        state["forecast_summary"] = None
        return state

    # Step 2: ask the AI to explain the forecast.
    try:
        state["forecast_summary"] = run_forecast_agent(state["forecast"])
    except Exception as e:
        logger.error("forecast_summary_failed", error=str(e))
        state["errors"].append(f"Forecast Agent failed: {str(e)}")
        state["forecast_summary"] = None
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


def insights_node(state: AnalysisState) -> AnalysisState:
    try:
        state["insights"] = run_insights_agent(
            state["row_count"], state.get("eda_stats"), state.get("cleaning_recommendations"), state.get("anomalies")
        )
    except Exception as e:
        logger.error("insights_node_failed", error=str(e))
        state["errors"].append(f"Insights Agent failed: {str(e)}")
        state["insights"] = None
    return state


def with_log(agent_name: str, node_fn):
    """
    Wraps a graph node so every run records when it started, when it ended,
    how long it took, and whether it failed. This is the data behind the
    'agent execution timeline' feature.
    """

    def wrapper(state: AnalysisState) -> AnalysisState:
        started = datetime.now(timezone.utc)
        errors_before = len(state["errors"])
        state = node_fn(state)
        completed = datetime.now(timezone.utc)
        failed = len(state["errors"]) > errors_before
        state["agent_logs"].append({
            "agent_name": agent_name,
            "status": "failed" if failed else "completed",
            "started_at": started.isoformat(),
            "completed_at": completed.isoformat(),
            "duration_seconds": round((completed - started).total_seconds(), 2),
            "error_message": state["errors"][-1] if failed else None,
        })
        return state

    return wrapper


def build_analysis_graph():
    graph = StateGraph(AnalysisState)

    graph.add_node("understanding", with_log("data_understanding", understanding_node))
    graph.add_node("cleaning", with_log("data_cleaning", cleaning_node))
    graph.add_node("eda", with_log("eda", eda_node))
    graph.add_node("anomaly", with_log("anomaly_detection", anomaly_node))
    graph.add_node("forecasting", with_log("forecasting", forecast_node))
    graph.add_node("visualization", with_log("visualization", visualization_node))
    graph.add_node("business_insights", with_log("business_insights", insights_node))

    graph.set_entry_point("understanding")
    graph.add_edge("understanding", "cleaning")
    graph.add_edge("cleaning", "eda")
    graph.add_edge("eda", "anomaly")
    graph.add_edge("anomaly", "forecasting")
    graph.add_edge("forecasting", "visualization")
    graph.add_edge("visualization", "business_insights")
    graph.add_edge("business_insights", END)

    return graph.compile()


analysis_graph = build_analysis_graph()from datetime import datetime, timezone

import structlog
from langgraph.graph import END, StateGraph

from app.agents.anomaly_agent import run_anomaly_agent
from app.agents.data_cleaning_agent import run_data_cleaning_agent
from app.agents.data_understanding_agent import run_data_understanding_agent
from app.agents.eda_agent import run_eda_agent
from app.agents.insights_agent import run_insights_agent
from app.agents.visualization_agent import run_visualization_agent
from app.graph.state import AnalysisState
from app.utils.anomaly_detection import detect_anomalies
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


def anomaly_node(state: AnalysisState) -> AnalysisState:
    # Step 1: statistical detection (pure pandas). Keep it even if the AI step fails.
    try:
        df = load_dataframe(state["storage_path"], state["file_type"])
        state["anomalies"] = detect_anomalies(df, state["columns"])
    except Exception as e:
        logger.error("anomaly_detection_failed", error=str(e))
        state["errors"].append(f"Anomaly detection failed: {str(e)}")
        state["anomalies"] = None
        state["anomaly_summary"] = None
        return state

    # Step 2: ask the AI to explain what was flagged.
    try:
        state["anomaly_summary"] = run_anomaly_agent(state["anomalies"])
    except Exception as e:
        logger.error("anomaly_summary_failed", error=str(e))
        state["errors"].append(f"Anomaly Agent failed: {str(e)}")
        state["anomaly_summary"] = None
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


def insights_node(state: AnalysisState) -> AnalysisState:
    try:
        state["insights"] = run_insights_agent(
            state["row_count"], state.get("eda_stats"), state.get("cleaning_recommendations"), state.get("anomalies")
        )
    except Exception as e:
        logger.error("insights_node_failed", error=str(e))
        state["errors"].append(f"Insights Agent failed: {str(e)}")
        state["insights"] = None
    return state


def with_log(agent_name: str, node_fn):
    """
    Wraps a graph node so every run records when it started, when it ended,
    how long it took, and whether it failed. This is the data behind the
    'agent execution timeline' feature.
    """

    def wrapper(state: AnalysisState) -> AnalysisState:
        started = datetime.now(timezone.utc)
        errors_before = len(state["errors"])
        state = node_fn(state)
        completed = datetime.now(timezone.utc)
        failed = len(state["errors"]) > errors_before
        state["agent_logs"].append({
            "agent_name": agent_name,
            "status": "failed" if failed else "completed",
            "started_at": started.isoformat(),
            "completed_at": completed.isoformat(),
            "duration_seconds": round((completed - started).total_seconds(), 2),
            "error_message": state["errors"][-1] if failed else None,
        })
        return state

    return wrapper


def build_analysis_graph():
    graph = StateGraph(AnalysisState)

    graph.add_node("understanding", with_log("data_understanding", understanding_node))
    graph.add_node("cleaning", with_log("data_cleaning", cleaning_node))
    graph.add_node("eda", with_log("eda", eda_node))
    graph.add_node("anomaly", with_log("anomaly_detection", anomaly_node))
    graph.add_node("visualization", with_log("visualization", visualization_node))
    graph.add_node("business_insights", with_log("business_insights", insights_node))

    graph.set_entry_point("understanding")
    graph.add_edge("understanding", "cleaning")
    graph.add_edge("cleaning", "eda")
    graph.add_edge("eda", "anomaly")
    graph.add_edge("anomaly", "visualization")
    graph.add_edge("visualization", "business_insights")
    graph.add_edge("business_insights", END)

    return graph.compile()


analysis_graph = build_analysis_graph()
