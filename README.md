# VyapaarVoice POS

A complete Point-of-Sale (POS) system for small Indian retail shops, built for a hackathon demonstration.

---

## Overview

VyapaarVoice POS is a full-stack retail management application featuring:

- 🛒 **Manual POS Billing** — add products to cart, apply discounts, complete Cash / UPI / Card payments
- 📦 **Inventory Management** — stock tracking, low-stock alerts, manual adjustments, movement history
- 📊 **Business Dashboard** — revenue cards, 7-day sales trend, top products, recent transactions (Recharts)
- 🧾 **Sales History** — full transaction list with search, date filter, receipt view and print
- 🗃️ **Product Management** — add, edit, search, filter by category, SKU uniqueness enforced

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19 + Vite 8 (plain JSX) |
| Charting | Recharts |
| HTTP Client | Axios |
| Backend | Python 3 + FastAPI |
| ORM | SQLAlchemy (synchronous) |
| Database | SQLite (file: `backend/vyapaarvoice.db`) |
| Icons | Lucide React |
| Package manager | npm (frontend) · pip venv (backend) |

---

## Project Structure

```
vyaapar voice project/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app, CORS, lifespan, migrations
│   │   ├── config.py        # Settings (pydantic-settings, reads .env)
│   │   ├── database.py      # SQLAlchemy engine + SessionLocal
│   │   ├── models.py        # ORM models: Product, Sale, SaleItem, StockMovement
│   │   ├── schemas.py       # Pydantic request/response schemas
│   │   └── routers/
│   │       ├── health.py    # GET /api/health, /api/health/db
│   │       ├── products.py  # CRUD /api/products/
│   │       ├── sales.py     # Checkout, list, detail /api/sales/
│   │       ├── inventory.py # Summary, adjustments, movements /api/inventory/
│   │       └── dashboard.py # KPIs, trend, top products /api/dashboard/
│   ├── seed_demo_data.py    # Optional demo data seeder
│   ├── .env                 # DATABASE_URL, SECRET_KEY (not committed)
│   ├── .venv/               # Python virtual environment
│   └── vyapaarvoice.db      # SQLite database file
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # Root layout + state-based routing
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Products.jsx
│   │   │   ├── Inventory.jsx
│   │   │   ├── Billing.jsx
│   │   │   └── SalesHistory.jsx
│   │   ├── components/
│   │   │   ├── Sidebar.jsx
│   │   │   ├── Topbar.jsx
│   │   │   ├── CartPanel.jsx
│   │   │   ├── ProductCard.jsx
│   │   │   └── ReceiptModal.jsx
│   │   ├── context/
│   │   │   └── CartContext.jsx
│   │   └── services/
│   │       └── api.js       # Axios base + all API calls
│   ├── vite.config.js       # Dev proxy: /api → http://127.0.0.1:8000
│   └── .env                 # VITE_API_BASE_URL
│
├── start_backend.bat        # Double-click launcher (Windows)
├── start_frontend.bat       # Double-click launcher (Windows)
├── seed_demo.bat            # Double-click demo seeder (Windows)
└── README.md
```

---

## Installation

### Prerequisites

- **Python 3.10+**
- **Node.js 18+**
- **npm** (bundled with Node.js)

### Backend setup

```powershell
cd "vyaapar voice project\backend"

# Create virtual environment (if not already created)
python -m venv .venv

# Activate it
.venv\Scripts\Activate.ps1        # PowerShell
# or: .venv\Scripts\activate.bat  # CMD

# Install dependencies
pip install fastapi uvicorn sqlalchemy pydantic-settings python-dotenv email-validator

# Verify .env exists
Get-Content .env
# Should show: DATABASE_URL=sqlite:///./vyapaarvoice.db
```

### Frontend setup

```powershell
cd "vyaapar voice project\frontend"
npm install
```

---

## Running the Application

> ⚠️ **Start the backend first**, then the frontend.

### Terminal 1 — Backend

