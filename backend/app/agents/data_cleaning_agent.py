import json

import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.data_cleaning import SYSTEM_PROMPT, build_user_prompt

logger = structlog.get_logger()


def run_data_cleaning_agent(row_count: int, columns: list[dict]) -> list[str]:
    client = get_groq_client()
    user_prompt = build_user_prompt(row_count, columns)

    logger.info("data_cleaning_agent_started")

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=2000,
    )

    raw = response.choices[0].message.content.strip()

    # Strip markdown code fences if the model wraps its JSON in ```json ... ```
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        recommendations = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("data_cleaning_agent_json_parse_failed", raw_response=raw)
        recommendations = [raw]  # fallback: return raw text as a single item

    logger.info("data_cleaning_agent_completed", recommendation_count=len(recommendations))

    return recommendations