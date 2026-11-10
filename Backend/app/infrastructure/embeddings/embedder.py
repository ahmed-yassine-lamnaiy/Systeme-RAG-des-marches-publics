# fichier: app/infrastructure/embeddings/embedder.py   —   INCHANGÉ (V2)
from typing import Sequence

from llama_index.embeddings.huggingface import HuggingFaceEmbedding

from app.config import get_settings
from app.domain.ports import Embedder


class HuggingFaceEmbedder(Embedder):
    """Génération de vecteurs derrière le port Embedder (bge-m3 par défaut, V1 inchangé)."""

    def __init__(
        self,
        model_name: str | None = None,
        device: str | None = None,
        *,
        normalize: bool | None = None,
        batch_size: int | None = None,
        query_prefix: str | None = None,
        passage_prefix: str | None = None,
    ):
        s = get_settings()
        model_name = model_name or s.embedding_model
        device = device or s.embedding_device
        batch_size = batch_size or getattr(s, "embedding_batch_size", 32)
        if normalize is None:
            normalize = getattr(s, "embedding_normalize", True)
        self._query_prefix = (
            query_prefix if query_prefix is not None else getattr(s, "embedding_query_prefix", "")
        )
        self._passage_prefix = (
            passage_prefix if passage_prefix is not None else getattr(s, "embedding_passage_prefix", "")
        )
        self._model = HuggingFaceEmbedding(
            model_name=model_name,
            device=device,
            embed_batch_size=batch_size,
            normalize=normalize,
        )

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        prepared = self._apply_prefix(self._passage_prefix, texts)
        return self._model.get_text_embedding_batch(prepared, show_progress=False)

    def embed_query(self, text: str) -> list[float]:
        prepared = self._apply_prefix(self._query_prefix, [text])[0]
        return self._model.get_query_embedding(prepared)

    @staticmethod
    def _apply_prefix(prefix: str, texts: Sequence[str]) -> list[str]:
        if not prefix:
            return list(texts)
        return [f"{prefix}{text}" for text in texts]


# Alias de compatibilité : container.py instancie l'embedder par ce nom.
BgeEmbedder = HuggingFaceEmbedder