```powershell
cd "vyaapar voice project\backend"
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Or double-click:** `start_backend.bat`

Backend is ready when you see:
```
INFO:     Application startup complete.
```

### Terminal 2 — Frontend

```powershell
cd "vyaapar voice project\frontend"
node node_modules\vite\bin\vite.js
```

**Or double-click:** `start_frontend.bat`

---

## Local URLs

| Service | URL |
|---------|-----|
| **Frontend app** | http://localhost:5173 |
| **Backend API** | http://127.0.0.1:8000 |
| **Swagger UI** | http://127.0.0.1:8000/docs |
| **ReDoc** | http://127.0.0.1:8000/redoc |

---

## Demo Data (Optional)

The database is empty on first run. Seed it with 21 realistic Indian retail products and 12 sample transactions (spread across the last 7 days) for a compelling demo:

```powershell
cd "vyaapar voice project\backend"
.venv\Scripts\python.exe seed_demo_data.py
```

**Or double-click:** `seed_demo.bat`

The seeder is **safe to run multiple times** — it skips products whose SKU already exists and skips sales if 3+ already exist. Use `--force-sales` to re-seed transactions.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/products/` | List all products |
| POST | `/api/products/` | Add product |
| GET | `/api/products/{id}` | Get product by ID |
| PUT | `/api/products/{id}` | Update product |
| DELETE | `/api/products/{id}` | Delete product |
| GET | `/api/products/categories` | List distinct categories |
| POST | `/api/sales/checkout` | Complete a POS sale |
| GET | `/api/sales/` | Sales history (filterable) |
| GET | `/api/sales/{id}` | Sale detail + items |
| GET | `/api/sales/summary` | KPI summary |
| GET | `/api/inventory/summary` | Inventory KPIs |
| POST | `/api/inventory/adjustments` | Manual stock adjustment |
| GET | `/api/inventory/movements` | Stock movement log |
| GET | `/api/dashboard/summary` | Dashboard KPIs |
| GET | `/api/dashboard/sales-trend` | 7-day revenue trend |
| GET | `/api/dashboard/top-products` | Top 5 selling products |
| GET | `/api/dashboard/recent-sales` | Last 10 transactions |

---

## Demo Workflow (Hackathon)

Follow this sequence for a smooth 5-minute demonstration:

| Step | Page | Action |
|------|------|--------|
| 1 | Dashboard | Show revenue cards, 7-day trend chart, top products |
| 2 | Products | Show product list; add one new product ("Surf Excel 500g") |
| 3 | Inventory | Show stock levels and low-stock / out-of-stock alerts |
| 4 | Billing | Search & add products to cart; apply ₹10 discount; pay via UPI |
| 5 | Billing | Show receipt modal; note stock has been deducted automatically |
| 6 | Inventory | Confirm stock dropped for items sold |
| 7 | Sales History | Show the new transaction; click to view full receipt; print |
| 8 | Dashboard | Refresh — today's revenue and transaction count updated live |

---

## Database

- **Engine:** SQLite (single-file, zero configuration)
- **File:** `backend/vyapaarvoice.db`
- **Tables:** `products`, `sales`, `sale_items`, `stock_movements`
- **Migrations:** handled automatically on startup via `_safe_add_columns()` in `main.py`

> To reset the database for a fresh demo, delete `vyapaarvoice.db` and re-run the seeder. This permanently deletes all data.

---

## Business Rules (Enforced by Backend)

- SKU must be unique (HTTP 409 on duplicate)
- Stock cannot go negative (HTTP 409 if requested quantity exceeds stock)
- Every checkout is atomic — partial failures roll back completely
- Every stock change (sale or manual adjustment) creates a `stock_movements` record
- Idempotent checkout via `idempotency_key` — double-click safe
- Backend computes all prices server-side — frontend prices are ignored

---

## Known Limitations

| Item | Detail |
|------|--------|
| No authentication | All pages are accessible without login — suitable for single-operator kiosk use |
| SQLite concurrency | SQLite handles one write at a time; suitable for single-terminal POS, not multi-terminal |
| No cloud deployment | Runs locally only; not deployed publicly |
| Chunk size warning | Vite warns about JS bundle > 500 kB (Recharts); no functionality impact |
| No barcode scanner | Products are added by search/click, not barcode |
| No customer database | Customer name is an optional free-text field, no CRM |

---

## Test Results

All 80 integration tests pass:

```
test_step8_direct.py    11/11 ✅
test_step9.py           17/17 ✅
test_step10.py           9/9  ✅
test_final_integration.py 43/43 ✅
─────────────────────────────
TOTAL                   80/80 ✅
```

Run tests:

```powershell
cd "vyaapar voice project\backend"
.venv\Scripts\python.exe test_final_integration.py
```

---

*Built with ❤️ for hackathon demonstration · VyapaarVoice POS v1.0.0*
