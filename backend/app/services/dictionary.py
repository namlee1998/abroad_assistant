"""
CC-CEDICT dictionary service — tra cứu Trung ↔ Anh offline thật.

Nguồn: CC-CEDICT (https://www.mdbg.net/chinese/dictionary?page=cc-cedict)
Giấy phép: Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)
Format mỗi dòng: 繁體 简体 [pin1 yin1] /nghĩa 1/nghĩa 2/

File data: app/data/cedict.txt (~9MB, 125k entries)
Tải lại: python -m app.tools.download_cedict

Đây KHÔNG phải hardcode — service đọc file CC-CEDICT thật, build index,
và tra cứu từ thật người dùng nhập. Lookup theo:
  - Chữ Hán (giản thể hoặc phồn thể): khớp chính xác + prefix
  - Pinyin (có hoặc không dấu): khớp âm
  - Tiếng Anh: tìm trong định nghĩa
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock

_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "cedict.txt"

# Regex parse 1 dòng CC-CEDICT: 繁 简 [pinyin] /def1/def2/
_LINE_RE = re.compile(r"^(\S+)\s+(\S+)\s+\[([^\]]*)\]\s+/(.+)/\s*$")

# Pinyin tone-number → tone-mark, để hiển thị đẹp (nǐ hǎo thay vì ni3 hao3)
_TONE_MARKS = {
    "a": "āáǎàa", "e": "ēéěèe", "i": "īíǐìi",
    "o": "ōóǒòo", "u": "ūúǔùu", "v": "ǖǘǚǜü",
}


@dataclass(frozen=True)
class DictEntry:
    traditional: str
    simplified: str
    pinyin: str           # dạng số: "ni3 hao3"
    pinyin_marks: str     # dạng dấu: "nǐ hǎo"
    definitions: list[str]

    def to_dict(self) -> dict:
        return {
            "traditional": self.traditional,
            "simplified": self.simplified,
            "pinyin": self.pinyin,
            "pinyin_marks": self.pinyin_marks,
            "definitions": self.definitions,
        }


def _num_to_mark(syllable: str) -> str:
    """Chuyển 1 âm tiết pinyin số → dấu: 'hao3' → 'hǎo'."""
    m = re.match(r"^([a-zA-Zü:]+)([1-5])?$", syllable)
    if not m:
        return syllable
    base, tone = m.group(1), m.group(2)
    base = base.replace("u:", "v").replace("U:", "v")
    if not tone or tone == "5":
        return base.replace("v", "ü")
    tone_idx = int(tone) - 1
    # Quy tắc đặt dấu: ưu tiên a/e, rồi ou→o, còn lại nguyên âm cuối
    target = None
    if "a" in base.lower():
        target = "a" if "a" in base else "A"
    elif "e" in base.lower():
        target = "e" if "e" in base else "E"
    elif "ou" in base.lower():
        target = "o"
    else:
        for ch in reversed(base):
            if ch.lower() in _TONE_MARKS:
                target = ch
                break
    if target is None:
        return base.replace("v", "ü")
    marked = _TONE_MARKS[target.lower()][tone_idx]
    if target.isupper():
        marked = marked.upper()
    return base.replace(target, marked, 1).replace("v", "ü")


def _pinyin_to_marks(pinyin: str) -> str:
    return " ".join(_num_to_mark(s) for s in pinyin.split())


def _pinyin_plain(pinyin: str) -> str:
    """Bỏ số tone + lowercase để so khớp không dấu: 'Ni3 Hao3' → 'ni hao'."""
    return re.sub(r"[1-5]", "", pinyin).lower().replace("u:", "v").replace(" ", "")


class Dictionary:
    """Load CC-CEDICT vào memory, build index để tra cứu nhanh."""

    def __init__(self) -> None:
        self._entries: list[DictEntry] = []
        self._by_hanzi: dict[str, list[int]] = {}     # giản thể/phồn thể → entry indices
        self._by_pinyin: dict[str, list[int]] = {}    # pinyin không dấu → indices
        self._loaded = False
        self._lock = Lock()

    @property
    def available(self) -> bool:
        return _DATA_PATH.exists()

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            if not _DATA_PATH.exists():
                self._loaded = True
                return
            with _DATA_PATH.open(encoding="utf-8") as f:
                for line in f:
                    if line.startswith("#") or not line.strip():
                        continue
                    m = _LINE_RE.match(line.rstrip("\n"))
                    if not m:
                        continue
                    trad, simp, pinyin, defs = m.groups()
                    entry = DictEntry(
                        traditional=trad,
                        simplified=simp,
                        pinyin=pinyin,
                        pinyin_marks=_pinyin_to_marks(pinyin),
                        definitions=[d for d in defs.split("/") if d],
                    )
                    idx = len(self._entries)
                    self._entries.append(entry)
                    self._by_hanzi.setdefault(simp, []).append(idx)
                    if trad != simp:
                        self._by_hanzi.setdefault(trad, []).append(idx)
                    self._by_pinyin.setdefault(_pinyin_plain(pinyin), []).append(idx)
            self._loaded = True

    def stats(self) -> dict:
        self._ensure_loaded()
        return {
            "available": self.available,
            "entries": len(self._entries),
            "source": "CC-CEDICT (CC BY-SA 4.0)",
        }

    def lookup(self, query: str, limit: int = 20) -> list[dict]:
        """
        Tra cứu thông minh — tự nhận diện loại input:
          - Có chữ Hán  → khớp hanzi (exact + prefix)
          - Có chữ Latin → thử pinyin trước, rồi English definition
        """
        self._ensure_loaded()
        query = query.strip()
        if not query or not self._entries:
            return []

        has_hanzi = any("一" <= ch <= "鿿" for ch in query)
        seen: set[int] = set()
        results: list[int] = []

        def add(indices: list[int]) -> None:
            for i in indices:
                if i not in seen:
                    seen.add(i)
                    results.append(i)
                    if len(results) >= limit:
                        return

        if has_hanzi:
            # 1. Khớp chính xác chữ Hán
            add(self._by_hanzi.get(query, []))
            # 2. Prefix: từ bắt đầu bằng query
            if len(results) < limit:
                for hanzi, idxs in self._by_hanzi.items():
                    if hanzi.startswith(query) and hanzi != query:
                        add(idxs)
                        if len(results) >= limit:
                            break
        else:
            plain = _pinyin_plain(query.replace(" ", ""))
            # 1. Khớp pinyin chính xác (không dấu)
            add(self._by_pinyin.get(plain, []))
            # 2. English: tìm trong định nghĩa
            if len(results) < limit:
                q_lower = query.lower()
                for i, entry in enumerate(self._entries):
                    if i in seen:
                        continue
                    if any(q_lower in d.lower() for d in entry.definitions):
                        add([i])
                        if len(results) >= limit:
                            break

        return [self._entries[i].to_dict() for i in results[:limit]]


# Singleton
dictionary = Dictionary()


@lru_cache(maxsize=512)
def cached_lookup(query: str, limit: int = 20) -> tuple:
    """Cache kết quả lookup phổ biến (immutable tuple để hashable)."""
    return tuple(tuple(sorted(r.items())) for r in dictionary.lookup(query, limit))
