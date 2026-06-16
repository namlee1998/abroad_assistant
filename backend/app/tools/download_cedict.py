"""
Tải CC-CEDICT dictionary file.

Usage:
    python -m app.tools.download_cedict

Tải file từ MDBG (~3.8MB gzip → ~9.4MB), giải nén vào app/data/cedict.txt.
CC-CEDICT giấy phép CC BY-SA 4.0. File không commit vào git (xem .gitignore).
"""
import gzip
import sys
from pathlib import Path

import httpx

URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
OUT = Path(__file__).resolve().parents[1] / "data" / "cedict.txt"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading CC-CEDICT from {URL} ...")
    verify = True
    try:
        with httpx.Client(timeout=60, verify=verify, follow_redirects=True) as client:
            resp = client.get(URL)
            resp.raise_for_status()
            raw = gzip.decompress(resp.content)
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        raise SystemExit(1)

    OUT.write_bytes(raw)
    entries = sum(
        1 for line in raw.decode("utf-8").splitlines()
        if line and not line.startswith("#")
    )
    print(f"Saved {OUT} — {len(raw) / 1_000_000:.1f} MB, {entries:,} entries")


if __name__ == "__main__":
    main()
