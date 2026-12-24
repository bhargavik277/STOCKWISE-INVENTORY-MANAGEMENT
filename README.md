# Stockwise — Inventory Management System

Stockwise is a full-stack inventory management platform for small and medium businesses. It helps teams track products, categories, stock levels, stock movements, suppliers and inventory analytics in one clean dashboard.

This project is built as part of the CODTECH internship program.

> **Current stage: Stage 14J — final local release cleanup and documentation (local implementation complete; production not deployed).**
> All planned application features are implemented: database models and migrations, JWT authentication, ADMIN-only user management (API, CLI bootstrap and `/users` page), dashboard and analytics, product catalog and detail view, categories, suppliers, and stock operations with low-stock inventory and immutable movement history. Stage 14D audited production infrastructure readiness. Stage 14E added Vercel SPA routing (`frontend/vercel.json`), corrected deployment and testing documentation, and changed the health endpoint to return HTTP 503 when PostgreSQL is unavailable. Stage 14E is complete. The Stage 14F read-only deployment preparation audit is complete: repository configuration for Render and Vercel is prepared, but production infrastructure is not provisioned and no production deployment has been completed. Stage 14G completed a read-only production-readiness security audit, and Stage 14G.1 implemented locally verifiable security hardening: stricter production configuration validation, security headers and CSP, structured rate-limit fallback logging, and pinned dependency files. Stage 14I added database-level SKU uniqueness with functional index `uq_products_sku_normalized` on `lower(btrim(sku))`. Stage 14I.1 independently audited that migration. Stage 14J updates documentation and local release hygiene. Production hosting verification, external security checks and infrastructure setup are still pending.

---

## Tech stack

| Layer          | Technology                                   |
| -------------- | -------------------------------------------- |
| Frontend       | React 19, Vite 8, JavaScript                 |
| Styling        | Tailwind CSS v4 (`@tailwindcss/vite`)        |
| Icons          | lucide-react                                 |
| Routing        | React Router                                 |
| Charts         | Recharts (stock movement bars, category distribution pie) |
| Backend        | Python, FastAPI, Uvicorn                     |
| Database       | PostgreSQL                                   |
| ORM            | SQLAlchemy 2.x                               |
| Migrations     | Alembic                                      |
| Auth           | JWT (PyJWT) + Argon2 hashing (argon2-cffi)   |

---

## Project structure

```text
stockwise-inventory-management/
├── backend/
│   ├── alembic.ini               # Alembic config (URL is read from .env)
│   ├── migrations/
│   │   ├── env.py                # Wired to app settings and Base.metadata
│   │   ├── script.py.mako
│   │   └── versions/             # 5 migrations: core tables, reference number, supplier names, category names, product SKUs
│   ├── app/
│   │   ├── main.py               # FastAPI app factory, CORS, security headers, root route
│   │   ├── cli.py                # create-admin command (no public admin signup)
│   │   ├── api/
│   │   │   ├── deps.py           # get_current_user, require_admin
│   │   │   └── v1/
│   │   │       ├── router.py     # Combines v1 endpoint routers
│   │   │       └── endpoints/    # auth, users, products, categories, suppliers, stock, dashboard, health
│   │   ├── core/
│   │   │   ├── config.py         # Typed settings and production validation
│   │   │   └── security.py       # Argon2 hashing, JWT create/decode
│   │   ├── db/
│   │   │   ├── base.py           # DeclarativeBase and naming convention
│   │   │   └── session.py        # Engine, SessionLocal, get_db dependency
│   │   ├── models/               # User, Category, Supplier, Product, StockMovement
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   └── services/             # Business logic and transactions
│   ├── tests/                    # pytest suite (conftest + 9 test modules, 247 tests)
│   ├── .env.example
│   ├── .gitignore
│   ├── pytest.ini
│   ├── requirements-dev.txt      # Test dependencies (includes production requirements)
│   └── requirements.txt          # Pinned production dependencies
├── frontend/
│   ├── public/favicon.svg
│   ├── src/
│   │   ├── auth/                 # AuthProvider, context, useAuth
│   │   ├── components/
│   │   │   ├── auth/             # ProtectedRoute, AdminRoute
│   │   │   ├── charts/           # Lazy-loaded Recharts components
│   │   │   ├── categories/       # Category form and delete dialogs
│   │   │   ├── layout/           # AppLayout, Sidebar, Topbar
│   │   │   ├── products/         # Product form, delete dialog, helpers, status badge
│   │   │   ├── stock/            # StockChangeModal (stock in / stock out)
│   │   │   ├── suppliers/        # Supplier form and delete dialogs
│   │   │   └── ui/               # Modal, Dropdown, Toast, Skeleton, DateRangeFilter
│   │   ├── hooks/                # useApiResource, usePresence, useReducedMotion, useCountUp, useToast
│   │   ├── lib/                  # api.js (fetch wrapper + endpoints), format.js
│   │   ├── pages/                # Login, Dashboard, Analytics, Products, ProductDetail, Categories,
│   │   │                         # Suppliers, StockMovements, Users
│   │   ├── __tests__/            # Vitest + Testing Library tests (10 files; 68 tests total)
│   │   ├── App.jsx               # Routes and role guards
│   │   ├── index.css             # Tailwind import + Stockwise theme tokens and motion
│   │   └── main.jsx              # React entry + BrowserRouter
│   ├── .env.example
│   ├── .gitignore
│   ├── index.html
│   ├── package.json
│   ├── vercel.json               # Vercel SPA rewrite and security headers
│   └── vite.config.js            # React + Tailwind plugins, /api dev proxy
├── .gitignore
└── README.md
```
**Why this structure?**

