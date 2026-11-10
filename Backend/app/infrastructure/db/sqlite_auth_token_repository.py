# fichier: app/infrastructure/db/sqlite_auth_token_repository.py   —   NOUVEAU V3
from datetime import datetime

from sqlalchemy import delete

from app.domain.entities import AuthToken
from app.domain.ports import AuthTokenRepository

from .models import AuthTokenModel


class SqliteAuthTokenRepository(AuthTokenRepository):
    """Jetons d'accès HACHÉS (sha256). Le jeton brut ne transite jamais par ce dépôt."""

    def __init__(self, session_factory):
        self._session_factory = session_factory

    def add(self, token: AuthToken) -> None:
        with self._session_factory() as s:
            s.add(
                AuthTokenModel(
                    token_hash=token.token_hash,
                    user_id=token.user_id,
                    created_at=token.created_at,
                    expires_at=token.expires_at,
                )
            )
            s.commit()

    def get(self, token_hash: str) -> AuthToken | None:
        with self._session_factory() as s:
            m = s.get(AuthTokenModel, token_hash)
            if m is None:
                return None
            return AuthToken(
                token_hash=m.token_hash,
                user_id=m.user_id,
                created_at=m.created_at,
                expires_at=m.expires_at,
            )

    def delete(self, token_hash: str) -> None:
        with self._session_factory() as s:
            m = s.get(AuthTokenModel, token_hash)
            if m:  # idempotent : un jeton déjà révoqué ne lève pas d'erreur
                s.delete(m)
                s.commit()

    def purge_expired(self, now: datetime) -> int:
        with self._session_factory() as s:
            result = s.execute(delete(AuthTokenModel).where(AuthTokenModel.expires_at <= now))
            s.commit()
            return result.rowcount or 0
