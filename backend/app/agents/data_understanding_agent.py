import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.data_understanding import SYSTEM_PROMPT, build_user_prompt

logger = structlog.get_logger()


def run_data_understanding_agent(row_count: int, columns: list[dict]) -> str:
    """
    Takes a dataset's profile and returns an AI-generated summary.
    Raises on API failure -- caller decides how to handle it.
    """
    client = get_groq_client()
    user_prompt = build_user_prompt(row_count, columns)

    logger.info("data_understanding_agent_started", row_count=row_count, column_count=len(columns))

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=2000,
    )

    summary = response.choices[0].message.content

    logger.info("data_understanding_agent_completed")

    return summary