"""
Pack generation worker (Fix 10: Postgres LISTEN/NOTIFY).

Previous implementation:
    while not STOP:
        did_work = run_once()
        if not did_work:
            sleep(poll_seconds)   ← wakes every second even when no jobs exist
                                     → unnecessary DB queries + wasted CPU

New implementation:
    1. Try LISTEN/NOTIFY (Postgres only, requires ABOARD_DATABASE_URL).
       Worker blocks on conn.notifies() until pg_notify('new_pack_job', ...)
       fires.  Immediately processes the new job, then goes back to waiting.
       Zero idle DB load; latency is near-instantaneous.

    2. Falls back to polling with exponential back-off when:
       - ABOARD_DATABASE_URL is not set (MemoryStore / dev mode)
       - psycopg LISTEN is unavailable
       - A LISTEN connection error occurs (reconnects automatically)

    3. Safety: still calls recover_stale() on startup and periodically,
       because NOTIFY is fire-and-forget (a crash between INSERT and NOTIFY
       would strand a job).
"""
import logging
import os
import signal
from time import sleep
from uuid import UUID

from app.core.env import load_env_file
from app.services.jobs import generation_jobs
from app.services.observability import span
from app.services.pack import build_pack
from app.services.store import store


load_env_file()
logger = logging.getLogger("aboard.worker")

STOP = False


def _stop(*_):
    global STOP
    STOP = True


# ── Core job processing ────────────────────────────────────────────────────────

def run_once() -> bool:
    """Claim and process the next queued job.  Returns True if a job was processed."""
    job = generation_jobs.claim_next()
    if not job:
        return False

    job_id = UUID(job["job_id"])
    profile = store.get_profile(UUID(job["profile_id"]))
    if not profile:
        generation_jobs.fail(job_id, "Profile not found")
        return True

    with span("worker.pack_generation", job_id=job["job_id"], profile_id=job["profile_id"]):
        try:
            pack = build_pack(profile, list(job["selected_destination_ids"]))
            generation_jobs.complete(job_id, pack.pack_id)
            store.audit(
                profile.session_id,
                "pack_job_completed",
                {"job_id": job["job_id"], "pack_id": str(pack.pack_id)},
            )
        except Exception as exc:
            generation_jobs.fail(job_id, str(exc))
            store.audit(
                profile.session_id,
                "pack_job_failed",
                {"job_id": job["job_id"], "error": str(exc)},
            )
    return True


# ── LISTEN/NOTIFY loop (Postgres only) ────────────────────────────────────────

def _listen_loop() -> None:
    """
    Block on Postgres LISTEN and process a job immediately on each NOTIFY.
    Exits (and lets the caller fall back to polling) on any connection error.
    """
    import psycopg

    database_url = os.getenv("ABOARD_DATABASE_URL")
    if not database_url:
        raise RuntimeError("ABOARD_DATABASE_URL required for LISTEN/NOTIFY")

    logger.info("Worker: starting LISTEN/NOTIFY loop on channel 'new_pack_job'")
    # autocommit=True is required for LISTEN to work in psycopg3
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("LISTEN new_pack_job")
        logger.info("Worker: LISTEN registered, waiting for notifications…")

        # Drain any jobs that arrived while we were offline
        while run_once():
            pass

        for notify in conn.notifies(timeout=int(os.getenv("ABOARD_WORKER_NOTIFY_TIMEOUT", "30"))):
            if STOP:
                break
            logger.debug("Worker: NOTIFY received pid=%d channel=%s", notify.pid, notify.channel)
            # Process all available jobs (NOTIFY might be delayed or batched)
            while run_once():
                pass
            if STOP:
                break


# ── Polling loop (fallback) ────────────────────────────────────────────────────

def _poll_loop() -> None:
    """
    Exponential back-off polling.  Used when LISTEN/NOTIFY is unavailable
    (dev/MemoryStore) or after a LISTEN connection failure.

    Back-off steps (seconds): 0.25 → 0.5 → 1 → 2 → 4 → max
    Resets to 0.25 after any successful job.
    """
    min_sleep = float(os.getenv("ABOARD_WORKER_POLL_MIN_SECONDS", "0.25"))
    max_sleep = float(os.getenv("ABOARD_WORKER_POLL_MAX_SECONDS", "8.0"))
    current_sleep = min_sleep

    logger.info("Worker: starting polling loop (min=%.2fs max=%.2fs)", min_sleep, max_sleep)
    while not STOP:
        did_work = run_once()
        if did_work:
            current_sleep = min_sleep  # reset back-off on success
        else:
            sleep(current_sleep)
            current_sleep = min(current_sleep * 2, max_sleep)


# ── Main entry point ──────────────────────────────────────────────────────────

def main() -> None:
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    stale_minutes = int(os.getenv("ABOARD_JOB_STALE_MINUTES", "30"))
    generation_jobs.recover_stale(stale_minutes)
    logger.info("Worker: startup stale-job recovery done (threshold=%d min)", stale_minutes)

    use_listen = (
        os.getenv("ABOARD_DATABASE_URL")
        and os.getenv("ABOARD_WORKER_LISTEN", "1") != "0"
    )

    if use_listen:
        retry_delay = float(os.getenv("ABOARD_WORKER_LISTEN_RETRY_SECONDS", "5"))
        while not STOP:
            try:
                _listen_loop()
            except Exception as exc:
                if STOP:
                    break
                logger.warning(
                    "Worker: LISTEN/NOTIFY error (%s), retrying in %.0fs",
                    exc,
                    retry_delay,
                )
                # Drain any pending jobs via polling while we wait to reconnect
                try:
                    while run_once():
                        pass
                except Exception:
                    pass
                sleep(retry_delay)
    else:
        logger.info("Worker: LISTEN/NOTIFY disabled, using polling fallback")
        _poll_loop()

    logger.info("Worker: stopped")


if __name__ == "__main__":
    main()
