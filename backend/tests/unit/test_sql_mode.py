"""The whole "Ask in SQL" request, with a stand-in for the language model."""
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agents import nl_query_agent, sql_query_agent
from app.api.v1 import chat, sql
from app.api.v1.deps import get_current_user
from app.utils.sql_chart import choose_chart

COLUMNS = [{"name": "city", "detected_type": "categorical"}, {"name": "sales", "detected_type": "numerical"}]
SQL = '```sql\nSELECT "city", SUM("sales") AS total FROM data GROUP BY "city" ORDER BY total DESC\n```'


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
    monkeypatch.setattr(nl_query_agent, "get_groq_client", lambda: client)

    api = FastAPI()
    api.include_router(sql.router)
    user = {"id": "me"}
    api.dependency_overrides[get_current_user] = lambda: user
    return SimpleNamespace(http=TestClient(api), replies=replies, prompts=prompts, user=user, api=api)


def ask(app, question="Sales by city?", dataset="d1"):
    return app.http.post(f"/datasets/{dataset}/ask-sql", json={"question": question})


def test_returns_sql_explanation_table_and_chart(app):
    app.replies += [SQL, "Dhaka sold the most, with 30."]
    body = ask(app).json()
    assert body["answered"] and body["sql"].startswith("SELECT")
    assert body["explanation"] == "Dhaka sold the most, with 30."
    assert body["result"]["rows"] == [{"city": "Dhaka", "total": 30}, {"city": "Sylhet", "total": 5}]
    assert body["chart"] == {"type": "bar", "types": ["bar", "line"], "x": "city", "y": ["total"]}


def test_a_failed_query_is_corrected_once(app):
    app.replies += ['SELECT "town" FROM data', SQL, "Done."]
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


def test_result_is_kept_when_the_explanation_fails(app):
    app.replies += [SQL, RuntimeError("rate limit")]
    body = ask(app).json()
    assert body["answered"] and body["result"]["rows"]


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
