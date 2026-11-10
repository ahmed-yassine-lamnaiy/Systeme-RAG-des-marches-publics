# fichier: app/infrastructure/security/password_hasher.py   —   NOUVEAU V3
from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import InvalidHashError, VerificationError

from app.domain.ports import PasswordHasher


class Argon2PasswordHasher(PasswordHasher):
    """Argon2id (profil RFC 9106 par défaut d'argon2-cffi)."""

    def __init__(self) -> None:
        self._ph = _Argon2()

    def hash(self, password: str) -> str:
        return self._ph.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._ph.verify(password_hash, password)
        except (VerificationError, InvalidHashError):  # mauvais mot de passe ou hash corrompu
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        return self._ph.check_needs_rehash(password_hash)
