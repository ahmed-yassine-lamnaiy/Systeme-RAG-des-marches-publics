# fichier: tests/conftest.py   —   NOUVEAU V3 (fixtures partagées)
import pytest
from fastapi.testclient import TestClient

from tests.support import ALICE, ALICE_PASSWORD, Backend, bearer


@pytest.fixture
def backend(tmp_path):
    return Backend(tmp_path)


@pytest.fixture
def app(backend):
    """Application FastAPI réelle, câblée sur le backend en mémoire."""
    from app import main as app_main
    from app.container import (
        get_answer_use_case,
        get_auth_service,
        get_document_repository,
        get_ingest_use_case,
        get_message_repository,
        get_session_service,
    )

    application = app_main.app
    application.dependency_overrides.update(
        {
            get_auth_service: lambda: backend.auth_service,
            get_session_service: lambda: backend.session_service,
            get_ingest_use_case: lambda: backend.ingest_uc,
            get_answer_use_case: lambda: backend.answer_uc,
            get_document_repository: lambda: backend.document_repo,
            get_message_repository: lambda: backend.message_repo,
        }
    )
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def anon_client(app):
    # Sans "with" : le lifespan (container réel, bge-m3, Ollama) n'est pas exécuté.
    return TestClient(app)


@pytest.fixture
def make_client(app):
    """Fabrique de clients HTTP authentifiés par un jeton donné."""

    def _make(token: str) -> TestClient:
        return TestClient(app, headers=bearer(token))

    return _make


@pytest.fixture
def client(backend, make_client):
    """Client HTTP authentifié en tant qu'alice (propriétaire par défaut des sessions de test)."""
    return make_client(backend.login(ALICE, ALICE_PASSWORD))
