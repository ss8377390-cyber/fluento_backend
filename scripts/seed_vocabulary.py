"""Idempotent SQLite vocabulary seeder for FLUENTO.

Run from backend/:
    python -m scripts.seed_vocabulary
"""
import json
from pathlib import Path

from app.core.database import get_db_client

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "dictionary_seed.json"
COLLECTION = "vocabulary"


def seed_vocabulary() -> int:
    with DATA_PATH.open("r", encoding="utf-8") as f:
        entries = json.load(f)

    db = get_db_client()
    batch = db.batch()
    for entry in entries:
        doc_ref = db.collection(COLLECTION).document(entry["word_id"])
        batch.set(doc_ref, entry, merge=True)
    batch.commit()
    return len(entries)


if __name__ == "__main__":
    count = seed_vocabulary()
    print(f"Seeded {count} vocabulary entries into '{COLLECTION}'.")
