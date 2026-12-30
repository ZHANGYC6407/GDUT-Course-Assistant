"""Integration tests with no real university or browser credentials."""
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from gdut_course_grabber.application import app
from gdut_course_grabber.context.account import account_hub
from gdut_course_grabber.context.grabber import grabber_task_manager
from gdut_course_grabber.utils.eas import EasClient, AuthorizationFailed


@pytest.fixture
def client():
    with TestClient(app, base_url="http://127.0.0.1:5000",
                    headers={"x-course-client": "local"}) as client:
        yield client
    account_hub.accounts.clear()
    grabber_task_manager._grabbers.clear()


def login(client):
    with patch.object(EasClient, "preflight", AsyncMock(return_value={"state": "valid"})):
        return client.post("/api/account/", json={"username": "local-test", "password": "demo-only"})


def test_local_boundary(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/account/", headers={"x-course-client": ""}).status_code == 403
    assert client.get("/api/account/", headers={"origin": "https://example.org"}).status_code == 403
    assert client.get("/api/account/", headers={"host": "example.org"}).status_code == 400
    assert client.get("/api/account/").headers["cache-control"] == "no-store"


def test_secrets_never_echoed(client):
    bad = client.post("/api/account/", json={"password": "demo-only"})
    assert bad.status_code == 422 and "demo-only" not in bad.text
    result = login(client)
    assert result.status_code == 200 and "demo-only" not in result.text
    result = client.get("/api/account/")
    assert "password" not in result.text and "demo-only" not in result.text
    assert login(client).status_code == 409
    assert client.delete("/api/account/?username=local-test").is_success
    assert client.get("/api/account/").json()["data"] == []


def test_failed_login_not_retained(client):
    with patch.object(EasClient, "preflight", AsyncMock(side_effect=AuthorizationFailed("expired"))):
        r = client.post("/api/account/", json={"username": "demo", "password": "placeholder"})
    assert r.status_code == 401
    assert client.get("/api/account/").json()["data"] == []


def test_read_check_and_task_lifecycle(client):
    login(client)
    with patch.object(EasClient, "preflight", AsyncMock(return_value={"state": "valid"})) as check:
        assert client.post("/api/account/check?username=local-test").json()["data"]["state"] == "valid"
        check.assert_awaited_once()
    payload = {"username": "local-test", "courses": [
        {"id": 1, "name": "fixture", "category": "", "teacher": "", "chosen": 0,
         "limit": 1, "source": 0}], "config": {"start_at": "2099-07-01T10:00:00Z", "delay": 3}}
    key = client.post("/api/grabber/", json=payload).json()["data"]
    path = f"/api/grabber/{key}"
    assert client.get(path + "/start").status_code == 405
    assert client.post(path + "/start").json()["data"] is True
    assert client.get(path + "/progress").json()["data"]["phase"] == "waiting"
    assert client.delete("/api/account/?username=local-test").status_code == 409
    assert client.post(path + "/cancel").json()["data"] is True
    assert client.delete(path).is_success


def test_invalid_tasks(client):
    login(client)
    r = client.post("/api/grabber/", json={"username": "local-test", "courses": []})
    assert r.status_code == 400
    assert client.get("/api/eas/courses?username=local-test&count=-5").status_code == 422
