import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.anomaly import SYSTEM_PROMPT, build_user_prompt

logger = structlog.get_logger()


def run_anomaly_agent(anomalies: dict) -> str:
    client = get_groq_client()

    logger.info("anomaly_agent_started", flagged=anomalies.get("total_flagged"))

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(anomalies)},
        ],
        temperature=0.2,
        max_tokens=2000,
    )

    return (response.choices[0].message.content or "").strip()
