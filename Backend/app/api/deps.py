# fichier: app/api/deps.py   —   MODIFIÉ V3 (authentification + propriété de la session)
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.application.auth_service import AuthService
from app.application.manage_session import SessionService
from app.container import get_auth_service, get_session_service
from app.domain.entities import Session, User

_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}


def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """Jeton brut de l'en-tête `Authorization: Bearer <jeton>` (401 sinon)."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Authentification requise.", headers=_UNAUTHORIZED
        )
    return credentials.credentials


def get_current_user(
    token: str = Depends(get_bearer_token),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    """Utilisateur propriétaire du jeton. 401 si le jeton est inconnu, révoqué ou expiré."""
    user = auth.authenticate(token)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Connexion expirée ou jeton invalide. Reconnectez-vous.",
            headers=_UNAUTHORIZED,
        )
    return user


def get_session_or_404(
    session_id: str,
    user: User = Depends(get_current_user),
    session_service: SessionService = Depends(get_session_service),
) -> Session:
    """
    Session POSSÉDÉE par l'utilisateur courant, sinon 404 — y compris si elle existe
    mais appartient à un autre (on ne révèle jamais son existence). Qdrant n'est
    JAMAIS touché avant cette validation. Injectée dans TOUS les endpoints
    dépendant d'une session (documents, ask, messages, get, delete).
    """
    session = session_service.get_owned(session_id, user.id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Session introuvable: {session_id}")
    return session
