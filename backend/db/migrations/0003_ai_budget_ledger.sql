-- Migration 0003: AI budget ledger (Fix 3)
-- Persistent spend tracking so budget caps survive restarts and scale across replicas.

CREATE TABLE IF NOT EXISTS ai_budget_ledger (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  month       TEXT NOT NULL,
  cost_vnd    INTEGER NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ai_budget_ledger_month_idx ON ai_budget_ledger(month);
