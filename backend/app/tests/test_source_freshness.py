from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.core.schemas import SourceRecord
from app.services.source_freshness import score_source_freshness


def test_high_risk_source_can_expire():
    source = SourceRecord(
        source_id=uuid4(),
        title="Visa source",
        url="https://official.example.com",
        source_type="official",
        last_checked_at=datetime.now(timezone.utc) - timedelta(days=200),
        risk_level="high",
        confidence="confirmed",
    )

    score = score_source_freshness(source)

    assert score["status"] == "expired"
    assert score["max_age_days"] == 90
