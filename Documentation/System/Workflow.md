# 2. Flux de fonctionnement de l'application

Ce chapitre décrit les flux réellement implémentés, de bout en bout, entre le frontend, le backend et les services locaux. Chaque flux renvoie aux chapitres détaillés du backend ou du frontend.

## A. Démarrage de l'application

### A.1 Frontend

1. Le serveur Vite (`npm run dev`) sert `index.html`, qui charge `src/main.jsx`.
2. `main.jsx` monte `ThemeProvider` (préférence de thème lue dans `localStorage`), puis `AuthProvider`.
3. `AuthProvider` lit le jeton dans `sessionStorage`. S'il n'existe pas, l'écran de connexion s'affiche. S'il existe, l'application appelle `GET /auth/me` avant d'afficher l'espace utilisateur.
4. Après connexion, `App` monte `UploadProvider`, puis `useSessions` charge la liste des sessions par `GET /sessions`.

### A.2 Backend

1. Uvicorn importe `app.main`. Le logging est configuré, `get_settings()` lit `.env` et crée les dossiers `data/`, `data/raw/`, `data/work/` et `data/qdrant/`.
2. L'application FastAPI est créée avec le gestionnaire `lifespan`, puis le middleware CORS et les routeurs sont montés.
3. Le `lifespan` construit le conteneur (`get_container()`). Cette étape ouvre le moteur SQLite (PRAGMA, création des tables), instancie l'analyseur PDF et le découpeur, charge le modèle bge-m3 et crée le client Qdrant.
4. Les jetons expirés sont purgés.
5. Le backend interroge Ollama (`GET /api/tags`). Si le modèle est installé, un préchauffage est lancé dans un thread séparé. Sinon, un avertissement est journalisé. L'absence d'Ollama ne bloque pas le démarrage.
6. Le backend accepte les requêtes. Qdrant n'est pas vérifié à ce stade.

```mermaid
sequenceDiagram
    autonumber
    participant V as Vite
    participant FE as Frontend
    participant U as Uvicorn
    participant BE as Backend lifespan
    participant DB as SQLite
    participant BGE as bge-m3
    participant OL as Ollama
    V->>FE: index.html puis main.jsx
    FE->>FE: ThemeProvider, AuthProvider, lecture de sessionStorage
    U->>BE: import app.main, création de l'application
    BE->>DB: build_engine : PRAGMA, create_all
    BE->>BGE: chargement du modèle (CPU)
    BE->>BE: client Qdrant créé (sans test de connexion)
    BE->>DB: purge des jetons expirés
    BE->>OL: GET /api/tags
    alt modèle présent
        BE->>OL: préchauffage dans un thread daemon
    else Ollama ou modèle absent
        BE->>BE: avertissement journalisé
    end
    BE-->>U: application prête
    FE->>BE: GET /auth/me si un jeton existe
```

### A.3 Vérification

| Vérification | Moyen |
|---|---|
| Backend opérationnel et LLM prêt | `GET /health` |
| Session active et jeton valide | `GET /auth/me` |

## B. Authentification de l'utilisateur

### B.1 Inscription

1. L'utilisateur saisit un nom (3 à 32 caractères : lettres, chiffres, `.`, `_`, `-`) et un mot de passe (8 à 128 caractères). Le frontend valide ces règles avant l'envoi.
2. `POST /auth/register` : le backend normalise le nom (`strip().lower()`), vérifie son unicité et hache le mot de passe avec Argon2id. La réponse est `201` avec `UserResponse`.
3. Le frontend enchaîne automatiquement sur la connexion.

### B.2 Connexion et émission du jeton

1. `POST /auth/login` avec `username` et `password`.
2. Le backend vérifie le mot de passe. En cas d'échec, le message est identique pour un compte inconnu et pour un mot de passe erroné. Après 5 échecs dans une fenêtre glissante (valeur par défaut), le compte est verrouillé pendant 15 minutes et la réponse est `429`.
3. Le backend génère un jeton aléatoire de 32 octets, en stocke uniquement le SHA-256 dans `auth_tokens`, et renvoie le jeton en clair une seule fois, avec `expires_at` (480 minutes par défaut).
4. Le frontend stocke `{ token, expiresAt, user }` dans `sessionStorage`.

