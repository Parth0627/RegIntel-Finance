import tempfile
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

# Import models so metadata includes all tables
import app.models.auth  # noqa: F401
import app.models.chat  # noqa: F401
import app.models.entities  # noqa: F401
import app.models.extraction  # noqa: F401
import app.models.filings  # noqa: F401
import app.models.graph  # noqa: F401
import app.models.indexing  # noqa: F401
import app.models.instruments  # noqa: F401
import app.models.market  # noqa: F401
import app.models.metrics  # noqa: F401
import app.models.parsing  # noqa: F401
import app.models.portfolio  # noqa: F401
import app.models.review  # noqa: F401
import app.models.sanity  # noqa: F401
import app.models.validation  # noqa: F401
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db_session
from app.main import app
from app.services.m1_ingestion import storage
from app.services.m1_ingestion.storage import LocalFileSystemStorage
from app.workers.celery_app import celery_app


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Returns application test settings."""
    return get_settings()


@pytest.fixture
async def test_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """In-memory SQLite async session factory for tests."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    yield factory

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def test_db_session(
    test_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """In-memory SQLite async database session for unit/API isolation."""
    async with test_session_factory() as session:
        yield session


@pytest.fixture
def temp_storage(monkeypatch: pytest.MonkeyPatch) -> str:
    """Provides isolated temporary storage directory for tests."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_storage = LocalFileSystemStorage(base_path=tmp_dir)
        monkeypatch.setattr(storage, "_storage_service", test_storage)
        yield tmp_dir


@pytest.fixture
async def async_client(
    test_db_session: AsyncSession,
    temp_storage: str,
) -> AsyncGenerator[AsyncClient, None]:
    """Provides async HTTP client configured for testing FastAPI application
    with DB and storage overrides.
    """

    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        yield test_db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    # Existing API tests act as an administrator; access rules have their own tests
    # (tests/api/test_route_protection.py, tests/api/test_auth.py).
    async with AsyncClient(
        transport=transport, base_url="http://testserver", headers=admin_auth_headers()
    ) as client:
        yield client

    app.dependency_overrides.clear()


TEST_ADMIN_ID = "00000000-0000-4000-8000-00000000ad01"


def admin_auth_headers(user_id: str = TEST_ADMIN_ID) -> dict[str, str]:
    """Authorization header for a signed access token with the ADMIN role."""
    from app.services.auth.tokens import create_access_token

    token, _ = create_access_token(user_id, "ADMIN")
    return {"Authorization": f"Bearer {token}"}


def user_auth_headers(user_id: str) -> dict[str, str]:
    """Authorization header for a signed access token with the USER role."""
    from app.services.auth.tokens import create_access_token

    token, _ = create_access_token(user_id, "USER")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def configure_celery_eager() -> None:
    """Configures Celery to run tasks synchronously in tests."""
    celery_app.conf.update(
        task_always_eager=True,
        task_eager_propagates=True,
    )


@pytest.fixture(autouse=True)
def generous_ai_rate_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Some older tests call AI routes against the live database; keep their repeated runs from
    hitting the hourly limits. Tests of the limits themselves set their own values."""
    settings = get_settings()
    monkeypatch.setattr(settings, "RATE_AI_PER_USER_PER_HOUR", 1_000_000)
    monkeypatch.setattr(settings, "RATE_AI_PER_IP_PER_HOUR", 1_000_000)
    # Older tests sign admin tokens for made-up ids; the live role check is tested on its own
    monkeypatch.setattr(settings, "ADMIN_LIVE_ROLE_CHECK", False)
    for name in ("AI_GLOBAL_PER_HOUR", "SUMMARY_PER_USER_PER_HOUR", "CHAT_PER_USER_PER_HOUR", "DEBRIEF_PER_USER_PER_HOUR"):
        monkeypatch.setattr(settings, name, 1_000_000)


@pytest.fixture(autouse=True)
def mailbox():
    """Every test sends email into memory; nothing can reach a real mail server."""
    from app.services.email.service import InMemoryBackend, set_email_backend

    box = InMemoryBackend()
    set_email_backend(box)
    yield box
    set_email_backend(None)
