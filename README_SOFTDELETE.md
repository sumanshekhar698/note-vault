# Soft Delete for Notes

## Overview

Implemented a soft-delete mechanism for NoteVault using SQLAlchemy and FastAPI. Instead of immediately removing a note from the database, deleting a note moves it to the trash by setting its `deleted_at` timestamp.

## Design Decisions

- Added a nullable, indexed `deleted_at` column to the `notes` table. A `NULL` value indicates an active note; a timestamp indicates a deleted note.
- Updated the service layer to handle soft deletion, restoration, permanent deletion, and emptying the trash.
- Used a shared `get_owned_note()` helper to retrieve only active notes belonging to the authenticated user.
- Added a separate lookup helper for restore and permanent-delete operations, since these operations must also find trashed notes.
- Added `NoteTrashRead` to include `deleted_at` in trash responses.
- Preserved existing note-list ordering and sorted trash by most recent deletion.

## Filtering and Relationship Considerations

All note queries used by the API's service layer explicitly filter by the authenticated user's ID and the appropriate `deleted_at` state.

The existing SQLAlchemy relationships `User.notes` and `Tag.notes` have not been modified. Accessing these relationships directly can still load soft-deleted notes because relationship loading does not automatically apply the active-note filter.

The current notes API uses explicit service-layer queries rather than relying on these relationship collections for note retrieval. Any future code that accesses `User.notes` or `Tag.notes` directly must apply the appropriate filtering to avoid exposing trashed notes.

## Available Endpoints

| Method | Endpoint | Purpose |

| DELETE | `/notes/{id}` | Move a note to trash |
| GET | `/notes/trash` | List trashed notes |
| DELETE | `/notes/trash` | Permanently empty the user's trash |
| POST | `/notes/{id}/restore` | Restore a note |
| DELETE | `/notes/{id}/permanent` | Permanently delete a trashed note |

Normal GET and PATCH operations only work with active notes. All operations enforce note ownership.

## Testing

Tests use a separate MySQL database named `notes_test`, configured through `TEST_DATABASE_URL`. The test suite covers soft deletion, restoration, permanent deletion, trash operations, and ownership checks.

Run the tests using:
export TEST_DATABASE_URL="mysql+pymysql://user:password@localhost:3306/notes_test"
uv run pytest -v

The current test suite contains 17 passing tests.