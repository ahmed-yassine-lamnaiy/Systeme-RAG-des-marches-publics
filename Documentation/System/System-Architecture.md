# 1. Architecture globale du système

## 1.1 Objectif

Le système est un assistant RAG (Retrieval-Augmented Generation) destiné à l'analyse des marchés publics au Maroc. Un utilisateur authentifié crée une session par marché public, y téléverse les pièces du marché (cahier des charges, règlement de consultation, pièces administratives, etc.), puis pose des questions en langage naturel. Chaque réponse est construite uniquement à partir des passages retrouvés dans les documents de la session, et cite sa source au format `[fichier, p.X]`.

Lorsqu'aucun passage n'atteint le seuil de pertinence, le LLM n'est pas appelé et le système répond : « Je ne sais pas d'après les documents fournis. »

## 1.2 Composants

| Composant | Technologie | Adresse par défaut | Rôle |
|---|---|---|---|
| Frontend | React 18, Vite 8 | `http://localhost:5173` | Interface utilisateur, appels REST au backend |
| Backend | FastAPI, Uvicorn | `http://localhost:8000` | API REST, authentification, ingestion, RAG |
| Base relationnelle | SQLite (`data/meta.db`) | Fichier local | Utilisateurs, jetons, sessions, documents, chunks, messages |
| Stockage des fichiers | Système de fichiers (`data/raw/`) | Dossier local | PDF d'origine, un dossier par document |
| Base vectorielle | Qdrant | `http://localhost:6333` | Vecteurs des chunks, une collection par session |
| Modèle d'embeddings | BAAI/bge-m3 | Chargé en local (CPU) | Vecteurs de 1024 dimensions pour les chunks et les questions |
| LLM | Ollama, `llama3.2:3b` | `http://localhost:11434` | Génération de la réponse à partir du contexte |

## 1.3 Architecture globale

```mermaid
flowchart LR
    subgraph Client ["Poste utilisateur"]
        NAV["Navigateur"]
    end
    subgraph FE ["Frontend : localhost:5173"]
        UI["React + Vite<br/>services/api.js"]
    end
    subgraph BE ["Backend : localhost:8000"]
        API["Couche API<br/>routes et deps"]
        APP["Couche Application<br/>cas d'usage"]
        INF["Couche Infrastructure<br/>adapters"]
        API --> APP --> INF
    end
    subgraph DATA ["Stockage local"]
        SQL[("SQLite<br/>data/meta.db")]
        FS[("Fichiers PDF<br/>data/raw/")]
        QD[("Qdrant<br/>localhost:6333")]
    end
    subgraph MODELS ["Modèles locaux"]
        BGE["bge-m3<br/>embeddings 1024 dim."]
        OL["Ollama<br/>llama3.2:3b"]
    end
    NAV --> UI
    UI -- "HTTP JSON<br/>Authorization: Bearer" --> API
    INF --> SQL
    INF --> FS
    INF --> QD
    INF --> BGE
    INF --> OL
```

Le navigateur n'accède qu'au frontend. Le frontend n'accède qu'au backend. Seul le backend accède aux stockages et aux modèles.

## 1.4 Responsabilités du frontend

- Présenter l'authentification, la liste des sessions, les documents et le fil de conversation.
- Conserver le jeton d'accès dans `sessionStorage` et l'envoyer à chaque requête.
- Convertir les réponses du backend pour l'affichage (noms de champs, Markdown, pastilles de sources).
- Gérer la file des téléversements (validation locale, concurrence de deux envois, annulation).
- Ne jamais décider des règles métier : l'isolation, la validation et le refus d'une réponse relèvent du backend.

## 1.5 Responsabilités du backend

- Authentifier chaque requête (jeton Bearer) et vérifier la propriété de chaque session.
- Recevoir, valider et indexer les PDF : extraction, OCR, découpage, embeddings, insertion vectorielle.
- Rechercher les passages pertinents dans la collection de la session, appliquer le seuil de similarité, construire le prompt et appeler le LLM.
- Persister les messages, les métadonnées et les comptes dans SQLite.
- Exposer l'état de santé du service et du LLM (`GET /health`).

## 1.6 Communication frontend et backend

| Aspect | Mise en œuvre |
|---|---|
| Protocole | HTTP, corps au format JSON ; `multipart/form-data` pour les PDF |
| Adresse | `VITE_API_URL` côté frontend, `http://localhost:8000` par défaut |
| Authentification | En-tête `Authorization: Bearer <jeton>`, jeton opaque de 32 octets encodé en base64 url-safe |
| Durée du jeton | 480 minutes par défaut (`AUTH_TOKEN_TTL_MINUTES`) |
| CORS | Origines autorisées : `http://localhost:5173` et `http://127.0.0.1:5173` |
| Délais | 120 s par défaut côté frontend, 300 s pour les questions |
| Format des erreurs | `{ "detail": "..." }`, traduit en message français par le frontend |

