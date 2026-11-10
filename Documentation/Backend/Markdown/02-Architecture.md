# 2. Architecture logicielle

## 2.1 Organisation générale

Le code est situé dans `Backend/app/`. Tous les dossiers de paquet contiennent un `__init__.py`.

| Module / Fichier | Responsabilité | Principaux composants |
|---|---|---|
| `main.py` | Point d'entrée FastAPI, lifespan, CORS, montage des routeurs | `app`, `lifespan`, `health()` |
| `config.py` | Configuration typée lue depuis `.env` | `Settings`, `get_settings()` |
| `container.py` | Composition root : construction et câblage des composants | `Container`, `get_container()`, fournisseurs `get_*()` |
| `logging_config.py` | Configuration du logging | `setup_logging()` |
| `api/deps.py` | Authentification et contrôle de propriété des sessions | `get_bearer_token()`, `get_current_user()`, `get_session_or_404()` |
| `api/schemas.py` | DTO Pydantic des requêtes et réponses | `RegisterRequest`, `LoginRequest`, `TokenResponse`, `SessionCreate`, `AskRequest`, `AskResponse`, etc. |
| `api/routes/auth.py` | Comptes et jetons | `register`, `login`, `logout`, `me` |
| `api/routes/sessions.py` | Cycle de vie des sessions | `create_session`, `list_sessions`, `get_session`, `delete_session` |
| `api/routes/documents.py` | Documents d'une session | `upload_document`, `list_documents`, `delete_document` |
| `api/routes/ask.py` | Question RAG | `ask` |
| `api/routes/messages.py` | Historique d'une session | `list_messages` |
| `application/auth_service.py` | Comptes, jetons, anti brute-force | `AuthService`, `hash_token()`, `normalize_username()` |
| `application/manage_session.py` | Création et suppression de session sur SQLite et Qdrant | `SessionService` |
| `application/ingest_document.py` | Pipeline d'ingestion et Saga | `IngestDocumentUseCase` |
| `application/answer_question.py` | Pipeline RAG | `AnswerQuestionUseCase` |
| `application/prompt_builder.py` | Prompt système et prompt utilisateur | `SYSTEM_PROMPT`, `build_context()`, `build_user_prompt()` |
| `domain/entities.py` | Entités métier | `User`, `AuthToken`, `Session`, `Document`, `Chunk`, `Passage`, `Reponse`, `Message` |
| `domain/value_objects.py` | Énumérations | `DocumentType`, `DocumentStatut`, `SessionMode`, `Phase` |
| `domain/ports.py` | Interfaces (Protocol) des dépendances | `FileStore`, `DocumentParser`, `Chunker`, `Embedder`, `SessionVectorStore`, `SessionRepository`, `DocumentRepository`, `MessageRepository`, `UserRepository`, `AuthTokenRepository`, `PasswordHasher`, `LLM` |
| `domain/errors.py` | Erreurs métier | `DomainError` et ses sous-classes |
| `domain/layout.py` | Représentation de la mise en page extraite | `ElementType`, `LayoutElement`, `PageContent` |
| `domain/collections.py` | Nommage unique des collections Qdrant | `get_session_collection_name()` |
| `infrastructure/db/models.py` | Modèles SQLAlchemy | `UserModel`, `AuthTokenModel`, `SessionModel`, `DocumentModel`, `ChunkModel`, `MessageModel` |
| `infrastructure/db/session.py` | Moteur SQLite, PRAGMA, fabrique de sessions | `build_engine()`, `build_session_factory()` |
| `infrastructure/db/sqlite_*_repository.py` | Adapters SQLite des ports | `SqliteUserRepository`, `SqliteAuthTokenRepository`, `SqliteSessionRepository`, `SqliteDocumentRepository`, `SqliteMessageRepository` |
| `infrastructure/embeddings/embedder.py` | Embeddings bge-m3 | `HuggingFaceEmbedder` (alias `BgeEmbedder`) |
| `infrastructure/parsing/pdf_parser.py` | Extraction PDF, OCR, tableaux | `PyMuPdfParser` |
| `infrastructure/parsing/chunker.py` | Découpage structure-aware | `StructureAwareChunker` (alias `RecursiveChunker`) |
| `infrastructure/vectorstore/qdrant_store.py` | Adapter Qdrant session-aware | `QdrantSessionVectorStore` |
| `infrastructure/llm/ollama_llm.py` | Adapter Ollama | `OllamaLLM` |
| `infrastructure/security/password_hasher.py` | Hachage Argon2id | `Argon2PasswordHasher` |
| `infrastructure/files/disk_file_store.py` | Stockage des PDF sur disque | `DiskFileStore` |

