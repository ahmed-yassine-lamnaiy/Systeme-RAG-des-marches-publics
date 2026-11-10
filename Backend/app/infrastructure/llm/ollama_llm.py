# fichier: app/infrastructure/llm/ollama_llm.py   —   NOUVEAU V3 (remplace groq_llm.py)
import logging

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from app.domain.errors import LLMUnavailableError
from app.domain.ports import LLM

logger = logging.getLogger(__name__)


class OllamaLLM(LLM):
    """
    Génération 100 % LOCALE via l'API REST native d'Ollama (POST /api/chat).
    Implémente le port LLM tel quel : aucun cas d'usage ne connaît Ollama.
    Le `client` httpx est injectable (tests via httpx.MockTransport, sans serveur).
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.2:3b",
        temperature: float = 0.1,
        num_predict: int = 1024,
        num_ctx: int = 8192,
        timeout_s: float = 300.0,
        keep_alive: str = "30m",
        client: httpx.Client | None = None,
    ):
        self._model = model
        self._keep_alive = keep_alive
        self._options = {
            "temperature": temperature,
            "num_predict": num_predict,
            "num_ctx": num_ctx,
        }
        self._client = client or httpx.Client(
            base_url=base_url, timeout=httpx.Timeout(timeout_s, connect=5.0)
        )

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self._model,
            "stream": False,
            "keep_alive": self._keep_alive,
            "options": self._options,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            response = self._post_chat(payload)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise LLMUnavailableError(
                "Ollama injoignable (le service `ollama serve` est-il lancé ?)."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMUnavailableError("Délai de génération dépassé pour le modèle local.") from exc
        except httpx.TransportError as exc:
            raise LLMUnavailableError(f"Communication avec Ollama interrompue : {exc}") from exc

        if response.status_code == 404:
            raise LLMUnavailableError(
                f"Modèle « {self._model} » absent : exécuter `ollama pull {self._model}`."
            )
        if response.status_code >= 400:
            raise LLMUnavailableError(
                f"Erreur Ollama {response.status_code} : {response.text[:200]}"
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise LLMUnavailableError("Réponse illisible du modèle local.") from exc
        content = ((data.get("message") or {}).get("content") or "").strip()
        if not content:
            raise LLMUnavailableError("Réponse vide du modèle local.")
        return content

    # Seule la connexion est rejouée : rejouer un timeout coûterait une nouvelle génération complète.
    @retry(
        retry=retry_if_exception_type(httpx.ConnectError),
        stop=stop_after_attempt(2),
        wait=wait_fixed(1),
        reraise=True,
    )
    def _post_chat(self, payload: dict) -> httpx.Response:
        return self._client.post("/api/chat", json=payload)

    def is_ready(self) -> bool:
        """Vrai si Ollama répond ET que le modèle configuré est installé (GET /api/tags)."""
        try:
            response = self._client.get("/api/tags", timeout=3.0)
            response.raise_for_status()
            names = {m.get("name") for m in response.json().get("models", [])}
        except (httpx.HTTPError, ValueError):
            return False
        return self._model in names or f"{self._model}:latest" in names

    def warm_up(self) -> None:
        """Charge le modèle en mémoire (/api/generate sans prompt) : la 1re question n'attend pas."""
        response = self._client.post(
            "/api/generate", json={"model": self._model, "keep_alive": self._keep_alive}
        )
        response.raise_for_status()
        logger.info("Modèle local %s chargé en mémoire.", self._model)
