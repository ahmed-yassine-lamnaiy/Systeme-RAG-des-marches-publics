# fichier: tests/test_backend_v2.py   —   MODIFIÉ V3 (sessions possédées + client HTTP authentifié)
"""Non-régression V2 : isolation par session, Saga, concurrence, E2E HTTP — désormais authentifiés."""
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.application.ingest_document import IngestDocumentUseCase
from app.domain.entities import Chunk, Document
from app.domain.value_objects import DocumentStatut, DocumentType, SessionMode
from app.infrastructure.db.sqlite_document_repository import SqliteDocumentRepository
from tests.support import TEXT_A, TEXT_B, make_pdf


class _FailingSaveChunks(SqliteDocumentRepository):
    """Simule une panne SQLite APRÈS un upsert Qdrant réussi (cas Qdrant OK / SQLite KO)."""

    def save_chunks(self, chunks):
        raise RuntimeError("panne SQLite simulée sur save_chunks")


def _create(backend, reference, mode=SessionMode.CLASSIC):
    return backend.session_service.create(backend.user.id, reference, mode)


def _owned(backend, session_id):
    return backend.session_service.get_owned(session_id, backend.user.id)


# =============================== ISOLATION (10 scénarios V2) ===============================
def test_1_two_sessions_have_isolated_collections(backend):
    a = _create(backend, "AO A", SessionMode.CLASSIC)
    b = _create(backend, "AO B", SessionMode.CLASSIC)
    assert backend.vector_store.collection_exists(a.id)
    assert backend.vector_store.collection_exists(b.id)
    backend.index_text(a.id, "Document_A.pdf", TEXT_A)
    backend.index_text(b.id, "Document_B.pdf", TEXT_B)
    ra = backend.vector_store.search(a.id, backend.embedder.embed_query(TEXT_A), 5)
    rb = backend.vector_store.search(b.id, backend.embedder.embed_query(TEXT_B), 5)
    assert ra and all(p.fichier == "Document_A.pdf" for p in ra)
    assert rb and all(p.fichier == "Document_B.pdf" for p in rb)


def test_2_retrieval_session_a_uses_document_a(backend):
    a = _create(backend, "AO A")
    backend.index_text(a.id, "Document_A.pdf", TEXT_A)
    resp = backend.answer_uc.execute(a.id, "Quel est le délai d'exécution des travaux ?")
    assert resp.est_repondu is True
    assert resp.passages and all(p.fichier == "Document_A.pdf" for p in resp.passages)


def test_3_cross_session_isolation(backend):
    a = _create(backend, "AO A")
    b = _create(backend, "AO B")
    backend.index_text(a.id, "Document_A.pdf", TEXT_A)
    backend.index_text(b.id, "Document_B.pdf", TEXT_B)
    resp = backend.answer_uc.execute(a.id, "Quelle est la caution définitive du marché ?")
    assert resp.est_repondu is False
    assert resp.passages == []
    raw = backend.vector_store.search(a.id, backend.embedder.embed_query(TEXT_B), 5)
    assert all(p.fichier != "Document_B.pdf" for p in raw)


def test_4_delete_document_keeps_rest(backend):
    a = _create(backend, "AO A")
    b = _create(backend, "AO B")
    da = backend.index_text(a.id, "Document_A.pdf", TEXT_A)
    backend.index_text(a.id, "Avis.pdf", "Avis d'appel d'offres ouvert numéro quinze publié.")
    backend.index_text(b.id, "Document_B.pdf", TEXT_B)
    backend.ingest_uc.delete(a.id, da)
    assert backend.document_repo.get_document(a.id, da) is None
    assert {d.nom_fichier for d in backend.document_repo.list_documents(a.id)} == {"Avis.pdf"}
    raw = backend.vector_store.search(a.id, backend.embedder.embed_query(TEXT_A), 5)
    assert all(p.fichier != "Document_A.pdf" for p in raw)
    assert _owned(backend, b.id) is not None
    assert backend.vector_store.collection_exists(b.id)


def test_5_delete_session_removes_everything(backend):
    a = _create(backend, "AO A")
    backend.index_text(a.id, "Document_A.pdf", TEXT_A)
    backend.answer_uc.execute(a.id, "Quel est le délai d'exécution ?")
    backend.session_service.delete(a.id)
    assert _owned(backend, a.id) is None
    assert backend.document_repo.list_documents(a.id) == []
    assert backend.message_repo.list(a.id) == []
    assert backend.vector_store.collection_exists(a.id) is False


