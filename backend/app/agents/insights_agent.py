import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.insights import SYSTEM_PROMPT, build_user_prompt
from app.utils.llm_json import parse_json_array

logger = structlog.get_logger()

VALID_CATEGORIES = {"business", "eda", "cleaning", "anomaly"}
VALID_SEVERITIES = {"info", "warning", "critical"}


def run_insights_agent(row_count: int, eda_stats: dict | None, cleaning_notes: list[str] | None, anomalies: dict | None = None) -> list[dict]:
    client = get_groq_client()

    logger.info("insights_agent_started")

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(row_count, eda_stats, cleaning_notes, anomalies)},
        ],
        temperature=0.3,
        max_tokens=3000,
    )

    items = parse_json_array(response.choices[0].message.content)
    if items is None:
        raise ValueError("Insights Agent did not return a valid JSON array.")

    insights = []
    for item in items:
        if not isinstance(item, dict):
            continue
        category = item.get("category", "business")
        severity = item.get("severity", "info")
        insights.append({
            "category": category if category in VALID_CATEGORIES else "business",
            "title": str(item.get("title", "Insight"))[:120],
            "description": str(item.get("description", "")),
            "severity": severity if severity in VALID_SEVERITIES else "info",
        })

    logger.info("insights_agent_completed", insight_count=len(insights))
    return insights
