"""
AI Budget ledger (Fix 3: Postgres-backed spend tracking).

Previously _monthly_spend_vnd was an in-memory dict that:
  - Disappeared on restart
  - Was not shared across replicas (2 workers → effective cap = 2× intended)

Now:
  - When ABOARD_DATABASE_URL is set → spend is persisted in ai_budget_ledger table.
  - In-memory dict is still used as a fast read-cache (refreshed from DB on miss).
  - Thread-safe writes use a DB INSERT; monthly total is a SUM query.
  - Falls back to in-memory-only when no DB is configured (dev/test).
"""
from __future__ import annotations

from datetime import datetime, timezone
from os import getenv
from threading import Lock

from app.services.metrics import metrics


_lock = Lock()
# In-memory cache of monthly spend {month: vnd}.  Used as a fast read path.
# Not relied on for correctness when DB is configured.
_monthly_spend_cache: dict[str, int] = {}


class BudgetExceeded(RuntimeError):
    pass


def current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def monthly_budget_cap_vnd() -> int:
    return int(getenv("ABOARD_AI_MONTHLY_BUDGET_VND", "200000"))


# ---------------------------------------------------------------------------
# DB helpers (only used when ABOARD_DATABASE_URL is configured)
# ---------------------------------------------------------------------------

def _db_available() -> bool:
    return bool(getenv("ABOARD_DATABASE_URL"))


def _db_monthly_spend(month: str) -> int:
    """Query the exact spend for *month* from the Postgres ledger."""
    try:
        from app.core.db import get_conn
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COALESCE(SUM(cost_vnd), 0) AS total FROM ai_budget_ledger WHERE month = %s",
                    (month,),
                )
                row = cur.fetchone()
        return int(row["total"]) if row else 0
    except Exception:
        # Graceful degradation: if DB is temporarily unavailable, use cache
        return _monthly_spend_cache.get(month, 0)


def _db_record_spend(month: str, cost_vnd: int) -> None:
    """Insert a single spend row into the ledger (append-only, never UPDATE)."""
    try:
        from app.core.db import get_conn
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO ai_budget_ledger (month, cost_vnd) VALUES (%s, %s)",
                    (month, int(cost_vnd)),
                )
    except Exception:
        # Best-effort: don't let a DB hiccup block an AI call already approved
        pass


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def reserve_ai_budget(estimated_cost_vnd: int = 0) -> None:
    """Raise BudgetExceeded if this month's spend would exceed the cap."""
    month = current_month()
    cap = monthly_budget_cap_vnd()
    with _lock:
        if _db_available():
            spent = _db_monthly_spend(month)
            _monthly_spend_cache[month] = spent  # refresh local cache
        else:
            spent = _monthly_spend_cache.get(month, 0)

        if spent + estimated_cost_vnd > cap:
            metrics.record("ai_budget_blocked", {"month": month, "spent_vnd": spent, "cap_vnd": cap})
            raise BudgetExceeded(f"AI monthly budget exceeded: {spent}/{cap} VND")


def record_ai_spend(cost_vnd: int) -> dict:
    """Record a spend event; persist to DB when available."""
    month = current_month()
    cap = monthly_budget_cap_vnd()
    with _lock:
        # Always update local cache first (fast path)
        _monthly_spend_cache[month] = _monthly_spend_cache.get(month, 0) + int(cost_vnd)
        spent = _monthly_spend_cache[month]

    # Persist to DB outside the lock to avoid blocking other threads
    if _db_available():
        _db_record_spend(month, cost_vnd)
        # Re-read authoritative total from DB for accurate reporting
        spent = _db_monthly_spend(month)
        with _lock:
            _monthly_spend_cache[month] = spent

    warning_threshold = float(getenv("ABOARD_AI_BUDGET_WARNING_RATIO", "0.8"))
    payload = {
        "month": month,
        "spent_vnd": spent,
        "cap_vnd": cap,
        "usage_ratio": round(spent / cap, 4) if cap else 0,
        "source": "postgres" if _db_available() else "memory",
    }
    if cap and spent >= cap * warning_threshold:
        metrics.record("ai_budget_warning", payload)
    return payload


def budget_snapshot() -> dict:
    month = current_month()
    cap = monthly_budget_cap_vnd()
    if _db_available():
        spent = _db_monthly_spend(month)
    else:
        spent = _monthly_spend_cache.get(month, 0)
    return {
        "month": month,
        "spent_vnd": spent,
        "cap_vnd": cap,
        "remaining_vnd": max(0, cap - spent),
        "source": "postgres" if _db_available() else "memory",
    }
