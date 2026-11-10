# fichier: app/api/routes/auth.py   —   NOUVEAU V3 (/auth/register · login · logout · me)
import logging
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_bearer_token, get_current_user
from app.api.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.application.auth_service import AuthService
from app.container import get_auth_service
from app.domain.entities import User
from app.domain.errors import (
    InvalidCredentialsError,
    RegistrationDisabledError,
    TooManyLoginAttemptsError,
    UsernameTakenError,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, username=user.username)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    auth: AuthService = Depends(get_auth_service),
) -> UserResponse:
    try:
        user = auth.register(payload.username, payload.password)
    except RegistrationDisabledError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Inscription désactivée.") from exc
    except UsernameTakenError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nom d'utilisateur déjà utilisé.") from exc
    return _to_user_response(user)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    auth: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        issued = auth.login(payload.username, payload.password)
    except TooManyLoginAttemptsError as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Trop de tentatives de connexion. Réessayez dans quelques minutes.",
        ) from exc
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Identifiants invalides.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return TokenResponse(
        access_token=issued.access_token,
        # UTC naïf en base -> UTC explicite ("…Z") pour que le navigateur ne le lise pas en heure locale.
        expires_at=issued.expires_at.replace(tzinfo=timezone.utc),
        user=_to_user_response(issued.user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token: str = Depends(get_bearer_token),
    _user: User = Depends(get_current_user),
    auth: AuthService = Depends(get_auth_service),
) -> None:
    auth.logout(token)  # révocation RÉELLE : la ligne auth_tokens est supprimée


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(user)
