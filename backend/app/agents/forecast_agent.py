import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.forecast import SYSTEM_PROMPT, build_user_prompt

logger = structlog.get_logger()


def _condense(forecast_result: dict) -> list[dict]:
    """Only the numbers the AI needs to explain; the full series stays out of the prompt."""
    condensed = []
    for f in forecast_result["forecasts"]:
        points = f["forecast"]
        condensed.append({
            "column": f["column"],
            "measure": "total per period" if f["aggregation"] == "sum" else "average per period",
            "time_step": f["frequency"],
            "periods_ahead": len(points),
            "last_actual": f["history"][-1]["value"],
            "forecast_first": points[0]["value"],
            "forecast_last": points[-1]["value"],
            "range_last": [points[-1]["lower"], points[-1]["upper"]],
            "expected_change_percent": f["change_percent"],
            "direction": f["direction"],
            "backtest_error_percent": f["backtest_error_percent"],
            "history_points": f["history_points"],
        })
    return condensed


def run_forecast_agent(forecast_result: dict) -> str:
    client = get_groq_client()

    logger.info("forecast_agent_started", targets=len(forecast_result["forecasts"]))

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(_condense(forecast_result))},
        ],
        temperature=0.2,
        max_tokens=2000,
    )

    return (response.choices[0].message.content or "").strip()
