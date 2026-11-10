# fichier: app/infrastructure/vectorstore/qdrant_store.py   —   MODIFIÉ V3 (compatibilité : query_points)
import logging

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from app.domain.collections import get_session_collection_name
from app.domain.entities import Chunk, Passage
from app.domain.ports import SessionVectorStore

logger = logging.getLogger(__name__)

_DISTANCES = {
    "cosine": Distance.COSINE,
    "dot": Distance.DOT,
    "euclid": Distance.EUCLID,
}

# Index de payload : UNIQUEMENT les champs réellement filtrés (pas d'index superflu).
_INDEXED_FIELDS = ("document_id", "phase", "category", "element_type")


def _is_already_exists(exc: Exception) -> bool:
    """Distingue un index/collection déjà présent (bénin) d'une erreur réelle Qdrant."""
    msg = str(exc).lower()
    return "already exists" in msg or "already indexed" in msg


class QdrantSessionVectorStore(SessionVectorStore):
    """
    Base vectorielle SESSION-AWARE : UNE collection Qdrant par session
    (nom résolu UNIQUEMENT via get_session_collection_name). L'isolation est
    STRUCTURELLE : chaque opération ne cible qu'une collection ; aucune recherche
    globale n'existe. Le constructeur accepte un `client` injectable (tests en mémoire).
    """

    def __init__(
        self,
        url: str | None = None,
        dim: int = 1024,
        distance: str = "cosine",
        client: QdrantClient | None = None,
    ):
        self._client = client or QdrantClient(url=url)
        self._dim = dim
        self._distance = _DISTANCES[distance.lower()]

    # ---- Cycle de vie d'une collection (création idempotente) ----
    def create_collection(self, session_id: str) -> None:
        name = get_session_collection_name(session_id)
        if self._client.collection_exists(name):
            # Idempotent : on ne recrée pas. On vérifie la compatibilité de dimension.
            existing_dim = self._existing_dim(name)
            if existing_dim is not None and existing_dim != self._dim:
                raise ValueError(
                    f"Collection {name} existe avec dim={existing_dim} != {self._dim} "
                    "attendue : incohérence, réutilisation REFUSÉE."
                )
            logger.warning("Collection %s déjà présente -> réutilisée (idempotent).", name)
        else:
            self._client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=self._dim, distance=self._distance),
            )
            logger.info("Collection Qdrant créée : %s", name)
        self._ensure_payload_indexes(name)

    def _existing_dim(self, name: str) -> int | None:
        try:
            return self._client.get_collection(name).config.params.vectors.size
        except Exception:  # config exotique / mode local : on ne bloque pas là-dessus
            return None

    def _existing_payload_indexes(self, name: str) -> set[str]:
        try:
            schema = self._client.get_collection(name).payload_schema or {}
            return set(schema.keys())
        except Exception:
            return set()

    def _ensure_payload_indexes(self, name: str) -> None:
        # On NE masque PAS les erreurs (pas de `except: pass`). On distingue :
        #   - index déjà présent  -> bénin (debug) ;
        #   - erreur réelle Qdrant -> loguée en ERROR (diagnosticable), sans faire échouer
        #     la création de la collection (un index manquant dégrade la perf, pas la correction).
        existing = self._existing_payload_indexes(name)
        for field in _INDEXED_FIELDS:
            if field in existing:
                logger.debug("Index payload %s déjà présent sur %s", field, name)
                continue
            try:
                self._client.create_payload_index(
                    collection_name=name,
                    field_name=field,
                    field_schema=PayloadSchemaType.KEYWORD,
                )
                logger.info("Index payload %s créé sur %s", field, name)
            except Exception as exc:
                if _is_already_exists(exc):
                    logger.debug("Index payload %s déjà présent (course) sur %s", field, name)
                else:
                    logger.error(
                        "Échec RÉEL création index payload %s sur %s : %s",
                        field, name, exc, exc_info=True,
                    )

    def delete_collection(self, session_id: str) -> None:
        name = get_session_collection_name(session_id)
        if self._client.collection_exists(name):
            self._client.delete_collection(name)
            logger.info("Collection Qdrant supprimée : %s", name)
        else:
            # Idempotent : déjà absente -> incohérence journalisée, aucune autre collection touchée.
            logger.warning("Collection %s déjà absente à la suppression (idempotent).", name)

    def collection_exists(self, session_id: str) -> bool:
        return self._client.collection_exists(get_session_collection_name(session_id))

    # ---- Indexation (dans la collection de la session) ----
    def upsert(self, session_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> list[str]:
        name = get_session_collection_name(session_id)
        points: list[PointStruct] = []
        for chunk, vector in zip(chunks, vectors):
            chunk.id_point_qdrant = chunk.id
            points.append(PointStruct(id=chunk.id, vector=vector, payload=_to_payload(chunk)))
        if points:
            self._client.upsert(collection_name=name, points=points)
        return [c.id for c in chunks]

    # ---- Interrogation (ISOLÉE à la collection de la session) ----
    def search(
        self,
        session_id: str,
        vector: list[float],
        top_k: int,
        phase: str | None = None,
        category: str | None = None,
    ) -> list[Passage]:
        name = get_session_collection_name(session_id)
        # query_points remplace client.search, retiré des versions récentes de qdrant-client.
        response = self._client.query_points(
            collection_name=name,
            query=vector,
            limit=top_k,
            query_filter=_phase_category_filter(phase, category),
            with_payload=True,
        )
        return [_to_passage(h) for h in response.points]

    # ---- Suppression ciblée d'un document (garde la collection) ----
    def delete_document(self, session_id: str, document_id: str) -> None:
        name = get_session_collection_name(session_id)
        self._client.delete(
            collection_name=name,
            points_selector=Filter(
                must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
            ),
        )


# ---- Traductions payload <-> domaine (aucune logique métier) ----
def _to_payload(chunk: Chunk) -> dict:
    return {
        "chunk_id": chunk.id,
        "document_id": chunk.document_id,
        "filename": chunk.nom_fichier or "",
        "page": chunk.page,
        "position": chunk.position,
        "element_type": chunk.element_type,
        "phase": chunk.phase,
        "category": chunk.category,
        "texte": chunk.texte,
    }


def _to_passage(hit) -> Passage:
    payload = hit.payload or {}
    return Passage(
        chunk_id=str(payload.get("chunk_id", hit.id)),
        fichier=payload.get("filename", ""),
        page=int(payload.get("page", 0)),
        extrait=payload.get("texte", ""),
        score=float(hit.score),
        position=payload.get("position"),
        element_type=payload.get("element_type"),
        phase=payload.get("phase"),
        category=payload.get("category"),
    )


def _phase_category_filter(phase: str | None, category: str | None) -> Filter | None:
    conditions = []
    if phase:
        conditions.append(FieldCondition(key="phase", match=MatchValue(value=phase)))
    if category:
        conditions.append(FieldCondition(key="category", match=MatchValue(value=category)))
    return Filter(must=conditions) if conditions else None