Autres fichiers du backend :

| Fichier | Rôle |
|---|---|
| `requirements.txt` | Dépendances Python |
| `pytest.ini` | Configuration pytest (`testpaths = tests`, `pythonpath = .`, marqueur `ollama`) |
| `.env` | Variables d'environnement (lues par `Settings`) |
| `scripts/run_offline.sh` | Lancement d'Uvicorn en mode hors ligne |
| `scripts/offline_assets.py` | Préchargement et vérification des ressources locales |
| `scripts/migrate_v2_add_users.py` | Migration d'une base SQLite sans `sessions.user_id` vers le schéma actuel |
| `tests/` | Tests d'isolation, d'authentification, d'ingestion, de RAG et du client Ollama |

## 2.2 Architecture logicielle

Le backend suit une organisation en couches inspirée de la Clean Architecture et de l'approche Ports & Adapters.

```mermaid
flowchart TB
    subgraph API ["Couche API (app/api)"]
        R["routes : auth, sessions, documents, ask, messages"]
        D["deps.py : Bearer, get_current_user, get_session_or_404"]
    end
    subgraph APP ["Couche Application (app/application)"]
        AS["AuthService"]
        SS["SessionService"]
        IU["IngestDocumentUseCase"]
        AQ["AnswerQuestionUseCase"]
    end
    subgraph DOM ["Couche Domain (app/domain)"]
        P["ports.py : Protocols"]
        E["entities.py, value_objects.py, errors.py"]
    end
    subgraph INF ["Couche Infrastructure (app/infrastructure)"]
        DB["SQLite repositories"]
        VS["QdrantSessionVectorStore"]
        LLM["OllamaLLM"]
        EMB["HuggingFaceEmbedder (bge-m3)"]
        PARSE["PyMuPdfParser + StructureAwareChunker"]
        FS["DiskFileStore"]
        SEC["Argon2PasswordHasher"]
    end
    C["container.py : Container (composition root)"]

    R --> D
    R --> AS & SS & IU & AQ
    D --> AS & SS
    AS & SS & IU & AQ --> P
    E --- P
    C -. instancie .-> INF
    C -. injecte .-> APP
    INF -. implémente .-> P
```

### Règles appliquées

- **La couche Domain ne dépend d'aucune autre couche.** Elle contient les entités, les énumérations, les erreurs métier et les ports (`typing.Protocol`).
- **La couche Application n'importe que le Domain**, à l'exception de `ingest_document.py` qui importe `fitz` pour compter les pages d'un PDF avant son ingestion.
- **L'Infrastructure implémente les ports.** Par exemple, `SqliteUserRepository` hérite de `UserRepository`, et `OllamaLLM` implémente le port `LLM`. Le remplacement d'un adapter n'impacte pas les cas d'usage.
- **La couche API** dépend des cas d'usage et des fournisseurs définis dans `container.py`. Les routes ne construisent jamais un adapter.

### Dépendances en pratique

La règle « le Domain n'importe rien » est respectée. Deux écarts existent et sont à connaître :

- `application/ingest_document.py` importe directement `fitz` (PyMuPDF) pour lire le nombre de pages.
- `api/deps.py` et les routes importent les fournisseurs (`get_*`) depuis `app/container.py`. Ces fournisseurs sont le point de liaison entre l'API et la composition.

## 2.3 Injection de dépendances

