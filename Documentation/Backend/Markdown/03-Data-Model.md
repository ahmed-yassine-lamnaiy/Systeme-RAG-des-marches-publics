# 3. Modèle de données et sécurité

## 3.1 Base de données relationnelle (SQLite)

La base est un fichier SQLite défini par `DATABASE_URL` (par défaut `sqlite:///data/meta.db`, relatif au répertoire de lancement). Les tables sont créées par `Base.metadata.create_all(engine)` au démarrage ; **il n'existe pas d'outil de migration** (Alembic). Les évolutions de schéma sont réalisées par script (voir [chapitre 9](08-Installation.md)).

### Tables

#### `users`

| Colonne | Type SQLAlchemy | Contrainte | Description |
|---|---|---|---|
| `id` | `String` | PK | UUID v4 généré par `AuthService.register()` |
| `username` | `String(32)` | `UNIQUE`, index | Nom normalisé en minuscules |
| `password_hash` | `String` | NOT NULL (implicite) | Hash Argon2id |
| `created_at` | `DateTime` | défaut UTC naïf | Date de création |

Aucune `relationship` avec cascade n'est définie vers les sessions : voir la règle `RESTRICT` ci-dessous.

#### `auth_tokens`

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `token_hash` | `String(64)` | PK | SHA-256 hexadécimal du jeton brut |
| `user_id` | `String` | FK `users.id` `ON DELETE CASCADE`, index | Propriétaire du jeton |
| `created_at` | `DateTime` | défaut UTC naïf | Date d'émission |
| `expires_at` | `DateTime` | index | Date d'expiration |