- **Frontend and backend are separate folders.** Each one has its own dependencies, environment file and run command. You can start, test or deploy them on their own.
- **Backend code is grouped by job.** `api` holds routes, `core` holds settings, `db` holds the database setup, `models` holds tables, `schemas` holds validation and `services` holds business logic. Each folder has one clear purpose.
- **All settings come from `.env`.** `app/core/config.py` reads them once and validates them, so no secrets live in the code. Alembic uses the same `DATABASE_URL`.
- **Tailwind v4 uses CSS configuration.** The theme (colours, font, shadow, animation) lives in `src/index.css` under `@theme`. No `tailwind.config.js` file is needed.
- **The dev server proxies `/api` to FastAPI.** The frontend calls `/api/v1/...` and Vite forwards it to `http://127.0.0.1:8001` (or `VITE_API_PROXY_TARGET` if set). This avoids CORS problems during development.

---

## Prerequisites

- **Node.js 20+** and npm
- **Python 3.11+**
- **PostgreSQL 14+** running locally (or a connection string to a Postgres server)
- Git (optional, for version control)

> PostgreSQL is required for the app and for Alembic. The development setup uses PostgreSQL 19 with a dedicated `stockwise` role and `stockwise_db` database. The API health check returns HTTP 200 with `"status": "ok"` and `"database": "connected"` when PostgreSQL is reachable. It returns HTTP 503 with `"status": "error"` and `"database": "unavailable"` when PostgreSQL is down or `DATABASE_URL` is wrong. Never point development or tests at an unrelated database.

---

## Backend setup

Run these commands from the project root.

### 1. Create and activate a virtual environment

```bash
cd backend
python -m venv .venv
```

Windows (PowerShell or cmd):

```powershell
.venv\Scripts\activate
```

Windows (Git Bash):

```bash
source .venv/Scripts/activate
```

macOS / Linux:

```bash
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements-dev.txt
```

`requirements-dev.txt` includes the pinned production dependencies from `requirements.txt` plus `pytest` and `httpx`. Use it for local development and tests. Render installs only `requirements.txt`.

### 3. Create your environment file

```bash
cp .env.example .env
```

On Windows cmd/PowerShell you can use `copy .env.example .env`.

Open `backend/.env` and set real local values:

| Variable                     | Purpose                                                          | Example                                                          |
| ---------------------------- | ---------------------------------------------------------------- | ---------------------------------------------------------------- |
| `DATABASE_URL`               | PostgreSQL connection string (`postgresql+psycopg://...`)        | `postgresql+psycopg://stockwise:yourpassword@localhost:5432/stockwise` |
| `JWT_SECRET_KEY`             | Secret used to sign login tokens. Generate a long random string. | Run `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `CORS_ORIGINS`               | Frontend origins allowed to call the API (comma-separated)       | `http://localhost:5173,http://127.0.0.1:5173`                    |
| `ACCESS_TOKEN_EXPIRE_MINUTES`| Login token lifetime in minutes                                  | `30`                                                             |

Do not commit `.env`. It is already listed in `.gitignore`.

### 4. Create the database (when PostgreSQL is ready)

Create a user and database in PostgreSQL, for example:

```sql
CREATE USER stockwise WITH PASSWORD 'yourpassword';
CREATE DATABASE stockwise OWNER stockwise;
```

Then check the connection:

```bash
python -c "from app.db.session import engine; from sqlalchemy import text; print(engine.connect().execute(text('SELECT 1')).scalar())"
```

It should print `1`.

### 5. Run the API server

The local backend uses port **8001**. Port 8000 can fail on Windows with WinError 10013.

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

- API health check: <http://127.0.0.1:8001/api/v1/health>
- Interactive docs (Swagger UI): <http://127.0.0.1:8001/docs>

Expected health response when PostgreSQL is connected:

```json
{
  "status": "ok",
  "service": "Stockwise API",
  "version": "0.1.0",
  "environment": "development",
  "database": "connected"
}
```

### Auth endpoints

| Method | Path                       | Access        | Purpose                                              |
| ------ | -------------------------- | ------------- | ---------------------------------------------------- |
| POST   | `/api/v1/auth/register`    | Public        | Create a STAFF account (`full_name`, `email`, `password`) |
| POST   | `/api/v1/auth/login`       | Public        | Check email and password, return a JWT access token  |
| GET    | `/api/v1/auth/me`          | Signed in     | Return the current user (`Authorization: Bearer <token>`) |

Public registration always creates a `STAFF` user. Extra fields such as `role` are rejected.
Reusable dependencies `CurrentUser` and `AdminUser` in `app/api/deps.py` protect later routes.

### Create the initial administrator

Public registration creates STAFF users only. To create the first ADMIN account, run this from `backend` with the virtual environment active:

```bash
python -m app.cli create-admin --full-name "Root Admin" --email admin@example.com
```

The command prompts for the password twice without echo. You can omit `--full-name` and `--email` to be prompted for them too. The command never accepts a password as an argument and never prints a password. It validates input with the same rules as the API, refuses a duplicate email, and does not change existing users. No administrator is created automatically at startup.

### User management endpoints

Only `ADMIN` can call these endpoints. STAFF users receive 403 and requests without a valid token receive 401. Responses never include password hashes, tokens or other sensitive fields.