L'injection est réalisée par la classe `Container` (fichier `app/container.py`), instanciée une seule fois grâce à `@lru_cache` sur `get_container()`.

### Rôle du Container

`Container.__init__` construit l'ensemble du graphe d'objets dans cet ordre :

1. **Moteur et dépôts SQLite.** `build_engine(settings.database_url)` crée le moteur, applique les PRAGMA et exécute `Base.metadata.create_all`. Les cinq dépôts (`session_repo`, `document_repo`, `message_repo`, `user_repo`, `token_repo`) reçoivent la même fabrique de sessions.
2. **Adapters techniques.** `DiskFileStore(raw_dir)`, `PyMuPdfParser()`, `StructureAwareChunker(chunk_size, chunk_overlap)`, `HuggingFaceEmbedder(embedding_model, embedding_device)`.
3. **LLM.** `OllamaLLM(base_url, model, temperature, num_predict, num_ctx, timeout_s, keep_alive)`.
4. **Vector store.** `QdrantSessionVectorStore(url, dim, distance)`.
5. **Sécurité.** `Argon2PasswordHasher()`.
6. **Cas d'usage.** `AuthService`, `SessionService`, `IngestDocumentUseCase`, `AnswerQuestionUseCase`, chacun reçoit ses ports par constructeur.

### Fournisseurs FastAPI

Les routes n'appellent pas `get_container()` directement. Elles déclarent une dépendance :

```python
# app/container.py (extrait)
def get_auth_service() -> AuthService:
    return get_container().auth_service
```

Dans les routes :

```python
# app/api/routes/ask.py (extrait)
def ask(payload: AskRequest,
        session: Session = Depends(get_session_or_404),
        answer_uc: AnswerQuestionUseCase = Depends(get_answer_use_case)) -> AskResponse:
```

