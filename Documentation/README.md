# Documentation technique : Système RAG des marchés publics

Documentation officielle du système RAG (Retrieval-Augmented Generation) d'analyse des marchés publics au Maroc. Elle couvre le backend, le frontend et le fonctionnement intégré de l'ensemble.

## Structure de la documentation

```text
Documentation/
├── README.md                    Ce document : point d'entrée
├── Backend/                     Documentation du backend FastAPI
│   ├── README.md
│   ├── Markdown/                Chapitres 01 à 08
│   ├── PDF/documentation.pdf
│   └── LaTeX/                   Sources LaTeX
├── Frontend/                    Documentation du frontend React
│   ├── README.md
│   ├── Markdown/                Chapitres 01 à 07
│   ├── PDF/documentation.pdf
│   └── LaTeX/                   Sources LaTeX
└── System/                      Documentation du système complet
    ├── README.md
    ├── System-Architecture.md   Architecture globale
    ├── Workflow.md              Flux d'exécution
    ├── PDF/system-documentation.pdf
    └── LaTeX/                   Sources LaTeX
```

## Backend

Le backend est une API REST FastAPI qui gère l'authentification, les sessions, l'ingestion des PDF et les réponses RAG.

| Chapitre | Contenu |
|---|---|
| [README](Backend/README.md) | Vue d'ensemble, installation, compilation du PDF |
| [01 : Introduction](Backend/Markdown/01-Introduction.md) | Présentation, stack technologique, glossaire |
| [02 : Architecture](Backend/Markdown/02-Architecture.md) | Couches, injection de dépendances, démarrage |
| [03 : Modèle de données](Backend/Markdown/03-Data-Model.md) | SQLite, Qdrant, isolation, sécurité |
| [04 : Authentification](Backend/Markdown/04-Authentication.md) | Comptes, jetons, sessions de marché |
| [05 : Ingestion documentaire](Backend/Markdown/05-Document-Ingestion.md) | Extraction, OCR, chunking, embeddings, saga |
| [06 : Pipeline RAG](Backend/Markdown/06-RAG-Pipeline.md) | Recherche, prompt, LLM, réponse |
| [07 : API REST](Backend/Markdown/07-REST-API.md) | Endpoints, schémas, erreurs, exemples |
| [08 : Installation](Backend/Markdown/08-Installation.md) | Configuration, démarrage, maintenance, dépannage |
| [PDF](Backend/PDF/documentation.pdf) | Version PDF complète du backend |

## Frontend

Le frontend est une application React 18 construite avec Vite. Il offre l'authentification, la gestion des sessions, le téléversement des documents et l'espace de questions.

| Chapitre | Contenu |
|---|---|
| [README](Frontend/README.md) | Vue d'ensemble, installation, démarrage |
| [01 : Introduction](Frontend/Markdown/01-Introduction.md) | Rôle, fonctionnalités, technologies |
| [02 : Architecture](Frontend/Markdown/02-Architecture.md) | Fournisseurs, démarrage, moteur d'upload |
| [03 : Structure du projet](Frontend/Markdown/03-Project-Structure.md) | Arborescence, fichiers, configuration |
| [04 : Pages et composants](Frontend/Markdown/04-Pages-and-Components.md) | Vues, composants, interactions |
| [05 : État et données](Frontend/Markdown/05-State-and-Data-Management.md) | État, persistance, authentification |
| [06 : Intégration backend](Frontend/Markdown/06-Backend-Integration.md) | Endpoints, erreurs, séquences d'échanges |
| [07 : Installation](Frontend/Markdown/07-Installation.md) | Installation, développement, build |
| [PDF](Frontend/PDF/documentation.pdf) | Version PDF complète du frontend |

## Système

La documentation système décrit comment le frontend, le backend et les services locaux (SQLite, Qdrant, bge-m3, Ollama) fonctionnent ensemble.

| Document | Contenu |
|---|---|
| [README](System/README.md) | Vue d'ensemble, composants, ordre de démarrage |
| [Architecture système](System/System-Architecture.md) | Architecture globale, responsabilités, communication |
| [Flux de fonctionnement](System/Workflow.md) | Démarrage, authentification, ingestion, questions, sessions |
| [PDF](System/PDF/system-documentation.pdf) | Version PDF de la documentation système |

