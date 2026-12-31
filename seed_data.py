"""Load synthetic data into an EMPTY database: python seed_data.py"""
import random
from datetime import date, datetime, timedelta
from werkzeug.security import generate_password_hash
from app import create_app
from app.extensions import db
from app.models import Batch, Medicine, StockMovement, Supplier, User

NAMES = ["Paracetamol 500", "Amoxicillin 250", "Metformin 500", "Atorvastatin 10",
         "Cetirizine 10", "Pantoprazole 40", "Azithromycin 500", "Amlodipine 5",
         "ORS Sachet", "Ibuprofen 400"]


def seed(password):
    if Medicine.query.first():
        raise SystemExit("Database already has data. Nothing changed.")
    rng = random.Random(7)
    user = User(username="ananya.reddy", email="ananya@example.com", role="Admin",
                password_hash=generate_password_hash(password))
    sup = Supplier(name="Deccan Medisupply (synthetic)", email="orders@example.com")
    db.session.add_all([user, sup])
    for i, name in enumerate(NAMES):
        med = Medicine(name=name, supplier=sup, reorder_level=40)
        batch = Batch(medicine=med, batch_number=f"SYN-{i:03}", quantity=0,
                      expiry_date=date.today() + timedelta(rng.randint(20, 500)))
        stock = rng.randint(500, 900)
        moves = [("IN", stock, 89)]
        for ago in range(88, -1, -1):
            n = min(stock, rng.randint(0, 12))
            if n:
                moves.append(("OUT", n, ago))
                stock -= n
        batch.quantity = stock
        for kind, qty, ago in moves:
            db.session.add(StockMovement(batch=batch, user=user, movement_type=kind,
                           quantity=qty, created_at=datetime.utcnow() - timedelta(ago)))
    db.session.commit()


if __name__ == "__main__":
    import getpass
    app = create_app()
    with app.app_context():
        db.create_all()
        pw = getpass.getpass("Password for ananya.reddy (12+ characters): ")
        if len(pw) < 12:
            raise SystemExit("Password too short.")
        seed(pw)
        print("Synthetic data loaded.")
