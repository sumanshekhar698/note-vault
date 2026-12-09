# from app.schemas.note import NoteCreate, NoteRead, NoteUpdate

# __all__ = ["NoteCreate", "NoteRead", "NoteUpdate"]


from app.schemas.note import NoteCreate, NoteRead, NoteTrashRead, NoteUpdate
from app.schemas.user import Token, UserCreate, UserRead

__all__ = [
    "NoteCreate",
    "NoteRead",
    "NoteTrashRead",
    "NoteUpdate",
    "Token",
    "UserCreate",
    "UserRead",
]
