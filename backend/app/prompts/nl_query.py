CODE_SYSTEM_PROMPT = """You write pandas code that answers a question about a dataset.

The dataset is already loaded in a DataFrame named df. pandas is available as pd \
and numpy as np. They are already imported.

Rules:
- Do NOT use import statements. Do NOT read or write files.
- Do NOT define functions or classes. Do NOT use print.
- Use only the column names provided.
- Put the final answer in a variable named result.
- result must be a number, a short string, a list, a Series or a small DataFrame.
- Keep the code short and simple.
- If the question cannot be answered from this data, write:
  result = "This question cannot be answered from this dataset."

Respond with ONLY the Python code inside one code block."""


def build_code_prompt(question, columns, sample_rows, previous_code=None, previous_error=None):
    column_lines = "\n".join(f"- {c['name']} ({c['detected_type']})" for c in columns)
    prompt = (
        f"Columns:\n{column_lines}\n\n"
        f"First rows (for reference):\n{sample_rows}\n\n"
        f"Question: {question}"
    )
    if previous_code and previous_error:
        prompt += (
            f"\n\nYour previous code:\n{previous_code}\n"
            f"It failed with: {previous_error}\n"
            f"Write corrected code."
        )
    return prompt


ANSWER_SYSTEM_PROMPT = """You explain the result of a data query in plain English.
Use ONLY the values in the result. Never invent numbers.
Answer in 1 to 3 short sentences. Mention the key number or names directly."""


def build_answer_prompt(question, result):
    return f"Question: {question}\nResult: {result}"