def test_6_other_session_intact_after_delete(backend):
    a = _create(backend, "AO A")
    b = _create(backend, "AO B")
    backend.index_text(b.id, "Document_B.pdf", TEXT_B)
    backend.answer_uc.execute(b.id, "Quelle est la caution définitive ?")
    backend.session_service.delete(a.id)
    assert _owned(backend, b.id) is not None
    assert backend.vector_store.collection_exists(b.id)
    resp = backend.answer_uc.execute(b.id, "Quelle est la caution définitive du montant ?")
    assert resp.passages and all(p.fichier == "Document_B.pdf" for p in resp.passages)
    assert len(backend.message_repo.list(b.id)) >= 2


def test_7_same_filename_no_collision(backend):
    a = _create(backend, "AO A")
    b = _create(backend, "AO B")
    da = backend.index_text(a.id, "CPS.pdf", TEXT_A)
    db = backend.index_text(b.id, "CPS.pdf", TEXT_B)
    assert da != db
    ra = backend.answer_uc.execute(a.id, "Quel est le délai d'exécution ?")
    assert ra.passages and all(p.fichier == "CPS.pdf" for p in ra.passages)
    cross = backend.answer_uc.execute(a.id, "Quelle est la caution définitive ?")
    assert cross.est_repondu is False


def test_8_unknown_session_returns_404(client):
    r = client.post("/sessions/inexistant/ask", json={"question": "Quelque chose ?"})
    assert r.status_code == 404


def test_9_idempotent_collection_lifecycle(backend):
    a = _create(backend, "AO A")
    backend.vector_store.create_collection(a.id)
    assert backend.vector_store.collection_exists(a.id)
    backend.vector_store.delete_collection(a.id)
    backend.vector_store.delete_collection(a.id)
    assert backend.vector_store.collection_exists(a.id) is False


def test_10_guided_phase_filter(backend):
    s = _create(backend, "AO GUIDED", SessionMode.GUIDED)
    backend.index_text(
        s.id, "Avis.pdf", "Avis de publication ouverture des plis prévue en mars.",
        phase="PUBLICATION", category="AVIS",
    )
    backend.index_text(
        s.id, "PV.pdf", "Procès-verbal évaluation des offres techniques retenues.",
        phase="EVALUATION", category="PV",
    )
    q = backend.embedder.embed_query("publication ouverture des plis")
    res = backend.vector_store.search(s.id, q, 5, phase="PUBLICATION")
    assert res and all(p.phase == "PUBLICATION" for p in res)
    assert all(p.fichier != "PV.pdf" for p in res)


# =============================== COMPENSATION (Saga) ===============================
def test_saga_qdrant_ok_sqlite_ko(backend):
    """Qdrant upsert réussi puis SQLite échoue -> vectors + fichier + doc nettoyés ; collection intacte."""
    s = _create(backend, "AO A")
    failing_repo = _FailingSaveChunks(backend.session_factory)
    ing = IngestDocumentUseCase(
        backend.file_store, backend.parser, backend.chunker, backend.embedder,
        backend.vector_store, failing_repo,
    )
    with pytest.raises(Exception):
        ing.execute(s.id, "CPS.pdf", make_pdf(TEXT_A))
    # Aucun vector orphelin ; la COLLECTION existe toujours (jamais supprimée).
    assert backend.vector_store.search(s.id, backend.embedder.embed_query(TEXT_A), 5) == []
    assert backend.vector_store.collection_exists(s.id)
    # Aucune incohérence SQLite : le document temporaire a été retiré.
    assert backend.document_repo.list_documents(s.id) == []


def test_saga_removes_orphan_file_on_invalid_pdf(backend):
    """PDF invalide -> pas de PDF orphelin dans data/raw, pas de doc SQLite, collection intacte."""
    s = _create(backend, "AO A")
    raw_root = backend.file_store._raw_dir / s.id
    with pytest.raises(Exception):
        backend.ingest_uc.execute(s.id, "corrompu.pdf", b"%PDF-1.4 ceci n'est pas un vrai pdf")
    assert backend.document_repo.list_documents(s.id) == []
    # Aucun sous-dossier document laissé sur le disque.
    assert not raw_root.exists() or not any(raw_root.iterdir())
    assert backend.vector_store.collection_exists(s.id)


