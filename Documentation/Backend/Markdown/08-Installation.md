# 8. Installation et exécution locale

## 8.1 Prérequis

| Élément | Exigence | Remarque |
|---|---|---|
| Système | Linux (environnement de référence du projet) | Les commandes ci-dessous sont données pour un shell POSIX. |
| Python | 3.10 ou supérieur | Vérifié avec Python 3.10.12. |
| Environnement virtuel | `venv` recommandé | Isole les dépendances du système. |
| Dépendances Python | `Backend/requirements.txt` | Inclut PyTorch via sentence-transformers. |
| Tesseract OCR | Binaire `tesseract` et données de langue `fra`, `ara` | `eng` est recommandé pour le départage des nombres. |
| Qdrant | Serveur sur `http://localhost:6333` | Image Docker officielle ou binaire. |
| Ollama | Service sur `http://localhost:11434` | Fournit l'API de génération. |
| Modèle Ollama | `llama3.2:3b` | Environ 2,0 Go sur disque. |
| Modèle d'embeddings | `BAAI/bge-m3` | Téléchargé une fois dans le cache Hugging Face. |
| Mémoire et disque | Quelques gigaoctets libres, RAM suffisante pour bge-m3 et le LLM | Dimensionner selon la machine. |

Installation de Tesseract et des langues (Debian ou Ubuntu) :

```bash
sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara tesseract-ocr-eng
tesseract --list-langs
```

## 8.2 Installation

Toutes les commandes se lancent depuis le dossier `Backend/`. Ce point est important : les chemins relatifs (`data/meta.db`, `data/raw/`, `.env`) sont résolus à partir du répertoire courant.

```bash
cd Backend

# 1. Environnement virtuel et dépendances
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Modèle Ollama (service déjà lancé, voir 8.4)
ollama pull llama3.2:3b

# 3. Préchargement de bge-m3 et du chunker (EN LIGNE, une seule fois)
python scripts/offline_assets.py --prefetch
```

`--prefetch` télécharge `BAAI/bge-m3` dans le cache Hugging Face et exécute le chunker, qui charge ses ressources de tokenisation.

## 8.3 Configuration

La configuration est lue par `pydantic-settings` depuis le fichier `Backend/.env`, puis depuis l'environnement. Les noms de variables sont insensibles à la casse, et seules les variables ci-dessous sont lues par le code.

### Variables réellement utilisées

| Variable | Valeur par défaut | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///data/meta.db` | Base SQLite des métadonnées, comptes et jetons |
| `QDRANT_URL` | `http://localhost:6333` | URL du serveur Qdrant |
| `QDRANT_DISTANCE` | `cosine` | Métrique : `cosine`, `dot` ou `euclid` |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Modèle d'embeddings Hugging Face |
| `EMBEDDING_DIM` | `1024` | Dimension des vecteurs. Doit correspondre au modèle. |
| `EMBEDDING_DEVICE` | `cpu` | Périphérique d'inférence (`cpu`, `cuda`, etc.) |
| `CHUNK_SIZE` | `800` | Taille des chunks (paragraphes : unité du splitter ; tableaux et clés-valeurs : caractères) |
| `CHUNK_OVERLAP` | `150` | Chevauchement des paragraphes |
| `TOP_K` | `5` | Nombre maximal de passages par question |
| `SCORE_THRESHOLD` | `0.37` | Score cosinus minimal d'un passage retenu |
| `OCR_LANGUAGES` | `fra+ara` | Langues Tesseract (séparées par `+`) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | URL de l'API Ollama |
| `OLLAMA_MODEL` | `llama3.2:3b` | Modèle de génération |
| `OLLAMA_TEMPERATURE` | `0.1` | Température de génération |
| `OLLAMA_NUM_PREDICT` | `1024` | Nombre maximal de tokens générés |
| `OLLAMA_NUM_CTX` | `8192` | Taille de la fenêtre de contexte |
| `OLLAMA_TIMEOUT_S` | `300` | Délai de lecture de la réponse, en secondes |
| `OLLAMA_KEEP_ALIVE` | `30m` | Durée de maintien du modèle en mémoire |
| `AUTH_TOKEN_TTL_MINUTES` | `480` | Durée de vie d'un jeton d'accès |
| `AUTH_ALLOW_REGISTRATION` | `true` | Autorise `POST /auth/register` |
| `AUTH_MAX_FAILED_LOGINS` | `5` | Nombre d'échecs déclenchant le blocage |
| `AUTH_LOCKOUT_MINUTES` | `15` | Fenêtre de comptage des échecs et durée de blocage |

Le paramètre `APP_NAME` (défaut `RAG Marchés Publics`) est utilisé dans le titre de l'API.

### Paramètres déclarés mais non utilisés

