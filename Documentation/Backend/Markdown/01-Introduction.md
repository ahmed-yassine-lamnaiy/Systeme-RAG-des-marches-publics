# 1. Présentation générale du backend

## 1.1 Présentation du système

Le backend implémente l'API d'un système RAG (Retrieval-Augmented Generation) dédié à l'analyse des marchés publics au Maroc. Un utilisateur authentifié crée des **sessions** (une session représente un marché public), y téléverse les documents PDF du marché (cahier des charges, règlement de consultation, pièces administratives, etc.), puis pose des questions en langage naturel.

Chaque réponse est construite uniquement à partir des passages retrouvés dans les documents de la session. Elle cite sa source au format `[fichier, p.X]`. Lorsque le contexte ne contient pas l'information demandée, le système répond exactement :

> Je ne sais pas d'après les documents fournis.

Le backend ne génère jamais de réponse sans passage pertinent : si aucun passage n'atteint le seuil de similarité, le LLM n'est pas appelé.

## 1.2 Objectif fonctionnel

Le backend permet de :

- créer et gérer des comptes utilisateurs, avec authentification par jeton ;
- isoler strictement les données de chaque utilisateur et de chaque session ;
- ingérer des documents PDF natifs ou scannés, avec extraction du texte, des tableaux et OCR si nécessaire ;
- interroger le contenu d'une session et obtenir une réponse sourcée ;
- consulter l'historique des questions et réponses de chaque session.

## 1.3 Rôle du backend dans l'application

Le backend est le seul point d'accès aux données. Le frontend (React + Vite, dossier `Frontend/`) n'accède ni à la base SQLite, ni à Qdrant, ni à Ollama : il consomme exclusivement l'API REST.

```mermaid
flowchart LR
    FE["Frontend React / Vite<br/>http://localhost:5173"] -- "HTTP JSON<br/>Authorization: Bearer" --> API
    subgraph BE ["Backend FastAPI — http://localhost:8000"]
        API["app.main:app<br/>routeurs /auth, /sessions, /health"]
    end
    API --> SQLITE[("SQLite<br/>data/meta.db")]
    API --> FILES[("Fichiers PDF<br/>data/raw/")]
    API --> QDRANT[("Qdrant<br/>localhost:6333")]
    API --> OLLAMA["Ollama<br/>localhost:11434<br/>llama3.2:3b"]
    API --> BGE["Modèle BAAI/bge-m3<br/>chargé en local"]
```

Le frontend indique l'URL de base du backend par la variable `VITE_API_URL` (valeur par défaut `http://localhost:8000`). Le backend n'autorise les requêtes navigateur que depuis `http://localhost:5173` et `http://127.0.0.1:5173` (CORS, voir [main.py](../../../Backend/app/main.py)).

## 1.4 Stack technologique

| Technologie | Contrainte / version | Rôle dans le backend |
|---|---|---|
| Python | 3.10 ou supérieur | Langage principal. Le code utilise la syntaxe `X \| None` évaluée à l'exécution, donc 3.10 minimum. |
| FastAPI | `>=0.111` | Définition des routes, injection de dépendances (`Depends`), gestion du cycle de vie (`lifespan`). |
| Uvicorn | `uvicorn[standard]>=0.30` | Serveur ASGI qui exécute l'application. |
| Pydantic / pydantic-settings | `>=2.7` / `>=2.3` | Schémas de requêtes et réponses (`api/schemas.py`) et lecture de la configuration depuis `.env` (`config.py`). |
| SQLAlchemy | `>=2.0` | ORM et accès à SQLite (modèles dans `infrastructure/db/models.py`). |
| SQLite | Bibliothèque standard | Base relationnelle `data/meta.db` : utilisateurs, jetons, sessions, documents, chunks, messages. |
| Qdrant (`qdrant-client`) | `>=1.10` | Base vectorielle. Une collection par session, interrogée avec `query_points`. |
| BAAI/bge-m3 | Modèle local, 1024 dimensions | Génération des embeddings denses des chunks et des questions. |
| llama-index-core | `>=0.11` | Fournit `SentenceSplitter` pour le découpage des paragraphes. |
| llama-index-embeddings-huggingface | `>=0.3` | Enveloppe le modèle bge-m3 (`HuggingFaceEmbedding`). |
| Ollama | Service local | Exécute le LLM via son API REST. |
| llama3.2:3b | Modèle Ollama | Modèle de génération, configuré par `OLLAMA_MODEL`. |
| PyMuPDF (`fitz`) | `>=1.24` | Lecture des PDF : texte avec coordonnées, tableaux natifs, images, nombre de pages. |
| Tesseract / pytesseract | `>=0.3.10` (binaire Tesseract requis) | OCR des pages scannées et des zones image. |
| Pillow, NumPy | `>=10.3` ; NumPy transitif | Prétraitement des images avant OCR (binarisation, redressement, détection de traits). |
| httpx | `>=0.27` | Client HTTP vers l'API Ollama. |
| tenacity | `>=8.3` | Nouvelle tentative sur erreur de connexion vers Ollama. |
| argon2-cffi | `>=23.1` | Hachage Argon2id des mots de passe. |
| hashlib (bibliothèque standard) | — | SHA-256 des jetons d'accès et empreinte SHA-256 des fichiers. |
| pytest | `>=8.0` | Tests automatisés. |