| Method | Path                                | Purpose |
| ------ | ----------------------------------- | ------- |
| GET    | `/api/v1/users`                     | Paginated list with `page`, `page_size` (maximum 100), `search` (full name or email), `role` and `is_active` filters |
| GET    | `/api/v1/users/{user_id}`           | User details |
| POST   | `/api/v1/users`                     | Create a STAFF account (`full_name`, `email`, `password`). The role is fixed to STAFF. |
| PATCH  | `/api/v1/users/{user_id}`           | Update `full_name` and/or `email` |
| PATCH  | `/api/v1/users/{user_id}/status`    | Activate or deactivate an account (`is_active` boolean) |
| PATCH  | `/api/v1/users/{user_id}/role`      | Change role (`ADMIN` or `STAFF`) |

Passwords use the existing Argon2 hashing. Duplicate emails return 409, including database race conditions. An inactive user cannot log in and existing tokens are rejected. An admin cannot deactivate themselves or change their own role, and the last active administrator cannot be removed or demoted. Role and status changes take effect at once because tokens carry the role and the API checks the stored account on each request.

### Category endpoints

Any signed-in user can read. Only `ADMIN` can create, update or delete.

| Method | Path                               | Access        | Purpose                         |
| ------ | ---------------------------------- | ------------- | ------------------------------- |
| GET    | `/api/v1/categories`               | Signed in     | List categories sorted by name  |
| GET    | `/api/v1/categories/{category_id}` | Signed in     | Category details                |
| POST   | `/api/v1/categories`               | ADMIN         | Create category (`name`, optional `description`) |
| PUT    | `/api/v1/categories/{category_id}` | ADMIN         | Update category (`name`, optional `description`) |
| DELETE | `/api/v1/categories/{category_id}` | ADMIN         | Delete category. Products stay and their `category_id` becomes empty. |

Names are unique without regard to letter case or leading/trailing spaces. A duplicate name returns 409. A missing category returns 404.

### Product endpoints

Any signed-in user can read. Only `ADMIN` can create, update or delete.

| Method | Path                             | Access        | Purpose                         |
| ------ | -------------------------------- | ------------- | ------------------------------- |
| GET    | `/api/v1/products`               | Signed in     | Paginated list with `page`, `page_size`, `search` (name or SKU) and `category_id` filters |
| GET    | `/api/v1/products/{product_id}`  | Signed in     | Product details                 |
| POST   | `/api/v1/products`               | ADMIN         | Create product. Stock starts at 0. |
| PUT    | `/api/v1/products/{product_id}`  | ADMIN         | Update product (`name`, `sku`, `unit_price`, `reorder_level`, optional `description`, `category_id`, `supplier_id`) |
| DELETE | `/api/v1/products/{product_id}`  | ADMIN         | Delete product. Returns 409 if stock movements exist. |

SKUs are trimmed, upper-cased and unique without regard to letter case or leading/trailing spaces. A functional unique index on `lower(btrim(sku))` blocks duplicates in the database. A duplicate SKU returns 409. A missing category or supplier returns 422. `quantity_on_hand` is not accepted in create or update requests (422).

### Supplier endpoints

Any signed-in user can read. Only `ADMIN` can create, update or delete.

| Method | Path                               | Access        | Purpose                         |
| ------ | ---------------------------------- | ------------- | ------------------------------- |
| GET    | `/api/v1/suppliers`                | Signed in     | Paginated list with `page`, `page_size` and `search` (name) |
| GET    | `/api/v1/suppliers/{supplier_id}`  | Signed in     | Supplier details                |
| POST   | `/api/v1/suppliers`                | ADMIN         | Create supplier (`name`, optional `contact_person`, `email`, `phone`, `address`) |
| PUT    | `/api/v1/suppliers/{supplier_id}`  | ADMIN         | Replace supplier fields         |
| DELETE | `/api/v1/suppliers/{supplier_id}`  | ADMIN         | Delete supplier. Products stay and their `supplier_id` becomes empty. |

Supplier names are unique without regard to letter case or surrounding spaces. A unique functional index on `lower(btrim(name))` blocks duplicates in the database, and the API returns 409. A missing supplier returns 404.

### Stock endpoints

Any signed-in user can read stock history and low stock. Only `ADMIN` can change stock.

| Method | Path                                     | Access        | Purpose                         |
| ------ | ---------------------------------------- | ------------- | ------------------------------- |
| POST   | `/api/v1/stock/in`                       | ADMIN         | Add stock (`product_id`, `quantity`, optional `reference_number`, `notes`) |
| POST   | `/api/v1/stock/out`                      | ADMIN         | Remove stock. Returns 409 if stock is too low. |
| GET    | `/api/v1/stock/movements`                | Signed in     | Paginated history, newest first. Filters: `product_id`, `movement_type`, `start_date`, `end_date` |
| GET    | `/api/v1/stock/movements/{movement_id}`  | Signed in     | One movement record           |
| GET    | `/api/v1/stock/low-stock`                | Signed in     | Paginated list of products with `quantity_on_hand <= reorder_level` |

Stock operations lock the product row (`SELECT ... FOR UPDATE`), update `quantity_on_hand` and add the movement in one transaction. Movement records have no update or delete endpoints.

### Dashboard analytics endpoints

Any signed-in user (ADMIN or STAFF) can read dashboard analytics.

