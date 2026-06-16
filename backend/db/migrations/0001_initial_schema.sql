-- Migration 0001: initial schema
-- Migrated from db/schema.sql (the original raw file run on every startup).
-- Now tracked in schema_migrations so it only runs once.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS user_sessions (
  session_id UUID PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  device_type TEXT NOT NULL,
  locale TEXT NOT NULL,
  consent_flags JSONB NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS trip_profiles (
  profile_id UUID PRIMARY KEY,
  session_id UUID NOT NULL REFERENCES user_sessions(session_id),
  month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
  duration_days INTEGER NOT NULL CHECK (duration_days BETWEEN 1 AND 30),
  party_size INTEGER NOT NULL CHECK (party_size BETWEEN 1 AND 20),
  interests TEXT[] NOT NULL,
  experience_level TEXT NOT NULL,
  travel_purpose TEXT NOT NULL,
  marriage_cert_history BOOLEAN NOT NULL DEFAULT false,
  origin_city TEXT NOT NULL DEFAULT 'hanoi',
  selected_destinations TEXT[] NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS source_records (
  source_id UUID PRIMARY KEY,
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  source_type TEXT NOT NULL,
  last_checked_at TIMESTAMPTZ NOT NULL,
  risk_level TEXT NOT NULL,
  confidence TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS readiness_packs (
  pack_id UUID PRIMARY KEY,
  profile_id UUID NOT NULL REFERENCES trip_profiles(profile_id),
  sections JSONB NOT NULL,
  sources JSONB NOT NULL,
  export_status TEXT NOT NULL,
  share_token TEXT UNIQUE,
  share_token_expiry TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  generated_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS readiness_packs_share_token_idx ON readiness_packs(share_token);

CREATE TABLE IF NOT EXISTS feedback_events (
  feedback_id UUID PRIMARY KEY,
  session_id UUID REFERENCES user_sessions(session_id),
  answer_id TEXT NOT NULL,
  rating TEXT NOT NULL,
  issue_type TEXT NOT NULL,
  free_text TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_logs (
  log_id UUID PRIMARY KEY,
  session_id UUID,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  cost_vnd INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS review_events (
  review_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  pack_id UUID NOT NULL REFERENCES readiness_packs(pack_id),
  section_name TEXT NOT NULL,
  status TEXT NOT NULL,
  reviewer_note TEXT,
  reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS generation_jobs (
  job_id UUID PRIMARY KEY,
  profile_id UUID NOT NULL REFERENCES trip_profiles(profile_id),
  selected_destination_ids TEXT[] NOT NULL,
  status TEXT NOT NULL,
  pack_id UUID REFERENCES readiness_packs(pack_id),
  error TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS generation_jobs_profile_idx ON generation_jobs(profile_id);
