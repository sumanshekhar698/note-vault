
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.core.deps import get_current_user
from app.main import app
from app.models import Note, Tag, User, note_tags


@pytest.fixture(scope="session")
def test_engine():
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.fail("TEST_DATABASE_URL environment variable is required")

    url = make_url(database_url)

    if url.database != "notes_test":
        pytest.fail("Tests must run against the notes_test database")

    engine = create_engine(database_url, pool_pre_ping=True)

    yield engine

    engine.dispose()



@pytest.fixture
def db_session(test_engine):
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    # Clear data left by previous test runs.
    with test_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())

    db = TestingSessionLocal()

    yield db

    db.close()



@pytest.fixture
def test_user(db_session):
    user = User(
        email="test@example.com",
        name="Test User",
        hashed_password="test-password",
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def another_user(db_session):
    user = User(
        email="another@example.com",
        name="Another User",
        hashed_password="another-password",
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def client(db_session):
    def make_client(user):
        def override_get_db():
            yield db_session

        def override_get_current_user():
            return user

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = override_get_current_user

        return TestClient(app)

    yield make_client

    app.dependency_overrides.clear()
