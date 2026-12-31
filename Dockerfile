FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=run.py

WORKDIR /app

COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY run.py config.py ./

RUN mkdir -p /app/instance /data

EXPOSE 10000

CMD ["sh", "-c", "python -c 'from run import app; from app.extensions import db; ctx=app.app_context(); ctx.push(); db.create_all(); ctx.pop()' && exec gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --timeout 60 run:app"]
