# PharmaOps

PharmaOps is a Flask and SQLite healthcare inventory management system with session authentication, role-based authorization, stock movement audit history, alerts, reporting, automated tests, security scanning, and Docker packaging.

## Run locally

```powershell
.\.venv\Scripts\Activate.ps1
python run.py
```

Open `http://127.0.0.1:5000`.

## Test

```powershell
python -m pytest -v
python -m pytest --cov=app --cov-report=term-missing
```

## Security checks

```powershell
python -m pip install bandit pip-audit
bandit -r app -ll
pip-audit -r requirements.txt
```

## Docker

```powershell
docker build -t pharmaops:local .
docker run --name pharmaops -p 5000:5000 `
  -e SECRET_KEY="change-this-secret" `
  -e DATABASE_URL="sqlite:////data/pharmaops.db" `
  -v pharmaops-data:/data `
  pharmaops:local
```

## Deploy to Render

The Blueprint uses Render's Starter web service plan because persistent disks
are required to retain the SQLite database across deploys. Review Render's
current pricing before creating the service.

1. Connect the GitHub repository to Render and create a Blueprint from `render.yaml`.
2. The Blueprint uses a persistent disk for SQLite and generates `SECRET_KEY`.
3. After the first deploy, open the service Shell and run:

   ```sh
   flask --app run.py create-admin
   ```

   Use a unique username, email, and a password of at least 12 characters.
4. Verify the deployed service at `/health`.

## Roles

- **Admin**: Create, update, and deactivate medicines, suppliers, batches, and alerts.
- **Staff**: View inventory and record authenticated stock movements.

## Main API areas

- `/api/auth/*`
- `/api/medicines`
- `/api/suppliers`
- `/api/batches`
- `/api/stock-movements`
- `/api/alerts`
- `/api/reports/inventory`
- `/api/reports/expiry`
- `/api/reports/movements`
- `/health`
