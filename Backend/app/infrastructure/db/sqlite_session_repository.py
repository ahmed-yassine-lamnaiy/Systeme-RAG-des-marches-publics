# fichier: app/infrastructure/db/sqlite_session_repository.py   —   MODIFIÉ V3 (propriétaire user_id)
from datetime import datetime

from app.domain.entities import Session
from app.domain.ports import SessionRepository
from app.domain.value_objects import SessionMode

from .models import SessionModel


class SqliteSessionRepository(SessionRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def create(self, session: Session) -> None:
        with self._session_factory() as s:
            s.add(
                SessionModel(
                    id=session.id,
                    user_id=session.user_id,
                    reference=session.reference,
                    mode=session.mode.value,
                    created_at=session.created_at,
                    updated_at=session.updated_at,
                )
            )
            s.commit()

    def get(self, session_id: str) -> Session | None:
        # Usage INTERNE (compensation, scripts) : l'API passe exclusivement par get_owned.
        with self._session_factory() as s:
            m = s.get(SessionModel, session_id)
            return _to_entity(m) if m else None

    def get_owned(self, session_id: str, user_id: str) -> Session | None:
        with self._session_factory() as s:
            m = (
                s.query(SessionModel)
                .filter(SessionModel.id == session_id, SessionModel.user_id == user_id)
                .one_or_none()
            )
            return _to_entity(m) if m else None

    def list_by_user(self, user_id: str) -> list[Session]:
        with self._session_factory() as s:
            rows = (
                s.query(SessionModel)
                .filter(SessionModel.user_id == user_id)
                .order_by(SessionModel.created_at.desc())
                .all()
            )
            return [_to_entity(m) for m in rows]

    def delete(self, session_id: str) -> None:
        with self._session_factory() as s:
            m = s.get(SessionModel, session_id)
            if m:
                s.delete(m)  # cascade -> documents/chunks/messages (PRAGMA FK ON)
                s.commit()

    def touch(self, session_id: str) -> None:
        with self._session_factory() as s:
            m = s.get(SessionModel, session_id)
            if m:
                m.updated_at = datetime.utcnow()
                s.commit()


def _to_entity(m: SessionModel) -> Session:
    return Session(
        id=m.id,
        user_id=m.user_id,
        reference=m.reference,
        mode=SessionMode(m.mode),
        created_at=m.created_at,
        updated_at=m.updated_at,
    )
