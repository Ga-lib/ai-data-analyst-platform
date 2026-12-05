import pandas as pd
import structlog

from app.utils.chart_specs import build_chart_specs

logger = structlog.get_logger()


def run_visualization_agent(df: pd.DataFrame, columns: list[dict], correlations: list[dict]) -> list[dict]:
    """Returns a list of chart specifications built from the dataset."""
    logger.info("visualization_agent_started")
    charts = build_chart_specs(df, columns, correlations)
    logger.info("visualization_agent_completed", chart_count=len(charts))
    return charts
