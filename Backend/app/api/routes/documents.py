# fichier: app/api/routes/documents.py   —   INCHANGÉ (V2 Final ; propriété vérifiée par get_session_or_404)
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.api.deps import get_session_or_404
from app.api.schemas import DocumentSummary, DocumentUploadResponse
from app.application.ingest_document import IngestDocumentUseCase
from app.container import get_document_repository, get_ingest_use_case
from app.domain.entities import Session
from app.domain.ports import DocumentRepository
from app.domain.value_objects import DocumentStatut

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions/{session_id}/documents", tags=["documents"])


@router.post("", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    session: Session = Depends(get_session_or_404),
    file: UploadFile = File(...),
    phase: str | None = Form(None),
    category: str | None = Form(None),
    ingest_uc: IngestDocumentUseCase = Depends(get_ingest_use_case),
) -> DocumentUploadResponse:
    if file.content_type != "application/pdf":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Seuls les PDF sont acceptés.")
    content = await file.read()
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Le fichier PDF est vide.")
    try:
        # En cas d'échec, la Saga (execute) a déjà tout nettoyé (vectors + fichier + SQLite).
        document_id = ingest_uc.execute(session.id, file.filename, content, phase, category)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except Exception as exc:
        logger.exception("Échec d'ingestion (session %s, %s)", session.id, file.filename)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Échec du traitement du document."
        ) from exc
    return DocumentUploadResponse(
        document_id=document_id, session_id=session.id, statut=DocumentStatut.INDEXE.value
    )


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    session: Session = Depends(get_session_or_404),
    document_repo: DocumentRepository = Depends(get_document_repository),
) -> list[DocumentSummary]:
    return [
        DocumentSummary(
            id=d.id, nom_fichier=d.nom_fichier, statut=d.statut.value,
            nb_pages=d.nb_pages, phase=d.phase, category=d.category,
        )
        for d in document_repo.list_documents(session.id)
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    session: Session = Depends(get_session_or_404),
    ingest_uc: IngestDocumentUseCase = Depends(get_ingest_use_case),
    document_repo: DocumentRepository = Depends(get_document_repository),
) -> None:
    # Garde-fou : le document doit exister DANS cette session (sinon 404).
    if document_repo.get_document(session.id, document_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Document introuvable: {document_id}")
    try:
        ingest_uc.delete(session.id, document_id)
    except Exception as exc:
        # FAIL-SAFE : Qdrant en premier ; si échec, SQLite N'EST PAS supprimé (réessayable).
        logger.exception("Échec suppression document %s (session %s)", document_id, session.id)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Échec de suppression du document (Qdrant indisponible ?). État conservé, réessayez.",
        ) from exc
