from datetime import date, datetime
from app.extensions import db

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )
    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="Staff"
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    department = db.Column(db.String(80))
    location = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    address = db.Column(db.String(300))

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    movements = db.relationship(
        "StockMovement",
        backref="user"
    )


class Supplier(db.Model):

    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(150),
        nullable=False
    )

    email = db.Column(db.String(120))

    phone = db.Column(db.String(20))

    address = db.Column(db.String(250))

    medicines = db.relationship(
        "Medicine",
        backref="supplier"
    )


class Medicine(db.Model):

    __tablename__ = "medicines"

    id = db.Column(db.Integer, primary_key=True)

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id")
    )

    name = db.Column(
        db.String(150),
        nullable=False
    )

    generic_name = db.Column(db.String(150))

    category = db.Column(db.String(100))

    manufacturer = db.Column(db.String(150))

    reorder_level = db.Column(
        db.Integer,
        nullable=False,
        default=10
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.Date,
        default=date.today,
        nullable=False
    )

    batches = db.relationship(
        "Batch",
        backref="medicine",
        cascade="all, delete-orphan"
    )

    alerts = db.relationship(
        "Alert",
        backref="medicine",
        cascade="all, delete-orphan"
    )


class Batch(db.Model):

    __tablename__ = "batches"

    id = db.Column(db.Integer, primary_key=True)

    medicine_id = db.Column(
        db.Integer,
        db.ForeignKey("medicines.id"),
        nullable=False
    )

    batch_number = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    expiry_date = db.Column(
        db.Date,
        nullable=False
    )

    movements = db.relationship(
        "StockMovement",
        backref="batch"
    )


class StockMovement(db.Model):

    __tablename__ = "stock_movements"

    id = db.Column(db.Integer, primary_key=True)

    batch_id = db.Column(
        db.Integer,
        db.ForeignKey("batches.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    movement_type = db.Column(
        db.String(30),
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    notes = db.Column(db.String(250))

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )


class Alert(db.Model):

    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)

    medicine_id = db.Column(
        db.Integer,
        db.ForeignKey("medicines.id"),
        nullable=False
    )

    alert_type = db.Column(
        db.String(50),
        nullable=False
    )

    message = db.Column(
        db.String(250),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="Active",
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )
