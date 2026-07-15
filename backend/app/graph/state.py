from typing import TypedDict


class AnalysisState(TypedDict):
    """
    Shared state passed between every node in the analysis graph.
    Each agent reads what it needs and writes its own results back in.
    """
    dataset_id: str
    row_count: int
    columns: list[dict]

    # Populated by Data Understanding Agent
    understanding_summary: str | None

    # Populated by Data Cleaning Agent
    cleaning_recommendations: list[str] | None

    # Error tracking -- if any node fails, we record it here instead of crashing the whole graph
    errors: list[str]