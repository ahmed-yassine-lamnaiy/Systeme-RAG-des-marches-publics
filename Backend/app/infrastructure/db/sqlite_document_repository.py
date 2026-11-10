# fichier: app/infrastructure/db/sqlite_document_repository.py   —   INCHANGÉ (V2)
from app.domain.entities import Chunk, Document
from app.domain.ports import DocumentRepository
from app.domain.value_objects import DocumentStatut, DocumentType

from .models import ChunkModel, DocumentModel


class SqliteDocumentRepository(DocumentRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def create_document(self, document: Document) -> None:
        with self._session_factory() as s:
            s.add(
                DocumentModel(
                    id=document.id,
                    session_id=document.session_id,
                    nom_fichier=document.nom_fichier,
                    chemin_disque=document.chemin_disque,
                    hash=document.hash,
                    type=document.type.value,
                    statut=document.statut.value,
                    nb_pages=document.nb_pages,
                    phase=document.phase,
                    category=document.category,
                    cree_le=document.cree_le,
                )
            )
            s.commit()

    def update_status(self, document_id: str, statut: DocumentStatut) -> None:
        with self._session_factory() as s:
            doc = s.get(DocumentModel, document_id)
            if doc:
                doc.statut = statut.value
                s.commit()

    def get_document(self, session_id: str, document_id: str) -> Document | None:
        with self._session_factory() as s:
            doc = s.get(DocumentModel, document_id)
            # GARDE-FOU D'ISOLATION : le document doit appartenir à la session demandée.
            if doc is None or doc.session_id != session_id:
                return None
            return _to_entity(doc)

    def list_documents(self, session_id: str) -> list[Document]:
        with self._session_factory() as s:
            rows = (
                s.query(DocumentModel)
                .filter(DocumentModel.session_id == session_id)
                .order_by(DocumentModel.cree_le.desc())
                .all()
            )
            return [_to_entity(d) for d in rows]

    def save_chunks(self, chunks: list[Chunk]) -> None:
        with self._session_factory() as s:
            s.add_all(_chunk_to_model(c) for c in chunks)
            s.commit()

    def delete_document(self, session_id: str, document_id: str) -> None:
        with self._session_factory() as s:
            doc = s.get(DocumentModel, document_id)
            # GARDE-FOU : on ne supprime que si le document est bien dans cette session.
            if doc and doc.session_id == session_id:
                s.delete(doc)  # cascade -> chunks
                s.commit()


def _to_entity(m: DocumentModel) -> Document:
    return Document(
        id=m.id,
        session_id=m.session_id,
        nom_fichier=m.nom_fichier,
        chemin_disque=m.chemin_disque,
        hash=m.hash,
        type=DocumentType(m.type),
        statut=DocumentStatut(m.statut),
        nb_pages=m.nb_pages,
        phase=m.phase,
        category=m.category,
        cree_le=m.cree_le,
    )


def _chunk_to_model(chunk: Chunk) -> ChunkModel:
    return ChunkModel(
        id=chunk.id,
        document_id=chunk.document_id,
        page=chunk.page,
        position=chunk.position,
        id_point_qdrant=chunk.id_point_qdrant or chunk.id,
        element_type=chunk.element_type,
        phase=chunk.phase,
        category=chunk.category,
    )
