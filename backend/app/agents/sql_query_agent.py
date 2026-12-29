"""
Answers a question with SQL: write the query, check it, run it, explain it.

The model says what the query calculates. The numbers in the explanation are
written by code, because the model sometimes misread a correct result.
"""
import json
import re

import pandas as pd
import structlog
from groq import RateLimitError

from app.core.llm import GROQ_MODEL, get_groq_client
from app.prompts.sql_query import CANNOT_ANSWER, SQL_SYSTEM_PROMPT, build_sql_prompt
from app.utils.sql_chart import choose_chart, describe_result
from app.utils.sql_guard import UnsafeQueryError
from app.utils.sql_sandbox import SqlRunError, SqlSandbox, sql_sandbox

logger = structlog.get_logger()

MAX_ATTEMPTS = 2
SAMPLE_ROWS = 3
FENCE = re.compile(r"```(?:sql|sqlite)?[ \t]*\r?\n?(.*?)```", re.DOTALL | re.IGNORECASE)


class AiServiceError(RuntimeError):
    """The language model could not be reached."""


def read_reply(text: str | None) -> tuple[str, str]:
    """Returns (sql, what the query calculates)."""
    text = (text or "").strip()
    match = FENCE.search(text)
    if not match:
        return text, ""
    return match.group(1).strip(), " ".join(text[: match.start()].split())[:300]


def generate_sql(question, schema, sample_rows, previous_sql=None, previous_error=None) -> tuple[str, str]:
    response = get_groq_client().chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SQL_SYSTEM_PROMPT},
            {"role": "user", "content": build_sql_prompt(question, schema, sample_rows, previous_sql, previous_error)},
        ],
        temperature=0,
        max_tokens=3000,
    )
    return read_reply(response.choices[0].message.content)


def write_and_run(question: str, sandbox: SqlSandbox) -> dict:
    """Returns {"sql", "about", "result", "error", "attempts"}. result is None if no query worked."""
    sample = json.dumps(sandbox.run_unchecked("SELECT * FROM data", SAMPLE_ROWS)["rows"], ensure_ascii=False)[:4000]
    sql = error = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            sql, about = generate_sql(question, sandbox.schema, sample, sql, error)
        except RateLimitError as e:
            logger.warning("sql_query_rate_limited", error=str(e))
            raise AiServiceError("The free AI limit is used up for now. Please try again later.") from e
        except Exception as e:
            logger.error("sql_query_llm_failed", error=str(e))
            raise AiServiceError("The AI service failed. Try again.") from e
        if CANNOT_ANSWER in sql:
            return {"sql": None, "about": "", "result": None, "error": None, "attempts": attempt}
        try:
            return {"sql": sql, "about": about, "result": sandbox.run(sql), "error": None, "attempts": attempt}
        except (UnsafeQueryError, SqlRunError) as e:
            error = str(e)
            logger.warning("sql_query_failed", attempt=attempt, error=error)
    return {"sql": sql, "about": "", "result": None, "error": error, "attempts": MAX_ATTEMPTS}


def answer_with_sql(question: str, df: pd.DataFrame, columns: list[dict]) -> dict:
    with sql_sandbox(df, {c["name"]: c["detected_type"] for c in columns}) as sandbox:
        outcome = write_and_run(question, sandbox)

    result = outcome["result"]
    reply = {"answered": result is not None, "sql": outcome["sql"], "error": outcome["error"],
             "result": result, "chart": None}
    if result is None:
        reply["explanation"] = "I could not answer that from this dataset. Try naming the columns you mean."
        return reply

    reply["chart"] = choose_chart(result["columns"], result["rows"])
    numbers = describe_result(result["columns"], result["rows"], result["truncated"], reply["chart"])
    reply["explanation"] = f"{outcome['about']} {numbers}".strip()
    return reply
