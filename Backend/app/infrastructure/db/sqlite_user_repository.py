# fichier: app/infrastructure/db/sqlite_user_repository.py   —   NOUVEAU V3
from sqlalchemy.exc import IntegrityError

from app.domain.entities import User
from app.domain.errors import UsernameTakenError
from app.domain.ports import UserRepository

from .models import UserModel


class SqliteUserRepository(UserRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def create(self, user: User) -> None:
        with self._session_factory() as s:
            s.add(
                UserModel(
                    id=user.id,
                    username=user.username,
                    password_hash=user.password_hash,
                    created_at=user.created_at,
                )
            )
            try:
                s.commit()
            except IntegrityError as exc:  # contrainte UNIQUE sur username
                s.rollback()
                raise UsernameTakenError(user.username) from exc

    def get(self, user_id: str) -> User | None:
        with self._session_factory() as s:
            m = s.get(UserModel, user_id)
            return _to_entity(m) if m else None

    def get_by_username(self, username: str) -> User | None:
        with self._session_factory() as s:
            m = s.query(UserModel).filter(UserModel.username == username).one_or_none()
            return _to_entity(m) if m else None

    def update_password_hash(self, user_id: str, password_hash: str) -> None:
        with self._session_factory() as s:
            m = s.get(UserModel, user_id)
            if m:
                m.password_hash = password_hash
                s.commit()


def _to_entity(m: UserModel) -> User:
    return User(
        id=m.id,
        username=m.username,
        password_hash=m.password_hash,
        created_at=m.created_at,
    )
