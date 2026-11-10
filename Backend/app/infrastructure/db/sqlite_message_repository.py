# fichier: app/infrastructure/db/sqlite_message_repository.py   —   INCHANGÉ (V2)
from app.domain.entities import Message
from app.domain.ports import MessageRepository

from .models import MessageModel


class SqliteMessageRepository(MessageRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def add(self, message: Message) -> None:
        with self._session_factory() as s:
            s.add(
                MessageModel(
                    id=message.id,
                    session_id=message.session_id,
                    role=message.role,
                    content=message.content,
                )
            )
            s.commit()

    def list(self, session_id: str) -> list[Message]:
        with self._session_factory() as s:
            rows = (
                s.query(MessageModel)
                .filter(MessageModel.session_id == session_id)   # garde-fou d'isolation
                .order_by(MessageModel.created_at.asc())
                .all()
            )
            return [
                Message(
                    id=m.id,
                    session_id=m.session_id,
                    role=m.role,
                    content=m.content,
                    created_at=m.created_at,
                )
                for m in rows
            ]