| Method | Path                                         | Access     | Purpose |
| ------ | -------------------------------------------- | ---------- | ------- |
| GET    | `/api/v1/dashboard/overview`                 | Signed in  | Totals: products, categories, suppliers, units in stock, inventory value, low-stock and out-of-stock counts |
| GET    | `/api/v1/dashboard/stock-movements`          | Signed in  | Daily STOCK_IN and STOCK_OUT totals in UTC. Query `start_date` and `end_date` (`YYYY-MM-DD`, inclusive). Defaults to the last 30 UTC days. Days with no movements return zero values. |
| GET    | `/api/v1/dashboard/category-distribution`    | Signed in  | Product count, units and inventory value by category. Uncategorized products appear as a separate `Uncategorized` group. |
| GET    | `/api/v1/dashboard/low-stock`                | Signed in  | Paginated low-stock products with category name. Query `page` and `page_size` (maximum 100). |
| GET    | `/api/v1/dashboard/recent-activity`          | Signed in  | Latest stock movements, newest first. Query `limit` from 1 to 100 (default 10). User data is limited to id and full name. |

Inventory value uses `unit_price × quantity_on_hand` in SQL with Decimal-safe results. Low-stock products use `quantity_on_hand <= reorder_level`. Out-of-stock products use `quantity_on_hand = 0`.

### Run backend tests

**Safety requirement:** tests run only against the isolated local PostgreSQL database `stockwise_test_db` on port 5432. `tests/conftest.py` loads `TEST_DATABASE_URL` and fails closed before importing the app if the URL is missing or does not name exactly `stockwise_test_db` on a local host. A second runtime guard checks `current_database()` and the server port on the opened connection. Each test runs in an outer transaction that is rolled back. The development `.env` is not changed.

Setup:

1. A PostgreSQL administrator creates the database and gives the app role access (the local `stockwise` role has no `CREATEDB` right):

   ```sql
   CREATE DATABASE stockwise_test_db OWNER stockwise;
   ```

2. Copy `backend/.env.test.example` to `backend/.env.test` and set `TEST_DATABASE_URL` there. `backend/.env.test` is ignored by git. You can also export `TEST_DATABASE_URL` in the shell; the environment variable takes precedence over the file. `JWT_SECRET_KEY` and other app settings still come from `backend/.env`.

   ```bash
   # backend/.env.test (never commit this file)
   TEST_DATABASE_URL=postgresql+psycopg://stockwise:YOUR_ENCODED_TEST_DB_PASSWORD@localhost:5432/stockwise_test_db
   ```

   **Special characters in the password:** percent-encode the password before you put it in the URL. Encode `@` as `%40`, `#` as `%23`, `%` as `%25`, `/` as `%2F` and `:` as `%3A`. Use this command to encode a password without printing it to a log:

   ```bash
   python -c "import urllib.parse, getpass; print(urllib.parse.quote(getpass.getpass('Test DB password: '), safe=''))"
   ```

   Put the encoded result in `TEST_DATABASE_URL`. Do not put the raw password in the URL, because `@`, `#`, `%`, `/` and `:` change how the URL is parsed.

3. Apply migrations to the test database only (the dev database is not touched):

   ```bash
   cd backend
   alembic -x database=test upgrade head
   ```

4. Run the suite and then confirm `stockwise_db` counts are unchanged:

   ```bash
   pytest -q
   ```

Routine development migrations still use `alembic upgrade head` without `-x database=test` and read `DATABASE_URL` from `backend/.env`.

### Alembic (migrations)

Alembic uses `Base.metadata` and `DATABASE_URL` from `.env`. The migrations are:

1. Create the five core tables.
2. Add `stock_movements.reference_number`.
3. Add the unique supplier name index on `lower(btrim(name))` after checking existing rows for conflicts.
4. Replace the case-sensitive category name constraint with a unique index on `lower(btrim(name))` after checking existing rows for conflicts.
5. Replace the case-sensitive product SKU constraint with a functional unique index on `lower(btrim(sku))` after checking existing rows for conflicts (Stage 14I, revision `8b4d0f6e2a31`).

Use these commands against the development database:

```bash
alembic current
alembic heads
alembic check
alembic history
alembic upgrade head
```

Use these commands against the isolated test database only:

```bash
alembic -x database=test current
alembic -x database=test heads
alembic -x database=test check
alembic -x database=test upgrade head
```

---

## Frontend setup

Open a second terminal.

```bash
cd frontend
npm install
```

Optional: create a local environment file (defaults already work for local development):

```bash
cp .env.example .env
```

| Variable                 | Default                      | Purpose                                                       |
| ------------------------ | ---------------------------- | ------------------------------------------------------------- |
| `VITE_API_BASE_URL`      | `/api/v1`                    | API path. `/api/v1` uses the Vite dev proxy.                  |
| `VITE_API_DOCS_URL`      | `http://127.0.0.1:8001/docs` | Local development target of the "API docs" link. Leave empty in production. |
| `VITE_API_PROXY_TARGET`  | `http://127.0.0.1:8001`      | Backend address for the Vite dev proxy. Restart Vite after a change. |

Start the dev server:

```bash
npm run dev
```

Open <http://127.0.0.1:5173>. The dashboard shows live inventory data from the FastAPI service and PostgreSQL.

### User management page

Create an administrator first with `python -m app.cli create-admin` from `backend`, then sign in as that user and open `/users`.

The page uses the ADMIN-only user endpoints and includes:

- Paginated user list with search by name or email and role/status filters. Filters and pagination use backend query parameters.
- Create a STAFF account with a password. Passwords are only entered in the create dialog.
- Edit a user's name and email.
- Change a user's role between ADMIN and STAFF, with a confirmation dialog.
- Activate or deactivate an account, with a confirmation dialog.

STAFF users do not see the Users navigation link and are redirected away from `/users`. The backend still checks every request. The UI disables self-role changes and self-deactivation, explains the last-active-administrator rule when the API returns a conflict, and has no delete action because the backend has no delete endpoint.