## Par où commencer

| Besoin | Document recommandé |
|---|---|
| Comprendre le système dans son ensemble | [Architecture système](System/System-Architecture.md) |
| Lancer rapidement l'application complète | [Lancer le projet complet](#lancer-le-projet-complet) |
| Installer en détail | [Backend : installation](Backend/Markdown/08-Installation.md) puis [Frontend : installation](Frontend/Markdown/07-Installation.md) |
| Consulter les endpoints de l'API | [Backend : API REST](Backend/Markdown/07-REST-API.md) |
| Comprendre le pipeline RAG | [Backend : pipeline RAG](Backend/Markdown/06-RAG-Pipeline.md) et [Flux de fonctionnement](System/Workflow.md) |
| Modifier l'interface | [Frontend : structure](Frontend/Markdown/03-Project-Structure.md) et [Frontend : composants](Frontend/Markdown/04-Pages-and-Components.md) |
| Connecter le frontend au backend | [Frontend : intégration backend](Frontend/Markdown/06-Backend-Integration.md) |

## Conventions

- Les documents sont rédigés en français. Les noms de code, les routes, les variables d'environnement et les commandes restent identiques à l'implémentation.
- Chaque version Markdown a une version PDF équivalente, générée à partir des sources LaTeX du même dossier.
- Les diagrammes Mermaid se rendent directement sur GitHub. Les PDF contiennent les mêmes diagrammes sous forme de figures TikZ.

## Lancer le projet complet

Ce guide démarre l'application entière en local, sans service distant. Les références détaillées restent [Backend : installation](Backend/Markdown/08-Installation.md) et [Frontend : installation](Frontend/Markdown/07-Installation.md).

| Ordre | Composant | Rôle | Adresse |
|---|---|---|---|
| 1 | Ollama | Exécute le LLM local `llama3.2:3b` | `http://localhost:11434` |
| 2 | Qdrant (Docker) | Base vectorielle | `http://localhost:6333` |
| 3 | Backend V3 (FastAPI) | API REST, ingestion, RAG | `http://127.0.0.1:8000` |
| 4 | Frontend V3 (React, Vite) | Interface utilisateur | `http://localhost:5173` |

Le projet ne fournit pas de script qui démarre tous les composants : trois terminaux sont nécessaires.

> **Statut des commandes.** La procédure Ubuntu reprend les commandes de la documentation et du script `Backend/scripts/run_offline.sh`. Les procédures Windows 11 et macOS ont été rédigées par inspection du code et de la configuration, sans exécution sur ces systèmes.

### Prérequis communs