> **Note.** `requirements.txt` déclare aussi `FlagEmbedding` et `llama-index-vector-stores-qdrant`. Aucun module du dossier `app/` ne les importe : ces dépendances ne sont pas utilisées par le code actuel. La recherche est uniquement dense et réalisée directement via le client Qdrant.

## 1.5 Fonctionnalités principales

| Domaine | Fonctionnalité | Endpoints principaux |
|---|---|---|
| Comptes | Inscription, connexion, déconnexion, profil | `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me` |
| Sessions | Création, liste, consultation, suppression | `/sessions`, `/sessions/{session_id}` |
| Documents | Téléversement PDF, liste, suppression | `/sessions/{session_id}/documents` |
| RAG | Question sur une session, réponse sourcée | `/sessions/{session_id}/ask` |
| Historique | Consultation des messages d'une session | `/sessions/{session_id}/messages` |
| Supervision | État de santé et disponibilité du LLM | `/health` |

## 1.6 Notions clés

| Terme | Signification dans le code |
|---|---|
| Utilisateur (`User`) | Compte authentifié. Son mot de passe n'est jamais stocké en clair. |
| Jeton d'accès | Chaîne opaque envoyée dans `Authorization: Bearer`. Seul son SHA-256 est stocké. |
| Session (`Session`) | Un marché public. Elle appartient à un seul utilisateur et possède sa propre collection Qdrant. |
| Mode de session | `CLASSIC` (par défaut) ou `GUIDED`. Le mode est enregistré ; le filtrage par phase et catégorie est disponible pour les deux modes via les champs `phase` et `category`. |
| Document (`Document`) | Un PDF téléversé dans une session, avec son statut d'ingestion. |
| Chunk (`Chunk`) | Fragment de texte d'un document, indexé dans Qdrant. |
| Passage (`Passage`) | Chunk retourné par une recherche, avec son score de similarité. |
| Message (`Message`) | Question ou réponse conservée dans l'historique d'une session. |

Ce document décrit le fonctionnement du backend actuel. Il ne présente pas l'historique des versions précédentes.

---

## 1.7 Glossaire

