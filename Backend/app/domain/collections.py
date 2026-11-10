# fichier: app/domain/collections.py   —   INCHANGÉ (V2)
"""Résolution centralisée : session_id -> nom de collection Qdrant.

Point UNIQUE de vérité pour le nommage des collections. Toute la V2 (création,
ingestion, retrieval, suppression, vérifications d'existence) DOIT passer par
`get_session_collection_name`. Conséquences de sécurité :
  * le nom de collection n'est JAMAIS construit "à la main" ailleurs ;
  * le client (Frontend) ne choisit JAMAIS un nom de collection : il n'a que le
    session_id, et le Backend en dérive la collection de façon déterministe.
"""
from __future__ import annotations

_COLLECTION_PREFIX = "session_"


def get_session_collection_name(session_id: str) -> str:
    """Nom déterministe et non arbitrairement-choisissable de la collection d'une session."""
    if not session_id or not isinstance(session_id, str):
        raise ValueError("session_id invalide pour la résolution de collection.")
    return f"{_COLLECTION_PREFIX}{session_id}"
