"""Purge trashed notes older than the retention window for all users.

Intended for cron / Task Scheduler:

    uv run python scripts/purge_expired_trash.py
    uv run python scripts/purge_expired_trash.py --days 30
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow `uv run python scripts/...` from the project root.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.services import note_service  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Purge expired soft-deleted notes for all users.")
    parser.add_argument(
        "--days",
        type=int,
        default=note_service.TRASH_RETENTION_DAYS,
        help=f"Delete trash older than this many days (default: {note_service.TRASH_RETENTION_DAYS})",
    )
    args = parser.parse_args()
    if args.days < 1:
        print("--days must be >= 1", file=sys.stderr)
        return 2

    db = SessionLocal()
    try:
        purged = note_service.purge_expired_trash_all(db, older_than_days=args.days)
    finally:
        db.close()

    print(f"purged={purged} older_than_days={args.days}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
