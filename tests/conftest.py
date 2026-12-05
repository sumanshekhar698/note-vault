import pytest
from fastapi import Depends, HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401  (registers all tables)
from app.config import settings
from app.core.deps import CurrentUser
from app.database import Base, SessionDep
from app.main import app as fastapi_app
from app.models import User

# Always a SEPARATE database, never your dev data
TEST_URL = make_url(settings.database_url).set(database="notes_test")
assert TEST_URL.database == "notes_test"
engine = create_engine(TEST_URL)
TestingSession = sessionmaker(bind=engine)

# Reuse the app's own dependencies so we don't need to know their names
DB_DEP = SessionDep.__metadata__[0].dependency
USER_DEP = CurrentUser.__metadata__[0].dependency


def override_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


def override_user(request: Request, db=Depends(override_db)):
    uid = request.headers.get("X-Test-User")
    user = db.get(User, int(uid)) if uid else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


@pytest.fixture(autouse=True)
def _fresh_tables():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    fastapi_app.dependency_overrides[DB_DEP] = override_db
    fastapi_app.dependency_overrides[USER_DEP] = override_user
    yield
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def db():
    session = TestingSession()
    yield session
    session.close()


def _make_user(db, email, name):
    user = User(email=email, name=name, hashed_password="x")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def user_a(db):
    return _make_user(db, "a@test.com", "A")


@pytest.fixture
def user_b(db):
    return _make_user(db, "b@test.com", "B")


@pytest.fixture
def client_a(user_a):
    return TestClient(fastapi_app, headers={"X-Test-User": str(user_a.id)})


@pytest.fixture
def client_b(user_b):
    return TestClient(fastapi_app, headers={"X-Test-User": str(user_b.id)})


@pytest.fixture
def note(client_a):
    res = client_a.post("/notes", json={"title": "My note", "content": "hello"})
    assert res.status_code == 201
    return res.json()