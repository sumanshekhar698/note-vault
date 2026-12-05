# Soft Delete (Trash) for Notes

## Overview
`DELETE /notes/{id}` no longer removes the row. It sets `notes.deleted_at` to the
current UTC time. `deleted_at IS NULL` means the note is active; a timestamp means
it is in the trash. Users can restore a trashed note or delete it permanently.

## Data model and migration
- `Note.deleted_at: Mapped[datetime | None]`, nullable, no default, indexed.
- Migration `add deleted_at to notes` adds the column and index `ix_notes_deleted_at`.
  Existing notes stay active because the column is NULL.
- Both `alembic upgrade head` and `alembic downgrade -1` work.

## Endpoints
| Method and path | Behaviour | Success | Errors |
|---|---|---|---|
| DELETE /notes/{id} | Soft delete | 204 | 404 missing / not yours / already trashed |
| GET /notes | Active notes only | 200 | - |
| GET /notes/{id} | One active note | 200 | 404 deleted / missing / not yours |
| PATCH /notes/{id} | Update active note | 200 | 404 deleted / missing / not yours |
| GET /notes/trash | Own trashed notes, newest deletion first, includes `deleted_at` | 200 | - |
| DELETE /notes/trash | Permanently delete all own trashed notes | 204 | - |
| POST /notes/{id}/restore | Set `deleted_at` back to NULL | 200 | 404 missing / not yours, 409 not in trash |
| DELETE /notes/{id}/permanent | Remove the row | 204 | 404 missing / not yours, 409 still active |

## Design
- All logic lives in `app/services/note_service.py`; routes stay thin.
- **One shared filter.** `_active_notes(user)` and `_trashed_notes(user)` are the only
  places that decide owned + active / owned + trashed, so no read path repeats the filter.
- **Separate lookup for restore and permanent delete.** `get_owned_note` hides deleted
  notes, so `_get_owned_note_any_state` finds both states (still owner-checked) and
  the service then returns 409 if the state is wrong.
- **Ownership.** Every query includes `user_id == current user`, so other users get
  404 for notes in the trash too, never 403, so existence is not revealed.

## Traps and how they were handled
1. **Missed filter leaks deleted notes.** Every read (list, get, update, soft delete)
   goes through `_active_notes`.
2. **Route order.** `/notes/trash` is declared before `/notes/{note_id}` in the router,
   otherwise "trash" would be parsed as an integer id and return 422.
3. **Relationships can leak.** `Tag.notes` and `User.notes` load notes through
   relationships that bypass the service filter. Both now use a join condition that
   adds `Note.deleted_at IS NULL` and are `viewonly=True`, so trashed notes never
   appear through a tag or a user. `Note.tags` is the writable side. Permanent
   delete goes through the ORM, so `note_tags` rows are removed too.
4. **Restore needs its own lookup.** See "Design" above.

## Running
    alembic upgrade head
    uvicorn app.main:app --reload

## Tests
Tests use a separate MySQL database `notes_test` (derived from `DATABASE_URL` with
the database name replaced). Create it once: `CREATE DATABASE notes_test;`

    pip install pytest httpx
    pytest -v

Tables are dropped and recreated before each test. Authentication is replaced by a
test header so two users can be simulated; dev data is never touched.

## Bonus: purge old trash
`note_service.purge_old_trash(db, days=30)` permanently deletes notes trashed more
than 30 days ago. Run it with `python -m app.scripts.purge_trash`. Covered by
`test_purge_old_trash`.