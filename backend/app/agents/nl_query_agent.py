import re

import structlog

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.nl_query import (
    ANSWER_SYSTEM_PROMPT,
    CODE_SYSTEM_PROMPT,
    build_answer_prompt,
    build_code_prompt,
)

logger = structlog.get_logger()

FENCE = re.compile(r"```(?:python)?[ \t]*\r?\n?(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    """Takes the code out of a markdown code block if the model used one."""
    text = (text or "").strip()
    match = FENCE.search(text)
    return (match.group(1) if match else text).strip()


def generate_code(question, columns, sample_rows, previous_code=None, previous_error=None) -> str:
    client = get_groq_client()
    logger.info("nl_query_generate_code_started")

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": CODE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_code_prompt(question, columns, sample_rows, previous_code, previous_error),
            },
        ],
        temperature=0.1,
        max_tokens=3000,
    )
    return extract_code(response.choices[0].message.content)


def explain_result(question: str, result: dict) -> str:
    client = get_groq_client()
    logger.info("nl_query_explain_started")

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
            {"role": "user", "content": build_answer_prompt(question, result)},
        ],
        temperature=0.2,
        max_tokens=2000,
    )
    return (response.choices[0].message.content or "").strip()