Les fournisseurs disponibles sont `get_auth_service`, `get_session_service`, `get_ingest_use_case`, `get_answer_use_case`, `get_session_repository`, `get_document_repository` et `get_message_repository`. Les tests remplacent ces fournisseurs via `app.dependency_overrides` (voir [chapitre 9](08-Installation.md#8811-exécuter-les-tests)).

### Connexion entre les couches

| Consommateur | Dépendance injectée | Implémentation réelle |
|---|---|---|
| `AuthService` | `UserRepository`, `AuthTokenRepository`, `PasswordHasher` | `SqliteUserRepository`, `SqliteAuthTokenRepository`, `Argon2PasswordHasher` |
| `SessionService` | `SessionRepository`, `SessionVectorStore`, `FileStore`, `DocumentRepository`, `MessageRepository` | `SqliteSessionRepository`, `QdrantSessionVectorStore`, `DiskFileStore`, `SqliteDocumentRepository`, `SqliteMessageRepository` |
| `IngestDocumentUseCase` | `FileStore`, `DocumentParser`, `Chunker`, `Embedder`, `SessionVectorStore`, `DocumentRepository` | `DiskFileStore`, `PyMuPdfParser`, `StructureAwareChunker`, `HuggingFaceEmbedder`, `QdrantSessionVectorStore`, `SqliteDocumentRepository` |
| `AnswerQuestionUseCase` | `Embedder`, `SessionVectorStore`, `LLM`, `MessageRepository` | `HuggingFaceEmbedder`, `QdrantSessionVectorStore`, `OllamaLLM`, `SqliteMessageRepository` |

### Cycle de vie des ressources

- Le `Container` vit pendant toute la durée du processus. Le moteur SQLite, le client `httpx` d'Ollama et le client Qdrant sont créés une fois.
- Les sessions SQLAlchemy sont **courtes** : chaque méthode de dépôt ouvre une session, effectue ses opérations, valide, puis ferme. Aucune transaction n'est maintenue pendant le parsing, les embeddings ou les appels Qdrant.
- Le modèle bge-m3 est chargé à la construction de `HuggingFaceEmbedder`, c'est-à-dire au démarrage.

## 2.4 Initialisation du backend

### Séquence de démarrage

```mermaid
sequenceDiagram
    participant U as Uvicorn
    participant M as app/main.py
    participant L as lifespan
    participant C as Container
    participant S as SQLite
    participant O as OllamaLLM
    U->>M: import app.main
    M->>M: setup_logging(), get_settings() (crée data/, data/raw, data/work, data/qdrant)
    M->>M: add CORSMiddleware, include_router (auth public, autres avec get_current_user)
    U->>L: démarrage du lifespan
    L->>C: get_container() puis Container()
    C->>S: build_engine() : PRAGMA, create_all
    C->>C: PyMuPdfParser, StructureAwareChunker, HuggingFaceEmbedder (chargement bge-m3)
    C->>C: QdrantClient(url), AuthService (hash factice Argon2)
    L->>C: auth_service.purge_expired_tokens()
    L->>O: is_ready() : GET /api/tags
    alt modèle présent
        L->>O: warm_up() dans un thread daemon (POST /api/generate)
    else Ollama absent ou modèle manquant
        L->>L: log d'avertissement, démarrage non bloqué
    end
    L-->>U: application prête (yield)
```

### Détail des étapes

1. **Import de `main.py`.** `setup_logging()` configure le logging ; `get_settings()` lit `.env` et crée les dossiers `data/`, `data/raw/`, `data/work/` et `data/qdrant/` relativement au répertoire courant.
2. **Construction de l'application.** `FastAPI(title=..., version="3.0.0", lifespan=lifespan)`, puis `CORSMiddleware` avec les origines `http://localhost:5173` et `http://127.0.0.1:5173`.
3. **Montage des routeurs.** `auth.router` est public. Les routeurs `sessions`, `documents`, `ask` et `messages` reçoivent `dependencies=[Depends(get_current_user)]`, ce qui impose un jeton valide sur toute route ajoutée ultérieurement dans ces routeurs.
4. **Lifespan, phase d'initialisation.**
   - `get_container()` construit le `Container` (bge-m3, clients Qdrant et Ollama, moteur SQLite).
   - `purge_expired_tokens()` supprime les jetons expirés et journalise le nombre de lignes purgées.
   - `llm.is_ready()` interroge `GET /api/tags`. Si le modèle configuré est installé, `warm_up()` est lancé dans un thread daemon pour charger le modèle en mémoire sans bloquer le démarrage. Sinon, un avertissement est journalisé. **Une absence d'Ollama ne bloque jamais le démarrage.**
5. **Arrêt.** Le bloc `lifespan` ne contient aucune instruction après `yield`. Aucune fermeture explicite n'est effectuée : les ressources (moteur SQLite, clients HTTP et Qdrant) sont libérées à la fin du processus.

> **Comportement de Qdrant au démarrage.** Qdrant n'est pas vérifié au démarrage. Si Qdrant est indisponible, les erreurs apparaissent lors de la première opération concernée (création de session, ingestion, question, suppression).

### Endpoint de supervision

`GET /health` (public) retourne l'état du service :

```json
{
  "status": "ok",
  "model": "llama3.2:3b",
  "llm_provider": "ollama",
  "llm_ready": true
}
```

`llm_ready` vaut `true` lorsque Ollama répond et que le modèle est installé.

## 2.5 Diagramme des couches et des modules

```mermaid
flowchart LR
    subgraph Routes
        r_auth[auth]
        r_sessions[sessions]
        r_documents[documents]
        r_ask[ask]
        r_messages[messages]
    end
    subgraph Application
        AuthService
        SessionService
        IngestDocumentUseCase
        AnswerQuestionUseCase
    end
    subgraph Domain
        ports
        entities
        errors
    end
    subgraph Infrastructure
        db[(SQLite repositories)]
        qdrant[qdrant_store]
        ollama[ollama_llm]
        embed[embedder]
        pdf[pdf_parser + chunker]
        files[disk_file_store]
        argon[password_hasher]
    end
    Routes --> Application
    Application --> Domain
    Infrastructure --> Domain
```
