from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Analysis(BaseModel):
    """
    One document per analysis run, stored in the 'analyses' Firestore collection.
    Agent logs and insights are embedded because they are small, always read
    together with the run, and never queried on their own.
    """

    dataset_id: str
    user_id: str
    status: str  # completed | completed_with_errors
    agent_logs: list[dict] = []
    insights: list[dict] = []
    charts: list[dict] = []
    understanding_summary: str | None = None
    cleaning_recommendations: list[str] | None = None
    eda_stats_json: str | None = None  # stored as JSON text: category names can be odd Firestore keys
    eda_summary: str | None = None
    anomalies_json: str | None = None  # JSON text, same reason as eda_stats_json
    anomaly_summary: str | None = None
    forecast_json: str | None = None  # JSON text, same reason as eda_stats_json
    forecast_summary: str | None = None
    errors: list[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None

    def to_firestore_dict(self) -> dict:
        return self.model_dump()
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Analysis(BaseModel):
    """
    One document per analysis run, stored in the 'analyses' Firestore collection.
    Agent logs and insights are embedded because they are small, always read
    together with the run, and never queried on their own.
    """

    dataset_id: str
    user_id: str
    status: str  # completed | completed_with_errors
    agent_logs: list[dict] = []
    insights: list[dict] = []
    charts: list[dict] = []
    understanding_summary: str | None = None
    cleaning_recommendations: list[str] | None = None
    eda_stats_json: str | None = None  # stored as JSON text: category names can be odd Firestore keys
    eda_summary: str | None = None
    anomalies_json: str | None = None  # JSON text, same reason as eda_stats_json
    anomaly_summary: str | None = None
    errors: list[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None

    def to_firestore_dict(self) -> dict:
        return self.model_dump()
