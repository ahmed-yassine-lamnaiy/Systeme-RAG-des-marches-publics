# fichier: app/domain/entities.py   —   MODIFIÉ V3 (+ User, AuthToken ; Session.user_id)
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .value_objects import DocumentStatut, DocumentType, SessionMode


@dataclass
class User:
    """Un compte. Le mot de passe n'est JAMAIS conservé : seulement son hash Argon2id."""

    id: str
    username: str                        # normalisé en minuscules (unicité insensible à la casse)
    password_hash: str
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AuthToken:
    """Jeton d'accès. Le jeton brut n'est JAMAIS stocké : seulement sha256(jeton)."""

    token_hash: str
    user_id: str
    created_at: datetime
    expires_at: datetime


@dataclass
class Session:
    """Un marché public indépendant. Frontière structurelle d'isolation, possédée par UN utilisateur."""

    id: str
    user_id: str                         # V3 : propriétaire (frontière d'autorisation)
    reference: str
    mode: SessionMode = SessionMode.CLASSIC
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Document:
    id: str
    session_id: str                      # V2 : chaque document appartient à une session
    nom_fichier: str
    chemin_disque: str
    hash: str
    type: DocumentType = DocumentType.NUMERIQUE
    statut: DocumentStatut = DocumentStatut.RECU
    nb_pages: int = 0
    phase: str | None = None             # GUIDED : phase du marché
    category: str | None = None          # GUIDED : catégorie (CPS, PV, RC, ...)
    cree_le: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Chunk:
    id: str
    document_id: str
    page: int
    position: int
    texte: str
    nom_fichier: str | None = None       # pour la citation (payload Qdrant)
    id_point_qdrant: str | None = None
    element_type: str | None = None      # type de bloc source (TABLE, PARAGRAPH, ...)
    phase: str | None = None             # hérité du document (GUIDED)
    category: str | None = None          # hérité du document (GUIDED)


@dataclass
class Passage:
    chunk_id: str
    fichier: str
    page: int
    extrait: str
    score: float
    position: int | None = None
    element_type: str | None = None
    phase: str | None = None
    category: str | None = None


@dataclass
class Reponse:
    texte: str
    passages: list[Passage] = field(default_factory=list)
    score_confiance: float = 0.0
    est_repondu: bool = True


@dataclass
class Message:
    """Un tour de conversation, rattaché à une session (historique isolé)."""

    id: str
    session_id: str
    role: str                            # "user" | "assistant"
    content: str
    created_at: datetime = field(default_factory=datetime.utcnow)