Ces champs figurent dans `config.py` mais ne sont lus par aucun autre module. Les modifier n'a aucun effet :

| Variable | Remarque |
|---|---|
| `API_HOST`, `API_PORT` | Le script de lancement fixe l'hôte et le port directement sur la ligne `uvicorn`. |
| `QDRANT_COLLECTION` | Non utilisée : les collections sont nommées `session_<id>`. |
| `WORK_DIR`, `QDRANT_DIR` | Les dossiers sont créés, mais aucun composant n'y écrit. |

### Variables d'environnement de bibliothèques

| Variable | Positionnée par | Effet |
|---|---|---|
| `HF_HUB_OFFLINE=1` | `scripts/run_offline.sh` | Interdit à huggingface_hub de contacter Internet |
| `TRANSFORMERS_OFFLINE=1` | `scripts/run_offline.sh` | Idem pour transformers |

Ces variables doivent être définies avant l'import de bibliothèques : elles ne peuvent pas être placées dans `.env`.

### Exemple de `.env`

Le fichier `Backend/.env` fourni contient les valeurs suivantes (extrait) :

```dotenv
DATABASE_URL=sqlite:///data/meta.db
QDRANT_URL=http://localhost:6333
EMBEDDING_MODEL=BAAI/bge-m3
EMBEDDING_DEVICE=cpu
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_NUM_CTX=8192
OLLAMA_TIMEOUT_S=300
OLLAMA_KEEP_ALIVE=30m
AUTH_ALLOW_REGISTRATION=true
AUTH_TOKEN_TTL_MINUTES=480
AUTH_MAX_FAILED_LOGINS=5
AUTH_LOCKOUT_MINUTES=15
```

Le fichier ne contient aucun secret : aucune clé d'API n'est nécessaire.

## 8.4 Démarrage du système

Démarrer les services dans l'ordre suivant. Les commandes 1 et 2 s'exécutent dans des terminaux dédiés.

### 1. Qdrant

Avec Docker, en conservant les données dans `data/qdrant/` :

```bash
docker run --rm -p 6333:6333 -v "$PWD/data/qdrant:/qdrant/storage" qdrant/qdrant
```

Vérification : `curl -s http://localhost:6333/collections`.

### 2. Ollama et le modèle local

```bash
ollama serve          # inutile si Ollama tourne déjà comme service
ollama pull llama3.2:3b
ollama list           # doit afficher llama3.2:3b
```

### 3. Vérification du mode hors ligne

Avec Qdrant, Ollama et Tesseract démarrés :

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python scripts/offline_assets.py --check
```

Le script vérifie, indépendamment les uns des autres : le chargement de bge-m3 depuis le cache, le chunker, Ollama et le modèle, Qdrant, puis Tesseract et ses langues. Il retourne `0` si tout est vert, `1` sinon.

### 4. Backend FastAPI

Mode production local, hors ligne :

```bash
bash scripts/run_offline.sh
```

Le script exécute `exec uvicorn app.main:app --host 127.0.0.1 --port 8000` avec les variables hors ligne. L'environnement virtuel doit être activé.

Mode développement (rechargement automatique) :

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Vérification

```bash
curl -s http://127.0.0.1:8000/health
```

Réponse attendue lorsque le LLM est prêt : `"llm_ready": true`.

Documentation interactive : `http://127.0.0.1:8000/docs`.

### Arrêt

- Backend : `Ctrl+C` dans son terminal. Le moteur SQLite est fermé avec le processus.
- Qdrant : `Ctrl+C` si lancé en premier plan, ou `docker stop <conteneur>`.
- Ollama : `Ctrl+C` pour `ollama serve`.

## 8.5 Fonctionnement hors ligne

Le backend est conçu pour fonctionner sans accès à Internet après la phase de préchargement. Aucun appel à un service externe n'est codé : toutes les URL par défaut pointent vers `localhost`.

| Composant | Ressource locale | Préparation |
|---|---|---|
| Embeddings | Poids de `BAAI/bge-m3` dans le cache Hugging Face | `offline_assets.py --prefetch` (en ligne) |
| Chunking | Ressources de tokenisation de llama-index | `offline_assets.py --prefetch` |
| Génération | Modèle `llama3.2:3b` dans le stockage Ollama | `ollama pull` |
| Vecteurs | Serveur Qdrant local, données dans `data/qdrant/` | Lancement de Qdrant |
| Métadonnées | Fichier `data/meta.db` | Créé au premier démarrage |
| OCR | Binaire Tesseract et données `fra`, `ara` | Installation des paquets système |
| Fichiers | `data/raw/` | Créé au démarrage |

Le script `run_offline.sh` active `HF_HUB_OFFLINE` et `TRANSFORMERS_OFFLINE`. Sans ces variables, huggingface_hub peut tenter de vérifier les mises à jour du modèle et échouer en l'absence de réseau.

