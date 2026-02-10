# Guild Hall Backend

FastAPI backend for the Guild Hall quest-based engagement platform.

## Requirements

- Python 3.11+
- PostgreSQL 15+ (optional for initial setup)

## Installation

1. Create a virtual environment (optional but recommended):
```bash
python3.11 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create a `.env` file (copy from `.env.example`):
```bash
cp .env.example .env
# Edit .env with your settings
```

## Running the Server

### Development Mode

From the `code/backend` directory:

```bash
# Set PYTHONPATH to src directory
export PYTHONPATH="${PWD}/src"

# Run with auto-reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

Or use the one-liner:
```bash
PYTHONPATH=src uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

### Production Mode

```bash
PYTHONPATH=src uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 4
```

## API Endpoints

- **Health Check**: `GET /health` - Returns `{"status": "ok"}`
- **API Docs** (dev only): `GET /docs` - Swagger UI
- **ReDoc** (dev only): `GET /redoc` - ReDoc UI

## Project Structure

```
code/backend/
├── src/
│   └── app/
│       ├── __init__.py
│       ├── main.py              # FastAPI app factory
│       ├── api/                 # API endpoints
│       │   └── __init__.py
│       └── core/                # Core modules
│           ├── __init__.py
│           └── config.py        # Settings with pydantic-settings
├── tests/                       # Test files
├── alembic/                     # Database migrations
├── requirements.txt             # Production dependencies
├── pyproject.toml              # Project metadata and tool configs
└── README.md                   # This file
```

## Configuration

Configuration is managed via `pydantic-settings` in `src/app/core/config.py`.

Settings can be configured via:
1. Environment variables (preferred for production)
2. `.env` file (for local development)
3. Default values (fallback)

Key settings:
- `DATABASE_URL`: PostgreSQL connection string (asyncpg driver)
- `JWT_SECRET_KEY`: Secret key for JWT token signing (must be secure in production)
- `CORS_ORIGINS`: List of allowed origins for CORS
- `DEBUG`: Enable/disable debug mode and API docs

## Next Steps

1. US-002: Set up Docker Compose for local development
2. US-003: Configure Alembic for database migrations
3. US-004: Create core database models
