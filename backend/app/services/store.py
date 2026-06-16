import json
from hashlib import sha256
from datetime import date, datetime, timedelta, timezone
from os import getenv
from pathlib import Path
from time import sleep
from secrets import token_urlsafe
from threading import RLock
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from app.core.schemas import ReadinessPack, SourceRecord, TripProfile, TripProfileCreate


class MemoryStore:
    def __init__(self) -> None:
        self.backend = "json"
        self.path = Path(getenv("ABOARD_STORE_PATH", Path(__file__).resolve().parents[2] / ".data" / "store.json"))
        self.sessions: dict[UUID, dict] = {}
        self.profiles: dict[UUID, TripProfile] = {}
        self.packs: dict[UUID, ReadinessPack] = {}
        self.audit_log: list[dict] = []
        self.lock = RLock()
        self.sources = self._seed_sources()
        self._load()

    def _seed_sources(self) -> dict[UUID, SourceRecord]:
        last_manually_checked = datetime(2025, 1, 1, tzinfo=timezone.utc)
        rows = [
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-cvasc"),
                title="CVASC Ho Chi Minh City - visa procedure",
                url="https://bio.visaforchina.cn/SGN3_EN/qianzhengyewu/jichuzhishi/banliliucheng",
                source_type="official",
                last_checked_at=last_manually_checked,
                risk_level="high",
                confidence="confirmed",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-cvasc-contact"),
                title="CVASC Ho Chi Minh City - contact and office hours",
                url="https://bio.visaforchina.cn/SGN3_EN/guanyuwomen/bangongshijianjidizhi",
                source_type="official",
                last_checked_at=last_manually_checked,
                risk_level="high",
                confidence="confirmed",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-alipay"),
                title="Ant Group - Alipay+ in China and international bank cards",
                url="https://www.antgroup.com/en/news-media/press-releases/1695114686000",
                source_type="official",
                last_checked_at=last_manually_checked,
                risk_level="high",
                confidence="confirmed",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-wechat-pay"),
                title="Tencent - Weixin Pay for overseas users visiting China",
                url="https://www.tencent.com.cn/en-us/articles/2201652.html",
                source_type="official",
                last_checked_at=last_manually_checked,
                risk_level="high",
                confidence="confirmed",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-exchange-rate"),
                title="ExchangeRate-API open CNY rates",
                url="https://www.exchangerate-api.com/docs/free",
                source_type="service",
                last_checked_at=last_manually_checked,
                risk_level="medium",
                confidence="likely",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-openweather"),
                title="Open-Meteo",
                url="https://open-meteo.com",
                source_type="official",
                last_checked_at=last_manually_checked,
                risk_level="low",
                confidence="confirmed",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-curated-destinations"),
                title="Curated China destination knowledge base",
                url="local://knowledge-base/destinations",
                source_type="curated",
                last_checked_at=last_manually_checked,
                risk_level="low",
                confidence="unverified",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-curated-booking"),
                title="Curated booking readiness checklist",
                url="local://knowledge-base/booking-readiness",
                source_type="curated",
                last_checked_at=last_manually_checked,
                risk_level="medium",
                confidence="unverified",
            ),
            SourceRecord(
                source_id=uuid5(NAMESPACE_URL, "aboard-source-curated-travel-tools"),
                title="Curated travel tools checklist",
                url="local://knowledge-base/travel-tools",
                source_type="curated",
                last_checked_at=last_manually_checked,
                risk_level="medium",
                confidence="unverified",
            ),
        ]
        return {row.source_id: row for row in rows}

    def _load(self) -> None:
        if not self.path.exists():
            return

        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Store file is not valid JSON: {self.path}") from exc
        self.sessions = {
            UUID(key): {
                **value,
                "session_id": UUID(value["session_id"]),
                "created_at": datetime.fromisoformat(value["created_at"]),
            }
            for key, value in data.get("sessions", {}).items()
        }
        self.profiles = {
            UUID(key): TripProfile.model_validate(value)
            for key, value in data.get("profiles", {}).items()
        }
        self.packs = {
            UUID(key): ReadinessPack.model_validate(value)
            for key, value in data.get("packs", {}).items()
        }
        self.audit_log = [
            {
                **value,
                "log_id": UUID(value["log_id"]),
                "session_id": UUID(value["session_id"]) if value.get("session_id") else None,
                "created_at": datetime.fromisoformat(value["created_at"]),
            }
            for value in data.get("audit_log", [])
        ]

    def _persist(self) -> None:
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
            "sessions": {
                str(key): {
                    **value,
                    "session_id": str(value["session_id"]),
                    "created_at": value["created_at"].isoformat(),
                }
                for key, value in self.sessions.items()
            },
            "profiles": {
                str(key): value.model_dump(mode="json")
                for key, value in self.profiles.items()
            },
            "packs": {
                str(key): value.model_dump(mode="json")
                for key, value in self.packs.items()
            },
            "audit_log": [
                {
                    **value,
                    "log_id": str(value["log_id"]),
                    "session_id": str(value["session_id"]) if value["session_id"] else None,
                    "created_at": value["created_at"].isoformat(),
                }
                for value in self.audit_log[-1000:]
            ],
            }
            tmp_path = self.path.with_name(f"{self.path.name}.{uuid4().hex}.tmp")
            tmp_path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
            for attempt in range(3):
                try:
                    tmp_path.replace(self.path)
                    break
                except PermissionError:
                    if attempt == 2:
                        raise
                    sleep(0.05 * (attempt + 1))

    def create_session(self, device_type: str = "mobile", locale: str = "vi") -> UUID:
        session_id = uuid4()
        self.sessions[session_id] = {
            "session_id": session_id,
            "created_at": datetime.now(timezone.utc),
            "device_type": device_type,
            "locale": locale,
            "consent_flags": {"analytics": True},
        }
        self.audit(session_id, "session_started", {"device_type": device_type, "referrer": None})
        return session_id

    def create_profile(self, session_id: UUID, payload: TripProfileCreate) -> TripProfile:
        now = datetime.now(timezone.utc)
        profile = TripProfile(
            profile_id=uuid4(),
            session_id=session_id,
            selected_destinations=[],
            created_at=now,
            updated_at=now,
            **payload.model_dump(),
        )
        self.profiles[profile.profile_id] = profile
        self.audit(
            session_id,
            "onboarding_completed",
            {
                "duration_days": payload.duration_days,
                "month": payload.month,
                "interests_count": len(payload.interests),
                "travel_purpose": payload.travel_purpose,
                "marriage_cert_history": payload.marriage_cert_history,
                "skipped_fields": 0,
            },
        )
        return profile

    def save_pack(self, pack: ReadinessPack) -> None:
        with self.lock:
            self.packs[pack.pack_id] = pack
            self._persist()

    def save_profile(self, profile: TripProfile) -> None:
        with self.lock:
            profile.updated_at = datetime.now(timezone.utc)
            self.profiles[profile.profile_id] = profile
            self._persist()

    def ping(self) -> bool:
        if self.backend == "json":
            self.path.parent.mkdir(parents=True, exist_ok=True)
            return self.path.parent.exists()
        return True

    def has_session(self, session_id: UUID) -> bool:
        return session_id in self.sessions

    def get_profile(self, profile_id: UUID) -> TripProfile | None:
        return self.profiles.get(profile_id)

    def get_pack(self, pack_id: UUID) -> ReadinessPack | None:
        return self.packs.get(pack_id)

    def counts(self) -> dict[str, int]:
        return {
            "sessions": len(self.sessions),
            "profiles": len(self.profiles),
            "packs": len(self.packs),
        }

    def create_share_token(self, pack_id: UUID) -> tuple[str, datetime]:
        pack = self.packs[pack_id]
        token = token_urlsafe(24)[:32]
        expiry = datetime.now(timezone.utc) + timedelta(days=30)
        pack.share_token = hash_share_token(token)
        pack.share_token_expiry = expiry
        self.packs[pack_id] = pack
        self._persist()
        return token, expiry

    def revoke_share_token(self, pack_id: UUID) -> None:
        pack = self.packs[pack_id]
        pack.share_token = None
        pack.share_token_expiry = None
        self.packs[pack_id] = pack
        self._persist()

    def audit(self, session_id: UUID | None, event_type: str, payload: dict, cost_vnd: int = 0) -> None:
        with self.lock:
            self.audit_log.append(
                {
                    "log_id": uuid4(),
                    "session_id": session_id,
                    "event_type": event_type,
                    "payload": payload,
                    "cost_vnd": cost_vnd,
                    "created_at": datetime.now(timezone.utc),
                }
            )
            self._persist()


