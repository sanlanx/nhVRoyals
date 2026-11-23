"""Register locally mirrored official legal documents and verify hashes."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "lanhai" / "data"
STATIC = ROOT / "lanhai" / "static"
DOCS = STATIC / "docs"
DOCS.mkdir(parents=True, exist_ok=True)

SPECS = [
    ("DOC-UNCLOS-EN", "UNCLOS", "en", "《联合国海洋法公约》英文作准本", "unclos_e.pdf",
     "https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_e.pdf"),
    ("DOC-UNCLOS-ZH", "UNCLOS", "zh", "《联合国海洋法公约》中文本", "unclos_c.pdf",
     "https://www.un.org/depts/los/convention_agreements/texts/unclos/unclos_c.pdf"),
]


def main():
    documents = []
    for did, iid, lang, title, filename, url in SPECS:
        path = DOCS / filename
        if not path.exists():
            print(f"missing {path}; download it first")
            continue
        raw = path.read_bytes()
        documents.append({
            "id": did, "instrument_id": iid, "language": lang, "title": title,
            "path": f"/docs/{filename}", "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "source_url": url, "license": "UN public document",
            "note": "Local mirror for offline reading; official UN text prevails.",
        })
    (DATA / "legal_documents.json").write_text(json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8")
    instruments = json.loads((DATA / "legal_instruments.json").read_text(encoding="utf-8"))
    by_inst = {}
    for d in documents:
        by_inst.setdefault(d["instrument_id"], []).append({"language": d["language"], "path": d["path"], "title": d["title"]})
    for inst in instruments:
        if inst["id"] in by_inst:
            inst["local_files"] = by_inst[inst["id"]]
    (DATA / "legal_instruments.json").write_text(json.dumps(instruments, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"documents={len(documents)} instruments_updated={len(by_inst)}")


if __name__ == "__main__":
    main()
