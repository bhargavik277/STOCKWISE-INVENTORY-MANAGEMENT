# Stockwise — Inventory Management System

![React](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy_2.x-336791?logo=postgresql&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?logo=tailwindcss&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-247_Backend_%7C_68_Frontend-16A34A)

## Internship Information

- **Intern ID:** CIS1077
- **Full Name:** Bhargavi Keche
- **Internship Duration:** 4 Weeks
- **Project Name:** Stockwise – Inventory Management System
- **Internship Program:** CODTECH

Stockwise is a full-stack inventory management platform designed for small and medium businesses. It unifies product catalogs, categories, suppliers, atomic stock operations, immutable movement history, role-based access control, and real-time analytics in a single responsive workspace.

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Role-Based Permissions](#role-based-permissions)
- [Screenshots](#screenshots)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Complete Project Structure](#complete-project-structure)
- [Installation and Local Setup](#installation-and-local-setup)
- [Running the Application](#running-the-application)
- [Testing and Verification Results](#testing-and-verification-results)
- [Security Features](#security-features)
- [Demo Environment](#demo-environment)
- [Future Improvements](#future-improvements)

---

## Project Overview

Small and medium businesses often rely on fragmented spreadsheets to track stock quantities, supplier contacts, and replenishment thresholds. Stockwise replaces that workflow with a structured, auditable web application built on a React 19 single-page frontend and a FastAPI + PostgreSQL backend.

Administrators manage users, catalog entities, and stock adjustments through transaction-safe APIs with row-level locking and database-enforced uniqueness constraints. Staff members receive read-only visibility into inventory health, movement history, and analytics dashboards. All stock changes are recorded as immutable ledger entries so quantities remain traceable and never drift negative.

---

## Key Features

- **Authentication & Access Control:** JWT bearer authentication (`PyJWT`) with `Argon2` password hashing and strict `ADMIN` / `STAFF` role enforcement.
- **Bootstrap CLI:** Secure command-line creation of the initial administrator account without hardcoded defaults or public admin registration.
- **Product Catalog Management:** Create, view, edit, and delete products with case- and whitespace-insensitive SKU uniqueness, search, category filtering, pagination, and dedicated detail pages.
- **Categories & Suppliers:** Full CRUD workflows with database-level normalized unique indexes (`lower(btrim(...))`) protecting against duplicate names under concurrent writes.
- **Atomic Stock Operations:** Transactional stock-in and stock-out processing with row-level locking (`SELECT ... FOR UPDATE`) to prevent negative stock and race conditions.
- **Immutable Movement Ledger:** Append-only stock movement history with product, type, and UTC date-range filters; movement creator summaries exclude unnecessary email exposure.
- **Inventory Health Tracking:** Dedicated low-stock and out-of-stock views computed directly against each product's reorder level.
- **Analytics & Dashboards:** Live KPI summaries, lazy-loaded `Recharts` visualizations for stock movement trends and category distribution, and interactive date-range filtering.
- **Responsive UI:** Adaptive desktop and mobile layouts with an accessible navigation drawer, keyboard-friendly modals, skeletons, toasts, and error boundaries.
- **Isolated Test & Demo Workflows:** Fail-closed safety guards ensure automated tests (`stockwise_test_db`) and the local demo stack (`stockwise_demo_db`) never touch development data.

---

## Role-Based Permissions

| Capability | `ADMIN` | `STAFF` |
| --- | :---: | :---: |
| Sign in / view own profile | Yes | Yes |
| View Dashboard & Analytics | Yes | Yes |
| Browse Products, Product Details, Categories & Suppliers | Yes | Yes |
| View Stock Movements & Low-Stock Lists | Yes | Yes |
| Record Stock In / Stock Out Operations | Yes | No |
| Create, Edit & Delete Products | Yes | No |
| Create, Edit & Delete Categories | Yes | No |
| Create, Edit & Delete Suppliers | Yes | No |
| Manage Users (create, edit, role, active status) | Yes | No |

---

## Screenshots

### Dashboard

![Stockwise Dashboard](screeenshots/DASHBOARD.png)

### Products and Product Details

![Stockwise Products](screeenshots/PRODUCT.png)

### Categories

![Stockwise Categories](screeenshots/CATEGORIES.png)

### Suppliers

![Stockwise Suppliers](screeenshots/SUPPLIER.png)

### Stock Operations and Stock Movements

![Stockwise Stock Movements](screeenshots/STOCK-MOVEMENT.png)

### Analytics

![Stockwise Analytics](screeenshots/ANALYTICS.png)

### User Management

![Stockwise User Management](screeenshots/USER.png)

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, Vite 8, JavaScript |
| **Styling & UI** | Tailwind CSS v4, Lucide React |
| **Routing** | React Router |
| **Data Visualization** | Recharts (lazy-loaded chart chunks) |
| **Backend** | Python, FastAPI, Uvicorn |
| **Database** | PostgreSQL |
| **ORM & Migrations** | SQLAlchemy 2.x, Alembic |
| **Authentication & Security** | JWT (`PyJWT`), Argon2 (`argon2-cffi`), Pydantic validation |
| **Rate Limiting** | In-memory limiter with Redis backend support |
| **Testing & Tooling** | pytest, HTTPX, Vitest, React Testing Library, oxlint |

---

## System Architecture

Stockwise follows a decoupled client-server architecture with clear separation of concerns:

```text
┌─────────────────────────────────────┐
│   React 19 + Vite Frontend (:5173)  │
│  Pages · Components · Hooks · API   │
└──────────────────┬──────────────────┘
                   │ REST / JSON (Bearer JWT)
                   │ /api/v1/* (Vite proxy in dev)
┌──────────────────▼──────────────────┐
│     FastAPI Backend (:8001)         │
│  Endpoints → Services → Schemas     │
│  Auth · RBAC · Rate Limit · Headers │
└──────────────────┬──────────────────┘
                   │ SQLAlchemy 2.x + psycopg
┌──────────────────▼──────────────────┐
│     PostgreSQL Database             │
│  Constraints · Indexes · Alembic    │
└─────────────────────────────────────┘
```

- **Backend layers:** `endpoints/` handle HTTP routing and authorization dependencies; `services/` implement business logic and transaction boundaries; `schemas/` enforce strict Pydantic request/response validation; `models/` define SQLAlchemy entities, check constraints, foreign keys, and functional unique indexes; `core/` centralizes config validation, security, rate limiting, and database isolation guards.
- **Frontend layers:** `pages/` implement route views; `components/` provide reusable UI, layout, modal, chart, and auth guards; `hooks/` manage API lifecycles, motion preferences, and toasts; `lib/api.js` centralizes authenticated fetch calls and normalized error handling.

---

## Complete Project Structure

```text
stockwise-inventory-management/
├── .gitignore
├── README.md
├── screeenshots/
│   ├── ANALYTICS.png
│   ├── CATEGORIES.png
│   ├── DASHBOARD.png
│   ├── PRODUCT.png
│   ├── STOCK-MOVEMENT.png
│   ├── SUPPLIER.png
│   └── USER.png
├── backend/
│   ├── .env.demo.example
│   ├── .env.example
│   ├── .env.test.example
│   ├── .gitignore
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── cli.py
│   │   ├── demo_seed.py
│   │   ├── demo_server.py
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── deps.py
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── router.py
│   │   │       └── endpoints/
│   │   │           ├── __init__.py
│   │   │           ├── auth.py
│   │   │           ├── categories.py
│   │   │           ├── dashboard.py
│   │   │           ├── health.py
│   │   │           ├── products.py
│   │   │           ├── stock.py
│   │   │           ├── suppliers.py
│   │   │           └── users.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── client_ip.py
│   │   │   ├── config.py
│   │   │   ├── demo_database.py
│   │   │   ├── rate_limit.py
│   │   │   ├── security.py
│   │   │   └── test_database.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── session.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── category.py
│   │   │   ├── product.py
│   │   │   ├── stock_movement.py
│   │   │   ├── supplier.py
│   │   │   └── user.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── category.py
│   │   │   ├── dashboard.py
│   │   │   ├── product.py
│   │   │   ├── stock.py
│   │   │   ├── supplier.py
│   │   │   └── user.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── auth_service.py
│   │       ├── category_service.py
│   │       ├── dashboard_service.py
│   │       ├── product_service.py
│   │       ├── stock_service.py
│   │       ├── supplier_service.py
│   │       └── user_service.py
│   ├── migrations/
│   │   ├── README
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 43210b1812b7_create_core_inventory_tables.py
│   │       ├── 1b1d6f44b84b_add_stock_movement_reference_number.py
│   │       ├── 668eb0e9ad2b_enforce_unique_normalized_supplier_names.py
│   │       ├── 7a3c9e5d1f20_enforce_unique_normalized_category_names.py
│   │       └── 8b4d0f6e2a31_enforce_unique_normalized_product_skus.py
│   └── tests/
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_categories.py
│       ├── test_config.py
│       ├── test_dashboard.py
│       ├── test_demo_database.py
│       ├── test_demo_seed.py
│       ├── test_products.py
│       ├── test_rate_limit.py
│       ├── test_stock.py
│       ├── test_suppliers.py
│       └── test_users.py
└── frontend/
    ├── .env.example
    ├── .gitignore
    ├── .oxlintrc.json
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── vercel.json
    ├── vite.config.js
    ├── public/
    │   └── favicon.svg
    └── src/
        ├── App.jsx
        ├── index.css
        ├── main.jsx
        ├── __tests__/
        │   ├── auth-routing.test.jsx
        │   ├── categories.test.jsx
        │   ├── dashboard.test.jsx
        │   ├── mobile-drawer.test.jsx
        │   ├── products.test.jsx
        │   ├── shared-components.test.jsx
        │   ├── stock-movements.test.jsx
        │   ├── suppliers.test.jsx
        │   └── users.test.jsx
        ├── auth/
        │   ├── AuthProvider.jsx
        │   ├── authContext.js
        │   └── useAuth.js
        ├── components/
        │   ├── ErrorBoundary.jsx
        │   ├── ErrorBoundary.test.jsx
        │   ├── auth/
        │   │   ├── AdminRoute.jsx
        │   │   └── ProtectedRoute.jsx
        │   ├── categories/
        │   │   ├── CategoryFormModal.jsx
        │   │   └── DeleteCategoryModal.jsx
        │   ├── charts/
        │   │   ├── CategoryDistributionChart.jsx
        │   │   └── StockMovementChart.jsx
        │   ├── layout/
        │   │   ├── AppLayout.jsx
        │   │   ├── Sidebar.jsx
        │   │   └── Topbar.jsx
        │   ├── products/
        │   │   ├── DeleteProductModal.jsx
        │   │   ├── ProductFormModal.jsx
        │   │   ├── ProductStatusBadge.jsx
        │   │   └── productHelpers.js
        │   ├── stock/
        │   │   └── StockChangeModal.jsx
        │   ├── suppliers/
        │   │   ├── DeleteSupplierModal.jsx
        │   │   └── SupplierFormModal.jsx
        │   └── ui/
        │       ├── DateRangeFilter.jsx
        │       ├── Dropdown.jsx
        │       ├── Modal.jsx
        │       ├── Skeleton.jsx
        │       ├── ToastProvider.jsx
        │       └── toastContext.js
        ├── hooks/
        │   ├── useApiResource.js
        │   ├── useCountUp.js
        │   ├── usePresence.js
        │   ├── useReducedMotion.js
        │   └── useToast.js
        ├── lib/
        │   ├── api.js
        │   └── format.js
        ├── pages/
        │   ├── Analytics.jsx
        │   ├── Categories.jsx
        │   ├── Dashboard.jsx
        │   ├── Login.jsx
        │   ├── ProductDetail.jsx
        │   ├── Products.jsx
        │   ├── StockMovements.jsx
        │   ├── Suppliers.jsx
        │   └── Users.jsx
        └── test/
            ├── setup.js
            └── utils.jsx
```

*(Note: Real local environment files such as `.env`, `.env.test`, `.env.demo`, and `.env.demo.local` are excluded from version control via `.gitignore`.)*

---

## Installation and Local Setup

### Prerequisites

- **Node.js** 20+ and npm
- **Python** 3.11+
- **PostgreSQL** 14+

### Backend Setup

Run these commands from the project root.

**Windows (PowerShell):**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
```

**Windows (Git Bash), macOS, or Linux:**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Git Bash on Windows
# source .venv/bin/activate # macOS/Linux
pip install -r requirements-dev.txt
cp .env.example .env
```

Create the PostgreSQL database and user:

```sql
CREATE USER stockwise WITH PASSWORD 'yourpassword';
CREATE DATABASE stockwise OWNER stockwise;
```

Update `backend/.env` with your local values. At minimum, configure:

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `CORS_ORIGINS`

Apply database migrations and optionally create the first administrator account:

```bash
alembic upgrade head
python -m app.cli create-admin --full-name "Root Admin" --email admin@example.com
```

### Frontend Setup

Open a second terminal from the project root:

```bash
cd frontend
npm install
cp .env.example .env
```

On Windows Command Prompt or PowerShell, use `copy .env.example .env`.

---

## Running the Application

Start the backend from `backend/`:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Start the frontend from `frontend/`:

```bash
npm run dev
```

Local URLs:

- **Frontend:** `http://127.0.0.1:5173`
- **Backend health check:** `http://127.0.0.1:8001/api/v1/health`
- **API documentation (development):** `http://127.0.0.1:8001/docs`

---

## Testing and Verification Results

Backend tests run exclusively against the isolated `stockwise_test_db` database and include fail-closed identity guards so they never touch development data.

| Check | Result |
| --- | --- |
| Backend test suite (`pytest -q`) | `247 passed` |
| Frontend test suite (`npm test`) | `68 passed across 10 files` |
| Frontend lint (`npm run lint`) | `0 warnings and 0 errors` |
| Frontend production build (`npm run build`) | Successful |
| Alembic migrations | `5` revisions |
| Schema consistency (`alembic check`) | No new upgrade operations detected |

### Useful Commands

Backend (from `backend/`):

```bash
pytest -q
alembic -x database=test current
alembic -x database=test heads
alembic -x database=test check
```

Frontend (from `frontend/`):

```bash
npm test
npm run lint
npm run build
```

---

## Security Features

- **Password & Token Security:** `Argon2` password hashing (`argon2-cffi`) and signed JWT access tokens (`PyJWT`) with strict algorithm and expiration validation.
- **Role-Based Access Control:** Backend dependency guards enforce `ADMIN`-only access on mutating inventory routes and user management endpoints.
- **Data Privacy:** Stock movement and dashboard activity responses return only minimal creator summaries (`id` and `full_name`) with no email or password hash exposure.
- **Database Integrity:** Row-level locking on stock changes, nonnegative check constraints, `RESTRICT` foreign keys on stock history, and normalized functional unique indexes (`lower(btrim(...))`) for supplier names, category names, and product SKUs.
- **Hardened API Configuration:** Strict startup validation for secrets, token lifetimes, `CORS_ORIGINS`, `TRUSTED_PROXY_IPS`, and `REDIS_URL`.
- **HTTP Security Headers:** API responses include `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`, and HTTPS HSTS headers in production mode. Frontend configuration (`vercel.json`) includes Content Security Policy and matching security headers.
- **Rate Limiting:** Redis-backed rate limiting support with safe structured fallback logging that omits URLs, credentials, and user data.
- **Environment Hygiene:** Real `.env` files (`.env`, `.env.test`, `.env.demo`, `.env.demo.local`) are excluded from Git; only sanitized `.env*.example` templates are tracked.

---

## Demo Environment

Stockwise includes a completely isolated local demo environment so presentations and walkthroughs never touch development or test databases.

| Component | Configuration |
| --- | --- |
| **Database** | `stockwise_demo_db` (role `stockwise_demo`, loopback port `5432`) |
| **Backend Server** | `http://127.0.0.1:8002` (`python -m app.demo_server`) |
| **Frontend Server** | `http://localhost:5174` (`npm run dev -- --mode demo`) |
| **Demo-Only CORS** | Allows `http://localhost:5174` and `http://127.0.0.1:5174` |

### Fictional Seeded Dataset

The idempotent, atomic seed command (`python -m app.demo_seed`) prompts securely for demo passwords via `getpass` and populates:

- **3 users** (1 `ADMIN`, 2 `STAFF`) using fictional `@example.com` addresses
- **6 categories** (`Office Supplies`, `Electronics`, `Packaging`, `Cleaning`, `Safety Equipment`, `Storage`)
- **5 suppliers**
- **24 products** with unique normalized SKUs, realistic prices, and reorder levels
- **50 stock movements** spanning the last 90 days, including normal stock, low-stock, and out-of-stock scenarios

### Demo Isolation & Safety

- All demo scripts enforce fail-closed URL validation and live PostgreSQL identity assertions (`stockwise_demo_db` / `stockwise_demo` / loopback / port `5432`) before any read or write.
- Alembic supports explicit demo mode via `alembic -x database=demo`.
- Demo configuration files (`backend/.env.demo` and `frontend/.env.demo.local`) are local-only and ignored by Git. No passwords or database URLs are stored in the repository.

---

## Future Improvements

- Verify Content Security Policy behavior interactively across all browser flows
- Add server-side category search and pagination for large catalogs
- Add token revocation or shorter-lived refresh-token handling
- Expand audit logging and CSV/PDF inventory report exports
- Continue routine dependency and security updates