Procédure de mise en service hors ligne :

1. Sur une machine connectée : `pip install -r requirements.txt`, `ollama pull llama3.2:3b`, `python scripts/offline_assets.py --prefetch`.
2. Transférer le cache Hugging Face, les modèles Ollama, et l'environnement virtuel si l'architecture est identique.
3. Sur la machine hors ligne : lancer Qdrant, Ollama, puis `python scripts/offline_assets.py --check`.

## 8.6 Persistance locale

| Chemin (relatif à `Backend/`) | Contenu | Sauvegarde |
|---|---|---|
| `data/meta.db`, `data/meta.db-wal`, `data/meta.db-shm` | SQLite (mode WAL) | Copier les trois fichiers à l'arrêt du backend, ou utiliser `sqlite3 data/meta.db ".backup sauvegarde.db"` |
| `data/raw/` | PDF originaux | Copie du dossier |
| `data/qdrant/` | Stockage Qdrant | Arrêter Qdrant avant la copie |

Les répertoires sont créés automatiquement au démarrage. Ne pas lancer le backend depuis un autre répertoire : un nouveau `data/meta.db` serait créé, et les données existantes ne seraient plus visibles (voir [chapitre 10](08-Installation.md)).

## 8.7 Migration d'une base existante

Le script `scripts/migrate_v2_add_users.py` convertit une base SQLite sans colonne `sessions.user_id` vers le schéma actuel. Il crée une sauvegarde de `meta.db`, crée les tables `users` et `auth_tokens`, ajoute la colonne `user_id`, puis attribue les sessions existantes à un compte désigné par `--username`. Le backend doit être arrêté pendant l'exécution :

```bash
python scripts/migrate_v2_add_users.py --username admin
```

Si le compte n'existe pas encore, le script demande son mot de passe (saisie masquée, confirmation). Il vérifie ensuite qu'aucune session n'est restée sans propriétaire. Qdrant et `data/raw/` ne sont pas modifiés.

---

## 8.8 Guide de développement et maintenance

### 8.8.1 Principes et conventions

Le code suit les conventions suivantes, observées dans l'ensemble du dossier `app/` :

- **En-tête de fichier.** Chaque fichier commence par un commentaire `# fichier: <chemin relatif à Backend>` suivi d'une brève description de son statut. Maintenir cette convention pour les nouveaux fichiers.
- **Langue.** Docstrings, messages métier et messages d'erreur destinés à l'utilisateur sont en français. Les noms de classes, fonctions et variables sont en anglais ou en français selon le domaine existant (`Session`, `Document`, `Passage` côté domaine ; `nom_fichier`, `chemin_disque` pour les champs persistés).
- **Ports.** Toute dépendance externe passe par un `typing.Protocol` défini dans `domain/ports.py`. Les adapters héritent explicitement du port.
- **Erreurs métier.** Le domaine lève des `DomainError` (`domain/errors.py`). La couche API les traduit en codes HTTP. Le domaine ne lève jamais `HTTPException`.
- **Routes minces.** Une route valide la requête, appelle un cas d'usage ou un dépôt, et construit la réponse. Aucune règle métier n'est écrite dans une route.
- **Sessions de base de données courtes.** Chaque méthode de dépôt ouvre sa propre session SQLAlchemy. Ne jamais garder une transaction ouverte pendant un appel réseau ou un traitement long.
- **Noms de collection.** Ne jamais construire un nom de collection Qdrant manuellement : utiliser `get_session_collection_name()`.
- **Isolation.** Toute nouvelle route portant un `session_id` doit dépendre de `get_session_or_404`. Toute nouvelle requête sur des documents ou messages doit filtrer par `session_id`.

### 8.8.2 Organisation d'une fonctionnalité

Pour une fonctionnalité qui touche plusieurs couches, suivre l'ordre :

1. **Domaine** : entité ou valeur dans `domain/entities.py` ou `domain/value_objects.py` ; erreur dans `domain/errors.py` ; port dans `domain/ports.py`.
2. **Infrastructure** : adapter implémentant le port (`infrastructure/...`), modèle SQLAlchemy dans `infrastructure/db/models.py` si une table est nécessaire.
3. **Application** : cas d'usage dans `application/`, qui ne reçoit que des ports par constructeur.
4. **Composition** : câblage dans `container.py` (`Container.__init__`), fournisseur `get_*()` dans le même fichier.
5. **API** : DTO dans `api/schemas.py`, route dans `api/routes/`, montage du routeur dans `main.py`.
6. **Tests** : fixture ou fake dans `tests/support.py`, tests dans `tests/test_*.py`.

