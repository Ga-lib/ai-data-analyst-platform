from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    conversation_id: str | None = None


class AskSqlRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


Cell = str | int | float | bool | None


class SqlResult(BaseModel):
    columns: list[str]
    rows: list[dict[str, Cell]]
    truncated: bool


class SqlChart(BaseModel):
    type: str
    types: list[str]
    x: str
    y: list[str]


class AskSqlResponse(BaseModel):
    answered: bool
    sql: str | None
    explanation: str
    result: SqlResult | None
    chart: SqlChart | None
    error: str | None
