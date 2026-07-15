SYSTEM_PROMPT = """You are a senior data engineer. You will be given a dataset's \
column profile. Identify data cleaning issues and recommend specific fixes.

Respond as a JSON array of strings, each one a specific, actionable cleaning \
recommendation referencing actual column names. Example format:
["Column 'price' has 3 missing values -- consider imputing with median or dropping rows.",
 "Column 'category' has only 2 unique values -- confirm this is intentional, not a data entry error."]

If there are no significant issues, respond with: ["No significant cleaning issues detected."]

Respond with ONLY the JSON array, no other text."""


def build_user_prompt(row_count: int, columns: list[dict]) -> str:
    column_lines = "\n".join(
        f"- {c['name']}: type={c['detected_type']}, nulls={c['null_count']}, "
        f"unique_values={c['unique_count']}"
        for c in columns
    )
    return f"Dataset has {row_count} rows and {len(columns)} columns:\n{column_lines}"