### Products page

`/products` shows the product catalog and `/products/:id` shows one product. Both pages are available to ADMIN and STAFF users.

- Paginated product list with backend search by name or SKU, category filter and clear filters.
- Product details show category, supplier, unit price, current stock, reorder level, stock status and description.
- ADMIN users can create, edit and delete products. STAFF users only view the list and details.
- Product forms never send `quantity_on_hand`. New products start at zero stock, and stock changes use the stock-in/stock-out endpoints.
- Deleting a product with stock movements is refused by the server, and the UI explains the conflict.

### Categories page

`/categories` lists all categories for ADMIN and STAFF users.

- The categories endpoint returns one sorted list with no search or pagination parameters, so search runs in the browser and no pagination controls are shown.
- The response has no product count field, so the page shows name, description and created date only.
- ADMIN users can create, edit and delete categories. STAFF users can view and search only.
- Duplicate names are rejected by the server without regard to capital letters, and the dialog shows the conflict message.
- Deleting a category keeps its products. The backend clears the category link and the products become uncategorized; the delete dialog explains this before confirming.

### Suppliers page

`/suppliers` lists suppliers for ADMIN and STAFF users. The Suppliers sidebar entry is visible to both roles because supplier reads are open to every signed-in user.

- The suppliers endpoint returns a paginated list, so the page uses server-side search by name (350 ms debounce) and server-side pagination with 10 rows per page, Previous/Next buttons and a result range.
- Rows show name, created date, contact person, email, phone and address. Missing values show "Not provided".
- ADMIN users can create, edit and delete suppliers. STAFF users can view, search and change pages only; the create button and row actions are hidden.
- The form follows the supplier schema limits: name is required and up to 150 characters, names are compared without regard to capital letters, contact person is up to 150 characters, email must be valid, phone is up to 50 characters using digits, spaces and `+ ( ) . -` with at least one digit, and address is up to 2000 characters.
- Duplicate names return 409 and the dialog shows the conflict message.
- Deleting a supplier keeps its products and their stock history. The products' `supplier_id` becomes empty (`ON DELETE SET NULL`). The delete dialog explains this before confirming.

### Stock operations page

`/stock-movements` shows low-stock inventory and movement history for ADMIN and STAFF users, and lets ADMIN users record stock in and stock out.

- **Low-stock inventory** uses `GET /api/v1/stock/low-stock` with 5 rows per page and Previous/Next paging. Rows show product name, SKU, available quantity, reorder level and a status badge. Items with zero units show **Out of stock** (rose) and other items show **Low stock** (amber). When no product is at or below its reorder level, the page shows an "All products have enough stock" empty state.
- **Movement history** uses `GET /api/v1/stock/movements` with 10 rows per page, newest first. Rows show product, SKU, movement type, signed quantity, reference number, notes, the user who recorded it and the timestamp. Missing reference or notes show a muted placeholder. The list has no edit or delete actions.
- History filters: product, movement type and a From/To date range. Dates are sent as UTC day boundaries so the whole end day is included. An invalid range shows an inline notice and can be cleared. **Clear filters** resets everything.
- Product filter and stock form product pickers load up to 100 products from `GET /api/v1/products` and support server-side search by name or SKU. When more products exist, a hint tells the user to search to narrow the list.
- **ADMIN only:** **Stock in** and **Stock out** open a modal that sends `product_id`, `quantity`, optional `reference_number` and optional `notes` to `POST /api/v1/stock/in` or `POST /api/v1/stock/out`. Stock in is shown in emerald and explains that stock increases; stock out is shown in rose, shows the available quantity and explains that stock decreases. The form validates whole numbers from 1 to 2,147,483,647, prevents duplicate submits while a request runs, and shows 409 insufficient stock messages clearly.
- **STAFF** can view low-stock inventory and movement history, including filters and paging, but the stock buttons and stock dialogs are hidden. The backend still rejects stock changes from STAFF tokens.

Other scripts:

```bash
npm run build    # Production build into frontend/dist
npm run preview  # Preview the production build
npm run lint     # Run Oxlint (0 warnings, 0 errors on the current suite)
npm test         # Run Vitest (68 tests across 10 files on the current suite)
```

---

## Local developer verification

Run these commands from the listed directory. Use only `stockwise_test_db` for backend tests and Alembic checks.

Backend:

```bash
cd backend
python -m venv .venv
pip install -r requirements-dev.txt
cp .env.example .env
cp .env.test.example .env.test
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
pytest -q
alembic -x database=test current
alembic -x database=test heads
alembic -x database=test check
```