### 8.8.3 Comment ajouter un nouveau service

Un « service » désigne ici un cas d'usage de la couche Application, par exemple `SessionService`.

1. Créer `app/application/mon_service.py` :

```python
# fichier: app/application/mon_service.py
class MonService:
    def __init__(self, sessions: SessionRepository, store: SessionVectorStore):
        self._sessions = sessions
        self._store = store

    def faire_quelque_chose(self, session_id: str) -> int:
        ...
```

2. Ajouter le service dans `Container.__init__` (`container.py`) avec ses dépendances :

```python
self.mon_service = MonService(self.session_repo, self.vector_store)
```

3. Ajouter un fournisseur :

```python
def get_mon_service() -> MonService:
    return get_container().mon_service
```

4. Utiliser le fournisseur dans une route avec `Depends(get_mon_service)`.

Un service ne doit jamais importer une classe concrète de `infrastructure/`.

### 8.8.4 Comment ajouter un repository

Exemple : une table `tags` rattachée aux documents.

1. **Port.** Ajouter un `Protocol` dans `domain/ports.py` :

```python
class TagRepository(Protocol):
    def add(self, document_id: str, tag: str) -> None: ...
    def list_for_document(self, document_id: str) -> list[str]: ...
```

2. **Modèle.** Ajouter la table dans `infrastructure/db/models.py`, avec une clé étrangère `ForeignKey("documents.id", ondelete="CASCADE")` pour que la suppression d'un document nettoie ses tags.

3. **Adapter.** Créer `infrastructure/db/sqlite_tag_repository.py` :

```python
# fichier: app/infrastructure/db/sqlite_tag_repository.py
class SqliteTagRepository(TagRepository):
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def add(self, document_id: str, tag: str) -> None:
        with self._session_factory() as s:
            s.add(TagModel(document_id=document_id, tag=tag))
            s.commit()
```

4. **Création de la table.** `build_engine()` appelle `Base.metadata.create_all()`. Le modèle doit être importé avant cet appel, par exemple dans `models.py` lui-même. Une table ajoutée à une base existante est créée au prochain démarrage, mais les colonnes ajoutées à une table existante ne le sont pas : elles nécessitent un script de migration.

5. **Câblage.** Instancier le dépôt dans `Container.__init__` avec `session_factory`, puis l'injecter dans les services concernés.

6. **Test.** Ajouter le dépôt à `tests/support.py` si un test d'intégration en a besoin.

Un dépôt doit toujours filtrer les requêtes par la clé de propriété (`session_id` ou `user_id`).

### 8.8.5 Comment ajouter un endpoint

Exemple : `GET /sessions/{session_id}/documents/{document_id}`.

1. **Schéma.** Si la réponse existe déjà (`DocumentSummary`), la réutiliser. Sinon, ajouter un modèle dans `api/schemas.py`.

2. **Route.** Ajouter la fonction dans `api/routes/documents.py`. Le contrôle de propriété de la session est obtenu par `get_session_or_404`, qui est déjà injecté dans les autres endpoints de ce fichier :

```python
@router.get("/{document_id}", response_model=DocumentSummary)
def get_document(
    document_id: str,
    session: Session = Depends(get_session_or_404),
    document_repo: DocumentRepository = Depends(get_document_repository),
) -> DocumentSummary:
    document = document_repo.get_document(session.id, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Document introuvable: {document_id}")
    return DocumentSummary(
        id=document.id, nom_fichier=document.nom_fichier, statut=document.statut.value,
        nb_pages=document.nb_pages, phase=document.phase, category=document.category,
    )
```

3. **Montage.** Les routeurs `sessions`, `documents`, `ask` et `messages` sont déjà protégés dans `main.py`. Un nouveau routeur doit être ajouté avec `dependencies=protected` pour rester fail-closed :

```python
app.include_router(mon_routeur.router, dependencies=protected)
```

4. **Erreurs.** Traduire les `DomainError` en codes HTTP dans la route. Ne pas laisser remonter une exception brute.

5. **Documentation.** Mettre à jour le [chapitre 7](07-REST-API.md) et le tableau récapitulatif.

### 8.8.6 Comment ajouter une nouvelle fonctionnalité

1. Définir le comportement attendu et l'appartenance des données (utilisateur, session).
2. Suivre l'ordre de la section 8.8.2.
3. Si la fonctionnalité écrit à la fois dans SQLite et dans Qdrant, prévoir une compensation ou un ordre de suppression sûr, sur le modèle de `SessionService` et de `IngestDocumentUseCase`.
4. Écrire d'abord les tests d'isolation : un utilisateur ne doit pas accéder aux données d'un autre.
5. Mettre à jour la documentation (chapitres concernés et `README.md`) et la version LaTeX.

