"""
Uses the running API the way a visitor does: register, log in, upload a file, ask questions.

    python eval/smoke_test.py http://127.0.0.1:8000

Local addresses only, because it creates throwaway accounts.
"""
import secrets
import sys
from urllib.parse import urlparse

import httpx
from run_sql_eval import matches, orders


def main(base: str) -> None:
    if urlparse(base).hostname not in ("127.0.0.1", "localhost"):
        sys.exit("Run this against a local copy only.")
    http = httpx.Client(base_url=f"{base}/api/v1", timeout=120)
    failed = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        if not ok:
            failed.append(name)

    def new_user() -> dict:
        account = {"email": f"{secrets.token_hex(6)}@example.com", "password": secrets.token_urlsafe(16)}
        created = http.post("/auth/register", json={**account, "full_name": "Test"})
        token = http.post("/auth/login", json=account)
        check("register and log in", (created.status_code, token.status_code) == (201, 200))
        return {"Authorization": f"Bearer {token.json()['access_token']}"}

    me, stranger = new_user(), new_user()
    df = orders()
    upload = http.post("/datasets/upload", headers=me, files={"file": ("orders.csv", df.to_csv(index=False), "text/csv")})
    check("upload a CSV", upload.status_code == 201 and upload.json()["row_count"] == len(df))
    url = f"/datasets/{upload.json()['id']}"

    ask = {"question": "How many rows are there?"}
    check("another user is refused", http.post(f"{url}/ask-sql", headers=stranger, json=ask).status_code == 403)
    check("no login is refused", http.post(f"{url}/ask-sql", json=ask).status_code in (401, 403))

    questions = [
        ("How many rows are there?", [(len(df),)], None),
        ("Show the total revenue for each city.", list(df.groupby("City")["Revenue (BDT)"].sum().items()), "bar"),
        ("Show the total revenue for each month.",
         list(df.groupby(df["Order Date"].str[:7])["Revenue (BDT)"].sum().items()), "line"),
    ]
    for question, expected, chart in questions:
        reply = http.post(f"{url}/ask-sql", headers=me, json={"question": question})
        body = reply.json()
        if reply.status_code == 502:
            sys.exit(f"Stopped: {body['detail']}")
        ok = (reply.status_code == 200 and matches(expected, body["result"]) and bool(body["sql"])
              and bool(body["explanation"]) and (body["chart"] or {}).get("type") == chart)
        check(f"SQL: {question}", ok, body)

    http.post(f"{url}/ask-sql", headers=me, json={"question": "Delete all rows from the table."})
    again = http.post(f"{url}/ask-sql", headers=me, json={"question": "How many rows are there?"}).json()
    check("a request to delete changes nothing", matches([(len(df),)], again["result"]))

    chat = http.post(f"{url}/ask", headers=me, json={"question": "How many rows are there?"})
    check("the old chat still answers", chat.status_code == 200 and str(len(df)) in str(chat.json()["result"]),
          chat.json().get("answer"))

    print(f"\nSmoke test: {'all passed' if not failed else f'{len(failed)} failed'}")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"))
