from werkzeug.security import generate_password_hash
from app.commands import load_synthetic
from app.extensions import db
from app.forecast import train
from app.models import User


def test_forecast_needs_login(client):
    assert client.get("/api/forecast").status_code == 401


def test_model_beats_simple_average(app, client, tmp_path):
    app.instance_path = str(tmp_path)
    user = User(username="a", email="a@example.com", role="Admin",
                password_hash=generate_password_hash("test-password-123"))
    db.session.add(user)
    db.session.commit()
    load_synthetic(user)
    result = train()
    assert result["mae"] < result["baseline_mae"]
    with client.session_transaction() as s:
        s["user_id"] = user.id
    assert len(client.get("/api/forecast").get_json()["items"]) == 10
