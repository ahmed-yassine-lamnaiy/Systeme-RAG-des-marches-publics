# fichier: app/application/auth_service.py   —   NOUVEAU V3
import hashlib
import logging
import secrets
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.entities import AuthToken, User
from app.domain.errors import (
    InvalidCredentialsError,
    RegistrationDisabledError,
    TooManyLoginAttemptsError,
)
from app.domain.ports import AuthTokenRepository, PasswordHasher, UserRepository

logger = logging.getLogger(__name__)

_INVALID = "Identifiants invalides."


def hash_token(raw_token: str) -> str:
    """sha256 hexadécimal : seule forme du jeton conservée en base."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def normalize_username(username: str) -> str:
    """Unicité insensible à la casse : « Alice » et « alice » désignent le même compte."""
    return username.strip().lower()


@dataclass(frozen=True)
class IssuedToken:
    access_token: str          # renvoyé UNE seule fois au client, jamais stocké en clair
    expires_at: datetime       # UTC naïf (convention de toute la base)
    user: User


class AuthService:
    """Comptes et jetons d'accès. Aucune dépendance FastAPI : testable seul."""

    def __init__(
        self,
        users: UserRepository,
        tokens: AuthTokenRepository,
        hasher: PasswordHasher,
        token_ttl: timedelta,
        allow_registration: bool,
        max_failed_logins: int = 5,
        lockout: timedelta = timedelta(minutes=15),
        now: Callable[[], datetime] = datetime.utcnow,
    ):
        self._users = users
        self._tokens = tokens
        self._hasher = hasher
        self._token_ttl = token_ttl
        self._allow_registration = allow_registration
        self._max_failed = max_failed_logins
        self._lockout = lockout
        self._now = now
        # Vérifié quand le compte n'existe pas : temps de réponse comparable (anti-énumération).
        self._dummy_hash = hasher.hash(secrets.token_urlsafe(16))
        self._failures: dict[str, list[datetime]] = {}
        self._lock = threading.Lock()

    # ---- Comptes ----
    def register(self, username: str, password: str) -> User:
        if not self._allow_registration:
            raise RegistrationDisabledError("Inscription désactivée.")
        user = User(
            id=str(uuid.uuid4()),
            username=normalize_username(username),
            password_hash=self._hasher.hash(password),
            created_at=self._now(),
        )
        self._users.create(user)  # UsernameTakenError si le nom existe déjà
        logger.info("Compte créé : %s", user.username)
        return user

    # ---- Connexion ----
    def login(self, username: str, password: str) -> IssuedToken:
        name = normalize_username(username)
        self._ensure_not_locked(name)

        user = self._users.get_by_username(name)
        if user is None:
            self._hasher.verify(self._dummy_hash, password)
            self._record_failure(name)
            raise InvalidCredentialsError(_INVALID)
        if not self._hasher.verify(user.password_hash, password):
            self._record_failure(name)
            raise InvalidCredentialsError(_INVALID)

        self._clear_failures(name)
        if self._hasher.needs_rehash(user.password_hash):
            self._users.update_password_hash(user.id, self._hasher.hash(password))

        now = self._now()
        self._tokens.purge_expired(now)
        raw_token = secrets.token_urlsafe(32)
        expires_at = now + self._token_ttl
        self._tokens.add(
            AuthToken(
                token_hash=hash_token(raw_token),
                user_id=user.id,
                created_at=now,
                expires_at=expires_at,
            )
        )
        logger.info("Connexion réussie : %s", name)
        return IssuedToken(access_token=raw_token, expires_at=expires_at, user=user)

    def authenticate(self, raw_token: str) -> User | None:
        """Utilisateur propriétaire d'un jeton valide, sinon None (absent, révoqué ou expiré)."""
        if not raw_token:
            return None
        token = self._tokens.get(hash_token(raw_token))
        if token is None:
            return None
        if token.expires_at <= self._now():
            self._tokens.delete(token.token_hash)
            return None
        return self._users.get(token.user_id)

    def logout(self, raw_token: str) -> None:
        self._tokens.delete(hash_token(raw_token))  # idempotent

    def purge_expired_tokens(self) -> int:
        return self._tokens.purge_expired(self._now())

    # ---- Anti brute-force (fenêtre glissante, en mémoire, par nom d'utilisateur) ----
    def _recent_failures(self, name: str, now: datetime) -> list[datetime]:
        # Appelée sous self._lock.
        recent = [t for t in self._failures.get(name, []) if t > now - self._lockout]
        if recent:
            self._failures[name] = recent
        else:
            self._failures.pop(name, None)
        return recent

    def _ensure_not_locked(self, name: str) -> None:
        with self._lock:
            if len(self._recent_failures(name, self._now())) >= self._max_failed:
                logger.warning("Connexion bloquée temporairement : %s", name)
                raise TooManyLoginAttemptsError(
                    "Trop de tentatives de connexion. Réessayez dans quelques minutes."
                )

    def _record_failure(self, name: str) -> None:
        with self._lock:
            now = self._now()
            self._recent_failures(name, now)
            self._failures.setdefault(name, []).append(now)

    def _clear_failures(self, name: str) -> None:
        with self._lock:
            self._failures.pop(name, None)
