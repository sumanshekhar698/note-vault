from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Note, User
from app.schemas import NoteCreate, NoteUpdate

TRASH_RETENTION_DAYS = 30


def get_owned_note(db: Session, user: User, note_id: int) -> Note:
    """Return an active note owned by the user. Trashed notes look like 404."""
    note = db.get(Note, note_id)
    if note is None or note.user_id != user.id or note.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return note


def get_owned_note_any(db: Session, user: User, note_id: int) -> Note:
    """Return an owned note whether active or trashed (restore / permanent delete)."""
    note = db.get(Note, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return note


def list_notes(db: Session, user: User) -> list[Note]:
    stmt = (
        select(Note)
        .where(Note.user_id == user.id, Note.deleted_at.is_(None))
        .order_by(Note.is_pinned.desc(), Note.updated_at.desc())
    )
    return list(db.scalars(stmt))


def create_note(db: Session, user: User, payload: NoteCreate) -> Note:
    note = Note(**payload.model_dump(), user_id=user.id)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def update_note(db: Session, user: User, note_id: int, payload: NoteUpdate) -> Note:
    note = get_owned_note(db, user, note_id)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(note, field, value)
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, user: User, note_id: int) -> None:
    """Soft-delete: set deleted_at. Already trashed → 404."""
    note = get_owned_note(db, user, note_id)
    note.deleted_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()


def list_trashed_notes(db: Session, user: User) -> list[Note]:
    stmt = select(Note).where(Note.user_id == user.id, Note.deleted_at.is_not(None)).order_by(Note.deleted_at.desc())
    return list(db.scalars(stmt))


def empty_trash(db: Session, user: User) -> None:
    """Permanently delete all trashed notes for this user. Active notes stay."""
    stmt = select(Note).where(Note.user_id == user.id, Note.deleted_at.is_not(None))
    for note in db.scalars(stmt):
        db.delete(note)
    db.commit()


def _purge_expired_notes(
    db: Session,
    *,
    older_than_days: int = TRASH_RETENTION_DAYS,
    user_id: int | None = None,
) -> int:
    """Hard-delete trashed notes older than the cutoff. Optionally limit to one user."""
    cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=older_than_days)
    conditions = [Note.deleted_at.is_not(None), Note.deleted_at < cutoff]
    if user_id is not None:
        conditions.append(Note.user_id == user_id)
    notes = list(db.scalars(select(Note).where(*conditions)))
    for note in notes:
        db.delete(note)
    db.commit()
    return len(notes)


def purge_expired_trash(db: Session, user: User, *, older_than_days: int = TRASH_RETENTION_DAYS) -> int:
    """Hard-delete this user's trashed notes older than `older_than_days`."""
    return _purge_expired_notes(db, older_than_days=older_than_days, user_id=user.id)


def purge_expired_trash_all(db: Session, *, older_than_days: int = TRASH_RETENTION_DAYS) -> int:
    """Hard-delete everyone's trashed notes older than `older_than_days` (for cron / jobs)."""
    return _purge_expired_notes(db, older_than_days=older_than_days, user_id=None)


def restore_note(db: Session, user: User, note_id: int) -> Note:
    note = get_owned_note_any(db, user, note_id)
    if note.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Note is not in the trash",
        )
    note.deleted_at = None
    db.commit()
    db.refresh(note)
    return note


def permanently_delete_note(db: Session, user: User, note_id: int) -> None:
    note = get_owned_note_any(db, user, note_id)
    if note.deleted_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Note is still active; soft-delete it first",
        )
    db.delete(note)
    db.commit()
