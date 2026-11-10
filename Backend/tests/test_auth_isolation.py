# fichier: tests/test_auth_isolation.py   —   NOUVEAU V3 (A1–A13 : authentification + isolation par utilisateur)
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.application.auth_service import AuthService, hash_token
from app.container import get_auth_service
from app.infrastructure.db.models import AuthTokenModel
from app.infrastructure.security.password_hasher import Argon2PasswordHasher
from tests.support import ALICE, ALICE_PASSWORD, BOB, BOB_PASSWORD, TEXT_A, TEXT_B, bearer, make_pdf


@pytest.fixture
def bob_client(backend, make_client) -> TestClient:
    backend.auth_service.register(BOB, BOB_PASSWORD)
    return make_client(backend.login(BOB, BOB_PASSWORD))


@pytest.fixture
def alice_session(client) -> dict:
    """Session d'alice avec un document indexé et un échange question/réponse (via HTTP)."""
    sid = client.post("/sessions", json={"reference": "AO Alice"}).json()["session_id"]
    r = client.post(
        f"/sessions/{sid}/documents",
        files={"file": ("CPS.pdf", make_pdf(TEXT_A), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    r = client.post(f"/sessions/{sid}/ask", json={"question": "Quel est le délai d'exécution des travaux ?"})
    assert r.status_code == 200
    return {"id": sid, "document_id": client.get(f"/sessions/{sid}/documents").json()[0]["id"]}


def test_a1_register_login_me_logout(anon_client):
    r = anon_client.post("/auth/register", json={"username": "Carol", "password": "motdepasse-carol"})
    assert r.status_code == 201
    assert r.json()["username"] == "carol"  # normalisé en minuscules
    r = anon_client.post("/auth/login", json={"username": "carol", "password": "motdepasse-carol"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["user"]["username"] == "carol"
    assert body["expires_at"].endswith(("Z", "+00:00"))  # UTC explicite pour le navigateur
    headers = bearer(body["access_token"])
    me = anon_client.get("/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["username"] == "carol"
    assert anon_client.post("/auth/logout", headers=headers).status_code == 204
    assert anon_client.get("/auth/me", headers=headers).status_code == 401


def test_a2_invalid_credentials_are_indistinguishable(anon_client):
    wrong_password = anon_client.post("/auth/login", json={"username": ALICE, "password": "mauvais-mdp"})
    unknown_user = anon_client.post("/auth/login", json={"username": "inconnu", "password": "mauvais-mdp"})
    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()


def test_a3_missing_or_invalid_token_is_rejected_everywhere(anon_client, backend):
    sid = backend.session_service.create(backend.user.id, "AO A").id
    pdf = {"file": ("CPS.pdf", make_pdf(TEXT_A), "application/pdf")}
    responses = [
        anon_client.get("/sessions"),
        anon_client.post("/sessions", json={"reference": "X"}),
        anon_client.get(f"/sessions/{sid}"),
        anon_client.delete(f"/sessions/{sid}"),
        anon_client.get(f"/sessions/{sid}/messages"),
        anon_client.post(f"/sessions/{sid}/ask", json={"question": "Quel est le délai ?"}),
        anon_client.post(f"/sessions/{sid}/documents", files=pdf),
        anon_client.get(f"/sessions/{sid}/documents"),
        anon_client.get("/auth/me"),
        anon_client.post("/auth/logout"),
        anon_client.get("/sessions", headers=bearer("jeton-invente")),
    ]
    assert [r.status_code for r in responses] == [401] * len(responses)
    # Rien n'a été écrit ni supprimé.
    assert backend.session_service.get_owned(sid, backend.user.id) is not None
    assert backend.message_repo.list(sid) == []
    assert backend.document_repo.list_documents(sid) == []
    assert [s.reference for s in backend.session_service.list(backend.user.id)] == ["AO A"]


def test_a4_expired_token_is_rejected_and_deleted(backend, make_client):
    token = backend.login(ALICE, ALICE_PASSWORD)
    c = make_client(token)
    assert c.get("/sessions").status_code == 200
    backend.clock.advance(timedelta(hours=8, minutes=1))
    assert c.get("/sessions").status_code == 401
    assert backend.token_repo.get(hash_token(token)) is None


def test_a5_session_list_is_scoped_to_owner(client, bob_client):
    assert client.post("/sessions", json={"reference": "AO Alice"}).status_code == 201
    assert [s["reference"] for s in client.get("/sessions").json()] == ["AO Alice"]
    assert bob_client.get("/sessions").json() == []


def test_a6_foreign_session_is_404_and_untouched(backend, bob_client, alice_session):
    sid = alice_session["id"]
    assert bob_client.get(f"/sessions/{sid}").status_code == 404
    assert bob_client.delete(f"/sessions/{sid}").status_code == 404
    assert backend.session_service.get_owned(sid, backend.user.id) is not None
    assert backend.vector_store.collection_exists(sid)


def test_a7_foreign_session_content_is_unreachable(backend, client, bob_client, alice_session):
    sid, doc_id = alice_session["id"], alice_session["document_id"]
    intruder_pdf = {"file": ("Intrus.pdf", make_pdf(TEXT_B), "application/pdf")}
    responses = [
        bob_client.post(f"/sessions/{sid}/ask", json={"question": "Quel est le délai d'exécution ?"}),
        bob_client.post(f"/sessions/{sid}/documents", files=intruder_pdf),
        bob_client.get(f"/sessions/{sid}/documents"),
        bob_client.get(f"/sessions/{sid}/messages"),
        bob_client.delete(f"/sessions/{sid}/documents/{doc_id}"),
    ]
    assert [r.status_code for r in responses] == [404] * len(responses)
    # Rien n'a été lu, écrit ni supprimé chez alice.
    assert [d["nom_fichier"] for d in client.get(f"/sessions/{sid}/documents").json()] == ["CPS.pdf"]
    assert [m["role"] for m in client.get(f"/sessions/{sid}/messages").json()] == ["user", "assistant"]
    hits = backend.vector_store.search(sid, backend.embedder.embed_query(TEXT_A), 5)
    assert hits and all(p.fichier == "CPS.pdf" for p in hits)


def test_a8_tokens_are_stored_hashed(backend):
    token = backend.login(ALICE, ALICE_PASSWORD)
    with backend.session_factory() as s:
        stored = [row.token_hash for row in s.query(AuthTokenModel).all()]
    assert stored == [hash_token(token)]
    assert token not in stored


def test_a9_passwords_are_hashed_with_argon2id(backend):
    stored = backend.user_repo.get_by_username(ALICE).password_hash
    assert stored.startswith("$argon2id$")
    assert ALICE_PASSWORD not in stored


def test_a10_brute_force_is_throttled(anon_client):
    for _ in range(5):
        r = anon_client.post("/auth/login", json={"username": ALICE, "password": "mauvais-mdp"})
        assert r.status_code == 401
    # Même le BON mot de passe est refusé pendant la fenêtre de blocage.
    r = anon_client.post("/auth/login", json={"username": ALICE, "password": ALICE_PASSWORD})
    assert r.status_code == 429


def test_a11_registration_can_be_disabled(app, anon_client, backend):
    closed = AuthService(
        backend.user_repo,
        backend.token_repo,
        Argon2PasswordHasher(),
        token_ttl=timedelta(hours=8),
        allow_registration=False,
    )
    app.dependency_overrides[get_auth_service] = lambda: closed
    r = anon_client.post("/auth/register", json={"username": "dave", "password": "motdepasse-dave"})
    assert r.status_code == 403
    assert backend.user_repo.get_by_username("dave") is None


def test_a12_usernames_are_case_insensitive(anon_client):
    r = anon_client.post("/auth/register", json={"username": "ALICE", "password": "autre-motdepasse"})
    assert r.status_code == 409


def test_a12b_registration_policy_is_enforced(anon_client):
    too_short = anon_client.post("/auth/register", json={"username": "eve", "password": "court"})
    bad_name = anon_client.post("/auth/register", json={"username": "e v", "password": "motdepasse-eve"})
    assert too_short.status_code == bad_name.status_code == 422


def test_a13_user_with_sessions_cannot_be_deleted_by_sql(backend):
    backend.session_service.create(backend.user.id, "AO A")
    with backend.session_factory() as s:
        with pytest.raises(IntegrityError):
            s.execute(text("DELETE FROM users WHERE id = :id"), {"id": backend.user.id})
        s.rollback()
    assert backend.user_repo.get(backend.user.id) is not None