### 8.8.7 Comment modifier le pipeline d'ingestion

| Modification | Fichier | Précautions |
|---|---|---|
| Règles de détection des titres, tableaux, clés-valeurs | `infrastructure/parsing/pdf_parser.py` (`_classify`, `_merge_layout`) | Tester sur des PDF natifs et scannés. |
| Seuils de décision OCR | Constantes en tête de `pdf_parser.py` (`_MIN_TEXT_QUALITY`, `_SCAN_IMAGE_COVERAGE`, etc.) | Modifier une constante à la fois et comparer les pages. |
| Langues ou DPI OCR | `OCR_LANGUAGES` (`.env`) ; `ocr_dpi` et `ocr_psm` dans le constructeur de `PyMuPdfParser` | Installer les langues Tesseract correspondantes. |
| Taille ou stratégie de chunking | `infrastructure/parsing/chunker.py` ; `CHUNK_SIZE`, `CHUNK_OVERLAP` | Une modification change les `element_type` et le contenu des points existants : réingérer les documents. |
| Champs du payload Qdrant | `_to_payload()` dans `qdrant_store.py` | Les index de payload ne sont créés que pour `_INDEXED_FIELDS`. |
| Étapes du workflow | `IngestDocumentUseCase.register()` et `process()` | Toute nouvelle ressource créée doit être annulée dans `_compensate()`. |

Après modification, relancer les tests `test_backend_v2.py` (en particulier `test_saga_*`) et tester un téléversement HTTP complet.

### 8.8.8 Comment modifier le pipeline RAG

| Modification | Fichier | Précautions |
|---|---|---|
| Nombre de passages, seuil | `TOP_K`, `SCORE_THRESHOLD` (`.env`) | Le seuil dépend de la métrique et du modèle d'embeddings. |
| Logique de réponse, refus, score | `application/answer_question.py` | Garder le contrôle de « je ne sais pas » en aval du LLM. |
| Prompt | `application/prompt_builder.py` (`SYSTEM_PROMPT`, `build_user_prompt`) | Documenter le changement ; le format `[fichier, p.X]` est attendu par le frontend. |
| Filtres Qdrant | `qdrant_store.py` (`search`, `_phase_category_filter`) | Un nouveau champ filtré doit être ajouté à `_INDEXED_FIELDS`. |
| Paramètres de génération | `OLLAMA_*` (`.env`) | Voir section 6.7. |

### 8.8.9 Comment ajouter un modèle local

#### Changer de modèle de génération (Ollama)

1. Télécharger le modèle : `ollama pull <nom:tag>`.
2. Modifier `OLLAMA_MODEL` dans `.env`.
3. Redémarrer le backend. `GET /health` doit afficher `llm_ready: true`.

Le modèle doit être compatible avec l'endpoint `/api/chat` d'Ollama et accepter les rôles `system` et `user`.

#### Ajouter un autre fournisseur de LLM

Créer un adapter qui implémente le port `LLM` (`generate(system_prompt, user_prompt) -> str`), en levant `LLMUnavailableError` pour toute indisponibilité afin que la route `ask` renvoie `503`. Puis l'instancier dans `Container.__init__` à la place de `OllamaLLM`. Les tests de `test_ollama_llm.py` servent de modèle : `httpx.MockTransport` permet de simuler le serveur.

#### Changer de modèle d'embeddings

Une modification de dimension impose de recréer toutes les collections :

1. Modifier `EMBEDDING_MODEL` et `EMBEDDING_DIM`.
2. Les collections existantes ont l'ancienne dimension : `create_collection()` lève alors `ValueError` (réutilisation refusée). Il faut supprimer les sessions concernées puis réingérer leurs documents.

Pour un nouvel adapter d'embeddings, implémenter le port `Embedder` (`embed_texts`, `embed_query`) et l'instancier dans `Container`.

### 8.8.10 Comment accéder aux données

#### SQLite

```bash
sqlite3 data/meta.db ".tables"
sqlite3 -header -column data/meta.db "SELECT id, username, created_at FROM users;"
sqlite3 -header -column data/meta.db "SELECT id, reference, mode FROM sessions;"
```

Pour la lecture pendant que le backend tourne, le mode WAL permet les lectures concurrentes. Ne pas modifier les tables à la main : préférer une route ou un script.

#### Qdrant

```bash
curl -s http://localhost:6333/collections
curl -s http://localhost:6333/collections/session_<session_id>
```

Le tableau de bord Qdrant est disponible sur `http://localhost:6333/dashboard` si l'interface est activée dans l'image utilisée.

#### Fichiers

Les PDF se trouvent dans `data/raw/<session_id>/<document_id>/original.pdf`.

### 8.8.11 Exécuter les tests

Depuis `Backend/` avec l'environnement virtuel activé :

