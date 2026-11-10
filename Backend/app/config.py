# fichier: app/config.py   —   MODIFIÉ V3 (Groq supprimé ; Ollama + Authentification)
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- API ---
    app_name: str = "RAG Marchés Publics"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # --- Stockage 1 : disque ---
    data_dir: Path = Path("data")
    raw_dir: Path = Path("data/raw")
    work_dir: Path = Path("data/work")
    qdrant_dir: Path = Path("data/qdrant")

    # --- Stockage 2 : base relationnelle (métadonnées + comptes) ---
    database_url: str = "sqlite:///data/meta.db"

    # --- Stockage 3 : Qdrant (vecteurs) ---
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "marches_publics"   # vestige V1 (non utilisé : collection = session_<id>)
    qdrant_distance: str = "cosine"

    # --- Embeddings (bge-m3, local) ---
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    embedding_device: str = "cpu"

    # --- Chunking ---
    chunk_size: int = 800
    chunk_overlap: int = 150

    # --- Retrieval ---
    top_k: int = 5
    score_threshold: float = 0.37

    # --- OCR ---
    ocr_languages: str = "fra+ara"

    # --- LLM local : Ollama (remplace Groq) ---
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_temperature: float = 0.1
    ollama_num_predict: int = 1024
    ollama_num_ctx: int = 8192       # toujours explicite : le défaut Ollama tronquerait le prompt RAG
    ollama_timeout_s: float = 300.0
    ollama_keep_alive: str = "30m"

    # --- Authentification ---
    auth_token_ttl_minutes: int = 480
    auth_allow_registration: bool = True
    auth_max_failed_logins: int = 5
    auth_lockout_minutes: int = 15


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    for directory in (settings.data_dir, settings.raw_dir, settings.work_dir, settings.qdrant_dir):
        directory.mkdir(parents=True, exist_ok=True)
    return settings
