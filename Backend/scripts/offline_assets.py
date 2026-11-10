# fichier: scripts/offline_assets.py   —   NOUVEAU V3
"""Ressources hors-ligne du backend V3.

  --prefetch : EN LIGNE, une seule fois. Télécharge bge-m3 dans le cache Hugging Face
               et exécute le chunker (tokenizer / ressources NLTK de llama-index).
  --check    : HORS-LIGNE. Vérifie que tout fonctionne sans Internet :
               HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python scripts/offline_assets.py --check

À lancer depuis backend/ (lecture de .env). Code retour 0 si tout est vert, 1 sinon.
"""
import argparse
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

# Lancé comme `python scripts/offline_assets.py` : rend le paquet `app` importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_SAMPLE = "Le délai d'exécution des travaux est fixé à quatre-vingt-dix jours calendaires."


def check_embeddings() -> str:
    from app.config import get_settings
    from app.infrastructure.embeddings.embedder import HuggingFaceEmbedder

    settings = get_settings()
    vector = HuggingFaceEmbedder().embed_query(_SAMPLE)
    if len(vector) != settings.embedding_dim:
        raise RuntimeError(f"dimension {len(vector)} != {settings.embedding_dim} attendue")
    return f"{settings.embedding_model} chargé (dim {len(vector)})"


def check_chunker() -> str:
    from app.config import get_settings
    from app.domain.layout import ElementType, LayoutElement, PageContent
    from app.infrastructure.parsing.chunker import StructureAwareChunker

    settings = get_settings()
    chunker = StructureAwareChunker(settings.chunk_size, settings.chunk_overlap)
    page = PageContent(
        page_number=1, elements=[LayoutElement(ElementType.PARAGRAPH, " ".join([_SAMPLE] * 200))]
    )
    chunks = chunker.split("verification", [page])
    if not chunks:
        raise RuntimeError("aucun chunk produit")
    return f"{len(chunks)} chunk(s) produit(s)"


def check_ollama() -> str:
    from app.config import get_settings
    from app.infrastructure.llm.ollama_llm import OllamaLLM

    settings = get_settings()
    llm = OllamaLLM(base_url=settings.ollama_base_url, model=settings.ollama_model)
    if not llm.is_ready():
        raise RuntimeError(
            f"Ollama injoignable sur {settings.ollama_base_url} "
            f"ou modèle « {settings.ollama_model} » absent (ollama pull {settings.ollama_model})"
        )
    return f"{settings.ollama_model} disponible sur {settings.ollama_base_url}"


def check_qdrant() -> str:
    from qdrant_client import QdrantClient

    from app.config import get_settings

    settings = get_settings()
    collections = QdrantClient(url=settings.qdrant_url, timeout=5).get_collections().collections
    return f"Qdrant joignable sur {settings.qdrant_url} ({len(collections)} collection(s))"


def check_tesseract() -> str:
    from app.config import get_settings

    if shutil.which("tesseract") is None:
        raise RuntimeError("binaire `tesseract` introuvable")
    result = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True)
    installed = set((result.stdout + result.stderr).split())  # selon la version : stdout ou stderr
    wanted = set(get_settings().ocr_languages.split("+"))
    missing = wanted - installed
    if missing:
        raise RuntimeError(f"langue(s) OCR manquante(s) : {', '.join(sorted(missing))}")
    return f"langues OCR présentes : {', '.join(sorted(wanted))}"


def _run(checks: list[tuple[str, Callable[[], str]]]) -> int:
    failures = 0
    for label, check in checks:
        try:
            print(f"✓ {label} : {check()}")
        except Exception as exc:  # chaque point est indépendant : on les affiche tous
            failures += 1
            print(f"✗ {label} : {exc}")
    print(f"\n{len(checks) - failures}/{len(checks)} vérification(s) réussie(s).")
    return 1 if failures else 0


def prefetch() -> int:
    print("Pré-chargement (connexion Internet requise, une seule fois)…")
    return _run(
        [
            ("Embeddings bge-m3 (téléchargement)", check_embeddings),
            ("Chunker llama-index", check_chunker),
        ]
    )


def check() -> int:
    if os.environ.get("HF_HUB_OFFLINE") != "1":
        print("⚠ HF_HUB_OFFLINE n'est pas à 1 : le chargement de bge-m3 pourrait encore tenter Internet.\n")
    return _run(
        [
            ("Embeddings bge-m3 (cache local)", check_embeddings),
            ("Chunker llama-index", check_chunker),
            ("LLM local Ollama", check_ollama),
            ("Qdrant", check_qdrant),
            ("Tesseract OCR", check_tesseract),
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Ressources hors-ligne du backend V3.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prefetch", action="store_true", help="télécharge les ressources (en ligne, une fois)")
    mode.add_argument("--check", action="store_true", help="vérifie le fonctionnement hors-ligne")
    args = parser.parse_args()
    return prefetch() if args.prefetch else check()


if __name__ == "__main__":
    sys.exit(main())
