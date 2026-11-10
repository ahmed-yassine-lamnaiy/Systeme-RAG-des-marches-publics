# Documentation du système

Documentation technique de l'ensemble du système RAG pour les marchés publics au Maroc. Elle explique comment le frontend, le backend et les services locaux (SQLite, Qdrant, bge-m3, Ollama) travaillent ensemble. Pour le détail de chaque partie, consulter la documentation du [backend](../Backend/README.md) et celle du [frontend](../Frontend/README.md).

## Objectifs du système

- Permettre à un utilisateur authentifié d'organiser ses marchés publics en sessions isolées.
- Indexer les pièces PDF de chaque marché, y compris les documents scannés (OCR) et les tableaux.
- Répondre aux questions en langage naturel, uniquement à partir des documents du marché, avec citation des sources.
- Fonctionner entièrement en local, sans service de génération distant.

## Composants principaux

| Composant | Technologie | Rôle |
|---|---|---|
| Frontend | React 18, Vite 8 | Interface utilisateur |
| Backend | FastAPI, SQLAlchemy | API REST, authentification, ingestion, RAG |
| SQLite | Fichier `data/meta.db` | Comptes, jetons, sessions, documents, chunks, messages |
| Qdrant | Base vectorielle locale | Un vecteur par chunk, une collection par session |
| bge-m3 | Modèle d'embeddings, 1024 dimensions | Vectorisation des chunks et des questions |
| Ollama | Service local, modèle `llama3.2:3b` | Génération des réponses |

## Architecture globale

L'architecture détaillée et les responsabilités de chaque composant figurent dans [System-Architecture.md](System-Architecture.md). Les flux d'exécution (démarrage, authentification, ingestion, questions, gestion des sessions) figurent dans [Workflow.md](Workflow.md).

## Documentation

| Document | Contenu |
|---|---|
| [System-Architecture.md](System-Architecture.md) | Architecture globale, responsabilités, communication, services |
| [Workflow.md](Workflow.md) | Démarrage, authentification, ingestion, questions, sessions |
| [Backend](../Backend/README.md) | Documentation du backend |
| [Frontend](../Frontend/README.md) | Documentation du frontend |

## Documentation PDF

La version PDF de la documentation système est générée à partir des sources LaTeX : [PDF/system-documentation.pdf](PDF/system-documentation.pdf).

## Démarrage complet

Ordre recommandé :

1. Démarrer Qdrant sur `http://localhost:6333`.
2. Démarrer Ollama (`ollama serve`) et vérifier que le modèle `llama3.2:3b` est installé.
3. Démarrer le backend sur `http://localhost:8000` (voir [Backend/README.md](../Backend/README.md)).
4. Démarrer le frontend sur `http://localhost:5173` (voir [Frontend/README.md](../Frontend/README.md)).

La disponibilité du backend et du LLM peut être vérifiée par `GET /health`.
