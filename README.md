# Hotel Meals Manager — Django REST Framework Backend

Production-oriented Django + DRF + MySQL 8 backend for **Hotel Meals Manager** (The Cedar Leaf Hotel & Bistro).

## Tech Stack
- Python 3.12+ / 3.13
- Django 5.1 & Django REST Framework
- MySQL 8 (`PyMySQL` + `cryptography`)
- `django-filter`, `django-cors-headers`, `drf-spectacular` (OpenAPI/Swagger), `Pillow`, `python-dotenv`

## Project Structure
```
backend/
  manage.py
  requirements.txt
  .env.example
  config/
    settings/ (base.py, development.py, production.py, testing.py)
    urls.py, wsgi.py, asgi.py
  common/ (permissions, pagination, exceptions, validators, money)
  apps/
    accounts/   (Custom User, hashed 4-digit PIN auth, rate limiting, lockout, session timeout)
    hotels/     (Hotel, HotelSettings, BillingSettings, DiningLocation, MenuCategory, MenuItem, seed_demo_data)
    billing/    (ActiveOrder, Bill, BillItem, BillRefund, BillCancellation, sequential bill numbers, idempotency)
    expenses/   (Expense, ExpenseCategory, server-side totals & summaries)
    invoices/   (SupplierInvoice, SupplierInvoiceItem, InvoiceAttachment file storage)
    staff/      (Employee, AttendanceRecord, SalaryRecord, SalaryAdjustment, salary locking & audit)
    suppliers/  (Supplier, SupplierQuote, SupplierPurchaseHistory, price comparison matrix)
    analytics/  (Dashboard, Overview, P&L, CSV export, 7-day forecasting)
    audit/      (Immutable AuditLog)
    backups/    (JSON export, schema validation, transactional restore, BackupHistory)
```

## Setup & Development

1. **Create & activate virtual environment**
   ```powershell
   cd backend
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Configure MySQL 8 & `.env`**
   Create the MySQL database:
   ```sql
   CREATE DATABASE hotel_meals_manager CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
   Copy `.env.example` to `.env` and fill in `DJANGO_SECRET_KEY`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`.

3. **Run migrations**
   ```powershell
   python manage.py migrate
   ```

4. **Initial Owner Account Setup (Production)**
   - Do **not** run `seed_demo_data` in production.
   - Create an admin superuser: `python manage.py createsuperuser`
   - Configure initial 4-digit PINs from the UI setup dialog (`POST /api/v1/auth/setup-pin/`) or Django admin.

5. **Seed Demo Data (Development / Testing Only)**
   ```powershell
   python manage.py seed_demo_data
   ```
   Demo PINs (development only): Business Owner `1234`, Billing Staff `5678`.

6. **Run Backend Server**
   ```powershell
   python manage.py runserver 8000
   ```
   Swagger / OpenAPI documentation: `http://127.0.0.1:8000/api/v1/docs/`

## Running Automated Tests
```powershell
python manage.py test tests --settings=config.settings.testing -v 2
```
To test against MySQL 8 directly, set `DB_TEST_MYSQL=1` with valid `DB_*` credentials in `.env`.