```bash
pytest                       # tous les tests
pytest -m "not ollama"       # sans le test qui exige Ollama
pytest tests/test_auth_isolation.py -v
pytest tests/test_backend_v2.py::test_saga_qdrant_ok_sqlite_ko
```

`pytest.ini` définit `testpaths = tests` et `pythonpath = .`. Le marqueur `ollama` désigne les tests d'intégration avec un serveur Ollama réel. Ils sont ignorés si le modèle est indisponible.

#### Fixtures et fakes

| Élément | Fichier | Rôle |
|---|---|---|
| `Backend` | `tests/support.py` | Câblage complet en mémoire : SQLite dans `tmp_path`, `QdrantClient(location=":memory:")`, parseur et chunker réels, `FakeEmbedder`, `FakeLLM`, horloge contrôlable |
| `backend` | `tests/conftest.py` | Instance de `Backend` par test |
| `app` | `tests/conftest.py` | Application FastAPI avec `dependency_overrides` pointant vers `backend` |
| `anon_client` | `tests/conftest.py` | `TestClient` sans authentification (sans `with`, donc sans lifespan réel) |
| `client` | `tests/conftest.py` | Client authentifié en tant qu'`alice` |
| `make_client(token)` | `tests/conftest.py` | Fabrique de clients pour un jeton donné |

Les tests ne démarrent ni Qdrant ni Ollama, sauf `test_o8_real_local_generation`.

#### Fichiers de tests

| Fichier | Contenu |
|---|---|
| `test_auth_isolation.py` | Inscription, connexion, jetons (hash, expiration, révocation), anti brute-force, isolation des sessions |
| `test_backend_v2.py` | Isolation des collections, suppression, Saga, uploads concurrents, E2E HTTP |
| `test_ollama_llm.py` | Payload envoyé à Ollama, retry sur connexion, timeouts, modèle absent, 503 de la route `ask` |

### 8.8.12 Scripts de maintenance

| Script | Usage |
|---|---|
| `scripts/offline_assets.py --prefetch` | Téléchargement et préchargement (en ligne) |
| `scripts/offline_assets.py --check` | Vérification de l'environnement hors ligne |
| `scripts/run_offline.sh` | Lancement de l'API en mode hors ligne |
| `scripts/migrate_v2_add_users.py --username <nom>` | Migration d'une base sans `sessions.user_id` (backend arrêté) |

Le script de migration crée une sauvegarde de la base avant toute modification. Le conserver jusqu'à vérification complète.

### 8.8.13 Maintenance des dépendances

- `requirements.txt` déclare `FlagEmbedding` et `llama-index-vector-stores-qdrant`, qui ne sont pas utilisés par le code. Les supprimer après vérification des tests.
- `numpy` est importé directement par `pdf_parser.py` sans être déclaré dans `requirements.txt` : il est installé comme dépendance transitive.
- Les bornes `>=` autorisent les mises à jour majeures. Figer les versions testées (`pip freeze`) pour les environnements de production.
- Vérifier la compatibilité de `qdrant-client` : la recherche utilise `query_points`, car `search` est retiré des versions récentes.

### 8.8.14 Particularités d'exploitation

- **Un seul processus.** Le compteur d'échecs de connexion et le cache du `Container` sont en mémoire de chaque processus : avec plusieurs workers Uvicorn, chaque processus dispose de son propre compteur et de son propre cache.
- **Chemins relatifs.** Lancer le backend depuis `Backend/`. Sinon, une nouvelle base vide est créée.
- **Coût de l'ingestion.** L'ingestion est synchrone dans la requête HTTP. Un gros PDF scanné peut dépasser le délai client de 120 secondes. Le traitement en tâche de fond n'est pas implémenté.
- **Pas de migrations automatiques.** Toute modification de colonne existante exige un script dédié.

---

## 8.9 Dépannage

Ce chapitre recense les erreurs les plus fréquentes, leur cause probable et la procédure de résolution. Les messages cités sont ceux renvoyés par le code.

### 8.9.1 Démarrage

