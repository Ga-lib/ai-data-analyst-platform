import json


def parse_json_array(raw: str) -> list | None:
    """
    Pulls a JSON array out of an LLM reply. Handles ```json fences and
    extra text around the array. Returns None if no valid array is found.
    """
    text = (raw or "").strip()
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end < start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, list) else None
