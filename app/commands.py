import random
from datetime import date, datetime, timedelta
import click
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models import Batch, Medicine, StockMovement, Supplier, User

MEDICINES = ["Dolo 650", "Azithral 500", "Augmentin 625", "Pan 40", "Glycomet 500",
             "Telma 40", "Cetzine 10", "Atorva 10", "Shelcal 500", "Electral ORS"]


def load_synthetic(user):
    if Batch.query.filter(Batch.batch_number.like("SYN-%")).first():
        return False
    rng = random.Random(7)
    sup = Supplier(name="Deccan Medisupply (synthetic)", email="orders@example.com")
    for i, name in enumerate(MEDICINES):
        stock = rng.randint(500, 900)
        med = Medicine(name=name, supplier=sup, reorder_level=40)
        batch = Batch(medicine=med, batch_number=f"SYN-{i:03}",
                      expiry_date=date.today() + timedelta(rng.randint(20, 500)))
        moves = [("IN", stock, 89)]
        for ago in range(88, -1, -1):
            busy = 1.8 if (date.today() - timedelta(ago)).weekday() >= 5 else 1
            n = min(stock, max(0, round((2 + i % 4) * busy + rng.uniform(-1.5, 1.5))))
            if n:
                moves.append(("OUT", n, ago))
                stock -= n
        batch.quantity = stock
        db.session.add(med)
        for kind, qty, ago in moves:
            db.session.add(StockMovement(batch=batch, user=user, movement_type=kind, quantity=qty,
                           notes="synthetic", created_at=datetime.utcnow() - timedelta(ago)))
    db.session.flush()
    from app.routes.shop import ShopPrice
    for med in sup.medicines:
        db.session.merge(ShopPrice(medicine_id=med.id, price=rng.randint(25, 220)))
    db.session.commit()
    return True


def register(app):
    @app.cli.command("train-model")
    def train_model():
        """Train the demand forecast from stock-out history."""
        from app.forecast import train
        result = train()
        if not result["medicines"]:
            raise click.ClickException("Not enough history. Run load-data first.")
        click.echo(f"Trained. Average daily error {result['mae']} units (simple average: {result['baseline_mae']}).")

    @app.cli.command("reset-admin")
    @click.option("--username", default="admin", prompt=True)
    @click.password_option()
    def reset_admin(username, password):
        """Create an admin, or reset its password."""
        if len(password) < 12:
            raise click.ClickException("Use at least 12 characters.")
        db.create_all()
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(username=username, email=f"{username}@pharmaops.local")
            db.session.add(user)
        user.password_hash = generate_password_hash(password)
        user.role, user.is_active = "Admin", True
        db.session.commit()
        click.echo(f"Admin '{username}' is ready.")

    @app.cli.command("load-data")
    def load_data():
        """Add synthetic data, recorded under an existing admin."""
        user = User.query.filter_by(role="Admin").first()
        if not user:
            raise click.ClickException("Run reset-admin first.")
        click.echo("Loaded." if load_synthetic(user) else "Already loaded.")
