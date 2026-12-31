import io, json
from app import create_app
from app.commands import load_synthetic
from app.extensions import db
from app.models import Medicine, User


def test_order_flow(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    app.instance_path = str(tmp_path)
    with app.app_context():
        db.create_all()
        pw = "Synthetic-Pass-123"
        app.test_cli_runner().invoke(args=["reset-admin", "--username", "admin", "--password", pw])
        load_synthetic(User.query.first())
        c = app.test_client()
        med = Medicine.query.first()

        def order(content, qty=2):
            return c.post("/api/shop/orders", data={"name": "Sneha Iyer", "phone": "9000000000",
                "address": "12 Sample Street, Hyderabad", "payment": "COD",
                "items": json.dumps({med.id: qty}), "prescription": (io.BytesIO(content), "rx.png")})

        assert order(b"not an image").status_code == 400
        assert order(b"\x89PNG-test", 0).status_code == 400
        assert order(b"\x89PNG-test").status_code == 201
        assert c.get("/api/orders").status_code == 401
        assert c.get("/api/orders/1/prescription").status_code == 401
        c.post("/api/auth/login", json={"username": "admin", "password": pw})
        before = sum(b.quantity for b in med.batches)
        assert c.post("/api/orders/1/dispatch", json={}).status_code == 409
        assert c.post("/api/orders/1/approve", json={}).status_code == 200
        assert c.post("/api/orders/1/dispatch", json={}).status_code == 200
        assert sum(b.quantity for b in med.batches) == before - 2
        assert c.get("/shop").status_code == c.get("/orders").status_code == 200
