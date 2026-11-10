# fichier: app/api/routes/sessions.py   —   MODIFIÉ V3 (création / liste pour l'utilisateur courant)
import logging

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, get_session_or_404
from app.api.schemas import SessionCreate, SessionResponse
from app.application.manage_session import SessionService
from app.container import get_session_service
from app.domain.entities import Session, User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions", tags=["sessions"])


def _to_response(s: Session) -> SessionResponse:
    return SessionResponse(
        session_id=s.id, reference=s.reference, mode=s.mode,
        created_at=s.created_at, updated_at=s.updated_at,
    )


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreate,
    user: User = Depends(get_current_user),
    service: SessionService = Depends(get_session_service),
) -> SessionResponse:
    try:
        session = service.create(user.id, payload.reference, payload.mode)
    except Exception as exc:  # échec Qdrant -> compensation déjà faite dans le service
        logger.exception("Échec de création de session")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Échec de création de la session (collection Qdrant indisponible ?).",
        ) from exc
    return _to_response(session)


@router.get("", response_model=list[SessionResponse])
def list_sessions(
    user: User = Depends(get_current_user),
    service: SessionService = Depends(get_session_service),
) -> list[SessionResponse]:
    return [_to_response(s) for s in service.list(user.id)]


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session: Session = Depends(get_session_or_404)) -> SessionResponse:
    return _to_response(session)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session: Session = Depends(get_session_or_404),
    service: SessionService = Depends(get_session_service),
) -> None:
    try:
        service.delete(session.id)
    except Exception as exc:
        # FAIL-SAFE : si Qdrant échoue, la session SQLite est CONSERVÉE (réessayable).
        logger.exception("Échec suppression session %s", session.id)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Échec de suppression de la session (Qdrant indisponible ?). État conservé, réessayez.",
        ) from exc
