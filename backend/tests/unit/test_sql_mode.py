"""The whole "Ask in SQL" request, with a stand-in for the language model."""
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from groq import RateLimitError

from app.agents import sql_query_agent
from app.api.v1 import chat, sql
from app.api.v1.deps import get_current_user
from app.utils.sql_chart import choose_chart, describe_result

COLUMNS = [{"name": "city", "detected_type": "categorical"}, {"name": "sales", "detected_type": "numerical"}]
SQL = 'This adds up the sales of each city.\n\n```sql\nSELECT "city", SUM("sales") AS total FROM data GROUP BY "city" ORDER BY total DESC\n```'


@pytest.fixture
def app(monkeypatch, tmp_path):
    path = tmp_path / "shop.csv"
    path.write_text("city,sales\nDhaka,10\nSylhet,5\nDhaka,20\n")
    dataset = {"user_id": "me", "storage_path": str(path), "file_type": "csv", "columns": COLUMNS}
    monkeypatch.setattr(chat, "DatasetRepository",
                        lambda: SimpleNamespace(get_by_id=lambda i: dataset if i == "d1" else None))
    replies, prompts = [], []

    def create(messages, **_):
        prompts.append(messages[-1]["content"])
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(sql_query_agent, "get_groq_client", lambda: client)

    api = FastAPI()
    api.include_router(sql.router)
    user = {"id": "me"}
    api.dependency_overrides[get_current_user] = lambda: user
    return SimpleNamespace(http=TestClient(api), replies=replies, prompts=prompts, user=user, api=api)


def ask(app, question="Sales by city?", dataset="d1"):
    return app.http.post(f"/datasets/{dataset}/ask-sql", json={"question": question})


def test_returns_sql_explanation_table_and_chart(app):
    app.replies += [SQL]
    body = ask(app).json()
    assert body["answered"] and body["sql"].startswith("SELECT")
    assert body["explanation"] == (
        "This adds up the sales of each city. 2 rows. Highest total: 30 (Dhaka). Lowest: 5 (Sylhet)."
    )
    assert body["result"]["rows"] == [{"city": "Dhaka", "total": 30}, {"city": "Sylhet", "total": 5}]
    assert body["chart"] == {"type": "bar", "types": ["bar", "line"], "x": "city", "y": ["total"]}


def test_a_failed_query_is_corrected_once(app):
    app.replies += ['SELECT "town" FROM data', SQL]
    assert ask(app).json()["answered"]
    assert "It failed with" in app.prompts[1] and "town" in app.prompts[1]


@pytest.mark.parametrize("bad", ["DROP TABLE data", "SELECT 1; DELETE FROM data"])
def test_an_unsafe_query_never_runs(app, bad):
    app.replies += [bad, bad]
    body = ask(app).json()
    assert not body["answered"] and body["result"] is None and body["error"]


def test_question_the_data_cannot_answer(app):
    app.replies += ["CANNOT_ANSWER"]
    body = ask(app).json()
    assert not body["answered"] and body["sql"] is None


def test_one_question_uses_one_ai_request(app):
    app.replies += [SQL]
    ask(app)
    assert len(app.prompts) == 1


def test_a_used_up_limit_is_explained(app):
    response = httpx.Response(429, request=httpx.Request("POST", "https://example.com"))
    app.replies += [RateLimitError("limit", response=response, body=None)]
    reply = ask(app)
    assert reply.status_code == 502 and "limit is used up" in reply.json()["detail"]


def test_ai_failure_is_a_502(app):
    app.replies += [RuntimeError("down")]
    assert ask(app).status_code == 502


def test_other_users_file_is_refused(app):
    app.user["id"] = "someone-else"
    assert ask(app).status_code == 403
    assert ask(app, dataset="nope").status_code == 404


def test_login_is_required(app):
    app.api.dependency_overrides.clear()
    assert ask(app).status_code in (401, 403)


@pytest.mark.parametrize("columns, rows, expected", [
    (["month", "n"], [{"month": "2026-01", "n": 1}, {"month": "2026-02", "n": 2}], "line"),
    (["city", "n"], [{"city": "A", "n": 1}, {"city": None, "n": 2}], "bar"),
    (["Order Year", "n"], [{"Order Year": 2025, "n": 1}, {"Order Year": 2026, "n": 2}], "line"),
    (["units", "n"], [{"units": 3, "n": 1}, {"units": 1, "n": 2}], "scatter"),
    (["n"], [{"n": 1}], None),
    (["n"], [{"n": 1}, {"n": 2}], None),
    (["a", "b"], [{"a": "x", "b": "y"}, {"a": "z", "b": None}], None),
])
def test_chart_choice(columns, rows, expected):
    chart = choose_chart(columns, rows)
    assert (chart and chart["type"]) == expected


@pytest.mark.parametrize("rows, truncated, expected", [
    ([], False, "The query ran, but no rows matched."),
    ([{"x": "a", "n": 1234.5}], False, "Result: x = a, n = 1,234.5."),
    # The case the model got wrong: the lowest value is in the last month.
    ([{"x": "2026-10", "n": 15680}, {"x": "2026-11", "n": 14510}, {"x": "2026-12", "n": 12280}], False,
     "3 rows. Highest n: 15,680 (2026-10). Lowest: 12,280 (2026-12)."),
    ([{"x": "a", "n": 2}, {"x": "b", "n": 2}, {"x": None, "n": 1}], False,
     "3 rows. Highest n: 2 (b and 1 more). Lowest: 1 (empty)."),
    ([{"x": "a", "n": 2}, {"x": "b", "n": 2}], False, "2 rows. n is 2 in every row that has a value."),
    ([{"x": "a", "n": 2}, {"x": "b", "n": 3}], True, "There are more rows than this. Only the first 2 are shown."),
])
def test_numbers_in_words(rows, truncated, expected):
    chart = choose_chart(["x", "n"], rows)
    assert describe_result(["x", "n"], rows, truncated, chart) == expected


def test_a_year_has_no_comma():
    assert describe_result(["Year", "n"], [{"Year": 2026, "n": 2026}], False, None) == "Result: Year = 2026, n = 2,026."
