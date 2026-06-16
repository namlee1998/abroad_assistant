from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from os import getenv
from threading import RLock
from time import sleep
from uuid import UUID, uuid4


TERMINAL_STATUSES = {"succeeded", "failed", "cancelled"}


class GenerationJobStore:
    def __init__(self) -> None:
        self.backend = "postgres" if getenv("ABOARD_DATABASE_URL") else "memory"
        self.database_url = getenv("ABOARD_DATABASE_URL")
        self.jobs: dict[UUID, dict] = {}
        self.lock = RLock()
        self.executor = ThreadPoolExecutor(max_workers=int(getenv("ABOARD_JOB_WORKERS", "2")), thread_name_prefix="pack-job")
        if self.backend == "postgres":
            self._ensure_schema()

    def create(self, profile_id: UUID, selected_destination_ids: list[str]) -> dict:
        now = datetime.now(timezone.utc)
        job = {
            "job_id": uuid4(),
            "profile_id": profile_id,
            "selected_destination_ids": selected_destination_ids,
            "status": "queued",
            "pack_id": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        if self.backend == "postgres":
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO generation_jobs (
                          job_id, profile_id, selected_destination_ids, status,
                          pack_id, error, created_at, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            job["job_id"],
                            job["profile_id"],
                            job["selected_destination_ids"],
                            job["status"],
                            job["pack_id"],
                            job["error"],
                            job["created_at"],
                            job["updated_at"],
                        ),
                    )
                    # Fix 10: NOTIFY so the worker wakes up immediately instead of
                    # waiting for the next poll cycle.
                    cur.execute("SELECT pg_notify('new_pack_job', %s)", (str(job["job_id"]),))
            return self._serialize(job)
        with self.lock:
            self.jobs[job["job_id"]] = job
        return self._serialize(job)

    def update(self, job_id: UUID, **fields) -> dict:
        job_id = self._uuid(job_id)
        fields["updated_at"] = datetime.now(timezone.utc)
        if self.backend == "postgres":
            allowed = {"status", "pack_id", "error", "updated_at"}
            updates = {key: value for key, value in fields.items() if key in allowed}
            if not updates:
                job = self.get(job_id)
                if not job:
                    raise KeyError(job_id)
                return job
            assignments = ", ".join(f"{key} = %s" for key in updates)
            values = list(updates.values())
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(f"UPDATE generation_jobs SET {assignments} WHERE job_id = %s", (*values, job_id))
            job = self.get(job_id)
            if not job:
                raise KeyError(job_id)
            return job
        with self.lock:
            job = self.jobs[job_id]
            job.update(fields)
            return self._serialize(job)

    def get(self, job_id: UUID) -> dict | None:
        job_id = self._uuid(job_id)
        if self.backend == "postgres":
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM generation_jobs WHERE job_id = %s", (job_id,))
                    row = cur.fetchone()
            return self._serialize(dict(row)) if row else None
        with self.lock:
            job = self.jobs.get(job_id)
            return self._serialize(job) if job else None

    def claim_next(self) -> dict | None:
        now = datetime.now(timezone.utc)
        if self.backend == "postgres":
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT * FROM generation_jobs
                        WHERE status = 'queued'
                        ORDER BY created_at
                        FOR UPDATE SKIP LOCKED
                        LIMIT 1
                        """
                    )
                    row = cur.fetchone()
                    if not row:
                        return None
                    cur.execute(
                        """
                        UPDATE generation_jobs
                        SET status = 'running', updated_at = %s
                        WHERE job_id = %s
                        RETURNING *
                        """,
                        (now, row["job_id"]),
                    )
                    claimed = cur.fetchone()
            return self._serialize(dict(claimed)) if claimed else None
        with self.lock:
            queued = sorted(
                [job for job in self.jobs.values() if job["status"] == "queued"],
                key=lambda item: item["created_at"],
            )
            if not queued:
                return None
            job = queued[0]
            job["status"] = "running"
            job["updated_at"] = now
            return self._serialize(job)

    def list(self, limit: int = 100) -> list[dict]:
        if self.backend == "postgres":
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM generation_jobs ORDER BY created_at DESC LIMIT %s", (limit,))
                    rows = cur.fetchall()
            return [self._serialize(dict(row)) for row in rows]
        with self.lock:
            return [self._serialize(job) for job in sorted(self.jobs.values(), key=lambda item: item["created_at"], reverse=True)[:limit]]

    def recover_stale(self, stale_after_minutes: int = 30) -> dict:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=stale_after_minutes)
        recovered = 0
        if self.backend == "postgres":
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE generation_jobs
                        SET status = 'failed', error = 'Recovered stale in-flight job', updated_at = now()
                        WHERE status IN ('queued', 'running') AND updated_at < %s
                        """,
                        (cutoff,),
                    )
                    recovered = cur.rowcount
            return {"recovered": recovered, "stale_after_minutes": stale_after_minutes}
        with self.lock:
            for job in self.jobs.values():
                updated_at = job["updated_at"]
                if isinstance(updated_at, str):
                    updated_at = datetime.fromisoformat(updated_at)
                if job["status"] in {"queued", "running"} and updated_at < cutoff:
                    job["status"] = "failed"
                    job["error"] = "Recovered stale in-flight job"
                    job["updated_at"] = datetime.now(timezone.utc)
                    recovered += 1
        return {"recovered": recovered, "stale_after_minutes": stale_after_minutes}

    def submit(self, job_id: UUID, fn, *args, **kwargs) -> None:
        def runner():
            self.update(job_id, status="running")
            try:
                pack = fn(*args, **kwargs)
                self.update(job_id, status="succeeded", pack_id=pack.pack_id, error=None)
            except Exception as exc:
                self.update(job_id, status="failed", error=str(exc))

        self.executor.submit(runner)

    def complete(self, job_id: UUID, pack_id: UUID) -> dict:
        return self.update(job_id, status="succeeded", pack_id=pack_id, error=None)

    def fail(self, job_id: UUID, error: str) -> dict:
        return self.update(job_id, status="failed", error=error)

    def _connect(self):
        """Fix 1: use shared connection pool when available; direct connect as fallback (startup)."""
        if not self.database_url:
            raise RuntimeError("ABOARD_DATABASE_URL is required for Postgres jobs")
        try:
            from app.core.db import get_conn as _pool_conn
            return _pool_conn()
        except Exception:
            pass
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("psycopg is required for Postgres jobs") from exc
        attempts = max(1, int(getenv("ABOARD_DATABASE_CONNECT_ATTEMPTS", "30")))
        delay_seconds = max(0.1, float(getenv("ABOARD_DATABASE_CONNECT_DELAY_SECONDS", "1")))
        last_error = None
        for attempt in range(attempts):
            try:
                return psycopg.connect(self.database_url, row_factory=dict_row)
            except psycopg.OperationalError as exc:
                last_error = exc
                if attempt == attempts - 1:
                    break
                sleep(delay_seconds)
        raise last_error

    def _ensure_schema(self) -> None:
        # Fix 5: generation_jobs table is now created by the migration runner (0001_initial_schema.sql).
        # This method is a no-op — migrations run during PostgresStore._ensure_schema at startup.
        pass

    @staticmethod
    def _uuid(value) -> UUID:
        return value if isinstance(value, UUID) else UUID(str(value))

    @staticmethod
    def _serialize(job: dict) -> dict:
        return {
            **job,
            "job_id": str(job["job_id"]),
            "profile_id": str(job["profile_id"]),
            "pack_id": str(job["pack_id"]) if job.get("pack_id") else None,
            "created_at": job["created_at"].isoformat() if hasattr(job["created_at"], "isoformat") else job["created_at"],
            "updated_at": job["updated_at"].isoformat() if hasattr(job["updated_at"], "isoformat") else job["updated_at"],
        }


generation_jobs = GenerationJobStore()