#### `sessions`

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `id` | `String` | PK | UUID v4 ; sert aussi à nommer la collection Qdrant |
| `user_id` | `String` | FK `users.id` `ON DELETE RESTRICT`, NOT NULL, index | Propriétaire |
| `reference` | `String` | index | Référence libre du marché (saisie par l'utilisateur) |
| `mode` | `String` | défaut `CLASSIC` | `CLASSIC` ou `GUIDED` |
| `created_at` | `DateTime` | défaut UTC naïf | Création |
| `updated_at` | `DateTime` | défaut UTC naïf, `onupdate` | Dernière modification |

Relations ORM : `documents` et `messages`, avec `cascade="all, delete-orphan"`.

#### `documents`

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `id` | `String` | PK | UUID v4 |
| `session_id` | `String` | FK `sessions.id` `ON DELETE CASCADE`, index | Session d'appartenance |
| `nom_fichier` | `String` | | Nom d'origine du fichier |
| `chemin_disque` | `String` | | Chemin du PDF (`data/raw/<session_id>/<document_id>/original.pdf`) |
| `hash` | `String` | index | SHA-256 du contenu du fichier |
| `type` | `String` | | `numerique` ou `scanne` (valeur enregistrée : `numerique` par défaut) |
| `statut` | `String` | index | `recu`, `en_traitement` ou `indexe` (voir [chapitre 5](05-Document-Ingestion.md)) |
| `nb_pages` | `Integer` | défaut 0 | Nombre de pages du PDF |
| `phase` | `String`, nullable | | Phase du marché (filtre optionnel) |
| `category` | `String`, nullable | | Catégorie du document (filtre optionnel) |
| `cree_le` | `DateTime` | défaut UTC naïf | Date de création |

Relations ORM : `session` et `chunks` (`cascade="all, delete-orphan"`).

#### `chunks`

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `id` | `String` | PK | UUID v4 du chunk, identique à l'ID du point Qdrant |
| `document_id` | `String` | FK `documents.id` `ON DELETE CASCADE`, index | Document source |
| `page` | `Integer` | | Numéro de page (base 1) |
| `position` | `Integer` | | Ordre du chunk dans le document |
| `id_point_qdrant` | `String` | | Identifiant du point Qdrant (égal à `id`) |
| `element_type` | `String`, nullable | | `TABLE`, `PARAGRAPH`, `HEADING` ou `KEY_VALUE` |
| `phase` | `String`, nullable | | Hérité du document |
| `category` | `String`, nullable | | Hérité du document |

Le texte des chunks n'est **pas** stocké dans SQLite : il réside dans le payload Qdrant.

#### `messages`

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `id` | `String` | PK | UUID v4 |
| `session_id` | `String` | FK `sessions.id` `ON DELETE CASCADE`, index | Session d'appartenance |
| `role` | `String` | | `user` ou `assistant` |
| `content` | `Text` | | Texte de la question ou de la réponse |
| `score_confiance` | `Float` | défaut 0.0 | Colonne présente, **jamais renseignée** par le code actuel |
| `created_at` | `DateTime` | défaut UTC naïf | Horodatage |

### Diagramme ERD

```mermaid
erDiagram
    users ||--o{ auth_tokens : "possède (CASCADE)"
    users ||--o{ sessions : "possède (RESTRICT)"
    sessions ||--o{ documents : "contient (CASCADE)"
    sessions ||--o{ messages : "historise (CASCADE)"
    documents ||--o{ chunks : "découpe en (CASCADE)"

    users {
        string id PK
        string username UK
        string password_hash
        datetime created_at
    }
    auth_tokens {
        string token_hash PK "sha256(jeton)"
        string user_id FK
        datetime created_at
        datetime expires_at
    }
    sessions {
        string id PK
        string user_id FK
        string reference
        string mode "CLASSIC | GUIDED"
        datetime created_at
        datetime updated_at
    }
    documents {
        string id PK
        string session_id FK
        string nom_fichier
        string chemin_disque
        string hash
        string type
        string statut
        int nb_pages
        string phase
        string category
        datetime cree_le
    }
    chunks {
        string id PK
        string document_id FK
        int page
        int position
        string id_point_qdrant
        string element_type
        string phase
        string category
    }
    messages {
        string id PK
        string session_id FK
        string role
        text content
        float score_confiance
        datetime created_at
    }
```

### Contraintes d'intégrité

- **Clés étrangères actives.** Le PRAGMA `foreign_keys=ON` est appliqué à chaque connexion (voir [3.4](#34-stockage-et-gestion-des-transactions)).
- **`CASCADE`** : la suppression d'une session supprime ses documents, ses chunks (via les documents) et ses messages. La suppression d'un utilisateur supprime ses jetons.
- **`RESTRICT`** : `sessions.user_id` interdit la suppression SQL d'un utilisateur possédant des sessions. Une telle suppression laisserait des collections Qdrant et des fichiers orphelins. Le test `test_a13_user_with_sessions_cannot_be_deleted_by_sql` vérifie ce comportement.
- **Unicité** : `users.username` est unique. Le nom est normalisé en minuscules avant insertion, ce qui rend l'unicité insensible à la casse.

### Opérations CRUD par dépôt

| Dépôt | Create | Read | Update | Delete |
|---|---|---|---|---|
| `SqliteUserRepository` | `create` (lève `UsernameTakenError` sur doublon) | `get`, `get_by_username` | `update_password_hash` (rehash) | — |
| `SqliteAuthTokenRepository` | `add` | `get` | — | `delete` (idempotent), `purge_expired` |
| `SqliteSessionRepository` | `create` | `get` (interne), `get_owned`, `list_by_user` | `touch` (non utilisé) | `delete` (cascade) |
| `SqliteDocumentRepository` | `create_document`, `save_chunks` | `get_document`, `list_documents` | `update_status` | `delete_document` |
| `SqliteMessageRepository` | `add` | `list` | — | — (supprimés par cascade) |

## 3.2 Isolation des données

L'isolation repose sur plusieurs barrières indépendantes. Chacune est vérifiée par au moins un test.

### Identification du propriétaire

Le propriétaire d'une ressource est déterminé exclusivement par le jeton :

1. `get_bearer_token()` extrait le jeton de l'en-tête `Authorization: Bearer`.
2. `get_current_user()` appelle `AuthService.authenticate()`, qui retourne le `User` associé au jeton.
3. Le `user.id` est ensuite transmis aux cas d'usage (`SessionService.create(user.id, ...)`, `SessionService.list(user.id)`).

Le client ne transmet jamais de `user_id` dans le corps d'une requête.

### Barrière 1 : contrôle de propriété de la session

`get_session_or_404()` (dans `api/deps.py`) est injectée dans chaque endpoint qui porte un `session_id`. Elle appelle `SessionRepository.get_owned(session_id, user_id)`, dont la requête SQL filtre sur **les deux** champs. Si la session n'existe pas **ou** appartient à un autre utilisateur, la réponse est `404 Session introuvable`. L'existence d'une session d'un autre utilisateur n'est donc jamais révélée.

Qdrant n'est jamais sollicité avant cette validation.

### Barrière 2 : garde-fous dans les dépôts

Même après la validation de la session, chaque dépôt vérifie à nouveau l'appartenance :

- `SqliteDocumentRepository.get_document(session_id, document_id)` retourne `None` si le document n'appartient pas à la session demandée.
- `SqliteDocumentRepository.delete_document(session_id, document_id)` ne supprime que si `doc.session_id == session_id`.
- `SqliteMessageRepository.list(session_id)` filtre sur `session_id`.

### Barrière 3 : stockage vectoriel par session

Une collection Qdrant distincte existe par session, nommée `session_<session_id>` par `get_session_collection_name()`. C'est le **seul** endroit où ce nom est construit. Le port `SessionVectorStore` ne propose aucune opération globale : chaque méthode reçoit un `session_id`. La recherche ne peut donc interroger qu'une seule session à la fois.

### Barrière 4 : stockage fichier par session

Les PDF sont rangés dans `data/raw/<session_id>/<document_id>/original.pdf`. La suppression d'une session supprime `data/raw/<session_id>/`. Deux sessions peuvent contenir un fichier de même nom sans collision, car l'unicité vient des identifiants UUID.

### Transmission de l'identité entre les couches

| Couche | Ce qui est transmis | Source |
|---|---|---|
| API | `User` (via `Depends(get_current_user)`) | Jeton Bearer |
| API | `Session` validée (via `Depends(get_session_or_404)`) | `user.id` + `session_id` |
| Application | `user_id` (création) ou `session_id` (opérations) | Route |
| Domain | Identifiants de session et de document | Application |
| Infrastructure | Filtres SQL `user_id` / `session_id`, nom de collection | Ports |

### Tests d'isolation

| Test | Vérification |
|---|---|
| `test_1_two_sessions_have_isolated_collections` | Deux sessions ont deux collections distinctes |
| `test_3_cross_session_isolation` | Une recherche dans une session ne retourne aucun passage d'une autre |
| `test_6_other_session_intact_after_delete` | La suppression d'une session n'altère pas les autres |
| `test_7_same_filename_no_collision` | Deux fichiers homonymes restent séparés |
| `test_http_cross_session_isolation` | Accès HTTP croisé refusé |
| `test_a5_session_list_is_scoped_to_owner` | La liste ne contient que les sessions du demandeur |
| `test_a6_foreign_session_is_404_and_untouched` | Session d'autrui : 404 et données intactes |
| `test_a7_foreign_session_content_is_unreachable` | Documents, messages et questions d'autrui inaccessibles |

## 3.3 Stockage vectoriel (Qdrant)

L'adapter `QdrantSessionVectorStore` (`infrastructure/vectorstore/qdrant_store.py`) implémente le port `SessionVectorStore`.

### Organisation des collections

| Paramètre | Valeur | Source |
|---|---|---|
| Nom | `session_<session_id>` | `domain/collections.py` |
| Taille du vecteur | `EMBEDDING_DIM` (1024 par défaut) | `config.py` |
| Distance | `cosine` (variable `QDRANT_DISTANCE`) | `config.py`, `Distance.COSINE` |
| Index de payload (KEYWORD) | `document_id`, `phase`, `category`, `element_type` | `_INDEXED_FIELDS` |

Lors de la création, si la collection existe déjà, elle est réutilisée **après vérification de sa dimension** : une dimension différente lève `ValueError` et la réutilisation est refusée. Les index de payload sont créés s'ils sont absents ; une erreur réelle est journalisée au niveau `ERROR` sans faire échouer la création.

### Structure d'un point

Chaque chunk est un point Qdrant :

| Champ | Contenu |
|---|---|
| `id` | UUID du chunk (identique à `chunks.id`) |
| `vector` | Embedding bge-m3, 1024 valeurs flottantes |
| `payload.chunk_id` | UUID du chunk |
| `payload.document_id` | UUID du document |
| `payload.filename` | Nom du fichier d'origine |
| `payload.page` | Numéro de page |
| `payload.position` | Position du chunk |
| `payload.element_type` | Type de bloc (`TABLE`, `PARAGRAPH`, `HEADING`, `KEY_VALUE`) |
| `payload.phase` | Phase du document (peut être `null`) |
| `payload.category` | Catégorie du document (peut être `null`) |
| `payload.texte` | Texte du chunk |

### Opérations

| Opération | Méthode | Comportement |
|---|---|---|
| Création | `create_collection(session_id)` | Idempotente. Crée la collection et les index. |
| Suppression de collection | `delete_collection(session_id)` | Idempotente (absence journalisée en `WARNING`). |
| Existence | `collection_exists(session_id)` | Booléen. |
| Insertion / mise à jour | `upsert(session_id, chunks, vectors)` | `PointStruct` avec `id = chunk.id` : une réinsertion remplace le point. |
| Recherche | `search(session_id, vector, top_k, phase, category)` | `query_points` avec filtre `must` sur `phase` et `category` si fournis. |
| Suppression d'un document | `delete_document(session_id, document_id)` | Supprime les points dont `document_id` correspond. La collection est conservée. |

Le client Qdrant est créé avec `QdrantClient(url=...)`. Dans les tests, il utilise `location=":memory:"`.

## 3.4 Stockage et gestion des transactions

### Configuration SQLite

`build_engine()` (`infrastructure/db/session.py`) applique les paramètres suivants :

| Paramètre | Valeur | Effet |
|---|---|---|
| `connect_args.timeout` | 30 s | Délai de l'attente driver |
| `check_same_thread` | `False` | Connexions utilisables depuis plusieurs threads (Uvicorn, thread de préchauffage) |
| `pool_pre_ping` | `True` | Vérifie la connexion avant usage |
| `PRAGMA foreign_keys` | `ON` | Active les contraintes et les cascades |
| `PRAGMA journal_mode` | `WAL` | Lecteurs concurrents et un écrivain sans verrou global |
| `PRAGMA synchronous` | `NORMAL` | Compromis performance et durabilité adapté au WAL |
| `PRAGMA busy_timeout` | `30000` ms | Attente au lieu d'une erreur « database is locked » |

### Sessions SQLAlchemy courtes

`build_session_factory()` crée une fabrique avec `autoflush=False`, `expire_on_commit=False`. Chaque méthode de dépôt suit le schéma : ouverture, opérations, `commit()`, fermeture par le bloc `with`. Aucune transaction n'englobe le parsing PDF, les embeddings ou les appels Qdrant. Cette règle explique la stratégie de compensation décrite au [chapitre 5](05-Document-Ingestion.md).

### Gestion des erreurs de contrainte

- Une insertion en doublon de `users.username` lève `IntegrityError`, convertie en `UsernameTakenError` par `SqliteUserRepository.create()`.
- Une suppression SQL d'un utilisateur ayant des sessions échoue à cause de `RESTRICT`.

### Lecture et écriture

- Les lectures ne modifient pas les données. La suppression d'un jeton expiré est déclenchée par `AuthService.authenticate()`, et non par le dépôt.
- Les écritures sont validées immédiatement (`commit()` dans chaque méthode).

## 3.5 Sécurité : résumé des mécanismes

| Mécanisme | Implémentation | Référence |
|---|---|---|
| Hachage des mots de passe | Argon2id via `argon2-cffi` (`PasswordHasher` par défaut) | `password_hasher.py` |
| Rehash automatique | `check_needs_rehash` à la connexion réussie | `auth_service.login()` |
| Jetons opaques | `secrets.token_urlsafe(32)`, renvoyé une seule fois | `auth_service.py` |
| Stockage des jetons | SHA-256 hexadécimal (64 caractères) | `hash_token()` |
| Expiration | `expires_at = now + AUTH_TOKEN_TTL_MINUTES` | `auth_service.py` |
| Révocation | Suppression de la ligne `auth_tokens` au `logout` | `auth_service.logout()` |
| Anti brute-force | Fenêtre glissante par nom d'utilisateur (en mémoire) | `auth_service._ensure_not_locked()` |
| Anti-énumération | Vérification factice d'un hash si le compte n'existe pas | `_dummy_hash` |
| Fail-closed | Routeurs protégés par `Depends(get_current_user)` | `main.py` |
| Isolation | Voir [3.2](#32-isolation-des-données) | — |
| Confidentialité des erreurs | Messages de connexion identiques pour compte inconnu et mot de passe faux | `_INVALID` |

Le backend n'implémente pas de chiffrement des fichiers PDF au repos, ni de rotation automatique des clés. Le serveur écoute par défaut sur `127.0.0.1` dans le script de lancement, et le protocole est HTTP en clair.
