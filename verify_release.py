"""Verify SHA256SUMS.txt without third-party packages."""
from __future__ import annotations
import hashlib
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sums = root / "SHA256SUMS.txt"
if not sums.exists():
    print("SHA256SUMS.txt missing")
    sys.exit(2)
bad = 0
for line in sums.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    digest, rel = line.split("  ", 1)
    p = root / rel
    if not p.is_file():
        print("MISSING", rel); bad += 1; continue
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    if h != digest:
        print("BAD", rel); bad += 1
print("OK" if not bad else f"FAILED {bad}")
sys.exit(0 if not bad else 1)