```mermaid
sequenceDiagram
    autonumber
    participant U as Utilisateur
    participant FE as Frontend
    participant BE as Backend
    participant DB as SQLite
    U->>FE: nom et mot de passe
    FE->>BE: POST /auth/login
    BE->>DB: lecture de users, vérification Argon2id
    alt identifiants valides
        BE->>DB: INSERT auth_tokens (sha256 du jeton)
        BE-->>FE: 200 { access_token, expires_at, user }
        FE->>FE: sessionStorage rag.auth
        FE-->>U: espace utilisateur
    else identifiants invalides
        BE-->>FE: 401 (message générique)
        FE-->>U: message d'erreur
    end
```

### B.3 Requêtes authentifiées

Chaque requête vers une route protégée porte l'en-tête `Authorization: Bearer <jeton>`. Le backend calcule le SHA-256 du jeton, recherche la ligne correspondante, vérifie son expiration et retrouve l'utilisateur. Un jeton expiré est supprimé. Une absence de jeton ou un jeton inconnu produit une réponse `401`. Le frontend traite cette réponse par une déconnexion locale.

### B.4 Déconnexion

1. L'utilisateur clique sur le bouton de déconnexion du menu utilisateur.
2. Le frontend envoie `POST /auth/logout`. Le backend supprime la ligne du jeton et répond `204`.
3. Le frontend purge `sessionStorage`, annule les téléversements en cours et revient à l'écran de connexion. Cette purge a lieu même si l'appel échoue.

## C. Ingestion d'un document

```mermaid
flowchart TD
    A["Utilisateur choisit un ou plusieurs PDF"] --> B{"Validation locale<br/>PDF, taille, doublon"}
    B -- "rejet" --> B1["Message d'erreur dans la file"]
    B -- "accepté" --> C["UploadEngine : file, au plus 2 envois"]
    C --> D["POST /sessions/{id}/documents<br/>multipart : file, phase, category"]
    D --> E{"Backend : Content-Type application/pdf<br/>et fichier non vide"}
    E -- "non" --> E1["400 renvoyé au frontend"]
    E -- "oui" --> F["Enregistrement : SHA-256, fichier disque, nombre de pages, statut recu"]
    F --> G["Statut en_traitement"]
    G --> H["Extraction : texte, tableaux, OCR"]
    H --> I["Découpage en chunks typés"]
    I --> J["Embeddings bge-m3, 1024 dimensions"]
    J --> K["Upsert dans la collection session_id de Qdrant"]
    K --> L["INSERT des chunks dans SQLite"]
    L --> M["Statut indexe"]
    M --> N["201 : document_id, session_id, statut"]
    N --> O["Frontend : libellé Indexé, ajout à la liste"]
    F -. "échec" .-> S["Saga : suppression Qdrant, fichiers, ligne documents"]
    H -. "échec" .-> S
    J -. "échec" .-> S
    K -. "échec" .-> S
    S --> R["Erreur renvoyée : 422 ou 500"]
    R --> T["Frontend : statut error, bouton Réessayer"]
```

### Étapes détaillées

1. **Sélection.** En mode `CLASSIC`, les fichiers sont envoyés dès la sélection. En mode `GUIDED`, l'utilisateur choisit d'abord la phase et la catégorie de chaque fichier.
2. **Validation locale.** Le moteur refuse les fichiers qui ne sont pas des PDF, les fichiers vides, les fichiers de plus de 50 Mo et les doublons déjà en cours dans la session.
3. **Envoi.** Le moteur envoie au plus deux fichiers simultanément. La progression est affichée pendant l'envoi.
4. **Traitement backend.** Le backend exécute l'ingestion de manière synchrone. Le détail des douze étapes figure dans [Backend/Markdown/05-Document-Ingestion.md](../Backend/Markdown/05-Document-Ingestion.md).
5. **Compensation.** En cas d'erreur, la saga supprime les points Qdrant, le dossier du document et la ligne `documents`. Le document n'apparaît donc pas dans la liste.
6. **Réponse.** Le frontend ajoute le document à la liste sans nouvel appel, puis affiche « Indexé ».

## D. Question et réponse (RAG)

