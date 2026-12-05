import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.eda import SYSTEM_PROMPT, build_user_prompt

logger = structlog.get_logger()


def run_eda_agent(stats: dict) -> str:
    client = get_groq_client()
    user_prompt = build_user_prompt(stats)

    logger.info("eda_agent_started")

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=2000,
    )

    result = response.choices[0].message.content

    logger.info("eda_agent_completed")

    return result