import os

os.environ["ABOARD_AI_ENABLED"] = "0"
os.environ["ABOARD_LIVE_API"] = "0"

from app.core.schemas import TripProfileCreate
from app.services.pack import build_pack
from app.services.review import review_queue, update_review
from app.services.store import store


def test_review_queue_and_approve():
    session_id = store.create_session()
    profile = store.create_profile(
        session_id,
        TripProfileCreate(
            month=10,
            duration_days=5,
            party_size=2,
            interests=["culture", "food"],
            experience_level="first_time",
        ),
    )
    pack = build_pack(profile, ["chengdu"])

    assert any(item["pack_id"] == str(pack.pack_id) for item in review_queue())

    result = update_review(pack.pack_id, "internet", "approved", "Checked manually")
    assert result["status"] == "approved"
    assert store.packs[pack.pack_id].sections["internet"]["needs_human_review"] is False
