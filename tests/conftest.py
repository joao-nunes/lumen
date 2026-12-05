"""Fixtures shared by all test packages.

Database fixtures: a migrated test database, one transaction per test.
Tests that need the database are skipped automatically when PostgreSQL isn't
reachable. Start it with `docker compose up -d db`. Set LUMEN_REQUIRE_DB=1
(as CI does) to fail instead of skipping, so a broken database setup can't
silently turn the integration suite green.
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from argon2 import PasswordHasher
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from lumen.auth.passwords import Passwords
from lumen.config import get_settings
from tests.ollama_stub import Stub


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    # Any test that (transitively) needs the database is an integration test.
    for item in items:
        if "engine" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """The test database, migrated to head, connected as its owner."""
    url = get_settings().test_database_url
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError:
        message = "PostgreSQL test database is not reachable (docker compose up -d db)"
        if os.environ.get("LUMEN_REQUIRE_DB") == "1":
            pytest.fail(message)
        pytest.skip(message)

    # Downgrading first exercises the downgrade path and guarantees a clean schema.
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")

    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session whose work is rolled back after each test, even if the test commits."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def passwords() -> Passwords:
    """Argon2id with minimal cost parameters, so tests stay fast.

    Production parameters are covered by a dedicated test.
    """
    return Passwords(PasswordHasher(time_cost=1, memory_cost=8, parallelism=1))


@pytest.fixture
def stub() -> Iterator[Stub]:
    """A stand-in for Ollama, for the clients that talk to a local model."""
    server = Stub()
    yield server
    server.close()


def _truncate_all(engine: Engine) -> None:
    with engine.begin() as conn:
        tables = conn.scalars(
            text(
                "SELECT quote_ident(table_schema) || '.' || quote_ident(table_name) "
                "FROM information_schema.tables "
                "WHERE table_schema IN ('public', 'auth') AND table_type = 'BASE TABLE' "
                "AND table_name <> 'alembic_version'"
            )
        ).all()
        # A request that leaked a transaction would otherwise block this forever.
        conn.execute(text("SET LOCAL lock_timeout = '5s'"))
        conn.execute(text(f"TRUNCATE {', '.join(tables)} CASCADE"))


def as_role(url: str, role: str) -> str:
    # Local and CI role passwords equal the role name (docker/postgres/init).
    return make_url(url).set(username=role, password=role).render_as_string(hide_password=False)


@pytest.fixture
def clean_db(engine: Engine) -> Iterator[Engine]:
    """For code that commits its own transactions, such as the app and the hosted gateway:
    every table is truncated before and after the test, because a rollback can't undo another
    connection's commits."""
    _truncate_all(engine)
    yield engine
    _truncate_all(engine)
