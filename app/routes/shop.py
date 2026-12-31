import base64, hashlib, hmac, json, os, secrets, time, urllib.request
from datetime import date, datetime
from pathlib import Path
from flask import Blueprint, current_app, g, jsonify, render_template, request, send_from_directory
from app.extensions import db
from app.models import Medicine, StockMovement
from app.security import get_current_user, login_required, manager_required

shop_bp = Blueprint("shop", __name__)
STAFF_LIMIT = 500  # ABAC: employees may act only on orders up to this value (INR)


class ShopPrice(db.Model):
    __tablename__ = "shop_prices"
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicines.id"), primary_key=True)
    price = db.Column(db.Integer, nullable=False)


class ShopOrder(db.Model):
    __tablename__ = "shop_orders"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name, phone, address = (db.Column(db.String(300), nullable=False) for _ in range(3))
    items = db.Column(db.Text, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    payment = db.Column(db.String(10), nullable=False)
    paid = db.Column(db.Boolean, default=False)
    gateway_id = db.Column(db.String(60))
    gateway_payment_id = db.Column(db.String(60))
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.String(12), default="Pending")
    prescription = db.Column(db.String(60), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def usable(med):
    return sorted((b for b in med.batches if b.quantity > 0 and b.expiry_date >= date.today()),
                  key=lambda b: b.expiry_date)


def upload_dir():
    path = Path(current_app.instance_path) / "prescriptions"
    path.mkdir(parents=True, exist_ok=True)
    return path


def keys():
    return os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET")


@shop_bp.get("/shop")
def shop():
    return render_template("shop.html")


@shop_bp.get("/orders")
def orders_page():
    return render_template("orders.html")


@shop_bp.get("/api/shop/catalog")
def catalog():
    rows = db.session.query(Medicine, ShopPrice).join(ShopPrice, ShopPrice.medicine_id == Medicine.id)
    return jsonify(online=all(keys()), items=[
        {"id": m.id, "name": m.name, "generic_name": m.generic_name,
         "category": m.category, "manufacturer": m.manufacturer,
         "price": p.price, "available": bool(usable(m))}
        for m, p in rows if m.is_active])


@shop_bp.post("/api/shop/orders")
def place():
    hits = current_app.extensions.setdefault("order_hits", {})
    recent = [t for t in hits.get(request.remote_addr, []) if time.time() - t < 600]
    if len(recent) >= 5:
        return jsonify(error="Too many orders. Try again later."), 429
    f = request.form
    name, phone, address = (f.get(k, "").strip()[:300] for k in ("name", "phone", "address"))
    if not name or not (phone.isdigit() and len(phone) == 10) or len(address) < 10:
        return jsonify(error="Enter your name, a 10 digit phone number and full address."), 400
    try:
        wanted = {int(k): int(v) for k, v in json.loads(f.get("items", "")).items()}
        assert wanted and all(0 < q <= 20 for q in wanted.values())
    except Exception:
        return jsonify(error="Choose 1 to 20 units of at least one medicine."), 400
    lines, total = [], 0
    for mid, qty in wanted.items():
        med, price = db.session.get(Medicine, mid), db.session.get(ShopPrice, mid)
        if not med or not price or not med.is_active or sum(b.quantity for b in usable(med)) < qty:
            return jsonify(error="A selected medicine is not available in that quantity."), 409
        lines.append({"id": mid, "name": med.name, "qty": qty})
        total += price.price * qty
    method = f.get("payment")
    if method not in ("COD", "ONLINE") or (method == "ONLINE" and not all(keys())):
        return jsonify(error="That payment method is not available."), 400
    upload = request.files.get("prescription")
    head = upload.stream.read(8) if upload else b""
    ext = next((e for sig, e in ((b"%PDF", ".pdf"), (b"\x89PNG", ".png"), (b"\xff\xd8\xff", ".jpg"))
                if head.startswith(sig)), None)
    if not ext:
        return jsonify(error="Upload your prescription as JPG, PNG or PDF."), 400
    gateway_id = None
    if method == "ONLINE":
        auth = base64.b64encode(":".join(keys()).encode()).decode()
        req = urllib.request.Request("https://api.razorpay.com/v1/orders",
            data=json.dumps({"amount": total * 100, "currency": "INR"}).encode(),
            headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"})
        try:
            gateway_id = json.load(urllib.request.urlopen(req, timeout=10))["id"]  # nosec B310
        except OSError:
            return jsonify(error="Payment service is not reachable. Choose cash on delivery."), 502
    upload.stream.seek(0)
    filename = secrets.token_hex(16) + ext
    upload.save(upload_dir() / filename)
    current = get_current_user()
    order = ShopOrder(code="PO-" + secrets.token_hex(4).upper(), name=name, phone=phone, address=address,
                      items=json.dumps(lines), total=total, payment=method,
                      prescription=filename, gateway_id=gateway_id,
                      user_id=current.id if current and current.role.lower() == "customer" else None)
    db.session.add(order)
    db.session.commit()
    hits[request.remote_addr] = recent + [time.time()]
    return jsonify(code=order.code, total=total, gateway_id=gateway_id,
                   key=keys()[0] if gateway_id else None), 201


@shop_bp.post("/api/shop/verify")
def verify():
    d = request.get_json(silent=True) or {}
    order = ShopOrder.query.filter_by(gateway_id=str(d.get("razorpay_order_id"))).first()
    if not order or not keys()[1]:
        return jsonify(error="Unknown payment."), 404
    payment_id = str(d.get("razorpay_payment_id"))
    if order.paid:
        return jsonify(ok=True, duplicate=True)
    if order.gateway_payment_id and order.gateway_payment_id != payment_id:
        return jsonify(error="This order already has a different payment reference."), 409
    expected = hmac.new(keys()[1].encode(), f"{order.gateway_id}|{d.get('razorpay_payment_id')}".encode(),
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), str(d.get("razorpay_signature")).encode()):
        return jsonify(error="Payment could not be verified."), 400
    order.paid = True
    order.gateway_payment_id = payment_id
    db.session.commit()
    return jsonify(ok=True)


@shop_bp.get("/api/orders")
@login_required
def list_orders():
    user = get_current_user()
    query = ShopOrder.query
    if user.role.lower() == "customer":
        query = query.filter_by(user_id=user.id)
    return jsonify(orders=[{k: getattr(o, k) for k in
        ("id", "code", "name", "phone", "address", "total", "payment", "paid", "status")}
        | {"items": json.loads(o.items)} for o in query.order_by(ShopOrder.id.desc()).limit(100)])


@shop_bp.get("/api/orders/<int:oid>/prescription")
@login_required
def prescription(oid):
    order = db.get_or_404(ShopOrder, oid)
    user = get_current_user()
    role = user.role.lower()
    if role == "customer" and order.user_id != user.id:
        return jsonify(error="You can only view your own prescription."), 403
    if role == "staff" and order.total > STAFF_LIMIT:
        return jsonify(error="A manager must review this prescription."), 403
    return send_from_directory(upload_dir(), order.prescription)


@shop_bp.post("/api/orders/<int:oid>/<action>")
@login_required
def act(oid, action):
    if not request.is_json:
        return jsonify(error="JSON required."), 415
    order = db.get_or_404(ShopOrder, oid)
    if g.current_user.role.lower() == "customer":
        return jsonify(error="Customers cannot change order workflow status."), 403
    if g.current_user.role.lower() not in ("admin", "manager") and order.total > STAFF_LIMIT:
        return jsonify(error="A manager must handle orders above Rs 500."), 403
    allowed = {"approve": ("Pending", "Approved"), "reject": ("Pending", "Rejected"),
               "dispatch": ("Approved", "Dispatched")}
    if action not in allowed or order.status != allowed[action][0]:
        return jsonify(error="That step is not allowed for this order."), 409
    if action == "dispatch":
        if order.payment == "ONLINE" and not order.paid:
            return jsonify(error="Online payment is not complete."), 409
        for line in json.loads(order.items):
            left = line["qty"]
            for batch in usable(db.session.get(Medicine, line["id"])):
                take = min(left, batch.quantity)
                if take:
                    batch.quantity -= take
                    left -= take
                    db.session.add(StockMovement(batch=batch, user=g.current_user,
                                   movement_type="OUT", quantity=take, notes=order.code))
            if left:
                db.session.rollback()
                return jsonify(error="Not enough stock to dispatch."), 409
    order.status = allowed[action][1]
    db.session.commit()
    return jsonify(status=order.status)


@shop_bp.post("/api/shop/prices")
@manager_required
def set_price():
    d = request.get_json(silent=True) or {}
    mid, price = d.get("medicine_id"), d.get("price")
    if not isinstance(mid, int) or not isinstance(price, int) or price <= 0 or not db.session.get(Medicine, mid):
        return jsonify(error="Enter a valid medicine ID and price."), 400
    db.session.merge(ShopPrice(medicine_id=mid, price=price))
    db.session.commit()
    return jsonify(ok=True)