Frontend:

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
npm test
npm run lint
npm run build
```

Do not print or commit values from `.env` or `.env.test`.

## Testing

### Locally verified (last run: Stage 14G.1)

The backend suite and Alembic check use only the isolated `stockwise_test_db` database. Never run them against `stockwise_db` or the Inkspire database.

- **Backend:** `pytest -q` from `backend` — **247 passed** across 9 test modules (auth, users, categories, suppliers, products, stock, dashboard, rate limiting and configuration), including production configuration, security-header and Stage 14I SKU uniqueness tests. See "Run backend tests" above for the isolated test database rules.
- **Alembic check:** `alembic -x database=test check` using only `stockwise_test_db` — **No new upgrade operations detected** (Stage 14E; no model or migration changes in later stages).
- **Frontend tests:** `npm test` from `frontend` — **68 passed across 10 files** using Vitest and React Testing Library.
- **Frontend lint:** `npm run lint` (Oxlint) — **0 warnings and 0 errors**.
- **Frontend production build:** `npm run build` — **passed**, output in `frontend/dist`.
- **Vercel configuration:** `frontend/vercel.json` parses as valid JSON, preserves the supported SPA rewrite, and defines CSP and security headers.
- **Security hardening:** focused tests cover production Redis TLS, HTTPS CORS, secret separation, JWT lifetime bounds, backend security headers, and structured secret-safe fallback logging. The built `index.html` has no inline scripts. CSP and header behavior in a real browser are not yet verified.

### Production verification still pending

Local checks do not prove production hosting behavior. Before release, verify:

- Render build and start with production environment variables and the selected Python runtime.
- Production PostgreSQL migrations, initial ADMIN creation, and health check behavior (`200` when connected, `503` when unavailable).
- Managed Redis TLS connection, Lua/`EVAL` execution, rate-limit keys, TTL/`Retry-After`, and structured fail-open logging and monitoring.
- PostgreSQL provider TLS configuration and connection verification.
- Vercel build with production `VITE_API_BASE_URL`, SPA deep links on refresh (`/products`, `/users`, `/categories`, `/suppliers`, `/stock-movements`, `/analytics`, and product detail), and no production docs link.
- Render trusted proxy verification: direct peer IP addresses/CIDRs, `X-Forwarded-For` and proxy-chain behavior, and staging checks of per-IP rate limits. Leave `TRUSTED_PROXY_IPS` empty until these facts are confirmed (Stage 14D F5 blocker). Do not guess ranges.
- Browser verification of the CSP and security headers on the built and deployed frontend, including Google Fonts, Recharts charts and modal styles. Tighten `connect-src` from `https:` to the exact backend origin once it is known.
- CORS from the exact Vercel origin and end-to-end smoke tests.

**Manual QA matrix:** sign in as ADMIN and STAFF, check loading/empty/error/retry states, form validation, 409 conflicts, pagination and filters, and the 390 / 768 / 1280 / 1440 px layouts.

## Pagination behavior

- Product list, supplier list, stock movement history, low-stock lists and user management use server-side pagination with `page` and `page_size`.
- `page_size` is limited to 100 where the endpoint documents that limit.
- A page beyond the last result returns an empty `items` array and the total count.
- The categories endpoint returns one sorted list without search or pagination parameters. Category search runs in the browser on that list.
- Dashboard recent activity uses a `limit` parameter from 1 to 100 (default 10).

## Normalization and database uniqueness

- Category names are compared without regard to letter case or leading/trailing spaces.
- Supplier names are compared without regard to letter case or leading/trailing spaces.
- Product SKUs are trimmed and upper-cased by the API, then compared without regard to letter case or leading/trailing spaces.
- The database enforces normalized uniqueness with functional unique indexes on `lower(btrim(name))` for suppliers and categories, and `lower(btrim(sku))` for products.
- Direct database writes that would create a normalized duplicate are rejected by these indexes.

## Current limitations

- Production infrastructure is not provisioned or deployed.
- No `render.yaml` is committed; Render is configured in the hosting dashboard.
- No production screenshots are committed.
- CSP and security headers are configured but have not been browser-verified.
- The access token is stored in browser `localStorage`; client-side logout does not revoke an already stolen JWT before expiry.
- The categories endpoint returns one sorted list and does not support server-side search or pagination.
- Automated backend tests require a local PostgreSQL `stockwise_test_db`.

## Screenshots

No screenshots are committed to this repository yet. Add real captures of the running app (Dashboard, Products, Stock operations, Suppliers, Users) under a `docs/screenshots/` folder when available. Do not add mock-up images.

## Deployment

The intended setup is a Render backend, a Vercel frontend, a managed PostgreSQL database and a managed Redis service. The repository contains `frontend/vercel.json` for Vercel SPA routing and security headers. It does not contain `render.yaml` or a production `.env`; configure Render and environment values in the hosting dashboards.

### Backend (Render)

- **Root directory:** `backend`
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health check path:** `/api/v1/health` — returns HTTP 200 with `"status": "ok"` and `"database": "connected"` when PostgreSQL is reachable. It returns HTTP 503 with `"status": "error"` and `"database": "unavailable"` when PostgreSQL is unavailable; no database URL, credentials or exception details are returned. Render treats `2xx`/`3xx` as healthy and `4xx`/`5xx` as unhealthy, so failed checks block deploys and repeated failures on a live service mark it unhealthy. A prolonged database outage can therefore cause Render to stop routing to the instance or restart it.
- **Environment variables:** `DATABASE_URL` (PostgreSQL URL with the `postgresql+psycopg://` prefix; enable your provider's TLS setting and verify it), `JWT_SECRET_KEY` (long random value, for example from `python -c "import secrets; print(secrets.token_urlsafe(48))"`), `RATE_LIMIT_EMAIL_KEY_SECRET` (dedicated long random value; must differ from `JWT_SECRET_KEY` in production), `REDIS_URL` (managed Redis URL; remote hosts must use `rediss://` in production, while loopback local configurations may use `redis://`), `CORS_ORIGINS` (explicit HTTPS origins, for example `https://your-app.vercel.app`; wildcard, `null`, localhost and loopback origins are rejected in production), `DEBUG=false`, `ENVIRONMENT=production`, `ALLOW_PUBLIC_REGISTRATION=false`, `ACCESS_TOKEN_EXPIRE_MINUTES=30` (production range 5 to 1440 minutes). Optional: `JWT_ALGORITHM=HS256` (or `HS384`/`HS512`) and `RATE_LIMIT_REDIS_TIMEOUT_SECONDS=0.5`; leave `TRUSTED_PROXY_IPS` empty until Render proxy behavior is verified. Keep secrets in the Render dashboard, never in git or logs.
- **Python runtime:** local verification runs on Python 3.14.6. All installed backend dependencies support Python 3.11 or newer, and the Render Python docs currently list Python 3.14.10 as the default and allow pinning a released version with a fully qualified `PYTHON_VERSION` environment variable or a `.python-version` file. Recommended explicit version for Render: set `PYTHON_VERSION=3.14.6` to match the locally tested interpreter. A runtime pin file is not committed yet.
- **Rate limiting:** production requires a managed Redis-compatible instance and a valid `REDIS_URL` with a host. Remote production hosts must use `rediss://`; `redis://` is allowed only for loopback local configurations. The `redis` Python package comes from `requirements.txt`. The managed Redis service must support Lua scripting (`EVAL`) because the rate limiter uses Lua scripts for atomic updates. Startup fails when these are missing or invalid. Set a dedicated strong `RATE_LIMIT_EMAIL_KEY_SECRET` for HMAC-hashed email keys; it must differ from `JWT_SECRET_KEY` in production, and startup fails when it is missing. `RATE_LIMIT_REDIS_TIMEOUT_SECONDS` defaults to `0.5`. If Redis is temporarily unavailable, the app fails open to a bounded in-memory fallback and logs a structured warning (`rate_limiter_storage_unavailable` with fallback, operation and error type only, never URLs, tokens, emails or credentials). Fallback counters are per process, are not shared between workers, can weaken limits across multiple workers, and are lost when Redis recovers. Set `TRUSTED_PROXY_IPS` only after verifying Render direct peer IPs/CIDRs, forwarded-header behavior and proxy-chain behavior; leave it empty to ignore all forwarded headers. Never use `*`, prefix length zero (`0.0.0.0/0` or `::/0`), guessed ranges, or arbitrary `X-Forwarded-For` values.
- **Rate-limit behavior:** login checks the per-IP limit before creating an atomic per-email reservation. Requests already blocked by an email limit or ADMIN-creation limit do not consume the other shared IP quota. A successful login releases only its own reservation and clears older failures while keeping failures from concurrent requests. The per-email limit is 5 failed attempts per 15 minutes; per-IP login is 20 attempts per 5 minutes.
- **Security headers:** API responses include `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `X-Frame-Options: DENY` and a restrictive `Permissions-Policy`. Production responses over HTTPS (direct or `X-Forwarded-Proto: https`) also include HSTS. Verify proxy scheme handling in staging.
- **PostgreSQL TLS:** enable TLS in your managed PostgreSQL provider and verify the connection in staging. The app requires a valid `postgresql+psycopg://` URL but does not enforce a provider-specific TLS query parameter, because valid providers use different options.
- **Migrations:** run `alembic upgrade head` from `backend` against the production database as a deliberate release step, after a backup. The app does not run migrations on startup.
- **Initial administrator:** run `python -m app.cli create-admin --full-name "Root Admin" --email admin@example.com` in the backend shell and enter the password at the prompts. There is no public admin registration.

