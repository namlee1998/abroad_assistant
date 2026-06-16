from datetime import datetime, timezone
from uuid import UUID

from app.services.store import store


def review_queue() -> list[dict]:
    items: list[dict] = []
    for pack in store.packs.values():
        for section_name, section in pack.sections.items():
            if isinstance(section, dict) and section.get("needs_human_review"):
                items.append(
                    {
                        "pack_id": str(pack.pack_id),
                        "profile_id": str(pack.profile_id),
                        "section": section_name,
                        "title": section.get("title", section_name),
                        "confidence": section.get("ai_confidence") or section.get("confidence") or "unverified",
                        "reason": section.get("verification_status") or section.get("disclaimer") or "Needs review",
                        "generated_at": pack.generated_at.isoformat(),
                    }
                )
    return items


def update_review(pack_id: UUID, section_name: str, status: str, reviewer_note: str | None = None) -> dict:
    pack = store.get_pack(pack_id)
    if not pack:
        raise KeyError("Pack not found")
    section = pack.sections.get(section_name)
    if not isinstance(section, dict):
        raise KeyError("Section not found")

    now = datetime.now(timezone.utc).isoformat()
    section["review_status"] = status
    section["reviewer_note"] = reviewer_note
    section["reviewed_at"] = now
    if status == "approved":
        section["needs_human_review"] = False
    if status == "rejected":
        section["needs_human_review"] = True
        section["ai_confidence"] = "unverified"
    pack.sections[section_name] = section
    store.save_pack(pack)
    store.audit(None, "human_review_updated", {"pack_id": str(pack_id), "section": section_name, "status": status})
    return {
        "pack_id": str(pack_id),
        "section": section_name,
        "status": status,
        "reviewed_at": now,
    }
