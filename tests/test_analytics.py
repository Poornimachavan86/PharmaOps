import pytest
from app import create_app
from app.extensions import db
from seed_data import seed


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        seed("Synthetic-Pass-123")
        yield app.test_client()


def login(c, pw="Synthetic-Pass-123"):
    return c.post("/api/auth/login", json={"username": "ananya.reddy", "password": pw})


def test_requires_login(client):
    assert client.get("/api/analytics/timeseries").status_code == 401


def test_series(client):
    assert login(client).status_code == 200
    data = client.get("/api/analytics/timeseries?days=30").get_json()
    assert len(data["labels"]) == len(data["outgoing"]) == 30
    assert sum(data["outgoing"]) > 0 and data["cover"]


@pytest.mark.parametrize("days,expected", [("1", 7), ("999", 180), ("abc", 30)])
def test_day_limits(client, days, expected):
    login(client)
    r = client.get("/api/analytics/timeseries?days=" + days)
    assert len(r.get_json()["labels"]) == expected


def test_lockout(client):
    for _ in range(5):
        assert login(client, "wrong").status_code == 401
    assert login(client, "wrong").status_code == 429


def test_pages(client):
    assert client.get("/").status_code == client.get("/analytics").status_code == 200
