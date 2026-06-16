from datetime import datetime, timezone

from app.core.schemas import SourceRecord


RISK_MAX_AGE_DAYS = {
    "high": 90,
    "medium": 180,
    "low": 365,
}


def score_source_freshness(source: SourceRecord, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    age_days = max(0, (now - source.last_checked_at).days)
    max_age = RISK_MAX_AGE_DAYS[source.risk_level]
    status = "fresh" if age_days <= max_age else "stale"
    if age_days > max_age * 2:
        status = "expired"
    return {
        "source_id": str(source.source_id),
        "title": source.title,
        "url": source.url,
        "risk_level": source.risk_level,
        "confidence": source.confidence,
        "last_checked_at": source.last_checked_at.isoformat(),
        "age_days": age_days,
        "max_age_days": max_age,
        "status": status,
    }


def source_freshness_report(sources: list[SourceRecord]) -> dict:
    items = [score_source_freshness(source) for source in sources]
    return {
        "total": len(items),
        "fresh": sum(1 for item in items if item["status"] == "fresh"),
        "stale": sum(1 for item in items if item["status"] == "stale"),
        "expired": sum(1 for item in items if item["status"] == "expired"),
        "items": items,
    }
