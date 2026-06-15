import os

os.environ.setdefault("SCHEDULER_ENABLED", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://breach:breach@localhost:5432/breach_radar_test",
)

engine = create_engine(TEST_DATABASE_URL, future=True)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def prepared_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session(prepared_database):
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(prepared_database):
    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_feed():
    """Feed representativo, incluindo registros com campos faltando (edge cases)."""
    return [
        {
            "Name": "Adobe",
            "Title": "Adobe",
            "Domain": "adobe.com",
            "BreachDate": "2013-10-04",
            "AddedDate": "2013-12-04T00:00:00Z",
            "PwnCount": 152445165,
            "DataClasses": ["Email addresses", "Password hints", "Passwords"],
            "IsVerified": True,
            "IsSensitive": False,
            "IsSpamList": False,
        },
        {
            "Name": "LinkedIn",
            "Title": "LinkedIn",
            "Domain": "linkedin.com",
            "BreachDate": "2012-05-05",
            "AddedDate": "2016-05-21T21:35:40Z",
            "PwnCount": 164611595,
            "DataClasses": ["Email addresses", "Passwords"],
            "IsVerified": True,
            "IsSensitive": False,
            "IsSpamList": False,
        },
        {
            "Name": "Dropbox",
            "Title": "Dropbox",
            "Domain": "dropbox.com",
            "BreachDate": "2012-07-01",
            "AddedDate": "2016-08-31T00:19:19Z",
            "PwnCount": 68648009,
            "DataClasses": ["Email addresses", "Passwords"],
            "IsVerified": True,
            "IsSensitive": False,
            "IsSpamList": False,
        },
        {
            "Name": "OnlyEmails",
            "BreachDate": "2020-01-15",
            "AddedDate": "2020-02-01T00:00:00Z",
            "PwnCount": 1000,
            "IsVerified": False,
            "IsSensitive": True,
            "IsSpamList": False,
        },
    ]
