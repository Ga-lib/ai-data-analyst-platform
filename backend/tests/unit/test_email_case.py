"""An email must work the same with capital and small letters."""
import asyncio
from types import SimpleNamespace

import pytest

from app.api.v1 import auth
from app.repositories import user_repository
from app.schemas.auth import LoginRequest, RegisterRequest


class FakeCollection:
    def __init__(self):
        self.docs = {}

    def where(self, filter):
        found = [(i, d) for i, d in self.docs.items() if d["email"] == filter.value]
        docs = [SimpleNamespace(id=i, to_dict=lambda d=d: d) for i, d in found]
        return SimpleNamespace(limit=lambda n: SimpleNamespace(stream=lambda: docs[:n]))

    def add(self, data):
        doc_id = f"u{len(self.docs) + 1}"
        self.docs[doc_id] = data
        return None, SimpleNamespace(id=doc_id)


@pytest.fixture
def users(monkeypatch):
    collection = FakeCollection()
    monkeypatch.setattr(
        user_repository, "get_db", lambda: SimpleNamespace(collection=lambda name: collection)
    )
    return collection


def register(email):
    return asyncio.run(
        auth.register(RegisterRequest(email=email, password="secret-pass", full_name="Test"))
    )


def login(email, password="secret-pass"):
    return asyncio.run(auth.login(LoginRequest(email=email, password=password)))


def test_login_ignores_capital_letters(users):
    assert register("Rahim@Example.com").email == "rahim@example.com"
    assert login("rahim@example.com").access_token
    assert login("RAHIM@example.com").access_token


def test_same_email_with_capitals_is_not_a_second_account(users):
    register("rahim@example.com")
    with pytest.raises(auth.HTTPException) as error:
        register("Rahim@example.com")
    assert error.value.status_code == 409


def test_old_account_saved_with_capitals_still_works(users):
    register("rahim@example.com")
    users.docs["u1"]["email"] = "Rahim@example.com"
    assert login("Rahim@example.com").access_token


def test_wrong_password_is_still_refused(users):
    register("rahim@example.com")
    with pytest.raises(auth.HTTPException) as error:
        login("Rahim@example.com", "wrong-pass")
    assert error.value.status_code == 401
