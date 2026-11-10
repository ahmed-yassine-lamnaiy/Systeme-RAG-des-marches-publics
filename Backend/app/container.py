# fichier: app/container.py   —   MODIFIÉ V3 (OllamaLLM + comptes/jetons + AuthService)
from datetime import timedelta
from functools import lru_cache

from app.application.answer_question import AnswerQuestionUseCase
from app.application.auth_service import AuthService
from app.application.ingest_document import IngestDocumentUseCase
from app.application.manage_session import SessionService
from app.config import get_settings
from app.domain.ports import DocumentRepository, MessageRepository, SessionRepository
from app.infrastructure.db.session import build_engine, build_session_factory
from app.infrastructure.db.sqlite_auth_token_repository import SqliteAuthTokenRepository
from app.infrastructure.db.sqlite_document_repository import SqliteDocumentRepository
from app.infrastructure.db.sqlite_message_repository import SqliteMessageRepository
from app.infrastructure.db.sqlite_session_repository import SqliteSessionRepository
from app.infrastructure.db.sqlite_user_repository import SqliteUserRepository
from app.infrastructure.embeddings.embedder import BgeEmbedder
from app.infrastructure.files.disk_file_store import DiskFileStore
from app.infrastructure.llm.ollama_llm import OllamaLLM
from app.infrastructure.parsing.chunker import RecursiveChunker
from app.infrastructure.parsing.pdf_parser import PyMuPdfParser
from app.infrastructure.security.password_hasher import Argon2PasswordHasher
from app.infrastructure.vectorstore.qdrant_store import QdrantSessionVectorStore


class Container:
    """Instancie et câble tout le backend V3 (une seule fois)."""

    def __init__(self):
        s = get_settings()
        self.settings = s

        engine = build_engine(s.database_url)
        session_factory = build_session_factory(engine)

        # --- Dépôts SQLite dédiés ---
        self.session_repo = SqliteSessionRepository(session_factory)
        self.document_repo = SqliteDocumentRepository(session_factory)
        self.message_repo = SqliteMessageRepository(session_factory)
        self.user_repo = SqliteUserRepository(session_factory)
        self.token_repo = SqliteAuthTokenRepository(session_factory)

        # --- Adapters réutilisés de V1/V2 ---
        self.file_store = DiskFileStore(s.raw_dir)
        self.parser = PyMuPdfParser()
        self.chunker = RecursiveChunker(s.chunk_size, s.chunk_overlap)
        self.embedder = BgeEmbedder(s.embedding_model, s.embedding_device)

        # --- LLM 100 % local (Ollama) ---
        self.llm = OllamaLLM(
            base_url=s.ollama_base_url,
            model=s.ollama_model,
            temperature=s.ollama_temperature,
            num_predict=s.ollama_num_predict,
            num_ctx=s.ollama_num_ctx,
            timeout_s=s.ollama_timeout_s,
            keep_alive=s.ollama_keep_alive,
        )

        # --- VectorStore SESSION-AWARE (une collection par session) ---
        self.vector_store = QdrantSessionVectorStore(
            url=s.qdrant_url, dim=s.embedding_dim, distance=s.qdrant_distance
        )

        # --- Sécurité ---
        self.password_hasher = Argon2PasswordHasher()

        # --- Cas d'usage ---
        self.auth_service = AuthService(
            self.user_repo,
            self.token_repo,
            self.password_hasher,
            token_ttl=timedelta(minutes=s.auth_token_ttl_minutes),
            allow_registration=s.auth_allow_registration,
            max_failed_logins=s.auth_max_failed_logins,
            lockout=timedelta(minutes=s.auth_lockout_minutes),
        )
        self.session_service = SessionService(
            self.session_repo, self.vector_store, self.file_store,
            self.document_repo, self.message_repo,
        )
        self.ingest_uc = IngestDocumentUseCase(
            self.file_store, self.parser, self.chunker, self.embedder,
            self.vector_store, self.document_repo,
        )
        self.answer_uc = AnswerQuestionUseCase(
            self.embedder, self.vector_store, self.llm, self.message_repo,
            s.top_k, s.score_threshold,
        )


@lru_cache
def get_container() -> Container:
    return Container()


# --- Fournisseurs FastAPI (les routes ne dépendent que de cas d'usage / ports) ---
def get_auth_service() -> AuthService:
    return get_container().auth_service


def get_session_service() -> SessionService:
    return get_container().session_service


def get_ingest_use_case() -> IngestDocumentUseCase:
    return get_container().ingest_uc


def get_answer_use_case() -> AnswerQuestionUseCase:
    return get_container().answer_uc


def get_session_repository() -> SessionRepository:
    return get_container().session_repo


def get_document_repository() -> DocumentRepository:
    return get_container().document_repo


def get_message_repository() -> MessageRepository:
    return get_container().message_repo
