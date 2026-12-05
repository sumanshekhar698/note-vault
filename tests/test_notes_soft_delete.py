
import time


def create_note(client, title="Test Note"):
    response = client.post(
        "/notes",
        json={
            "title": title,
            "content": "Testing soft delete",
            "is_pinned": False,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_soft_delete_note(client, test_user):
    with client(test_user) as api:
        note = create_note(api)

        response = api.delete(f"/notes/{note['id']}")
        assert response.status_code == 204

        active_notes = api.get("/notes").json()
        assert all(n["id"] != note["id"] for n in active_notes)

        trash = api.get("/notes/trash")
        assert trash.status_code == 200

        trashed_note = next(
            n for n in trash.json() if n["id"] == note["id"]
        )
        assert trashed_note["deleted_at"] is not None


def test_deleted_note_cannot_be_retrieved(client, test_user):
    with client(test_user) as api:
        note = create_note(api)
        api.delete(f"/notes/{note['id']}")

        response = api.get(f"/notes/{note['id']}")
        assert response.status_code == 404


def test_deleted_note_cannot_be_updated(client, test_user):
    with client(test_user) as api:
        note = create_note(api)
        api.delete(f"/notes/{note['id']}")

        response = api.patch(
            f"/notes/{note['id']}",
            json={"title": "Updated title"},
        )
        assert response.status_code == 404


def test_repeated_soft_delete_returns_404(client, test_user):
    with client(test_user) as api:
        note = create_note(api)

        api.delete(f"/notes/{note['id']}")
        response = api.delete(f"/notes/{note['id']}")

        assert response.status_code == 404


def test_restore_note(client, test_user):
    with client(test_user) as api:
        note = create_note(api)
        api.delete(f"/notes/{note['id']}")

        response = api.post(f"/notes/{note['id']}/restore")
        assert response.status_code == 200
        assert response.json()["id"] == note["id"]

        active_notes = api.get("/notes").json()
        assert any(n["id"] == note["id"] for n in active_notes)


def test_restore_active_note_returns_409(client, test_user):
    with client(test_user) as api:
        note = create_note(api)

        response = api.post(f"/notes/{note['id']}/restore")
        assert response.status_code == 409


def test_permanent_delete_active_note_returns_409(client, test_user):
    with client(test_user) as api:
        note = create_note(api)

        response = api.delete(f"/notes/{note['id']}/permanent")
        assert response.status_code == 409


def test_permanent_delete_trashed_note(client, test_user):
    with client(test_user) as api:
        note = create_note(api)
        api.delete(f"/notes/{note['id']}")

        response = api.delete(f"/notes/{note['id']}/permanent")
        assert response.status_code == 204

        response = api.get(f"/notes/{note['id']}")
        assert response.status_code == 404


def test_empty_trash_preserves_active_notes(client, test_user):
    with client(test_user) as api:
        active_note = create_note(api, "Active Note")
        trashed_note = create_note(api, "Trashed Note")

        api.delete(f"/notes/{trashed_note['id']}")

        response = api.delete("/notes/trash")
        assert response.status_code == 204

        active_notes = api.get("/notes").json()
        assert any(n["id"] == active_note["id"] for n in active_notes)

        trash = api.get("/notes/trash").json()
        assert all(n["id"] != trashed_note["id"] for n in trash)


def test_empty_trash_with_no_deleted_notes(client, test_user):
    with client(test_user) as api:
        response = api.delete("/notes/trash")
        assert response.status_code == 204


def test_user_cannot_access_another_users_note(
    client, test_user, another_user
):
    with client(test_user) as user_a:
        note = create_note(user_a, "Private Note")

    with client(another_user) as user_b:
        response = user_b.get(f"/notes/{note['id']}")
        assert response.status_code == 404


def test_user_cannot_restore_another_users_note(
    client, test_user, another_user
):
    with client(test_user) as user_a:
        note = create_note(user_a, "Deleted Private Note")

        response = user_a.delete(f"/notes/{note['id']}")
        assert response.status_code == 204

    with client(another_user) as user_b:
        response = user_b.post(f"/notes/{note['id']}/restore")
        assert response.status_code == 404


def test_user_cannot_permanently_delete_another_users_note(
    client, test_user, another_user
):
    with client(test_user) as user_a:
        note = create_note(user_a, "Another Private Note")

        response = user_a.delete(f"/notes/{note['id']}")
        assert response.status_code == 204

    with client(another_user) as user_b:
        response = user_b.delete(
            f"/notes/{note['id']}/permanent"
        )
        assert response.status_code == 404


def test_user_cannot_soft_delete_another_users_note(
    client, test_user, another_user
):
    with client(test_user) as api:
        note = create_note(api)
        note_id = note["id"]

    with client(another_user) as api:
        response = api.delete(f"/notes/{note_id}")

    assert response.status_code == 404

    with client(test_user) as api:
        response = api.get(f"/notes/{note_id}")

    assert response.status_code == 200


def test_user_cannot_see_another_users_trashed_notes(
    client, test_user, another_user
):
    with client(test_user) as api:
        note = create_note(api, title="Private trashed note")
        note_id = note["id"]

        response = api.delete(f"/notes/{note_id}")
        assert response.status_code == 204

    with client(another_user) as api:
        response = api.get("/notes/trash")

    assert response.status_code == 200
    assert all(note["id"] != note_id for note in response.json())


def test_empty_trash_only_deletes_current_users_notes(
    client, test_user, another_user
):
    with client(test_user) as api:
        first_note = create_note(api, title="User A trash")
        first_note_id = first_note["id"]

        response = api.delete(f"/notes/{first_note_id}")
        assert response.status_code == 204

    with client(another_user) as api:
        second_note = create_note(api, title="User B trash")
        second_note_id = second_note["id"]

        response = api.delete(f"/notes/{second_note_id}")
        assert response.status_code == 204

        response = api.delete("/notes/trash")
        assert response.status_code == 204

        assert api.get("/notes/trash").json() == []

    with client(test_user) as api:
        response = api.get("/notes/trash")

    assert response.status_code == 200
    assert any(
        note["id"] == first_note_id
        for note in response.json()
    )


def test_trash_is_ordered_by_most_recent_deletion(
    client, test_user
):
    with client(test_user) as api:
        older_note = create_note(api, title="Older deletion")
        newer_note = create_note(api, title="Newer deletion")

        older_note_id = older_note["id"]
        newer_note_id = newer_note["id"]

        response = api.delete(f"/notes/{older_note_id}")
        assert response.status_code == 204

        # Ensure the deletion timestamps differ.
        time.sleep(1.1)

        response = api.delete(f"/notes/{newer_note_id}")
        assert response.status_code == 204

        response = api.get("/notes/trash")

    assert response.status_code == 200

    trashed_notes = response.json()

    assert len(trashed_notes) == 2
    assert trashed_notes[0]["id"] == newer_note_id
    assert trashed_notes[1]["id"] == older_note_id
