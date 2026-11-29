# VyapaarVoice POS — Backend

A clean, beginner-friendly **FastAPI + SQLite** backend for the VyapaarVoice manual and voice-based billing system for small retail shops.

---

## 📁 Project Structure

```
backend/
├── app/
│   ├── __init__.py          # Marks 'app' as a Python package
│   ├── main.py              # FastAPI entry point, CORS, startup, routers
│   ├── database.py          # SQLite engine, session, Base
│   ├── models.py            # SQLAlchemy ORM models (Product, Sale, SaleItem)
│   ├── schemas.py           # Pydantic request/response models
│   └── routers/
│       ├── __init__.py
│       └── products.py      # All /api/products endpoints
├── requirements.txt         # Python dependencies
├── vyapaar_voice.db         # SQLite database (auto-created on first run)
└── README.md
```

---

## ⚡ Quick Start

### 1. Navigate to the backend folder

```bash
cd "vyaapar voice project/backend"
```

### 2. Activate the virtual environment

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**
```cmd
.venv\Scripts\activate.bat
```

### 3. Install dependencies (already done if .venv exists)

```bash
pip install -r requirements.txt
```

### 4. Start the development server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- `--reload` → auto-restarts when you save a file (great for development)
- `--port 8000` → server listens on port 8000

### 5. Open the API docs

| URL | Description |
|-----|-------------|
| http://localhost:8000/docs | ✅ Swagger UI — interactive API explorer |
| http://localhost:8000/redoc | 📖 ReDoc — clean API reference |
| http://localhost:8000/api/health | ❤️ Health check |

---

## 🛠️ API Endpoints Reference

### Health

| Method | URL | Description |
|--------|-----|-------------|
| `GET` | `/api/health` | Check if the server is running |

**Response:**
```json
{ "status": "ok", "message": "VyapaarVoice POS backend is running 🚀" }
```

---

### Products `/api/products`

| Method | URL | Description |
|--------|-----|-------------|
| `POST` | `/api/products/` | Add a new product |
| `GET` | `/api/products/` | List all products |
| `GET` | `/api/products/?search=rice` | Search products by name |
| `GET` | `/api/products/{id}` | Get a single product by ID |
| `PUT` | `/api/products/{id}` | Update a product (partial update OK) |
| `DELETE` | `/api/products/{id}` | Delete a product |

#### Add a product — `POST /api/products/`

**Request body:**
```json
{
  "name": "Basmati Rice",
  "description": "Premium long-grain rice",
  "price": 80.0,
  "quantity": 50,
  "unit": "kg"
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `name` | string | ✅ | 1–200 chars, must be unique |
| `price` | float | ✅ | Must be > 0 |
| `description` | string | ❌ | Optional |
| `quantity` | int | ❌ | Defaults to 0 |
| `unit` | string | ❌ | Defaults to "pcs" |

**Response (201 Created):**
```json
{
  "id": 1,
  "name": "Basmati Rice",
  "description": "Premium long-grain rice",
  "price": 80.0,
  "quantity": 50,
  "unit": "kg",
  "created_at": "2026-11-28T12:30:00Z",
  "updated_at": "2026-11-28T12:30:00Z"
}
```

#### Update a product — `PUT /api/products/{id}`

Send **only** the fields you want to change:
```json
{ "price": 85.0 }
```

#### Search products — `GET /api/products/?search=rice`

Returns all products whose name **contains** "rice" (case-insensitive).

---

## 🗄️ Database

- **Engine:** SQLite (file-based, zero config)
- **File location:** `backend/vyapaar_voice.db`
- **Tables created automatically** on startup — no migration step needed

### Tables

| Table | Description |
|-------|-------------|
| `products` | Shop inventory |
| `sales` | Billing transactions (skeleton for future voice billing) |
| `sale_items` | Line items inside a sale |

---

## 🔧 Configuration

| Setting | Value | File |
|---------|-------|------|
| CORS origin | `http://localhost:5173` | `main.py` |
| DB file | `backend/vyapaar_voice.db` | `database.py` |
| Server port | `8000` | `uvicorn` command |

To allow more frontend origins, edit the `allow_origins` list in `app/main.py`.

---

## 🚫 Out of Scope (for now)

- Voice billing (planned for a future phase)
- Sales/invoice APIs (models are ready, routes coming soon)
- Authentication / login

---

## 📦 Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.165.0 | Web framework |
| uvicorn | 0.54.0 | ASGI server |
| sqlalchemy | 2.1.9 | ORM + DB toolkit |
| pydantic | 2.14.4 | Data validation |

> SQLite is built into Python — no extra installation needed.
