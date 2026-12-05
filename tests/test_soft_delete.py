from datetime import datetime, timedelta

from app.models import Note, Tag
from app.services import note_service


def ids(response):
    return [n["id"] for n in response.json()]


def test_delete_hides_note(client_a, note):
    assert client_a.delete(f"/notes/{note['id']}").status_code == 204
    assert note["id"] not in ids(client_a.get("/notes"))
    assert client_a.get(f"/notes/{note['id']}").status_code == 404


def test_delete_appears_in_trash(client_a, note):
    client_a.delete(f"/notes/{note['id']}")
    res = client_a.get("/notes/trash")
    assert res.status_code == 200  # proves /trash is not swallowed by /{note_id}
    assert note["id"] in ids(res)
    assert res.json()[0]["deleted_at"] is not None


def test_restore_brings_note_back(client_a, note):
    client_a.delete(f"/notes/{note['id']}")
    res = client_a.post(f"/notes/{note['id']}/restore")
    assert res.status_code == 200
    assert note["id"] in ids(client_a.get("/notes"))
    assert client_a.get("/notes/trash").json() == []


def test_restore_active_note_409(client_a, note):
    assert client_a.post(f"/notes/{note['id']}/restore").status_code == 409


def test_permanent_delete_active_note_409(client_a, note):
    assert client_a.delete(f"/notes/{note['id']}/permanent").status_code == 409


def test_permanent_delete_trashed_note(client_a, note, db):
    client_a.delete(f"/notes/{note['id']}")
    assert client_a.delete(f"/notes/{note['id']}/permanent").status_code == 204
    assert client_a.get("/notes/trash").json() == []
    assert db.get(Note, note["id"]) is None  # really gone from the database


def test_other_user_cannot_see_restore_or_delete_trashed_note(client_a, client_b, note):
    client_a.delete(f"/notes/{note['id']}")
    assert client_b.get("/notes/trash").json() == []
    assert client_b.post(f"/notes/{note['id']}/restore").status_code == 404
    assert client_b.delete(f"/notes/{note['id']}/permanent").status_code == 404
    assert note["id"] in ids(client_a.get("/notes/trash"))  # still there for A


def test_delete_already_deleted_note_404(client_a, note):
    client_a.delete(f"/notes/{note['id']}")
    assert client_a.delete(f"/notes/{note['id']}").status_code == 404


def test_update_deleted_note_404(client_a, note):
    client_a.delete(f"/notes/{note['id']}")
    res = client_a.patch(f"/notes/{note['id']}", json={"title": "new"})
    assert res.status_code == 404


def test_missing_note_404(client_a):
    assert client_a.delete("/notes/99999").status_code == 404
    assert client_a.post("/notes/99999/restore").status_code == 404
    assert client_a.delete("/notes/99999/permanent").status_code == 404


def test_trash_newest_deletion_first(client_a):
    first = client_a.post("/notes", json={"title": "one"}).json()
    second = client_a.post("/notes", json={"title": "two"}).json()
    client_a.delete(f"/notes/{first['id']}")
    client_a.delete(f"/notes/{second['id']}")
    assert ids(client_a.get("/notes/trash")) == [second["id"], first["id"]]


def test_empty_trash_keeps_active_notes(client_a):
    keep = client_a.post("/notes", json={"title": "keep"}).json()
    gone = client_a.post("/notes", json={"title": "gone"}).json()
    client_a.delete(f"/notes/{gone['id']}")
    assert client_a.delete("/notes/trash").status_code == 204
    assert client_a.get("/notes/trash").json() == []
    assert ids(client_a.get("/notes")) == [keep["id"]]


def test_empty_trash_does_not_touch_other_users(client_a, client_b):
    b_note = client_b.post("/notes", json={"title": "b"}).json()
    client_b.delete(f"/notes/{b_note['id']}")
    client_a.delete("/notes/trash")
    assert b_note["id"] in ids(client_b.get("/notes/trash"))


def test_tag_relationship_does_not_leak_deleted_notes(client_a, note, db, user_a):
    tag = Tag(name="work", user_id=user_a.id)
    db_note = db.get(Note, note["id"])
    db_note.tags.append(tag)
    db.commit()
    db.refresh(tag)
    assert [n.id for n in tag.notes] == [note["id"]]

    client_a.delete(f"/notes/{note['id']}")
    db.expire_all()
    assert tag.notes == []


# ---------- Bonus: purge notes deleted more than 30 days ago ----------
def test_purge_old_trash(client_a, db, user_a):
    old = client_a.post("/notes", json={"title": "old"}).json()
    recent = client_a.post("/notes", json={"title": "recent"}).json()
    active = client_a.post("/notes", json={"title": "active"}).json()
    client_a.delete(f"/notes/{old['id']}")
    client_a.delete(f"/notes/{recent['id']}")

    db.get(Note, old["id"]).deleted_at = datetime.utcnow() - timedelta(days=31)
    db.commit()

    assert note_service.purge_old_trash(db, days=30) == 1
    db.expire_all()
    assert db.get(Note, old["id"]) is None
    assert db.get(Note, recent["id"]) is not None
    assert db.get(Note, active["id"]) is not None