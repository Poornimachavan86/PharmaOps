"""Demand forecast: learns each medicine's average sales per weekday."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from flask import Blueprint, current_app, jsonify, render_template
from app.models import Medicine, StockMovement
from app.security import login_required

forecast_bp = Blueprint("forecast", __name__)


def model_path():
    return Path(current_app.instance_path) / "demand_model.json"


def weekday_means(series):
    overall = sum(q for _, q in series) / len(series)
    return [sum(v) / len(v) if (v := [q for d, q in series if d.weekday() == w]) else overall
            for w in range(7)]


def train():
    today = datetime.now(timezone.utc).date()
    sales = {}
    for m in StockMovement.query.filter_by(movement_type="OUT"):
        day = m.created_at.date()
        if day < today:
            daily = sales.setdefault(m.batch.medicine_id, {})
            daily[day] = daily.get(day, 0) + m.quantity
    weights, errors, base = {}, [], []
    for mid, daily in sales.items():
        first = max(min(daily), today - timedelta(90))
        series = [(d, daily.get(d, 0)) for d in (first + timedelta(i) for i in range((today - first).days))]
        if len(series) < 28:
            continue
        past, test = series[:-14], series[-14:]  # hold out the last 14 days
        means, avg = weekday_means(past), sum(q for _, q in past) / len(past)
        errors += [abs(q - means[d.weekday()]) for d, q in test]
        base += [abs(q - avg) for _, q in test]
        weights[str(mid)] = weekday_means(series)
    result = {"medicines": weights, "trained_on": today.isoformat(),
              "mae": round(sum(errors) / len(errors), 2) if errors else None,
              "baseline_mae": round(sum(base) / len(base), 2) if base else None}
    if weights:
        model_path().write_text(json.dumps(result))
    return result


@forecast_bp.get("/forecast")
def page():
    return render_template("forecast.html")


@forecast_bp.get("/api/forecast")
@login_required
def forecast():
    if not model_path().exists():
        return jsonify(error="No model yet. Run: flask --app run train-model"), 409
    model = json.loads(model_path().read_text())
    days = [date.today() + timedelta(i) for i in range(14)]
    items = []
    for mid, means in model["medicines"].items():
        med = Medicine.query.filter_by(id=int(mid), is_active=True).first()
        if not med:
            continue
        stock = sum(b.quantity for b in med.batches if b.expiry_date >= date.today())
        need = round(sum(means[d.weekday()] for d in days))
        items.append({"name": med.name, "stock": stock, "need": need,
                      "order": max(0, need + med.reorder_level - stock)})
    items.sort(key=lambda x: -x["order"])
    return jsonify(items=items, mae=model["mae"], baseline_mae=model["baseline_mae"],
                   trained_on=model["trained_on"])
