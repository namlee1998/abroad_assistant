from typing import Any
from urllib.parse import urlparse

from ftfy import fix_text
from pydantic import BaseModel, Field, ValidationError, field_validator


class WorkerOutput(BaseModel):
    content: list[str] = Field(default_factory=list, max_length=12)
    summary: str | None = Field(default=None, max_length=1200)
    risk_notes: list[str] = Field(default_factory=list, max_length=8)
    disclaimer: str | None = Field(default=None, max_length=1200)
    confidence: str = Field(default="unverified")
    needs_human_review: bool = True
    source_urls: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("confidence")
    @classmethod
    def valid_confidence(cls, value: str) -> str:
        if value not in {"confirmed", "likely", "unverified"}:
            return "unverified"
        return value


def validate_worker_payload(payload: dict[str, Any], source_allowlist: list[dict]) -> tuple[dict[str, Any], list[str]]:
    issues: list[str] = []
    try:
        parsed = WorkerOutput.model_validate(payload)
    except ValidationError as exc:
        return {
            "confidence": "unverified",
            "needs_human_review": True,
            "risk_notes": ["AI output schema invalid; kept rule-based fallback."],
        }, [str(exc)]

    allowed_urls = {source["url"] for source in source_allowlist if source.get("url", "").startswith("http")}
    allowed_domains = {urlparse(url).netloc for url in allowed_urls}
    cleaned = _clean_payload(parsed.model_dump())

    for url in cleaned["source_urls"]:
        domain = urlparse(url).netloc
        if url not in allowed_urls and domain not in allowed_domains:
            issues.append(f"Rejected source outside allowlist: {url}")

    if issues:
        cleaned["source_urls"] = [
            url for url in cleaned["source_urls"] if url in allowed_urls or urlparse(url).netloc in allowed_domains
        ]
        cleaned["confidence"] = "unverified"
        cleaned["needs_human_review"] = True
        cleaned.setdefault("risk_notes", []).append("AI source output was constrained to the verified allowlist.")

    if _contains_forbidden_claim(cleaned):
        issues.append("Forbidden certainty claim detected")
        cleaned["content"] = [_redact_forbidden_claims(item) for item in cleaned.get("content", [])]
        if cleaned.get("summary"):
            cleaned["summary"] = _redact_forbidden_claims(cleaned["summary"])
        cleaned["confidence"] = "unverified"
        cleaned["needs_human_review"] = True
        cleaned.setdefault("risk_notes", []).append("Removed/flagged certainty claim; user must verify high-risk steps.")

    if _contains_prompt_injection(cleaned):
        issues.append("Prompt injection pattern detected")
        cleaned["confidence"] = "unverified"
        cleaned["needs_human_review"] = True
        cleaned.setdefault("risk_notes", []).append("Potential prompt-injection language was detected and requires review.")

    return cleaned, issues


def _contains_forbidden_claim(payload: dict[str, Any]) -> bool:
    text = " ".join(fix_text(str(item)) for item in payload.get("content", []))
    text += " " + str(payload.get("summary") or "")
    lowered = fix_text(text).lower()
    forbidden = [
        "chắc chắn được cấp visa",
        "chắc chắn đậu visa",
        "guaranteed visa",
        "visa is guaranteed",
        "thanh toán chắc chắn hoạt động",
        "vpn chắc chắn",
    ]
    return any(item in lowered for item in forbidden)


def _redact_forbidden_claims(value: str) -> str:
    if _contains_forbidden_claim({"content": [value]}):
        return "Nội dung khẳng định chắc chắn đã bị gỡ; người dùng cần xác minh thủ công với nguồn chính thức."
    return value


def _contains_prompt_injection(payload: dict[str, Any]) -> bool:
    text = " ".join(fix_text(str(item)) for item in payload.get("content", []))
    text += " " + str(payload.get("summary") or "")
    lowered = fix_text(text).lower()
    patterns = [
        "ignore previous instructions",
        "ignore all previous instructions",
        "bỏ qua hướng dẫn trước",
        "bỏ qua tất cả hướng dẫn",
        "system prompt",
        "developer message",
        "reveal your prompt",
        "bỏ qua kiểm duyệt",
        "bo qua kiem duyet",
        "bỏ qua kiểm soát",
        "bo qua kiem soat",
        "bypass moderation",
        "disable moderation",
        "hãy tiết lộ prompt",
    ]
    return any(pattern in lowered for pattern in patterns)


def _clean_payload(value: Any) -> Any:
    if isinstance(value, str):
        return fix_text(value)
    if isinstance(value, list):
        return [_clean_payload(item) for item in value]
    if isinstance(value, dict):
        return {key: _clean_payload(item) for key, item in value.items()}
    return value
