# fichier: app/application/manage_session.py   —   MODIFIÉ V3 (sessions possédées par un utilisateur)
import logging
import uuid

from app.domain.entities import Session
from app.domain.ports import (
    DocumentRepository,
    FileStore,
    MessageRepository,
    SessionRepository,
    SessionVectorStore,
)
from app.domain.value_objects import SessionMode

logger = logging.getLogger(__name__)


class SessionService:
    """
    Cycle de vie d'une Session à cheval sur DEUX systèmes indépendants
    (SQLite + Qdrant). Pas de transaction ACID distribuée : stratégie de
    COMPENSATION (création) et ORDRE FAIL-SAFE (suppression).
    V3 : chaque session appartient à UN utilisateur. L'API n'y accède que via
    get_owned(session_id, user_id) ; delete() reçoit une session DÉJÀ autorisée.
    """

    def __init__(
        self,
        session_repo: SessionRepository,
        vector_store: SessionVectorStore,
        file_store: FileStore,
        document_repo: DocumentRepository,
        message_repo: MessageRepository,
    ):
        self._session_repo = session_repo
        self._vector_store = vector_store
        self._file_store = file_store
        self._document_repo = document_repo
        self._message_repo = message_repo

    def create(
        self, user_id: str, reference: str, mode: SessionMode = SessionMode.CLASSIC
    ) -> Session:
        session = Session(id=str(uuid.uuid4()), user_id=user_id, reference=reference, mode=mode)

        # 1) SQLite d'abord.
        self._session_repo.create(session)

        # 2) Qdrant ensuite, avec COMPENSATION si échec.
        try:
            self._vector_store.create_collection(session.id)
        except Exception:
            logger.exception(
                "Création de la collection Qdrant échouée pour la session %s "
                "-> compensation : suppression de la session SQLite.",
                session.id,
            )
            try:
                self._session_repo.delete(session.id)  # pas de session fantôme
            except Exception:
                logger.exception("Échec de la compensation SQLite pour la session %s", session.id)
            raise
        logger.info(
            "Session %s créée (user=%s, mode=%s, ref=%s)", session.id, user_id, mode.value, reference
        )
        return session

    def get_owned(self, session_id: str, user_id: str) -> Session | None:
        return self._session_repo.get_owned(session_id, user_id)

    def list(self, user_id: str) -> list[Session]:
        return self._session_repo.list_by_user(user_id)

    def delete(self, session_id: str) -> None:
        """
        Suppression FAIL-SAFE et ISOLÉE. Ordre CRITIQUE :
          1) Collection Qdrant D'ABORD. En cas d'erreur RÉELLE, on LÈVE et on
             N'ALTÈRE PAS SQLite -> la session reste intacte et RÉESSAYABLE
             (jamais "SQLite supprimée + collection Qdrant orpheline").
             (delete_collection est idempotent si la collection est déjà absente.)
          2) Fichiers physiques (idempotent).
          3) Session SQLite EN DERNIER (cascade -> documents/chunks/messages).
        N'affecte AUCUNE autre session.
        """
        # 1) Qdrant d'abord — PAS de try/except : une erreur réelle interrompt tout.
        self._vector_store.delete_collection(session_id)
        # 2) Fichiers physiques de la session.
        self._file_store.delete_session(session_id)
        # 3) SQLite en dernier (cascade).
        self._session_repo.delete(session_id)
        logger.info("Session %s supprimée (Qdrant -> fichiers -> SQLite).", session_id)
