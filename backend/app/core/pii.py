import re


PATTERNS = [
    re.compile(r"\b[A-Z]{1,2}\d{7,8}\b"),
    re.compile(r"\b\d{12}\b"),
    re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    re.compile(r"\b\d{3}[\s-]?\d{3}[\s-]?\d{3}\b"),
]


def redact_pii(value: str | None) -> tuple[str | None, bool]:
    if value is None:
        return None, False

    redacted = value
    found = False
    for pattern in PATTERNS:
        redacted, count = pattern.subn("[REDACTED]", redacted)
        found = found or count > 0
    return redacted, found