```mermaid
sequenceDiagram
    autonumber
    participant U as Utilisateur
    participant FE as Frontend
    participant API as Route ask
    participant AQ as AnswerQuestionUseCase
    participant EM as bge-m3
    participant QD as Qdrant session_id
    participant LLM as Ollama
    participant DB as SQLite
    U->>FE: saisie d'une question, au moins 3 caractères
    FE->>FE: question ajoutée au fil, saisie bloquée
    FE->>API: POST /sessions/{id}/ask { question, phase?, category? }
    API->>API: jeton valide et session appartenant à l'utilisateur
    API->>AQ: execute(session_id, question, phase, category)
    AQ->>DB: INSERT messages (role user)
    AQ->>EM: embed_query(question)
    AQ->>QD: query_points, top_k 5, filtres phase et category
    QD-->>AQ: passages avec score cosinus
    AQ->>AQ: conserver les passages dont le score est au moins 0.37
    alt aucun passage retenu
        AQ->>DB: INSERT messages (role assistant, refus)
        AQ-->>API: est_repondu false
    else passages retenus
        AQ->>LLM: generate(SYSTEM_PROMPT, prompt utilisateur)
        LLM->>LLM: POST /api/chat, stream false
        LLM-->>AQ: texte de la réponse
        AQ->>DB: INSERT messages (role assistant)
        AQ-->>API: reponse, passages, score_confiance
    end
    API-->>FE: 200 AskResponse
    FE-->>U: Markdown et pastilles de sources, ou message de refus
```

### Étapes détaillées

| # | Étape | Résultat |
|---|---|---|
| 1 | Validation | `question` d'au moins 3 caractères. Les filtres `phase` et `category` sont optionnels. |
| 2 | Autorisation | La session doit appartenir à l'utilisateur, sinon `404`. |
| 3 | Trace | La question est enregistrée avant la recherche. |
| 4 | Recherche | Les 5 passages les plus proches sont recherchés dans la collection de la session seule. |
| 5 | Seuil | Seuls les passages au score d'au moins 0.37 sont conservés. |
| 6 | Refus | Sans passage retenu, le LLM n'est pas appelé. La réponse est « Je ne sais pas d'après les documents fournis. » |
| 7 | Génération | Le LLM répond uniquement à partir du contexte. Un délai dépassé ou un LLM indisponible produit une erreur `503`. |
| 8 | Réponse | `reponse`, `est_repondu`, `score_confiance` (moyenne des scores retenus) et `passages`. |

Les détails figurent dans [Backend/Markdown/06-RAG-Pipeline.md](../Backend/Markdown/06-RAG-Pipeline.md).

## E. Gestion des sessions et des conversations

### E.1 Création d'une session

```mermaid
flowchart LR
    A["POST /sessions<br/>reference, mode"] --> B["INSERT sessions dans SQLite"]
    B --> C{"Collection Qdrant session_id créée ?"}
    C -- "oui" --> D["201 SessionResponse"]
    C -- "non" --> E["Compensation : DELETE de la session SQLite"]
    E --> F["Erreur renvoyée"]
```

Le frontend ajoute la session à la liste et la sélectionne. La référence doit être non vide.

### E.2 Liste et sélection

- `GET /sessions` ne renvoie que les sessions de l'utilisateur authentifié.
- Le frontend mémorise l'identifiant de la session active par utilisateur (`rag.activeSessionId.<userId>`).
- Au chargement, si l'identifiant mémorisé n'existe plus, il est ignoré.

### E.3 Historique

`GET /sessions/{id}/messages` renvoie les messages dans l'ordre chronologique : `role` (`user` ou `assistant`), `content` et `created_at`. Les passages et les scores ne sont pas enregistrés : ils ne sont visibles que dans la réponse reçue en direct.

### E.4 Suppression d'une session

```mermaid
flowchart LR
    A["DELETE /sessions/{id}"] --> B["Suppression de la collection Qdrant"]
    B --> C["Suppression de data/raw/session_id/"]
    C --> D["DELETE sessions dans SQLite"]
    D --> E["Cascade : documents, chunks, messages"]
    E --> F["204 No Content"]
```

Côté frontend, les téléversements de la session sont annulés avant l'appel. Si la session supprimée était active, la première session restante devient active.

### E.5 Isolation

Chaque ressource est vérifiée à deux niveaux : la route valide la propriété de la session, puis le dépôt filtre à nouveau sur `session_id`. Une recherche vectorielle n'interroge que la collection de la session demandée. Les détails figurent dans [Backend/Markdown/03-Data-Model.md](../Backend/Markdown/03-Data-Model.md).
