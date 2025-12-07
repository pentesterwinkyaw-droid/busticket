"""ASGI entrypoint for the BusTicket FastAPI application.

This module intentionally keeps the entrypoint minimal. The real
application lives in `backend.server` which has been migrated to use
Postgres via `backend.pg_db`.

Run with: `uvicorn backend.main:app --host 0.0.0.0 --port 8000`
"""

from backend.server import app

