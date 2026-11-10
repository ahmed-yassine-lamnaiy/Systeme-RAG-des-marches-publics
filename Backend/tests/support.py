# fichier: tests/support.py   —   NOUVEAU V3 (backend en mémoire partagé par les 3 suites)
"""Backend V3 complet pour les tests : aucun Docker, aucun réseau, aucun Ollama.

Vrais composants : QdrantSessionVectorStore (QdrantClient ":memory:"), dépôts SQLite
(fichier temporaire), parser/chunker, AuthService + Argon2id.
Factices : embedder (sac-de-mots) et LLM.
"""
import math
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import fitz  # PyMuPDF : génère de vrais PDF déterministes
from qdrant_client import QdrantClient

from app.application.answer_question import AnswerQuestionUseCase
from app.application.auth_service import AuthService
from app.application.ingest_document import IngestDocumentUseCase
from app.application.manage_session import SessionService
from app.domain.entities import Chunk, Document
from app.domain.ports import LLM, Embedder
from app.domain.value_objects import DocumentStatut, DocumentType
from app.infrastructure.db.session import build_engine, build_session_factory
from app.infrastructure.db.sqlite_auth_token_repository import SqliteAuthTokenRepository
from app.infrastructure.db.sqlite_document_repository import SqliteDocumentRepository
from app.infrastructure.db.sqlite_message_repository import SqliteMessageRepository
from app.infrastructure.db.sqlite_session_repository import SqliteSessionRepository
from app.infrastructure.db.sqlite_user_repository import SqliteUserRepository
from app.infrastructure.files.disk_file_store import DiskFileStore
from app.infrastructure.parsing.chunker import RecursiveChunker
from app.infrastructure.parsing.pdf_parser import PyMuPdfParser
from app.infrastructure.security.password_hasher import Argon2PasswordHasher
from app.infrastructure.vectorstore.qdrant_store import QdrantSessionVectorStore

DIM = 1024
TEXT_A = "Le délai d'exécution des travaux est fixé à quatre-vingt-dix jours calendaires."
TEXT_B = "La caution définitive représente trois pour cent du montant total du marché."
ALICE, ALICE_PASSWORD = "alice", "motdepasse-alice"
BOB, BOB_PASSWORD = "bob", "motdepasse-bob"

_STOPWORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "est", "et", "quel", "quelle",
    "quels", "quelles", "pour", "dans", "sur", "que", "qui", "the", "is", "of",
}


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-zàâçéèêëîïôûùüÿœæ0-9]+", text.lower())
    return [w for w in words if len(w) > 3 and w not in _STOPWORDS]


def make_pdf(text: str) -> bytes:
    """Vrai PDF déterministe contenant `text` (E2E HTTP réel)."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class FakeEmbedder(Embedder):
    """Sac-de-mots haché, L2-normalisé : mots de contenu disjoints -> vecteurs orthogonaux."""

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * DIM
        for tok in _tokens(text):
            v[hash(tok) % DIM] += 1.0
        norm = math.sqrt(sum(x * x for x in v))
        if norm == 0.0:
            v[0] = 1.0
            return v
        return [x / norm for x in v]

    def embed_texts(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


class FakeLLM(LLM):
    def generate(self, system_prompt, user_prompt):
        return "Réponse fondée uniquement sur le contexte fourni."


class Clock:
    """Horloge contrôlable : advance() simule l'écoulement du temps (expiration des jetons)."""

    def __init__(self):
        self._offset = timedelta(0)

    def now(self) -> datetime:
        return datetime.utcnow() + self._offset

    def advance(self, delta: timedelta) -> None:
        self._offset += delta


class Backend:
    """Câblage V3 complet, équivalent à app/container.py mais en mémoire et déterministe."""

    def __init__(self, tmp_path: Path):
        engine = build_engine(f"sqlite:///{tmp_path / 'meta.db'}")
        self.session_factory = build_session_factory(engine)
        self.session_repo = SqliteSessionRepository(self.session_factory)
        self.document_repo = SqliteDocumentRepository(self.session_factory)
        self.message_repo = SqliteMessageRepository(self.session_factory)
        self.user_repo = SqliteUserRepository(self.session_factory)
        self.token_repo = SqliteAuthTokenRepository(self.session_factory)
        self.file_store = DiskFileStore(tmp_path / "raw")
        self.vector_store = QdrantSessionVectorStore(
            dim=DIM, distance="cosine", client=QdrantClient(location=":memory:")
        )
        self.embedder = FakeEmbedder()
        self.llm = FakeLLM()
        # Parser/chunker RÉELS (le pipeline HTTP indexe un vrai PDF) ; embedder/LLM factices.
        self.parser = PyMuPdfParser()
        self.chunker = RecursiveChunker(800, 150)
        self.clock = Clock()
        self.auth_service = AuthService(
            self.user_repo,
            self.token_repo,
            Argon2PasswordHasher(),
            token_ttl=timedelta(hours=8),
            allow_registration=True,
            now=self.clock.now,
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
            self.embedder, self.vector_store, self.llm, self.message_repo, 5, 0.37,
        )
        # Propriétaire par défaut des sessions de test.
        self.user = self.auth_service.register(ALICE, ALICE_PASSWORD)

    def login(self, username: str, password: str) -> str:
        return self.auth_service.login(username, password).access_token

    def index_text(self, session_id, filename, text, phase=None, category=None):
        """Indexation déterministe SANS PDF (exerce le vrai vector store + dépôts)."""
        document_id = str(uuid.uuid4())
        self.document_repo.create_document(
            Document(
                id=document_id, session_id=session_id, nom_fichier=filename,
                chemin_disque="(test)", hash="h", type=DocumentType.NUMERIQUE,
                statut=DocumentStatut.INDEXE, nb_pages=1, phase=phase, category=category,
            )
        )
        paras = [p for p in text.split("\n") if p.strip()]
        chunks = [
            Chunk(
                id=str(uuid.uuid4()), document_id=document_id, page=1, position=i,
                texte=para, nom_fichier=filename, element_type="PARAGRAPH",
                phase=phase, category=category,
            )
            for i, para in enumerate(paras)
        ]
        vectors = self.embedder.embed_texts([c.texte for c in chunks])
        self.vector_store.upsert(session_id, chunks, vectors)
        self.document_repo.save_chunks(chunks)
        return document_id
