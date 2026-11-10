# fichier: app/api/schemas.py   —   MODIFIÉ V3 (DTO d'authentification ; HealthResponse étendu)
from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.value_objects import SessionMode

_USERNAME_PATTERN = r"^[A-Za-z0-9._-]{3,32}$"


# ---- Authentification ----
class RegisterRequest(BaseModel):
    username: str = Field(..., pattern=_USERNAME_PATTERN)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    # Validation volontairement lâche : la connexion ne révèle pas la politique de création.
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    username: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserResponse


# ---- Sessions ----
class SessionCreate(BaseModel):
    reference: str = Field(..., min_length=1)
    mode: SessionMode = SessionMode.CLASSIC


class SessionResponse(BaseModel):
    session_id: str
    reference: str
    mode: SessionMode
    created_at: datetime
    updated_at: datetime


# ---- Documents ----
class DocumentUploadResponse(BaseModel):
    document_id: str
    session_id: str
    statut: str


class DocumentSummary(BaseModel):
    id: str
    nom_fichier: str
    statut: str
    nb_pages: int
    phase: str | None = None
    category: str | None = None


# ---- Ask ----
class AskRequest(BaseModel):
    question: str = Field(..., min_length=3)
    phase: str | None = None       # filtre secondaire GUIDED (optionnel)
    category: str | None = None


class PassageResponse(BaseModel):
    texte: str
    nom_fichier: str
    page: int
    position: int | None = None
    score: float
    element_type: str | None = None
    phase: str | None = None
    category: str | None = None


class AskResponse(BaseModel):
    reponse: str
    est_repondu: bool
    score_confiance: float
    passages: list[PassageResponse]


# ---- Messages ----
class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime


# ---- System ----
class HealthResponse(BaseModel):
    status: str
    model: str
    llm_provider: str = "ollama"
    llm_ready: bool
