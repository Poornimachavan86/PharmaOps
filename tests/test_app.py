
from app.extensions import db


def test_application_starts(app):
    assert app is not None


def test_database_tables_exist(app):
    expected_tables = {
        "users",
        "suppliers",
        "medicines",
        "batches",
        "stock_movements",
        "alerts",
    }

    actual_tables = set(db.metadata.tables.keys())

    assert expected_tables.issubset(actual_tables)


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200

    data = response.get_json()

    assert data is not None
    assert data["status"] == "healthy"


def test_stock_movements_endpoint_requires_login(client):
    response = client.get("/api/stock-movements")

    assert response.status_code == 401


def test_medicines_endpoint(client):
    response = client.get("/api/medicines")

    assert response.status_code == 200


def test_suppliers_endpoint(client):
    response = client.get("/api/suppliers")

    assert response.status_code == 200


def test_batches_endpoint(client):
    response = client.get("/api/batches")

    assert response.status_code == 200


def test_alerts_endpoint(client):
    response = client.get("/api/alerts")

    assert response.status_code == 200


def test_alert_summary_endpoint(client):
    response = client.get("/api/alerts/summary")

    assert response.status_code == 200


def test_login_endpoint_exists(app):
    rules = [rule.rule for rule in app.url_map.iter_rules()]

    assert "/api/auth/login" in rules