| Symptôme | Cause probable | Solution |
|---|---|---|
| Log `LLM local indisponible (llama3.2:3b sur http://localhost:11434)` | Ollama n'est pas lancé, ou le modèle n'est pas installé | `ollama serve`, puis `ollama pull llama3.2:3b`. Le backend démarre quand même. |
| `GET /health` renvoie `"llm_ready": false` | Idem, ou `OLLAMA_BASE_URL` incorrect | Vérifier `curl http://localhost:11434/api/tags`. |
| Le démarrage échoue pendant la construction du `Container` | Modèle bge-m3 absent du cache alors que `HF_HUB_OFFLINE=1` est défini, ou téléchargement interrompu | Lancer `python scripts/offline_assets.py --prefetch` en ligne. |
| `OCR désactivé : Tesseract indisponible` | Binaire `tesseract` absent du `PATH` | `sudo apt install tesseract-ocr`. |
| `Langue(s) Tesseract absente(s) : ara` | Données de langue manquantes | `sudo apt install tesseract-ocr-ara`, puis `tesseract --list-langs`. |
| `Échec RÉEL création index payload ...` dans les logs | Erreur Qdrant lors de la création d'un index | Vérifier les logs de Qdrant. La collection reste utilisable, mais les filtres peuvent être plus lents. |
| Erreur de connexion à `localhost:6333` au premier usage | Qdrant n'est pas démarré | Lancer Qdrant (voir [8.4](08-Installation.md#84-démarrage-du-système)). Qdrant n'est pas vérifié au démarrage. |

Vérification globale :

```bash
python scripts/offline_assets.py --check
```

### 8.9.2 Interrogation RAG

| Code | Message | Cause | Solution |
|---|---|---|---|
| `503` | `Ollama injoignable (le service ollama serve est-il lancé ?).` | Ollama n'écoute pas sur `OLLAMA_BASE_URL` | `ollama serve` |
| `503` | `Modèle « llama3.2:3b » absent : exécuter ollama pull llama3.2:3b.` | Modèle non téléchargé | `ollama pull llama3.2:3b` |
| `503` | `Délai de génération dépassé pour le modèle local.` | Machine trop lente pour la génération | Augmenter `OLLAMA_TIMEOUT_S`, réduire `OLLAMA_NUM_PREDICT`, vérifier la charge CPU |
| `503` | `Réponse vide du modèle local.` | Le modèle n'a rien produit | Réessayer ; vérifier les logs Ollama |
| `503` | `Erreur Ollama 500 : ...` | Erreur côté Ollama (mémoire insuffisante, par exemple) | Consulter les logs Ollama |
| `422` | Validation | Question de moins de 3 caractères | Corriger la requête |
| `200` avec `est_repondu: false` | Refus normal | Aucun passage au-dessus de `SCORE_THRESHOLD` (0,37) | Voir la section suivante |

#### La réponse est « Je ne sais pas » alors que le document contient l'information

Vérifier dans l'ordre :

1. **Statut du document.** `GET /sessions/{id}/documents` : le statut doit être `indexe`. Un document absent de la liste a échoué pendant l'ingestion.
2. **Filtres.** Si `phase` ou `category` est fourni, il doit correspondre exactement aux valeurs enregistrées au téléversement. Les valeurs sont sensibles à la casse.
3. **Qualité de l'extraction.** `GET /sessions/{id}/messages` ne montre pas les passages : utiliser `POST /ask` et examiner `passages`, ou interroger Qdrant directement. Un PDF scanné de mauvaise qualité produit un texte OCR dégradé.
4. **Formulation.** Reformuler la question avec les termes du document. Le score est un cosinus entre embeddings : une question très courte ou très générale obtient souvent un score faible.
5. **Seuil.** Le seuil est défini par `SCORE_THRESHOLD`. Le réduire augmente le nombre de réponses, mais aussi le risque de passages hors sujet.

### 8.9.3 Ingestion documentaire

| Code | Message | Cause | Solution |
|---|---|---|---|
| `400` | `Seuls les PDF sont acceptés.` | Le `Content-Type` de la requête n'est pas `application/pdf` | Dans curl : `-F "file=@fichier.pdf;type=application/pdf"`. Dans le navigateur, vérifier le type du `File` envoyé. |
| `400` | `Le fichier PDF est vide.` | Fichier de taille nulle | Vérifier le fichier source. |
| `422` | Message de `ValueError` | Erreur de valeur pendant le traitement | Lire le message et les logs de l'instance |
| `500` | `Échec du traitement du document.` | Erreur pendant l'ingestion : PDF corrompu, Qdrant ou SQLite indisponible, erreur de l'embedder | Consulter les logs (`logger.exception`) ; la Saga a déjà nettoyé le document. Corriger puis retéléverser. |
| `500` | Échec sur l'ouverture du PDF | Fichier qui n'est pas un PDF réel, malgré le `Content-Type` | Vérifier le fichier avec `pdfinfo` |

Un PDF rejeté ne laisse aucune trace dans `data/raw/` ni dans la liste des documents. Une absence de trace après un échec est donc normale.

#### Qualité de l'OCR

- Les pages scannées sont détectées automatiquement. Si le texte OCR est mauvais, vérifier que `OCR_LANGUAGES` contient les langues du document, et que `tesseract --list-langs` les affiche.
- Un tampon ou une écriture manuscrite peuvent dégrader la lecture : l'encre colorée est traitée séparément, mais la qualité reste dépendante du scan.

