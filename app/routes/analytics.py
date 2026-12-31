from collections import defaultdict
from datetime import date, datetime, timedelta
from flask import Blueprint, jsonify, render_template, request
from app.models import Medicine, StockMovement
from app.security import login_required

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/analytics")
def page():
    return render_template("analytics.html")


@analytics_bp.get("/api/analytics/timeseries")
@login_required
def timeseries():
    days = max(7, min(request.args.get("days", 30, type=int), 180))
    today = datetime.utcnow().date()
    start = today - timedelta(days=days - 1)
    flow = {start + timedelta(i): {"IN": 0, "OUT": 0} for i in range(days)}
    used = defaultdict(int)
    rows = StockMovement.query.filter(
        StockMovement.created_at >= datetime.combine(start, datetime.min.time()))
    for m in rows:
        day = m.created_at.date()
        if day in flow and m.movement_type in ("IN", "OUT"):
            flow[day][m.movement_type] += m.quantity
            if m.movement_type == "OUT":
                used[m.batch.medicine_id] += m.quantity
    cover = []
    for med in Medicine.query.filter_by(is_active=True):
        stock = sum(b.quantity for b in med.batches if b.expiry_date >= date.today())
        daily = used[med.id] / days
        cover.append({"medicine": med.name, "stock": stock,
                      "days_left": round(stock / daily) if daily else None})
    cover.sort(key=lambda r: (r["days_left"] is None, r["days_left"] or 0))
    return jsonify(labels=[d.isoformat() for d in flow],
                   incoming=[v["IN"] for v in flow.values()],
                   outgoing=[v["OUT"] for v in flow.values()], cover=cover[:8])
