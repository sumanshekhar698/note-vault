from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Note, User
from app.schemas import NoteCreate, NoteUpdate


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")


# Shared filters: the only places that decide "active" vs "trashed"
def _active_notes(user: User):
    return select(Note).where(Note.user_id == user.id, Note.deleted_at.is_(None))


def _trashed_notes(user: User):
    return select(Note).where(Note.user_id == user.id, Note.deleted_at.is_not(None))


def get_owned_note(db: Session, user: User, note_id: int) -> Note:
    """Active notes only (get / update / soft delete)."""
    note = db.scalars(_active_notes(user).where(Note.id == note_id)).first()
    if note is None:
        raise _not_found()
    return note


def _get_owned_note_any_state(db: Session, user: User, note_id: int) -> Note:
    """Active or trashed (restore / permanent delete only)."""
    note = db.scalars(
        select(Note).where(Note.id == note_id, Note.user_id == user.id)
    ).first()
    if note is None:
        raise _not_found()
    return note


def list_notes(db: Session, user: User) -> list[Note]:
    stmt = _active_notes(user).order_by(Note.is_pinned.desc(), Note.updated_at.desc())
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


def soft_delete_note(db: Session, user: User, note_id: int) -> None:
    note = get_owned_note(db, user, note_id)
    note.deleted_at = _utcnow()
    db.commit()


def list_trash(db: Session, user: User) -> list[Note]:
    stmt = _trashed_notes(user).order_by(Note.deleted_at.desc())
    return list(db.scalars(stmt))


def restore_note(db: Session, user: User, note_id: int) -> Note:
    note = _get_owned_note_any_state(db, user, note_id)
    if note.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Note is not in the trash")
    note.deleted_at = None
    db.commit()
    db.refresh(note)
    return note


def permanent_delete_note(db: Session, user: User, note_id: int) -> None:
    note = _get_owned_note_any_state(db, user, note_id)
    if note.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Note is still active")
    db.delete(note)
    db.commit()


def empty_trash(db: Session, user: User) -> None:
    for note in db.scalars(_trashed_notes(user)).all():
        db.delete(note)
    db.commit()

def purge_old_trash(db: Session, days: int = 30) -> int:
    """Permanently delete notes (all users) trashed more than `days` days ago."""
    if days < 0:
        raise ValueError("days must be zero or greater")
    cutoff = _utcnow() - timedelta(days=days)
    old = db.scalars(
        select(Note).where(Note.deleted_at.is_not(None), Note.deleted_at < cutoff)
    ).all()
    for note in old:
        db.delete(note)
    db.commit()
    return len(old)