### 8.9.4 Sessions et documents

| Code | Message | Cause | Solution |
|---|---|---|---|
| `404` `Session introuvable: <id>` | Session inexistante, **ou appartenant à un autre compte** | Vérifier l'identifiant et le jeton utilisé. Le backend ne distingue pas les deux cas. |
| `404` `Document introuvable: <id>` | Document absent de cette session | Vérifier que l'identifiant de session est correct. |
| `500` `Échec de création de la session (collection Qdrant indisponible ?).` | Qdrant injoignable | Démarrer Qdrant. La session SQLite a été supprimée par la compensation : relancer la création. |
| `500` `Échec de suppression de la session ... État conservé, réessayez.` | Qdrant injoignable pendant la suppression | Démarrer Qdrant, puis relancer le `DELETE`. Rien n'a été supprimé. |
| `500` `Échec de suppression du document ... État conservé, réessayez.` | Idem pour un document | Idem |
| Session absente après redémarrage | Lancement depuis un autre dossier : une nouvelle `data/meta.db` a été créée | Relancer depuis `Backend/`. Retrouver la base d'origine. |
| `ValueError: Collection session_... existe avec dim=... != 1024` | `EMBEDDING_DIM` ou le modèle a changé | Rétablir la dimension d'origine, ou supprimer et réingérer la session (voir [9.9](08-Installation.md#889-comment-ajouter-un-modèle-local)). |

### 8.9.5 Authentification

| Code | Message | Cause | Solution |
|---|---|---|---|
| `401` `Authentification requise.` | En-tête `Authorization` absent ou non `Bearer` | Ajouter `Authorization: Bearer <token>` |
| `401` `Connexion expirée ou jeton invalide. Reconnectez-vous.` | Jeton expiré (480 minutes par défaut), révoqué par `logout`, ou inconnu | Se reconnecter. |
| `401` `Identifiants invalides.` | Nom ou mot de passe incorrect | Le message ne précise jamais lequel est faux. |
| `429` `Trop de tentatives de connexion. Réessayez dans quelques minutes.` | Cinq échecs dans les 15 dernières minutes pour ce nom | Attendre 15 minutes, ou redémarrer le backend (le compteur est en mémoire). |
| `403` `Inscription désactivée.` | `AUTH_ALLOW_REGISTRATION=false` | Créer le compte par un autre moyen, ou réactiver l'inscription. |
| `409` `Nom d'utilisateur déjà utilisé.` | Nom déjà pris, sans tenir compte de la casse | Choisir un autre nom. |
| `422` sur `/auth/register` | Nom hors de `[A-Za-z0-9._-]{3,32}` ou mot de passe hors de 8 à 128 caractères | Corriger la saisie. |

### 8.9.6 Base de données SQLite

| Symptôme | Cause | Solution |
|---|---|---|
| `database is locked` | Écriture concurrente prolongée au-delà de `busy_timeout` (30 s) | Vérifier qu'aucun autre processus (script de migration, outil graphique) n'écrit dans la base. |
| Erreur de contrainte à la suppression d'un utilisateur | `sessions.user_id` est en `RESTRICT` | Supprimer d'abord les sessions (via l'API ou la base), puis l'utilisateur. |
| Fichiers `meta.db-wal` et `meta.db-shm` présents | Mode WAL normal | Ne pas les supprimer pendant que le backend tourne. |

### 8.9.7 Frontend et CORS

| Symptôme | Cause | Solution |
|---|---|---|
| Erreur CORS dans le navigateur | Le frontend ne tourne pas sur `localhost:5173` ou `127.0.0.1:5173` | Lancer le frontend sur ce port, ou modifier `allow_origins` dans `main.py`. |
| Le frontend n'atteint pas l'API | `VITE_API_URL` pointe ailleurs que `http://localhost:8000` | Définir `VITE_API_URL` dans l'environnement du frontend. |
| Requêtes d'upload ou de question qui expirent côté client | Ingestion ou génération plus longues que le délai du client (120 s) | Réduire la taille des PDF, utiliser un modèle plus léger, ou augmenter le délai côté client. |

### 8.9.8 Diagnostic général

Procédure recommandée :

1. Vérifier les services : `curl http://127.0.0.1:8000/health`, `curl http://localhost:6333/collections`, `curl http://localhost:11434/api/tags`.
2. Consulter les logs du backend : chaque erreur 500 est journalisée avec sa trace (`logger.exception`).
3. Vérifier la configuration effective (`.env` et variables d'environnement) : `DATABASE_URL` et les chemins relatifs dépendent du répertoire de lancement.
4. Reproduire avec `curl` avant de modifier le frontend.
5. Lancer les tests : `pytest -m "not ollama"` depuis `Backend/`.