### Frontend (Vercel)

- **Root directory:** `frontend`
- **Build command:** `npm run build`
- **Output directory:** `dist`
- **SPA rewrite:** `frontend/vercel.json` routes all unmatched paths to `/index.html` with `{ "source": "/(.*)", "destination": "/index.html" }`. Vercel applies a rewrite only when no static file or function matches the path, so files from the Vite build output in `dist` (for example `/assets/*.js`, `/assets/*.css` and `favicon.svg`) are served directly. Direct navigation and refresh work for `/products`, `/users`, `/categories`, `/suppliers`, `/stock-movements`, `/analytics`, product detail paths and other React Router routes.
- **Security headers and CSP:** `frontend/vercel.json` adds `Content-Security-Policy` (`default-src 'self'`, `script-src 'self'`, `style-src 'self' https://fonts.googleapis.com`, `font-src 'self' https://fonts.gstatic.com`, `img-src 'self' data:`, `connect-src 'self' https:`, `object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'none'`, `form-action 'self'`, `upgrade-insecure-requests`), `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy` and HSTS. There is no `unsafe-inline` or `unsafe-eval`. `connect-src` allows HTTPS until the exact backend origin is known; tighten it to that exact origin before release. Google Fonts are allowed by `style-src` and `font-src`. Check charts, inline style attributes and modal scroll lock in a real browser against this CSP before release; CSP compatibility is not yet browser-verified.
- **Token handling:** the access token is stored in browser `localStorage` and sent as a Bearer token. Logout clears the stored token and frontend user state, but client-side logout does not revoke an already stolen JWT. Tokens remain valid until expiry (default 30 minutes). Never log tokens.
- **Environment variables:**
  - `VITE_API_BASE_URL=https://<backend-host>/api/v1` — required in practice for production; must be the full HTTPS backend URL ending in `/api/v1`. Without it, requests target `/api/v1` on the Vercel origin and fail.
  - `VITE_API_DOCS_URL` — must be unset or empty in production because backend `/docs`, `/redoc` and `/openapi.json` are disabled in production. The top bar hides the docs link when this is empty; do not set it to `https://<backend-host>/docs`.
  - `VITE_API_PROXY_TARGET` — development-only target for the Vite dev proxy; do not set or rely on it in production.
- Sign out and sign in again after changing `VITE_API_BASE_URL`; Vite bakes it into the build.