| Terme | Définition dans ce backend |
|---|---|
| **Adapter** | Implémentation concrète d'un port, située dans `app/infrastructure/` (par exemple `SqliteUserRepository`, `OllamaLLM`). |
| **Argon2id** | Fonction de hachage de mots de passe résistante aux attaques matérielles. Utilisée via `argon2-cffi` pour stocker les mots de passe. |
| **Authorization Bearer** | Schéma HTTP où le client envoie `Authorization: Bearer <jeton>`. |
| **Batch d'embeddings** | Lot de textes vectorisés en un seul appel. La taille est fixée à 32. |
| **bge-m3** | Modèle d'embeddings `BAAI/bge-m3`, qui produit des vecteurs de 1024 dimensions. |
| **Chunk** | Fragment de texte d'un document (paragraphe découpé, tableau ou bloc clé-valeur), indexé dans Qdrant. |
| **Chevauchement (overlap)** | Partie commune entre deux chunks consécutifs d'un paragraphe (`CHUNK_OVERLAP`). |
| **Clean Architecture** | Organisation en couches où le domaine ne dépend d'aucune technologie externe. |
| **Collection Qdrant** | Ensemble de points vectoriels. Ici, une collection par session, nommée `session_<session_id>`. |
| **Compensation** | Annulation des effets d'une étape lorsqu'une étape ultérieure échoue. Utilisée à la création de session et dans la Saga d'ingestion. |
| **Composition root** | Endroit où les dépendances sont instanciées et câblées. Ici, `Container` dans `container.py`. |
| **Cascade** | Suppression automatique des lignes liées par une clé étrangère (`ON DELETE CASCADE`). |
| **Cosinus (similarité)** | Mesure de proximité entre deux vecteurs, entre -1 et 1. Un score proche de 1 indique des textes proches. |
| **Document** | PDF téléversé dans une session, avec son statut d'ingestion (`recu`, `en_traitement`, `indexe`). |
| **Embedding** | Représentation vectorielle d'un texte, produite par bge-m3. |
| **Fail-closed** | Principe selon lequel une route sans contrôle explicite est refusée par défaut. Ici, les routeurs protégés exigent un jeton. |
| **Fournisseur (provider)** | Fonction `get_*()` de `container.py` utilisée par `Depends` pour obtenir un composant. |
| **Guided (mode)** | Valeur `GUIDED` de `SessionMode`. Le mode est enregistré ; le filtrage par phase et catégorie est disponible via les champs `phase` et `category`. |
| **Hash SHA-256 (jeton)** | Empreinte stockée à la place du jeton d'accès, pour qu'une fuite de base ne permette pas de rejouer les jetons. |
| **Jeton d'accès (access token)** | Chaîne opaque de 43 caractères environ, générée par `secrets.token_urlsafe(32)`, valide pendant `AUTH_TOKEN_TTL_MINUTES`. |
| **Lifespan** | Gestionnaire FastAPI exécuté au démarrage et à l'arrêt de l'application. Ici, il construit le `Container` et purge les jetons expirés. |
| **LLM** | Large Language Model : modèle de langage génératif. Ici, `llama3.2:3b` exécuté par Ollama. |
| **Message** | Question (`role=user`) ou réponse (`role=assistant`) enregistrée dans l'historique d'une session. |
| **Ollama** | Serveur local qui exécute des LLM et expose une API REST (`/api/chat`, `/api/tags`). |
| **OCR** | Reconnaissance optique de caractères. Ici, Tesseract via pytesseract, pour les pages scannées. |
| **Passage** | Chunk retourné par une recherche vectorielle, accompagné de son score de similarité. |
| **Payload** | Métadonnées associées à un point Qdrant (texte, page, nom de fichier, phase, catégorie). |
| **Port** | Interface définie dans le domaine (`typing.Protocol`) que l'application utilise sans connaître l'implémentation. |
| **PRAGMA** | Commande SQLite de configuration (`foreign_keys`, `journal_mode`, `busy_timeout`). |
| **Propriété (ownership)** | Lien entre une ressource et l'utilisateur qui la possède (`sessions.user_id`). |
| **Qdrant** | Base de données vectorielle, utilisée pour la recherche de similarité. |
| **RAG** | Retrieval-Augmented Generation : génération de réponses à partir de passages récupérés dans une base documentaire. |
| **RESTRICT** | Contrainte de clé étrangère qui interdit la suppression du parent tant que des enfants existent. |
| **Saga** | Séquence d'étapes locales, chacune ayant une compensation. Ici, l'ingestion d'un document. |
| **Score de confiance** | Moyenne des scores des passages retenus, arrondie à 3 décimales (`score_confiance`). |
| **Seuil de similarité** | Score minimal (`SCORE_THRESHOLD`, 0,37) pour qu'un passage soit utilisé. |
| **Session (marché)** | Entité `Session` : un marché public, possédé par un utilisateur, avec sa collection Qdrant et ses documents. |
| **Session (authentification)** | Terme courant désignant ici un jeton d'accès. Distinct de la session de marché. |
| **Session SQLAlchemy** | Objet qui ouvre une transaction sur la base. Chaque méthode de dépôt en ouvre une courte. |
| **Table (type d'élément)** | Élément `TABLE` : bloc tabulaire extrait d'un PDF, converti en Markdown. |
| **Top-k** | Nombre maximal de passages retournés par une recherche (`TOP_K`, 5). |
| **Upsert** | Insertion d'un point, ou remplacement s'il existe déjà avec le même identifiant. |
| **WAL** | Write-Ahead Logging, mode de journalisation SQLite qui autorise des lectures concurrentes pendant une écriture. |