Le détail des endpoints figure dans [Backend/Markdown/07-REST-API.md](../Backend/Markdown/07-REST-API.md), et l'intégration côté client dans [Frontend/Markdown/06-Backend-Integration.md](../Frontend/Markdown/06-Backend-Integration.md).

## 1.7 Couche API du backend

La couche API regroupe cinq routeurs : `auth`, `sessions`, `documents`, `ask` et `messages`. Les routeurs `sessions`, `documents`, `ask` et `messages` sont protégés par la dépendance `get_current_user`. Seul `auth` est public, en plus de `GET /health`.

Pour chaque requête sur une session, la dépendance `get_session_or_404` vérifie que la session appartient à l'utilisateur authentifié. Une session étrangère produit une réponse `404`, identique à une session inexistante.

## 1.8 Base relationnelle

SQLite est le stockage des métadonnées. Il contient six tables : `users`, `auth_tokens`, `sessions`, `documents`, `chunks` et `messages`. Le texte des chunks n'y est pas stocké : il réside dans le payload Qdrant. Les clés étrangères sont actives et les suppressions se propagent en cascade, sauf la suppression d'un utilisateur possédant des sessions, interdite par `RESTRICT`. Le détail figure dans [Backend/Markdown/03-Data-Model.md](../Backend/Markdown/03-Data-Model.md).

## 1.9 Base vectorielle

Qdrant stocke un point par chunk, avec un vecteur de 1024 valeurs et un payload (identifiants, nom de fichier, page, type d'élément, phase, catégorie, texte). Chaque session dispose d'une collection nommée `session_<session_id>`. La distance est cosinus. Les recherches ne portent jamais sur plusieurs sessions à la fois.

## 1.10 Modèle d'embeddings

BAAI/bge-m3 produit les vecteurs de 1024 dimensions, sans préfixe, pour les chunks et pour les questions. Le modèle est chargé en mémoire au démarrage du backend, sur le périphérique défini par `EMBEDDING_DEVICE` (`cpu` par défaut).

## 1.11 LLM

Le LLM est servi par Ollama, avec le modèle `llama3.2:3b` par défaut. Les paramètres principaux sont :

| Paramètre | Valeur par défaut |
|---|---|
| Température | 0.1 |
| Tokens générés maximum | 1024 |
| Fenêtre de contexte | 8192 |
| Délai d'attente | 300 s |
| Durée de maintien en mémoire | 30 minutes |

Si Ollama est absent, le backend démarre quand même : il journalise un avertissement, et répond `503` aux questions tant que le service ou le modèle n'est pas disponible.

## 1.12 Services externes et locaux

| Service | Lancement | Dépendance au démarrage |
|---|---|---|
| Qdrant | Service local à lancer avant le backend | Non vérifié au démarrage ; les erreurs apparaissent à la première opération vectorielle |
| Ollama | `ollama serve` puis `ollama pull llama3.2:3b` | Non bloquant ; état vérifié par `GET /health` |
| bge-m3 | Téléchargé au premier usage, puis chargé depuis le cache | Chargé à la construction du conteneur, donc avant d'accepter les requêtes |

Un mode hors ligne est documenté dans [Backend/Markdown/08-Installation.md](../Backend/Markdown/08-Installation.md#85-fonctionnement-hors-ligne).

## 1.13 Initialisation et exécution

Au démarrage, le backend construit le conteneur de dépendances, crée le schéma SQLite s'il n'existe pas, purge les jetons expirés et vérifie la disponibilité d'Ollama. Le frontend, quant à lui, ne contacte le backend qu'à partir de l'affichage de la page. La séquence détaillée figure dans [Workflow.md](Workflow.md#a-démarrage-de-lapplication).

## 1.14 Interactions entre composants

```mermaid
flowchart TB
    FE["Frontend"] -- "1. POST /auth/login" --> AUTH["auth"]
    FE -- "2. POST /sessions/{id}/documents" --> DOC["documents"]
    FE -- "3. POST /sessions/{id}/ask" --> ASK["ask"]
    DOC --> ING["Ingestion"]
    ASK --> RAG["RAG"]
    ING --> PDF["Parsing PDF, OCR"]
    ING --> EMB["bge-m3"]
    ING --> VEC["Qdrant"]
    ING --> META["SQLite"]
    RAG --> EMB
    RAG --> VEC
    RAG --> LLM["Ollama"]
    RAG --> META
```