### Release checklist

- [ ] Production PostgreSQL database created, provider TLS enabled and verified, and backed up before release.
- [ ] `alembic upgrade head` run and `alembic current` matches the head revision.
- [ ] Strong `JWT_SECRET_KEY` set on the backend; `.env` files are not committed.
- [ ] `CORS_ORIGINS` lists only real HTTPS frontend origin(s); no wildcard, `null`, localhost or loopback origin.
- [ ] `DEBUG=false` and `ENVIRONMENT=production`.
- [ ] `ACCESS_TOKEN_EXPIRE_MINUTES` is between 5 and 1440 minutes in production (default 30).
- [ ] Managed Redis is provisioned with TLS and Lua/`EVAL` support. `REDIS_URL` uses `rediss://` for remote hosts. Verify rate limiting, `Retry-After` and structured fallback logging/monitoring.
- [ ] `RATE_LIMIT_EMAIL_KEY_SECRET` is set to a strong random value that differs from `JWT_SECRET_KEY`, and it is never logged.
- [ ] Verify Render direct peer IPs/CIDRs, `X-Forwarded-For` and proxy-chain behavior, then set `TRUSTED_PROXY_IPS` only from confirmed data. Verify per-IP rate limits in staging. Never use wildcard trust, prefix length zero, guessed ranges, or arbitrary forwarded headers.
- [ ] Backend health check returns HTTP 200 with `"status": "ok"` and `"database": "connected"`; when PostgreSQL is unavailable it returns HTTP 503 with `"status": "error"` and `"database": "unavailable"` without leaking details.
- [ ] Initial ADMIN created with the CLI; test STAFF account created through the app.
- [ ] Frontend `VITE_API_BASE_URL` is the HTTPS backend URL ending in `/api/v1`, `VITE_API_DOCS_URL` is unset or empty, and the `frontend/vercel.json` SPA rewrite works on refresh for nested routes.
- [ ] Security headers and CSP are present on the deployed frontend and API; the CSP works in a browser (Google Fonts, charts, modal styles) and `connect-src` is tightened to the exact backend origin; HSTS is verified through Render/Vercel.
- [ ] `npm test`, `npm run lint` and `npm run build` pass.
- [ ] Smoke test: login, dashboard, products, categories, suppliers, stock in/out, movement history, users.
- [ ] Confirm tokens remain in `localStorage`, serve the frontend only over HTTPS, verify logout clears the browser token and user state, and note that client-side logout does not revoke an already stolen JWT. Never log tokens.

---

## Feature checklist

- [x] FastAPI backend with settings, CORS, health endpoint and consistent error responses
- [x] PostgreSQL schema with SQLAlchemy 2.x models and five Alembic migrations
- [x] JWT authentication with Argon2id password hashing and inactive-user rejection
- [x] ADMIN-only CLI bootstrap (`python -m app.cli create-admin`) and user management API/page
- [x] Role enforcement on the backend; STAFF sees read-only pages
- [x] Dashboard and analytics with live aggregates and lazy-loaded Recharts charts
- [x] Products list, product detail, category filter and ADMIN CRUD
- [x] Categories list with client-side search and ADMIN CRUD
- [x] Suppliers list with server-side search/pagination and ADMIN CRUD
- [x] Stock operations: atomic stock in / stock out with row locking, low-stock list and immutable movement history
- [x] Responsive layout at 390 / 768 / 1280 / 1440 px with reduced-motion support
- [x] Isolated `stockwise_test_db` workflow for automated backend tests (247 backend tests passing)
- [x] Vercel SPA routing configuration (`frontend/vercel.json`)
- [x] Local security hardening: production config rules, CSP and security headers, structured rate-limit fallback logging, and pinned dependency files (Stage 14G.1)
- [ ] Production Render configuration (`render.yaml`), production deployment verification, and screenshots

## Design direction

- **Palette:** deep navy (`navy-950` → `navy-50`) for the sidebar and headings, indigo for actions and highlights, slate neutrals for backgrounds and text.
- **Typography:** Inter with a clear size scale for page titles, card titles, body text and labels.
- **Layout:** fixed navy sidebar on desktop, slide-in drawer on mobile, sticky top bar with dynamic breadcrumbs, editorial page sections with subtle separators and grouped metrics on a light slate background. Chart areas and data tables get the main visual focus.
- **Motion:** a shared CSS motion system uses 200–400 ms transitions for page entrances, staggered cards, sidebar expansion, buttons, modals, dropdowns, toasts, table rows and skeletons. Dashboard counts and the Recharts readiness chart use live API data. `prefers-reduced-motion` turns off non-essential motion.

All theme values are defined once in `frontend/src/index.css`.

---

## Troubleshooting

- **Dashboard says "FastAPI service: Offline"** — start the backend with `uvicorn app.main:app --reload` from `backend`, then select **Refresh** on the dashboard.
- **Dashboard says "PostgreSQL: Unavailable"** — the API is running but cannot connect. Check that PostgreSQL is running and that `DATABASE_URL` in `backend/.env` has the correct user, password, host, port and database name.
- **Backend fails at startup with a settings error** — `backend/.env` is missing or does not define `DATABASE_URL` and `JWT_SECRET_KEY`. Copy `.env.example` to `.env` and fill in the values.
- **Port already in use** — start Uvicorn on another port (for example `--port 8002`) and set `VITE_API_PROXY_TARGET=http://127.0.0.1:8002` in `frontend/.env`. Also update `VITE_API_DOCS_URL` if you want the docs link to match. Restart the Vite dev server.
