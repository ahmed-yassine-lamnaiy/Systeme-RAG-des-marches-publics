# fichier: app/application/answer_question.py   —   INCHANGÉ (V2 : le port LLM est désormais servi par Ollama)
import logging
import uuid

from app.application.prompt_builder import SYSTEM_PROMPT, build_user_prompt
from app.domain.entities import Message, Reponse
from app.domain.ports import LLM, Embedder, MessageRepository, SessionVectorStore

logger = logging.getLogger(__name__)

_REFUS = "Je ne sais pas d'après les documents fournis."


class AnswerQuestionUseCase:
    """
    RAG SESSION-AWARE. La recherche vectorielle est STRICTEMENT limitée à la
    collection de la session (isolation structurelle). En mode GUIDED, un filtre
    secondaire phase/category restreint le périmètre À L'INTÉRIEUR de la session.
    Question et réponse sont journalisées comme Message (historique isolé).
    """

    def __init__(
        self,
        embedder: Embedder,
        vector_store: SessionVectorStore,
        llm: LLM,
        message_repo: MessageRepository,
        top_k: int = 5,
        score_threshold: float = 0.37,
    ):
        self._embedder = embedder
        self._vector_store = vector_store
        self._llm = llm
        self._message_repo = message_repo
        self._top_k = top_k
        self._score_threshold = score_threshold

    def execute(
        self,
        session_id: str,
        question: str,
        phase: str | None = None,
        category: str | None = None,
    ) -> Reponse:
        # Historique : trace la question (rattachée à la session).
        self._message_repo.add(
            Message(id=str(uuid.uuid4()), session_id=session_id, role="user", content=question)
        )

        query_vector = self._embedder.embed_query(question)
        passages = self._vector_store.search(
            session_id, query_vector, self._top_k, phase=phase, category=category
        )
        pertinents = [p for p in passages if p.score >= self._score_threshold]

        # Chemin "je ne sais pas" : contexte insuffisant -> on n'invente pas, on n'appelle pas Groq.
        if not pertinents:
            reponse = Reponse(texte=_REFUS, passages=[], score_confiance=0.0, est_repondu=False)
            self._persist_answer(session_id, reponse)
            return reponse

        user_prompt = build_user_prompt(question, pertinents)
        texte = self._llm.generate(SYSTEM_PROMPT, user_prompt)
        score = sum(p.score for p in pertinents) / len(pertinents)
        est_repondu = "je ne sais pas" not in texte.lower()
        reponse = Reponse(
            texte=texte,
            passages=pertinents,
            score_confiance=round(score, 3),
            est_repondu=est_repondu,
        )
        self._persist_answer(session_id, reponse)
        return reponse

    def _persist_answer(self, session_id: str, reponse: Reponse) -> None:
        self._message_repo.add(
            Message(
                id=str(uuid.uuid4()),
                session_id=session_id,
                role="assistant",
                content=reponse.texte,
            )
        )
