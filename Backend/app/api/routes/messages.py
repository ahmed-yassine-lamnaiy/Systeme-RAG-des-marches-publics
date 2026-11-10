# fichier: app/api/routes/messages.py   —   INCHANGÉ (V2 ; propriété vérifiée par get_session_or_404)
from fastapi import APIRouter, Depends

from app.api.deps import get_session_or_404
from app.api.schemas import MessageResponse
from app.container import get_message_repository
from app.domain.entities import Session
from app.domain.ports import MessageRepository

router = APIRouter(prefix="/sessions/{session_id}", tags=["messages"])


@router.get("/messages", response_model=list[MessageResponse])
def list_messages(
    session: Session = Depends(get_session_or_404),
    message_repo: MessageRepository = Depends(get_message_repository),
) -> list[MessageResponse]:
    return [
        MessageResponse(id=m.id, role=m.role, content=m.content, created_at=m.created_at)
        for m in message_repo.list(session.id)
    ]
