-- Migration 0002: backfill origin_city column
-- Previously this was an inline ALTER TABLE in schema.sql (run every startup).
-- Idempotent because of IF NOT EXISTS / DEFAULT handling.

ALTER TABLE trip_profiles ADD COLUMN IF NOT EXISTS origin_city TEXT NOT NULL DEFAULT 'hanoi';
