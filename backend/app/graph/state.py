from typing import TypedDict


class AnalysisState(TypedDict):
    dataset_id: str
    row_count: int
    columns: list[dict]
    storage_path: str
    file_type: str

    understanding_summary: str | None
    cleaning_recommendations: list[str] | None
    eda_stats: dict | None
    eda_summary: str | None
    anomalies: dict | None
    anomaly_summary: str | None
    forecast: dict | None
    forecast_summary: str | None
    charts: list[dict] | None
    insights: list[dict] | None
    agent_logs: list[dict]

    errors: list[str]from typing import TypedDict


class AnalysisState(TypedDict):
    dataset_id: str
    row_count: int
    columns: list[dict]
    storage_path: str
    file_type: str

    understanding_summary: str | None
    cleaning_recommendations: list[str] | None
    eda_stats: dict | None
    eda_summary: str | None
    anomalies: dict | None
    anomaly_summary: str | None
    charts: list[dict] | None
    insights: list[dict] | None
    agent_logs: list[dict]

    errors: list[str]
