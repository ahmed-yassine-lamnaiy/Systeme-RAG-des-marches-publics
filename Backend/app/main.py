# fichier: app/main.py   —   MODIFIÉ V3 (/auth public ; routeurs protégés ; Ollama ; /health)
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import get_current_user
from app.api.routes import ask, auth, documents, messages, sessions
from app.api.schemas import HealthResponse
from app.config import get_settings
from app.container import Container, get_container
from app.logging_config import setup_logging

setup_logging()
settings = get_settings()
logger = logging.getLogger(__name__)


def _warm_up_llm(container: Container) -> None:
    try:
        container.llm.warm_up()
    except Exception:
        logger.exception("Préchargement du modèle local échoué (non bloquant).")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Construit le container (bge-m3, clients Qdrant/Ollama) au démarrage plutôt qu'à la 1re requête.
    container = get_container()
    purged = container.auth_service.purge_expired_tokens()
    if purged:
        logger.info("%s jeton(s) expiré(s) purgé(s).", purged)
    # Ollama absent ne bloque PAS le démarrage : sessions, uploads et historique restent utilisables.
    if container.llm.is_ready():
        threading.Thread(target=_warm_up_llm, args=(container,), daemon=True).start()
    else:
        logger.warning(
            "LLM local indisponible (%s sur %s) : lancer `ollama serve` / `ollama pull %s`.",
            settings.ollama_model, settings.ollama_base_url, settings.ollama_model,
        )
    yield


app = FastAPI(
    title=f"{settings.app_name} — V3 (local + comptes utilisateurs)",
    version="3.0.0",
    lifespan=lifespan,
)

# CORS : autorise le Frontend React/Vite. Aucune logique métier ici.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# FAIL-CLOSED : toute route (actuelle ou future) de ces routeurs exige un jeton valide.
protected = [Depends(get_current_user)]
app.include_router(auth.router)  # public : register / login (logout / me vérifient eux-mêmes le jeton)
app.include_router(sessions.router, dependencies=protected)
app.include_router(documents.router, dependencies=protected)
app.include_router(ask.router, dependencies=protected)
app.include_router(messages.router, dependencies=protected)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        model=settings.ollama_model,
        llm_provider="ollama",
        llm_ready=get_container().llm.is_ready(),
    )