| Logiciel | Rôle | Version | Téléchargement |
|---|---|---|---|
| Python | Exécution du backend | 3.10 ou supérieure (vérifié avec 3.10.12) | [python.org](https://www.python.org/downloads/) |
| Node.js et npm | Exécution du frontend | Node.js `^20.19.0` ou `>=22.12.0`, imposé par Vite 8. npm est fourni avec Node.js. | [nodejs.org](https://nodejs.org/) |
| Git | Récupération du dépôt | Aucune version imposée | [git-scm.com](https://git-scm.com/downloads) |
| Docker | Exécution de Qdrant | Docker Desktop (Windows, macOS) ou Docker Engine (Ubuntu) ; aucune version imposée | [docs.docker.com](https://docs.docker.com/get-started/get-docker/) |
| Ollama | Service du LLM local | Aucune version imposée | [ollama.com/download](https://ollama.com/download) |
| Modèle `llama3.2:3b` | Génération des réponses | Environ 2,0 Go sur disque | `ollama pull llama3.2:3b` |
| Tesseract OCR | OCR des PDF scannés, langues `fra` et `ara` | Aucune version imposée ; le binaire `tesseract` doit être dans le `PATH` | [tesseract-ocr.github.io](https://tesseract-ocr.github.io/tessdoc/Installation.html) |

Ressources : la documentation demande quelques gigaoctets d'espace disque et assez de mémoire vive pour le modèle d'embeddings `BAAI/bge-m3` et le LLM. Aucun chiffre précis n'est documenté.

**Première installation uniquement, avec accès à Internet :** installer les dépendances, télécharger `llama3.2:3b`, puis précharger `BAAI/bge-m3` avec `python scripts/offline_assets.py --prefetch`. Ces étapes figurent dans chaque procédure ci-dessous. Ensuite, le système fonctionne hors ligne.

Le fichier `Backend/.env` est fourni sans secret ; aucune clé d'API n'est nécessaire. Le fichier `Frontend/.env` contient `VITE_API_URL=http://localhost:8000`.

### Ubuntu

Installation initiale (une seule fois) :

```bash
sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara tesseract-ocr-eng

cd Backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python scripts/offline_assets.py --prefetch
deactivate

cd ../Frontend
npm ci
```

**Terminal 1 : Qdrant et Ollama** (depuis la racine du dépôt)

```bash
cd Backend
docker run -d --rm --name qdrant -p 6333:6333 -v "$PWD/data/qdrant:/qdrant/storage" qdrant/qdrant
ollama pull llama3.2:3b   # première fois uniquement
ollama serve              # inutile si Ollama tourne déjà comme service systemd
```

Les données de Qdrant sont conservées dans `Backend/data/qdrant/`. Si `ollama serve` signale que l'adresse est déjà utilisée, le service Ollama est déjà actif.

**Terminal 2 : Backend V3**

```bash
cd Backend
source .venv/bin/activate
bash scripts/run_offline.sh
```

Le script `run_offline.sh` fonctionne sous Ubuntu. Il se place lui-même dans `Backend/`, définit `HF_HUB_OFFLINE=1` et `TRANSFORMERS_OFFLINE=1`, puis lance `uvicorn app.main:app --host 127.0.0.1 --port 8000`. Il n'active pas l'environnement virtuel : il faut l'activer avant.

**Terminal 3 : Frontend V3**

```bash
cd Frontend
npm run dev
```

### Windows 11

`run_offline.sh` est un script Bash : il ne s'exécute pas dans PowerShell. L'équivalent consiste à définir les deux variables hors ligne dans la session, puis à lancer la même commande `uvicorn`. WSL n'est pas nécessaire.

Prérequis propres à Windows :

- Installer [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) et le démarrer avant Qdrant.
- Installer Tesseract (par exemple le paquet [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki)) avec les langues française et arabe, puis ajouter son dossier d'installation au `PATH`. Le backend appelle `tesseract` via `pytesseract` sans chemin configuré.
- L'application Ollama pour Windows démarre le service automatiquement.

Installation initiale (PowerShell, une seule fois) :

```powershell
cd Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts\offline_assets.py --prefetch
deactivate

cd ..\Frontend
npm ci
```

Si PowerShell refuse d'exécuter `Activate.ps1`, autoriser les scripts pour la session courante uniquement :

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**Terminal 1 : Qdrant et Ollama** (PowerShell, depuis la racine du dépôt)

```powershell
cd Backend
docker run -d --rm --name qdrant -p 6333:6333 -v "${PWD}\data\qdrant:/qdrant/storage" qdrant/qdrant
ollama pull llama3.2:3b   # première fois uniquement
ollama list               # doit afficher llama3.2:3b
```

**Terminal 2 : Backend V3** (PowerShell)

```powershell
cd Backend
.\.venv\Scripts\Activate.ps1
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Le backend doit être lancé depuis `Backend/` : les chemins `data/meta.db`, `data/raw/` et `.env` sont relatifs au répertoire courant.

**Terminal 3 : Frontend V3** (PowerShell)

```powershell
cd Frontend
npm run dev
```

### macOS

Prérequis propres à macOS :

- Installer [Docker Desktop pour Mac](https://docs.docker.com/desktop/setup/install/mac-install/) en choisissant la version Apple Silicon ou Intel selon le processeur, puis le démarrer.
- Installer [Ollama pour macOS](https://ollama.com/download). L'application démarre le service automatiquement. Sur Apple Silicon, Ollama utilise le GPU via Metal ; sur Intel, l'exécution est plus lente.
- Python, Node.js et Tesseract peuvent être installés avec [Homebrew](https://brew.sh/) : `brew install python node tesseract tesseract-lang`. Vérifier que la version de Node.js respecte `^20.19.0` ou `>=22.12.0`.

Installation initiale (Terminal, une seule fois) :

```bash
cd Backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python scripts/offline_assets.py --prefetch
deactivate

cd ../Frontend
npm ci
```

**Terminal 1 : Qdrant et Ollama**

```bash
cd Backend
docker run -d --rm --name qdrant -p 6333:6333 -v "$PWD/data/qdrant:/qdrant/storage" qdrant/qdrant
ollama pull llama3.2:3b   # première fois uniquement
ollama list               # doit afficher llama3.2:3b
```

**Terminal 2 : Backend V3**

```bash
cd Backend
source .venv/bin/activate
bash scripts/run_offline.sh
```

`run_offline.sh` n'utilise que des commandes POSIX (`set -euo pipefail`, `dirname`, `export`, `exec`) : il est compatible avec le Bash fourni par macOS.

**Terminal 3 : Frontend V3**

```bash
cd Frontend
npm run dev
```

### Vérification

| Élément | Commande ou adresse | Résultat attendu |
|---|---|---|
| Qdrant | `curl -s http://localhost:6333/collections` | Réponse JSON |
| Ollama et modèle | `ollama list` | `llama3.2:3b` présent |
| Backend | `curl -s http://127.0.0.1:8000/health` | `"status": "ok"` et `"llm_ready": true` |
| Documentation de l'API | `http://127.0.0.1:8000/docs` | Interface Swagger |
| Frontend | `http://localhost:5173` | Écran de connexion |
| Mode hors ligne (optionnel) | `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python scripts/offline_assets.py --check` depuis `Backend/` | Code de sortie `0` |

Sous PowerShell, `curl` est un alias de `Invoke-WebRequest` : utiliser `curl.exe` ou ouvrir l'URL dans un navigateur.

Premier test : ouvrir `http://localhost:5173`, créer un compte, créer une session, téléverser un PDF, puis poser une question sur son contenu.

### Arrêt de l'application

Arrêter les composants dans l'ordre inverse du démarrage :

| Composant | Arrêt | Données |
|---|---|---|
| Frontend | `Ctrl+C` dans le terminal 3 | Aucune donnée locale à préserver |
| Backend | `Ctrl+C` dans le terminal 2 | SQLite et les PDF restent dans `Backend/data/` |
| Qdrant | `docker stop qdrant` | Les vecteurs restent dans `Backend/data/qdrant/` |
| Ollama | `Ctrl+C` si lancé avec `ollama serve` ; sinon, quitter l'application Ollama si nécessaire | Le modèle reste installé |

Ne pas supprimer le dossier `Backend/data/` : il contient les comptes, les documents et les vecteurs.

### Dépannage courant

| Problème | Vérification | Solution |
|---|---|---|
| Ollama injoignable | `ollama list` | Lancer `ollama serve` ou l'application Ollama |
| Modèle absent (`llm_ready: false`) | `ollama list` | `ollama pull llama3.2:3b` |
| Qdrant inaccessible | `curl -s http://localhost:6333/collections` | Démarrer Docker, puis relancer le conteneur `qdrant` |
| Port 6333 ou 8000 déjà utilisé | `docker ps`, puis rechercher le processus qui occupe le port | Arrêter le conteneur ou le processus existant |
| `ModuleNotFoundError` au démarrage du backend | Environnement virtuel actif ? | Activer `.venv`, puis `pip install -r requirements.txt` |
| Échec de `npm run dev` ou `npm run build` | `node -v` | Installer Node.js `^20.19.0` ou `>=22.12.0` |
| Frontend : « Backend injoignable » | Backend démarré ? Valeur de `VITE_API_URL` | Démarrer le backend ; utiliser le port `5173`, seule origine autorisée par CORS avec `127.0.0.1:5173` |
| Erreur de chargement de `BAAI/bge-m3` en mode hors ligne | `offline_assets.py --check` | Relancer une fois `python scripts/offline_assets.py --prefetch` avec accès à Internet |
| Base de données vide après redémarrage | Répertoire de lancement | Lancer le backend depuis `Backend/` (`run_offline.sh` s'y place automatiquement) |

Pour les autres cas, voir la section Dépannage de [Backend : installation](Backend/Markdown/08-Installation.md) et [Frontend : installation](Frontend/Markdown/07-Installation.md).
