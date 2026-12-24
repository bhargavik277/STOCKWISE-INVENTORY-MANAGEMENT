# Stockwise — Inventory Management System

Stockwise is a full-stack inventory management platform for small and medium businesses. It helps teams track products, categories, suppliers, stock levels, stock movements, and inventory analytics from one dashboard.

The application is built with a React frontend and a FastAPI backend. It supports role-based access for `ADMIN` and `STAFF` users.

> **Status:** Local implementation and verification are complete. Stockwise has **not yet been deployed to production**.

---

## Project Overview

Stockwise gives businesses a single place to manage inventory operations. Users can browse products, monitor low-stock items, record stock movements, review supplier and category data, and view dashboard analytics. Administrators can manage users, products, categories, suppliers, and stock changes. Staff users have read-only access to operational data.

The backend uses PostgreSQL, SQLAlchemy, Alembic migrations, JWT authentication, and Argon2 password hashing. The frontend uses React, Vite, Tailwind CSS, and Recharts.

---

## Key Features

- JWT authentication with Argon2 password hashing
- Role-based access control for `ADMIN` and `STAFF`
- CLI bootstrap for the first administrator
- Product catalog with search, filters, pagination, and detail pages
- Category and supplier management
- Atomic stock-in and stock-out operations with row locking
- Immutable stock movement history
- Low-stock and out-of-stock tracking
- Dashboard and analytics views
- Lazy-loaded charts for stock movement and category distribution
- Responsive layout for desktop and mobile
- Isolated test database workflow for backend tests

### Permissions

| Role | Access |
| --- | --- |
| `ADMIN` | Full access to users, products, categories, suppliers, stock operations, and analytics |
| `STAFF` | Read-only access to products, categories, suppliers, stock history, low stock, and analytics |

---

## Screenshots

Real screenshots of the running application belong in:

```text
docs/screenshots/
```

Suggested captures:

- Dashboard
- Products
- Product detail
- Categories
- Suppliers
- Stock operations
- Users

No mock screenshots or placeholder image links are included in this repository.

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, Vite 8, JavaScript |
| Styling | Tailwind CSS v4 |
| Charts | Recharts |
| Routing | React Router |
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Authentication | JWT with PyJWT and Argon2 hashing |

---

## System Architecture and Project Structure

Stockwise uses a separate frontend and backend. The frontend calls `/api/v1/...`, and Vite proxies those requests to FastAPI during local development.

```text
stockwise-inventory-management/
├── backend/        # FastAPI API, models, services, migrations, tests
├── frontend/       # React application, components, pages, tests
├── README.md
└── .gitignore
```

Backend responsibilities include authentication, validation, business logic, database access, migrations, and security configuration. Frontend responsibilities include routing, forms, dashboards, charts, and API communication.

---

## Installation and Local Setup

### Prerequisites

- Node.js 20+ and npm
- Python 3.11+
- PostgreSQL 14+

### Backend Setup

Run these commands from the project root.

Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
```

Windows (Git Bash), macOS, or Linux:

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate   # Git Bash on Windows
# source .venv/bin/activate      # macOS/Linux
pip install -r requirements-dev.txt
cp .env.example .env
```

Create the PostgreSQL database and user:

```sql
CREATE USER stockwise WITH PASSWORD 'yourpassword';
CREATE DATABASE stockwise OWNER stockwise;
```

Update `backend/.env` with your local values. At minimum, set:

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `CORS_ORIGINS`

### Frontend Setup

Open a second terminal:

```bash
cd frontend
npm install
cp .env.example .env
```

On Windows Command Prompt or PowerShell, use `copy .env.example .env`.

---

## Running the Application

Start the backend from `backend`:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Start the frontend from `frontend`:

```bash
npm run dev
```

Local URLs:

- Frontend: `http://127.0.0.1:5173`
- Backend health check: `http://127.0.0.1:8001/api/v1/health`
- API documentation in development: `http://127.0.0.1:8001/docs`

---

## Testing and Verification Results

Backend tests use only the isolated `stockwise_test_db` database. They never use the development database.

Verified results:

- Backend tests: `247 passed`
- Frontend tests: `68 passed across 10 files`
- Frontend lint: `0 warnings and 0 errors`
- Frontend production build: successful
- Alembic migrations: 5
- `alembic check`: no new upgrade operations detected

Useful commands:

```bash
cd backend
pytest -q
alembic -x database=test current
alembic -x database=test heads
alembic -x database=test check
```

```bash
cd frontend
npm test
npm run lint
npm run build
```

---

## Security Features

- JWT authentication with Argon2 password hashing
- Role-based access control on backend routes
- Production configuration validation
- Security headers on API responses
- Content Security Policy and security headers on the frontend
- Rate limiting with Redis support and structured fallback logging
- CORS origin validation
- Trusted proxy configuration controls
- No real `.env` files committed to the repository

---

## Internship Information

- **Intern ID:** CIS1077
- **Full Name:** Bhargavi Keche
- **Internship Duration:** 4 Weeks
- **Project Name:** Stockwise – Inventory Management System
- **Project Scope:** Development of a full-stack inventory management platform with authentication, product and supplier management, stock operations, analytics, and role-based access control.

This project was completed as part of the CODTECH internship program.

---

## Source Code

The complete source code is included in this repository:

- `backend/` contains the FastAPI application, models, services, migrations, and tests.
- `frontend/` contains the React application, components, pages, and tests.

No external repository URL is included in this README.

---

## Documentation and Deliverables

- `README.md` — project overview, setup, testing, security, and deployment status
- `backend/` — application source code, migrations, and tests
- `frontend/` — application source code and tests
- `docs/screenshots/` — intended location for real application screenshots
- `.env.example` files — safe templates for environment configuration

---

## Deployment Status

Stockwise has **not yet been deployed to production**.

Local implementation and verification are complete, but production infrastructure provisioning, production migration execution, hosting verification, and browser-based security checks are still pending.

---

## Future Improvements

- Deploy and verify the application in a production environment
- Add real screenshots to `docs/screenshots/`
- Verify Content Security Policy behavior in a browser
- Add server-side category search and pagination
- Add token revocation or shorter-lived refresh-token handling
- Continue dependency and security updates before release
