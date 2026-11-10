# fichier: app/application/ingest_document.py   —   INCHANGÉ (V2 Final : Saga de compensation)
import hashlib
import logging
import uuid

import fitz  # PyMuPDF (comptage de pages)

from app.domain.entities import Document
from app.domain.ports import (
    Chunker,
    DocumentParser,
    DocumentRepository,
    Embedder,
    FileStore,
    SessionVectorStore,
)
from app.domain.value_objects import DocumentStatut

logger = logging.getLogger(__name__)


class IngestDocumentUseCase:
    """
    Ingestion SESSION-AWARE avec SAGA de compensation. Réutilise TELS QUELS les
    composants V1 (parser, chunker, embedder). En cas d'échec APRÈS création de
    ressources, on annule tout (vectors -> fichier -> SQLite) : aucun vector
    orphelin, aucun PDF orphelin dans data/raw, aucune incohérence SQLite.
    """

    def __init__(
        self,
        file_store: FileStore,
        parser: DocumentParser,
        chunker: Chunker,
        embedder: Embedder,
        vector_store: SessionVectorStore,
        document_repo: DocumentRepository,
    ):
        self._file_store = file_store
        self._parser = parser
        self._chunker = chunker
        self._embedder = embedder
        self._vector_store = vector_store
        self._document_repo = document_repo

    def register(
        self,
        session_id: str,
        filename: str,
        content: bytes,
        phase: str | None = None,
        category: str | None = None,
    ) -> str:
        document_id = str(uuid.uuid4())
        file_hash = hashlib.sha256(content).hexdigest()
        path = self._file_store.save(session_id, document_id, filename, content)
        try:
            with fitz.open(path) as doc:
                nb_pages = doc.page_count
            document = Document(
                id=document_id,
                session_id=session_id,
                nom_fichier=filename,
                chemin_disque=path,
                hash=file_hash,
                nb_pages=nb_pages,
                statut=DocumentStatut.RECU,
                phase=phase,
                category=category,
            )
            self._document_repo.create_document(document)
        except Exception:
            # Compensation fichier : un PDF invalide ne doit pas rester orphelin dans data/raw.
            logger.exception(
                "register: échec après sauvegarde fichier -> compensation fichier (%s/%s).",
                session_id, document_id,
            )
            try:
                self._file_store.delete_document(session_id, document_id)
            except Exception:
                logger.exception("register: échec compensation fichier (%s/%s).", session_id, document_id)
            raise
        return document_id

    def process(self, session_id: str, document_id: str) -> None:
        document = self._document_repo.get_document(session_id, document_id)
        if document is None:
            raise ValueError(f"Document introuvable dans la session: {document_id}")
        self._document_repo.update_status(document_id, DocumentStatut.EN_TRAITEMENT)
        pages = self._parser.extract(document.chemin_disque)
        chunks = self._chunker.split(document_id, pages)
        for c in chunks:
            c.nom_fichier = document.nom_fichier
            c.phase = document.phase           # héritage GUIDED
            c.category = document.category
        vectors = self._embedder.embed_texts([c.texte for c in chunks])
        self._vector_store.upsert(session_id, chunks, vectors)   # -> collection de la session
        self._document_repo.save_chunks(chunks)                  # étape SQLite (peut échouer après upsert)
        self._document_repo.update_status(document_id, DocumentStatut.INDEXE)
        logger.info(
            "Document %s (session %s) indexé (%s chunks)", document_id, session_id, len(chunks)
        )

    def execute(
        self,
        session_id: str,
        filename: str,
        content: bytes,
        phase: str | None = None,
        category: str | None = None,
    ) -> str:
        # register() est atomique (compense son fichier en cas d'échec).
        document_id = self.register(session_id, filename, content, phase, category)
        try:
            self.process(session_id, document_id)
        except Exception:
            # SAGA : toute panne (parsing / embedding / Qdrant / SQLite) annule les ressources créées.
            logger.exception(
                "Ingestion échouée (session %s, doc %s) -> compensation Saga.", session_id, document_id
            )
            self._compensate(session_id, document_id)
            raise
        return document_id

    def _compensate(self, session_id: str, document_id: str) -> None:
        """Annule les ressources d'un document : vectors -> fichier -> SQLite. Best-effort, idempotent.

        Ne supprime JAMAIS la collection entière : uniquement les points `document_id`.
        """
        try:
            self._vector_store.delete_document(session_id, document_id)
        except Exception:
            logger.exception("Compensation vectors échouée (%s/%s).", session_id, document_id)
        try:
            self._file_store.delete_document(session_id, document_id)
        except Exception:
            logger.exception("Compensation fichier échouée (%s/%s).", session_id, document_id)
        try:
            self._document_repo.delete_document(session_id, document_id)
        except Exception:
            logger.exception("Compensation SQLite échouée (%s/%s).", session_id, document_id)

    def delete(self, session_id: str, document_id: str) -> None:
        """Suppression ciblée FAIL-SAFE : Qdrant -> fichier -> SQLite (EN DERNIER).

        Si la suppression Qdrant échoue (erreur réelle), l'exception se propage
        AVANT toute écriture SQLite -> la ligne SQLite reste (réessayable).
        """
        self._vector_store.delete_document(session_id, document_id)
        self._file_store.delete_document(session_id, document_id)
        self._document_repo.delete_document(session_id, document_id)
