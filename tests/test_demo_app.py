from fastapi.testclient import TestClient

from app.main import app


def test_health_and_demo_users():
    client = TestClient(app)

    assert client.get("/health").json()["status"] == "ok"
    users = client.get("/users").json()

    assert users[0]["role"] == "approver"


def test_demo_auth():
    client = TestClient(app)

    response = client.post("/auth/login", json={"username": "security", "password": "demo-password"})

    assert response.json()["authenticated"] is True
