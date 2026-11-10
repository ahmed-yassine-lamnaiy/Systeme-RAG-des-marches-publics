# fichier: app/api/routes/ask.py   —   MODIFIÉ V3 (LLM local indisponible -> 503)
import logging

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_session_or_404
from app.api.schemas import AskRequest, AskResponse, PassageResponse
from app.application.answer_question import AnswerQuestionUseCase
from app.container import get_answer_use_case
from app.domain.entities import Session
from app.domain.errors import LLMUnavailableError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions/{session_id}", tags=["ask"])


@router.post("/ask", response_model=AskResponse)
def ask(
    payload: AskRequest,
    session: Session = Depends(get_session_or_404),
    answer_uc: AnswerQuestionUseCase = Depends(get_answer_use_case),
) -> AskResponse:
    try:
        reponse = answer_uc.execute(session.id, payload.question, payload.phase, payload.category)
    except LLMUnavailableError as exc:
        # 503 = "réessayez plus tard" ; le message (ex : ollama pull …) est affiché tel quel.
        logger.warning("LLM local indisponible (session %s) : %s", session.id, exc)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except Exception as exc:
        logger.exception("Échec ask (session %s)", session.id)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Échec du traitement de la question."
        ) from exc
    return AskResponse(
        reponse=reponse.texte,
        est_repondu=reponse.est_repondu,
        score_confiance=reponse.score_confiance,
        passages=[
            PassageResponse(
                texte=p.extrait, nom_fichier=p.fichier, page=p.page, position=p.position,
                score=round(p.score, 3), element_type=p.element_type,
                phase=p.phase, category=p.category,
            )
            for p in reponse.passages
        ],
    )