# =============================== CONCURRENCE (10 uploads, même session) ===============================
def test_concurrent_uploads_same_session(backend):
    s = _create(backend, "AO A")
    # ":memory:" (mode local) n'est pas garanti thread-safe -> on sérialise l'upsert Qdrant.
    # Les ÉCRITURES SQLITE restent CONCURRENTES : c'est ce qui valide WAL + busy_timeout.
    qlock = threading.Lock()

    def worker(i: int) -> str:
        document_id = str(uuid.uuid4())
        backend.document_repo.create_document(
            Document(
                id=document_id, session_id=s.id, nom_fichier=f"doc{i}.pdf",
                chemin_disque="(t)", hash="h", type=DocumentType.NUMERIQUE,
                statut=DocumentStatut.INDEXE, nb_pages=1,
            )
        )
        chunks = [Chunk(
            id=str(uuid.uuid4()), document_id=document_id, page=1, position=0,
            texte=f"contenu numero {i} delai execution travaux", nom_fichier=f"doc{i}.pdf",
            element_type="PARAGRAPH",
        )]
        vectors = backend.embedder.embed_texts([c.texte for c in chunks])
        with qlock:
            backend.vector_store.upsert(s.id, chunks, vectors)
        backend.document_repo.save_chunks(chunks)   # écriture SQLite concurrente (hors lock)
        return document_id

    with ThreadPoolExecutor(max_workers=10) as ex:
        ids = list(ex.map(worker, range(10)))

    assert len(set(ids)) == 10                                    # pas de collision
    assert len(backend.document_repo.list_documents(s.id)) == 10  # pas de perte / database locked
    res = backend.vector_store.search(s.id, backend.embedder.embed_query("delai execution contenu"), 10)
    assert res and all(p.fichier.startswith("doc") for p in res)  # Qdrant cohérent, pas de contamination


# =============================== E2E HTTP COMPLET (authentifié) ===============================
def test_http_full_e2e(client):
    # POST /sessions
    r = client.post("/sessions", json={"reference": "AO E2E", "mode": "CLASSIC"})
    assert r.status_code == 201
    sid = r.json()["session_id"]
    # POST /sessions/{id}/documents (vrai PDF)
    r = client.post(
        f"/sessions/{sid}/documents",
        files={"file": ("CPS.pdf", make_pdf(TEXT_A), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    doc_id = r.json()["document_id"]
    # GET /sessions/{id}/documents
    docs = client.get(f"/sessions/{sid}/documents").json()
    assert len(docs) == 1 and docs[0]["nom_fichier"] == "CPS.pdf"
    # POST /sessions/{id}/ask
    r = client.post(
        f"/sessions/{sid}/ask", json={"question": "Quel est le délai d'exécution des travaux ?"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["est_repondu"] is True
    assert body["passages"] and all(p["nom_fichier"] == "CPS.pdf" for p in body["passages"])
    # GET /sessions/{id}/messages (user + assistant)
    msgs = client.get(f"/sessions/{sid}/messages").json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    # DELETE /sessions/{id}/documents/{doc_id}
    assert client.delete(f"/sessions/{sid}/documents/{doc_id}").status_code == 204
    assert client.get(f"/sessions/{sid}/documents").json() == []
    # DELETE /sessions/{id}
    assert client.delete(f"/sessions/{sid}").status_code == 204
    assert client.get(f"/sessions/{sid}").status_code == 404


def test_http_cross_session_isolation(client):
    # Deux sessions, un document distinct chacune (via le vrai pipeline HTTP).
    a = client.post("/sessions", json={"reference": "A"}).json()["session_id"]
    b = client.post("/sessions", json={"reference": "B"}).json()["session_id"]
    client.post(f"/sessions/{a}/documents", files={"file": ("A.pdf", make_pdf(TEXT_A), "application/pdf")})
    client.post(f"/sessions/{b}/documents", files={"file": ("B.pdf", make_pdf(TEXT_B), "application/pdf")})
    # Dans A, on demande une info qui n'existe que dans B -> aucune fuite.
    r = client.post(f"/sessions/{a}/ask", json={"question": "Quelle est la caution définitive du marché ?"})
    body = r.json()
    assert body["est_repondu"] is False
    assert all(p["nom_fichier"] != "B.pdf" for p in body["passages"])
