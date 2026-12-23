PHARMAOPS UPDATED CODE PACK

Included full files:
- app/static/js/app.js
- app/templates/index.html
- Dockerfile (kept unchanged because the tested version already works)
- app/security.py
- app/routes/medicines.py
- app/routes/suppliers.py
- app/routes/batches.py
- app/routes/alerts.py
- app/routes/health.py
- tests/test_app.py

Changes:
1. Medicine, supplier, batch and alert read endpoints now require login.
2. Admin-only create/update/delete/refresh/resolve endpoints remain Admin-only.
3. Tests now expect 401 for unauthenticated protected read endpoints.
4. Existing frontend and tested Dockerfile are preserved.

IMPORTANT:
- Copy files into the matching folders in your PharmaOps project.
- Back up your existing files first.
- This pack does not change your database or delete any records.
- After copying, run: python -m pytest -v
- The frontend expects the existing backend response structures and route names.
