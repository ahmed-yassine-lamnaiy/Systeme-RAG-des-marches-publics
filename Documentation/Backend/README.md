# Documentation du backend

Documentation technique du backend **Backend V3** du système RAG d'analyse des marchés publics au Maroc. Le backend est une API REST FastAPI qui gère les comptes utilisateurs, les sessions (un marché public chacune), l'ingestion des documents PDF et l'interrogation documentaire par RAG (Retrieval-Augmented Generation) avec un LLM local servi par Ollama.

## Responsabilités principales

- Authentification par jeton opaque, avec hachage Argon2id des mots de passe.
- Isolation stricte des données par utilisateur et par session.
- Ingestion des PDF : extraction du texte et des tableaux, OCR si nécessaire, découpage, embeddings et indexation.
- Réponse sourcée aux questions, à partir des seuls passages retrouvés dans la session.
- Historique des questions et réponses de chaque session.

## Technologies

| Domaine | Technologie |
|---|---|
| API | FastAPI, Uvicorn, Pydantic |
| Base relationnelle | SQLite via SQLAlchemy 2.0 |
| Base vectorielle | Qdrant (`qdrant-client`), une collection par session |
| Embeddings | BAAI/bge-m3 (1024 dimensions), local |
| LLM | Ollama, modèle `llama3.2:3b` |
| Extraction PDF | PyMuPDF, Tesseract (OCR) |
| Sécurité | argon2-cffi, SHA-256 pour les jetons |

## Architecture en bref

Le code est organisé en couches : `api/` (routes), `application/` (cas d'usage), `domain/` (entités et ports), `infrastructure/` (adapters). Le conteneur `container.py` assemble les composants au démarrage. Le détail figure dans [02-Architecture.md](Markdown/02-Architecture.md).

## Documentation Markdown

| Chapitre | Contenu |
|---|---|
| [01-Introduction.md](Markdown/01-Introduction.md) | Présentation, objectifs, stack technologique, glossaire |
| [02-Architecture.md](Markdown/02-Architecture.md) | Couches, injection de dépendances, démarrage, lifespan |
| [03-Data-Model.md](Markdown/03-Data-Model.md) | Tables SQLite, collections Qdrant, isolation, sécurité |
| [04-Authentication.md](Markdown/04-Authentication.md) | Inscription, connexion, jetons, sessions de marché |
| [05-Document-Ingestion.md](Markdown/05-Document-Ingestion.md) | Ingestion PDF, OCR, tableaux, chunking, embeddings, saga |
| [06-RAG-Pipeline.md](Markdown/06-RAG-Pipeline.md) | Recherche sémantique, prompt, appel du LLM, réponse |
| [07-REST-API.md](Markdown/07-REST-API.md) | Endpoints, schémas, codes d'erreur, exemples curl |
| [08-Installation.md](Markdown/08-Installation.md) | Installation, configuration, démarrage, maintenance, dépannage |

## Documentation PDF

La version PDF est générée à partir des sources LaTeX : [PDF/documentation.pdf](PDF/documentation.pdf).

## Installation et démarrage

Le guide complet se trouve dans [08-Installation.md](Markdown/08-Installation.md). Résumé :

```bash
cd Backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.2:3b
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Qdrant et Ollama doivent être lancés avant le backend (voir [08-Installation.md](Markdown/08-Installation.md#84-démarrage-du-système)). L'API est alors disponible sur `http://localhost:8000`, et la documentation interactive générée par FastAPI sur `http://localhost:8000/docs`.

## Compilation du PDF

Les sources se trouvent dans [LaTeX/](LaTeX/) (`main.tex`, `preamble.tex`, `chapters/`, `figures/`). Les chapitres et les figures sont générés à partir des fichiers Markdown par `Frontend/LaTeX/md2latex.py` : ne pas les modifier à la main. Le moteur utilisé est `pdflatex`.

```bash
cd Backend/LaTeX
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
cp main.pdf ../PDF/documentation.pdf
```

Les deux passes `pdflatex` résolvent le sommaire, les listes de figures et de tableaux, et les références croisées. Paquets requis : TeX Live avec `babel` (option `french`), `tikz`, `longtable`, `tabularx`, `booktabs`, `listings`, `titlesec`, `fancyhdr`, `hyperref`, `underscore` et `microtype`.

## Liens connexes

- [Documentation générale](../README.md)
- [Documentation du frontend](../Frontend/README.md)
- [Documentation du système](../System/README.md)