class PostgresStore(MemoryStore):
    def __init__(self, database_url: str) -> None:
        self.backend = "postgres"
        self.database_url = database_url
        # Fix 1 + Fix 2: in-memory caches are write-through only; NOT pre-loaded from DB.
        # PostgresStore queries DB directly for reads — no full _load() at startup.
        self.sessions: dict[UUID, dict] = {}
        self.profiles: dict[UUID, TripProfile] = {}
        self.packs: dict[UUID, ReadinessPack] = {}
        self.audit_log: list[dict] = []
        self.lock = RLock()
        self.sources = self._seed_sources()
        self._ensure_schema()
        self._upsert_sources()
        self._load_sources()   # Only load sources (needed for source allowlist)

    def _connect(self):
        """Return a pooled connection via app.core.db.
        Falls back to a direct psycopg connect with retry when the pool is not
        yet initialised (e.g. during _ensure_schema at startup)."""
        try:
            from app.core.db import get_conn as _pool_conn
            return _pool_conn()
        except Exception:
            # Pool not ready (startup path) — fall back to direct connect with retry
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as exc:
                raise RuntimeError("psycopg is required when ABOARD_DATABASE_URL is set") from exc
            attempts = max(1, int(getenv("ABOARD_DATABASE_CONNECT_ATTEMPTS", "30")))
            delay_seconds = max(0.1, float(getenv("ABOARD_DATABASE_CONNECT_DELAY_SECONDS", "1")))
            last_error = None
            for attempt in range(attempts):
                try:
                    import psycopg
                    from psycopg.rows import dict_row
                    return psycopg.connect(self.database_url, row_factory=dict_row)
                except psycopg.OperationalError as exc:
                    last_error = exc
                    if attempt == attempts - 1:
                        break
                    sleep(delay_seconds)
            raise last_error

    def _json(self, value):
        from psycopg.types.json import Jsonb

        return Jsonb(_json_safe(value))

    def _ensure_schema(self) -> None:
        # Fix 5: use versioned migration runner instead of running schema.sql on every startup.
        # Old code: cur.execute(schema_path.read_text()) — no version tracking, no rollback.
        # New code: run_migrations() tracks applied versions in schema_migrations table.
        from app.core.migrations import run_migrations
        import psycopg
        from psycopg.rows import dict_row
        attempts = max(1, int(getenv("ABOARD_DATABASE_CONNECT_ATTEMPTS", "30")))
        delay_seconds = max(0.1, float(getenv("ABOARD_DATABASE_CONNECT_DELAY_SECONDS", "1")))
        last_error = None
        for attempt in range(attempts):
            try:
                conn = psycopg.connect(self.database_url, row_factory=dict_row)
                try:
                    run_migrations(conn)
                finally:
                    conn.close()
                return
            except psycopg.OperationalError as exc:
                last_error = exc
                if attempt == attempts - 1:
                    break
                sleep(delay_seconds)
        raise last_error

    def _upsert_sources(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                for source in self.sources.values():
                    cur.execute(
                        """
                        INSERT INTO source_records (source_id, title, url, source_type, last_checked_at, risk_level, confidence)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (source_id) DO UPDATE SET
                          title = EXCLUDED.title,
                          url = EXCLUDED.url,
                          source_type = EXCLUDED.source_type,
                          last_checked_at = EXCLUDED.last_checked_at,
                          risk_level = EXCLUDED.risk_level,
                          confidence = EXCLUDED.confidence
                        """,
                        (
                            source.source_id,
                            source.title,
                            source.url,
                            source.source_type,
                            source.last_checked_at,
                            source.risk_level,
                            source.confidence,
                        ),
                    )

    def _load_sources(self) -> None:
        """Load only source_records into memory (needed for source allowlist).
        Fix 2: PostgresStore no longer bulk-loads sessions/profiles/packs/audit_log
        into RAM at startup — those are queried on-demand from DB."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM source_records")
                self.sources = {
                    row["source_id"]: SourceRecord.model_validate(row)
                    for row in cur.fetchall()
                }

    def _load(self) -> None:
        """Kept for MemoryStore compatibility. PostgresStore uses _load_sources() instead."""
        self._load_sources()

    def _persist(self) -> None:
        return

    def ping(self) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                return cur.fetchone() is not None

    def has_session(self, session_id: UUID) -> bool:
        # Fix 2: query DB directly — never call _load() on a cache miss.
        # _load() would reload ALL rows from every table into RAM, which is
        # catastrophic at production scale. A single SELECT 1 is all we need.
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM user_sessions WHERE session_id = %s", (session_id,))
                return cur.fetchone() is not None

    def get_profile(self, profile_id: UUID) -> TripProfile | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM trip_profiles WHERE profile_id = %s", (profile_id,))
                row = cur.fetchone()
        if not row:
            self.profiles.pop(profile_id, None)
            return None
        profile = TripProfile(
            profile_id=row["profile_id"],
            session_id=row["session_id"],
            month=row["month"],
            duration_days=row["duration_days"],
            party_size=row["party_size"],
            interests=list(row["interests"] or []),
            experience_level=row["experience_level"],
            travel_purpose=row["travel_purpose"],
            marriage_cert_history=row["marriage_cert_history"],
            origin_city=row.get("origin_city") or "hanoi",
            selected_destinations=list(row["selected_destinations"] or []),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        self.profiles[profile_id] = profile
        return profile

    def get_pack(self, pack_id: UUID) -> ReadinessPack | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM readiness_packs WHERE pack_id = %s", (pack_id,))
                row = cur.fetchone()
        if not row:
            self.packs.pop(pack_id, None)
            return None
        pack = ReadinessPack(
            pack_id=row["pack_id"],
            profile_id=row["profile_id"],
            sections=row["sections"],
            sources=[SourceRecord.model_validate(item) for item in row["sources"]],
            export_status=row["export_status"],
            share_token=row["share_token"],
            share_token_expiry=row["share_token_expiry"],
            generated_at=row["generated_at"],
        )
        self.packs[pack_id] = pack
        return pack

    def counts(self) -> dict[str, int]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                      (SELECT count(*) FROM user_sessions) AS sessions,
                      (SELECT count(*) FROM trip_profiles) AS profiles,
                      (SELECT count(*) FROM readiness_packs) AS packs
                    """
                )
                row = cur.fetchone()
        return {key: int(row[key]) for key in ["sessions", "profiles", "packs"]}

    def today_cost_vnd(self) -> int:
        """Return total AI cost for today, queried directly from DB (Fix 2: avoid audit_log in-memory scan)."""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COALESCE(SUM(cost_vnd), 0) AS total
                    FROM audit_logs
                    WHERE created_at::date = CURRENT_DATE
                    """
                )
                row = cur.fetchone()
        return int(row["total"]) if row else 0

    def create_session(self, device_type: str = "mobile", locale: str = "vi") -> UUID:
        session_id = uuid4()
        created_at = datetime.now(timezone.utc)
        session = {
            "session_id": session_id,
            "created_at": created_at,
            "device_type": device_type,
            "locale": locale,
            "consent_flags": {"analytics": True},
        }
        with self.lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO user_sessions (session_id, created_at, device_type, locale, consent_flags)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (session_id, created_at, device_type, locale, self._json(session["consent_flags"])),
                    )
            self.sessions[session_id] = session
        self.audit(session_id, "session_started", {"device_type": device_type, "referrer": None})
        return session_id

    def create_profile(self, session_id: UUID, payload: TripProfileCreate) -> TripProfile:
        now = datetime.now(timezone.utc)
        profile = TripProfile(
            profile_id=uuid4(),
            session_id=session_id,
            selected_destinations=[],
            created_at=now,
            updated_at=now,
            **payload.model_dump(),
        )
        with self.lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO trip_profiles (
                          profile_id, session_id, month, duration_days, party_size, interests,
                          experience_level, travel_purpose, marriage_cert_history,
                          origin_city, selected_destinations, created_at, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            profile.profile_id,
                            profile.session_id,
                            profile.month,
                            profile.duration_days,
                            profile.party_size,
                            profile.interests,
                            profile.experience_level,
                            profile.travel_purpose,
                            profile.marriage_cert_history,
                            profile.origin_city,
                            profile.selected_destinations,
                            profile.created_at,
                            profile.updated_at,
                        ),
                    )
            self.profiles[profile.profile_id] = profile
        self.audit(
            session_id,
            "onboarding_completed",
            {
                "duration_days": payload.duration_days,
                "month": payload.month,
                "interests_count": len(payload.interests),
                "travel_purpose": payload.travel_purpose,
                "marriage_cert_history": payload.marriage_cert_history,
                "skipped_fields": 0,
            },
        )
        return profile

    def save_profile(self, profile: TripProfile) -> None:
        with self.lock:
            profile.updated_at = datetime.now(timezone.utc)
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE trip_profiles
                        SET selected_destinations = %s, updated_at = %s
                        WHERE profile_id = %s
                        """,
                        (profile.selected_destinations, profile.updated_at, profile.profile_id),
                    )
            self.profiles[profile.profile_id] = profile

    def save_pack(self, pack: ReadinessPack) -> None:
        with self.lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO readiness_packs (
                          pack_id, profile_id, sections, sources, export_status,
                          share_token, share_token_expiry, generated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (pack_id) DO UPDATE SET
                          sections = EXCLUDED.sections,
                          sources = EXCLUDED.sources,
                          export_status = EXCLUDED.export_status,
                          share_token = EXCLUDED.share_token,
                          share_token_expiry = EXCLUDED.share_token_expiry,
                          generated_at = EXCLUDED.generated_at
                        """,
                        (
                            pack.pack_id,
                            pack.profile_id,
                            self._json(pack.sections),
                            self._json([source.model_dump(mode="json") for source in pack.sources]),
                            pack.export_status,
                            pack.share_token,
                            pack.share_token_expiry,
                            pack.generated_at,
                        ),
                    )
            self.packs[pack.pack_id] = pack

    def create_share_token(self, pack_id: UUID) -> tuple[str, datetime]:
        pack = self.packs[pack_id]
        token = token_urlsafe(24)[:32]
        expiry = datetime.now(timezone.utc) + timedelta(days=30)
        pack.share_token = hash_share_token(token)
        pack.share_token_expiry = expiry
        self.save_pack(pack)
        return token, expiry

    def revoke_share_token(self, pack_id: UUID) -> None:
        pack = self.packs[pack_id]
        pack.share_token = None
        pack.share_token_expiry = None
        self.save_pack(pack)

    def audit(self, session_id: UUID | None, event_type: str, payload: dict, cost_vnd: int = 0) -> None:
        event = {
            "log_id": uuid4(),
            "session_id": session_id,
            "event_type": event_type,
            "payload": payload,
            "cost_vnd": cost_vnd,
            "created_at": datetime.now(timezone.utc),
        }
        with self.lock:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO audit_logs (log_id, session_id, event_type, payload, cost_vnd, created_at)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            event["log_id"],
                            event["session_id"],
                            event["event_type"],
                            self._json(event["payload"]),
                            event["cost_vnd"],
                            event["created_at"],
                        ),
                    )
            self.audit_log.append(event)


def build_store():
    database_url = getenv("ABOARD_DATABASE_URL")
    if database_url:
        return PostgresStore(database_url)
    return MemoryStore()


store = build_store()


def hash_share_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def _json_safe(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "model_dump"):
        return _json_safe(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    return value
