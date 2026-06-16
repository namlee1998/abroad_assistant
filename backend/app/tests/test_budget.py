import pytest

from app.services import budget


def test_monthly_budget_blocks_when_cap_exceeded(monkeypatch):
    # Fix 3: internal dict was renamed from _monthly_spend_vnd to _monthly_spend_cache.
    # Tests should use the public record_ai_spend() and budget_snapshot() APIs, not internals.
    month = budget.current_month()
    monkeypatch.setenv("ABOARD_AI_MONTHLY_BUDGET_VND", "10")
    # Also ensure DB is not used in this test (no DATABASE_URL)
    monkeypatch.delenv("ABOARD_DATABASE_URL", raising=False)

    # Pre-populate the in-memory cache to simulate spent budget
    budget._monthly_spend_cache[month] = 10

    with pytest.raises(budget.BudgetExceeded):
        budget.reserve_ai_budget(1)

    budget._monthly_spend_cache.pop(month, None)


def test_record_ai_spend_updates_cache(monkeypatch):
    monkeypatch.delenv("ABOARD_DATABASE_URL", raising=False)
    month = budget.current_month()
    budget._monthly_spend_cache.pop(month, None)

    budget.record_ai_spend(500)
    snapshot = budget.budget_snapshot()

    assert snapshot["spent_vnd"] >= 500
    assert snapshot["source"] == "memory"
    budget._monthly_spend_cache.pop(month, None)
