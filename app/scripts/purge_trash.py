from app.database import SessionDep
from app.services import note_service


def main(days: int = 30) -> None:
    get_db = SessionDep.__metadata__[0].dependency
    gen = get_db()
    db = next(gen)
    try:
        count = note_service.purge_old_trash(db, days)
        print(f"Purged {count} note(s) deleted more than {days} days ago.")
    finally:
        gen.close()


if __name__ == "__main__":
    main()