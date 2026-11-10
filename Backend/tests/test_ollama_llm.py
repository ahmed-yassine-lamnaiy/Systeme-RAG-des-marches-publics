# fichier: tests/test_ollama_llm.py   —   NOUVEAU V3 (O1–O8 : adapter Ollama + traduction 503)
import json

import httpx
import pytest

from app.application.answer_question import AnswerQuestionUseCase
from app.config import get_settings
from app.container import get_answer_use_case
from app.domain.errors import LLMUnavailableError
from app.domain.ports import LLM
from app.infrastructure.llm.ollama_llm import OllamaLLM
from tests.support import TEXT_A

_MODEL = "llama3.2:3b"


def _llm(handler) -> OllamaLLM:
    """OllamaLLM branché sur un faux serveur (httpx.MockTransport) : aucun réseau."""
    client = httpx.Client(base_url="http://ollama.test", transport=httpx.MockTransport(handler))
    return OllamaLLM(model=_MODEL, client=client)


def _answer(content: str):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"role": "assistant", "content": content}})

    return handler


def test_o1_payload_sent_to_ollama():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "ok"}})

    _llm(handler).generate("SYSTEME", "QUESTION")
    body = captured["body"]
    assert captured["path"] == "/api/chat"
    assert body["model"] == _MODEL and body["stream"] is False and body["keep_alive"] == "30m"
    assert body["options"] == {"temperature": 0.1, "num_predict": 1024, "num_ctx": 8192}
    assert [(m["role"], m["content"]) for m in body["messages"]] == [
        ("system", "SYSTEME"),
        ("user", "QUESTION"),
    ]


def test_o2_content_is_stripped():
    assert _llm(_answer("  Réponse [CPS.pdf, p.1]\n")).generate("s", "u") == "Réponse [CPS.pdf, p.1]"


def test_o3_connect_error_is_retried_once_then_unavailable():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ConnectError("connexion refusée", request=request)

    with pytest.raises(LLMUnavailableError, match="injoignable"):
        _llm(handler).generate("s", "u")
    assert len(calls) == 2


def test_o4_timeout_is_not_retried():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ReadTimeout("génération trop longue", request=request)

    with pytest.raises(LLMUnavailableError, match="Délai"):
        _llm(handler).generate("s", "u")
    assert len(calls) == 1


def test_o5_missing_model_suggests_pull():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": f"model '{_MODEL}' not found"})

    with pytest.raises(LLMUnavailableError, match="ollama pull"):
        _llm(handler).generate("s", "u")


@pytest.mark.parametrize(
    "status_code, payload",
    [(500, {"error": "out of memory"}), (200, {"message": {"role": "assistant", "content": "   "}})],
)
def test_o5b_server_error_or_empty_answer_is_unavailable(status_code, payload):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    with pytest.raises(LLMUnavailableError):
        _llm(handler).generate("s", "u")


def test_o6_is_ready_checks_installed_models():
    def tags(*names):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"models": [{"name": n} for n in names]})

        return handler

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connexion refusée", request=request)

    assert _llm(tags(_MODEL, "mistral:7b")).is_ready() is True
    assert _llm(tags("mistral:7b")).is_ready() is False
    assert _llm(down).is_ready() is False


class _UnavailableLLM(LLM):
    def generate(self, system_prompt, user_prompt):
        raise LLMUnavailableError("Ollama injoignable (le service `ollama serve` est-il lancé ?).")


def test_o7_ask_returns_503_when_llm_is_unavailable(app, backend, client):
    session = backend.session_service.create(backend.user.id, "AO A")
    backend.index_text(session.id, "CPS.pdf", TEXT_A)
    failing = AnswerQuestionUseCase(
        backend.embedder, backend.vector_store, _UnavailableLLM(), backend.message_repo, 5, 0.37,
    )
    app.dependency_overrides[get_answer_use_case] = lambda: failing
    r = client.post(
        f"/sessions/{session.id}/ask", json={"question": "Quel est le délai d'exécution des travaux ?"}
    )
    assert r.status_code == 503
    assert "ollama serve" in r.json()["detail"]


@pytest.mark.ollama
def test_o8_real_local_generation():
    settings = get_settings()
    llm = OllamaLLM(base_url=settings.ollama_base_url, model=settings.ollama_model, num_predict=32)
    if not llm.is_ready():
        pytest.skip(f"Ollama ou le modèle {settings.ollama_model} n'est pas disponible localement.")
    assert llm.generate("Tu réponds en français, en une seule phrase.", "Dis bonjour.")
