# 7. Documentation de l'API REST

## 7.1 Présentation générale

| Élément | Valeur |
|---|---|
| URL de base | `http://127.0.0.1:8000` (lancement par `scripts/run_offline.sh`) ou `http://localhost:8000` (le frontend utilise `VITE_API_URL`, défaut `http://localhost:8000`) |
| Préfixes des routes | `/auth`, `/sessions`, `/sessions/{session_id}/...`, `/health` |
| Format | JSON (`application/json`), sauf l'upload de document en `multipart/form-data` |
| Authentification | En-tête `Authorization: Bearer <access_token>` sur toutes les routes sauf `/auth/register`, `/auth/login` et `/health` |
| Dates | Datetimes sans suffixe (UTC naïf), sauf `expires_at` qui porte le suffixe `Z` |
| Documentation interactive | `GET /docs` (Swagger UI), `GET /openapi.json` (générés par FastAPI) |
| CORS | Origines autorisées : `http://localhost:5173` et `http://127.0.0.1:5173`, avec identifiants |

### Format des erreurs

Les erreurs métier renvoient :

```json
{ "detail": "Session introuvable: 3f6c2a1e-8b7d-4c1a-9e2f-5d4b3a2c1f00" }
```

Les erreurs de validation Pydantic renvoient `422` avec la structure standard de FastAPI (`detail` est une liste décrivant `loc`, `msg` et `type`). Les réponses `401` incluent l'en-tête `WWW-Authenticate: Bearer`.

### Identifiants d'exemple

Les identifiants et jetons dans les exemples ci-dessous sont fictifs.

## 7.2 Récapitulatif des endpoints

| # | Méthode | URL | Auth | Description | Succès |
|---|---|---|---|---|---|
| 1 | POST | `/auth/register` | Non | Création d'un compte | `201` |
| 2 | POST | `/auth/login` | Non | Émission d'un jeton | `200` |
| 3 | POST | `/auth/logout` | Oui | Révocation du jeton courant | `204` |
| 4 | GET | `/auth/me` | Oui | Profil de l'utilisateur courant | `200` |
| 5 | POST | `/sessions` | Oui | Création d'une session de marché | `201` |
| 6 | GET | `/sessions` | Oui | Liste des sessions de l'utilisateur | `200` |
| 7 | GET | `/sessions/{session_id}` | Oui | Détail d'une session | `200` |
| 8 | DELETE | `/sessions/{session_id}` | Oui | Suppression d'une session | `204` |
| 9 | POST | `/sessions/{session_id}/documents` | Oui | Téléversement et ingestion d'un PDF | `201` |
| 10 | GET | `/sessions/{session_id}/documents` | Oui | Liste des documents d'une session | `200` |
| 11 | DELETE | `/sessions/{session_id}/documents/{document_id}` | Oui | Suppression d'un document | `204` |
| 12 | POST | `/sessions/{session_id}/ask` | Oui | Question RAG sur une session | `200` |
| 13 | GET | `/sessions/{session_id}/messages` | Oui | Historique d'une session | `200` |
| 14 | GET | `/health` | Non | État du service et du LLM | `200` |

---

## 7.3 Documentation des endpoints

### 7.3.1 `POST /auth/register`

- **Description.** Crée un compte. Aucun jeton n'est émis.
- **Authentification.** Non.
- **Corps.** `RegisterRequest`

| Champ | Type | Contrainte |
|---|---|---|
| `username` | string | Obligatoire. Regex `^[A-Za-z0-9._-]{3,32}$`. Insensible à la casse. |
| `password` | string | Obligatoire. 8 à 128 caractères. |

```json
{ "username": "alice.benali", "password": "motdepasse-solide" }
```

- **Réponse `201`** : `UserResponse`

```json
{ "id": "7b1e4c2d-0f3a-4d8e-9a6b-2c5f1e9d8a71", "username": "alice.benali" }
```

- **Codes HTTP** : `201` créé ; `403` inscription désactivée (`AUTH_ALLOW_REGISTRATION=false`) ; `409` nom déjà utilisé ; `422` validation.

### 7.3.2 `POST /auth/login`

- **Description.** Vérifie les identifiants et émet un jeton d'accès.
- **Authentification.** Non.
- **Corps.** `LoginRequest` : `username` (1 à 64 caractères), `password` (1 à 128 caractères).

```json
{ "username": "alice.benali", "password": "motdepasse-solide" }
```

- **Réponse `200`** : `TokenResponse`

```json
{
  "access_token": "q7Yx1Lk9PzR2vT8mNcW3eH0sJdA5bF6gU4iO-kVtXyE",
  "token_type": "bearer",
  "expires_at": "2026-11-05T19:12:44.318204Z",
  "user": { "id": "7b1e4c2d-0f3a-4d8e-9a6b-2c5f1e9d8a71", "username": "alice.benali" }
}
```

- **Codes HTTP** : `200` ; `401` identifiants invalides (message identique pour un compte inconnu et un mot de passe faux) ; `429` trop de tentatives ; `422` validation.

### 7.3.3 `POST /auth/logout`

- **Description.** Révoque le jeton utilisé pour la requête.
- **Authentification.** Oui.
- **Corps.** Aucun.
- **Réponse `204`** : corps vide.
- **Codes HTTP** : `204` ; `401` jeton absent, invalide ou expiré.

### 7.3.4 `GET /auth/me`

- **Description.** Retourne le profil de l'utilisateur propriétaire du jeton.
- **Authentification.** Oui.
- **Réponse `200`** : `UserResponse`

```json
{ "id": "7b1e4c2d-0f3a-4d8e-9a6b-2c5f1e9d8a71", "username": "alice.benali" }
```

- **Codes HTTP** : `200` ; `401`.

### 7.3.5 `POST /sessions`

- **Description.** Crée une session de marché pour l'utilisateur courant. Crée la collection Qdrant de la session (avec compensation SQLite en cas d'échec).
- **Authentification.** Oui.
- **Corps.** `SessionCreate`

| Champ | Type | Contrainte |
|---|---|---|
| `reference` | string | Obligatoire, au moins 1 caractère |
| `mode` | string | `CLASSIC` (défaut) ou `GUIDED` |

```json
{ "reference": "AO-2026-0142 Travaux de voirie", "mode": "CLASSIC" }
```

- **Réponse `201`** : `SessionResponse`

```json
{
  "session_id": "3f6c2a1e-8b7d-4c1a-9e2f-5d4b3a2c1f00",
  "reference": "AO-2026-0142 Travaux de voirie",
  "mode": "CLASSIC",
  "created_at": "2026-11-05T10:12:44.318204",
  "updated_at": "2026-11-05T10:12:44.318204"
}
```

- **Codes HTTP** : `201` ; `401` ; `422` validation ; `500` échec de création Qdrant (« collection Qdrant indisponible ? »), la session SQLite a été supprimée.

### 7.3.6 `GET /sessions`

- **Description.** Liste les sessions de l'utilisateur, de la plus récente à la plus ancienne.
- **Authentification.** Oui.
- **Réponse `200`** : tableau de `SessionResponse`.
- **Codes HTTP** : `200` ; `401`.

### 7.3.7 `GET /sessions/{session_id}`

- **Description.** Retourne une session possédée par l'utilisateur.
- **Authentification.** Oui.
- **Paramètres de chemin.** `session_id` (UUID).
- **Réponse `200`** : `SessionResponse`.
- **Codes HTTP** : `200` ; `401` ; `404` session inexistante **ou** appartenant à un autre utilisateur.

### 7.3.8 `DELETE /sessions/{session_id}`

- **Description.** Supprime la session : collection Qdrant, dossier de fichiers, puis ligne SQLite (cascade sur documents, chunks et messages). Voir [4.5](04-Authentication.md#45-cycle-de-vie-dune-session-de-marché).
- **Authentification.** Oui.
- **Réponse `204`** : corps vide.
- **Codes HTTP** : `204` ; `401` ; `404` ; `500` échec Qdrant, session conservée et réessayable.

### 7.3.9 `POST /sessions/{session_id}/documents`

- **Description.** Téléverse un PDF et lance l'ingestion synchrone (extraction, OCR si nécessaire, chunking, embeddings, indexation). Voir [chapitre 5](05-Document-Ingestion.md).
- **Authentification.** Oui.
- **Corps.** `multipart/form-data`

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `file` | fichier | Oui | PDF. Le `Content-Type` doit être `application/pdf`. |
| `phase` | string | Non | Phase du marché, utilisée comme filtre (ex. `PREPARATION`) |
| `category` | string | Non | Catégorie du document, utilisée comme filtre (ex. `CPS`) |

- **Réponse `201`** : `DocumentUploadResponse`

```json
{
  "document_id": "c9a0d4f1-2e7b-4b3c-8d5e-6f1a2b3c4d5e",
  "session_id": "3f6c2a1e-8b7d-4c1a-9e2f-5d4b3a2c1f00",
  "statut": "indexe"
}
```

- **Codes HTTP** : `201` ; `400` type non PDF (« Seuls les PDF sont acceptés. ») ou fichier vide ; `401` ; `404` session ; `422` erreur de valeur levée par le traitement ; `500` échec du traitement (« Échec du traitement du document. »), ressources annulées par la Saga.

### 7.3.10 `GET /sessions/{session_id}/documents`

- **Description.** Liste les documents de la session.
- **Réponse `200`** : tableau de `DocumentSummary`

```json
[
  {
    "id": "c9a0d4f1-2e7b-4b3c-8d5e-6f1a2b3c4d5e",
    "nom_fichier": "cahier_des_charges.pdf",
    "statut": "indexe",
    "nb_pages": 34,
    "phase": "PREPARATION",
    "category": "CPS"
  }
]
```

- **Codes HTTP** : `200` ; `401` ; `404`.

### 7.3.11 `DELETE /sessions/{session_id}/documents/{document_id}`

- **Description.** Supprime un document : points Qdrant du document, dossier de fichier, puis ligne SQLite (cascade sur les chunks).
- **Réponse `204`** : corps vide.
- **Codes HTTP** : `204` ; `401` ; `404` session ou document introuvable dans cette session ; `500` échec Qdrant, document conservé.

### 7.3.12 `POST /sessions/{session_id}/ask`

- **Description.** Pose une question sur la session. Voir [chapitre 6](06-RAG-Pipeline.md).
- **Authentification.** Oui.
- **Corps.** `AskRequest`

| Champ | Type | Contrainte |
|---|---|---|
| `question` | string | Obligatoire, au moins 3 caractères |
| `phase` | string | Facultatif. Filtre sur le payload `phase`. |
| `category` | string | Facultatif. Filtre sur le payload `category`. |

```json
{ "question": "Quel est le montant de la caution provisoire ?", "phase": "PREPARATION", "category": "RC" }
```

- **Réponse `200`** : `AskResponse`

```json
{
  "reponse": "La caution provisoire est fixée à 20 000 DH [rc_reglement.pdf, p.3].",
  "est_repondu": true,
  "score_confiance": 0.641,
  "passages": [
    {
      "texte": "Caution provisoire : 20 000 DH (vingt mille dirhams).",
      "nom_fichier": "rc_reglement.pdf",
      "page": 3,
      "position": 11,
      "score": 0.663,
      "element_type": "KEY_VALUE",
      "phase": "PREPARATION",
      "category": "RC"
    }
  ]
}
```

Lorsque aucun passage n'est pertinent :

```json
{
  "reponse": "Je ne sais pas d'après les documents fournis.",
  "est_repondu": false,
  "score_confiance": 0.0,
  "passages": []
}
```

- **Codes HTTP** : `200` ; `401` ; `404` session ; `422` question de moins de 3 caractères ; `500` erreur inattendue ; `503` LLM local indisponible, délai dépassé ou réponse vide (le message indique la cause, par exemple `ollama pull`).

### 7.3.13 `GET /sessions/{session_id}/messages`

- **Description.** Historique complet de la session, dans l'ordre chronologique.
- **Réponse `200`** : tableau de `MessageResponse`

```json
[
  {
    "id": "0e5d9a7c-3b1f-4e2a-b8c6-7d9e0f1a2b3c",
    "role": "user",
    "content": "Quel est le montant de la caution provisoire ?",
    "created_at": "2026-11-05T10:20:01.112233"
  },
  {
    "id": "a4f8b2c1-6d3e-4f5a-9b7c-8e0d1f2a3b4c",
    "role": "assistant",
    "content": "La caution provisoire est fixée à 20 000 DH [rc_reglement.pdf, p.3].",
    "created_at": "2026-11-05T10:20:03.487610"
  }
]
```

- **Codes HTTP** : `200` ; `401` ; `404`.

### 7.3.14 `GET /health`

- **Description.** Vérifie l'état du service. Route publique, qui n'interroge pas Qdrant.
- **Réponse `200`** : `HealthResponse`

```json
{ "status": "ok", "model": "llama3.2:3b", "llm_provider": "ollama", "llm_ready": true }
```

- **Codes HTTP** : `200` (même si `llm_ready` vaut `false`).

---

## 7.4 Schémas de données (Pydantic)

| Schéma | Champs |
|---|---|
| `RegisterRequest` | `username`, `password` |
| `LoginRequest` | `username`, `password` |
| `UserResponse` | `id`, `username` |
| `TokenResponse` | `access_token`, `token_type`, `expires_at`, `user` |
| `SessionCreate` | `reference`, `mode` |
| `SessionResponse` | `session_id`, `reference`, `mode`, `created_at`, `updated_at` |
| `DocumentUploadResponse` | `document_id`, `session_id`, `statut` |
| `DocumentSummary` | `id`, `nom_fichier`, `statut`, `nb_pages`, `phase`, `category` |
| `AskRequest` | `question`, `phase`, `category` |
| `PassageResponse` | `texte`, `nom_fichier`, `page`, `position`, `score`, `element_type`, `phase`, `category` |
| `AskResponse` | `reponse`, `est_repondu`, `score_confiance`, `passages` |
| `MessageResponse` | `id`, `role`, `content`, `created_at` |
| `HealthResponse` | `status`, `model`, `llm_provider`, `llm_ready` |

---

## 7.5 Exemples d'utilisation avec curl

Les exemples supposent `BASE=http://127.0.0.1:8000`.

### Inscription

```bash
curl -s -X POST "$BASE/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice.benali","password":"motdepasse-solide"}'
```

### Connexion

```bash
TOKEN=$(curl -s -X POST "$BASE/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"alice.benali","password":"motdepasse-solide"}' \
  | python3 -c 'import sys, json; print(json.load(sys.stdin)["access_token"])')
```

### Consultation du profil

```bash
curl -s "$BASE/auth/me" -H "Authorization: Bearer $TOKEN"
```

### Création d'une session

```bash
SID=$(curl -s -X POST "$BASE/sessions" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"reference":"AO-2026-0142","mode":"CLASSIC"}' \
  | python3 -c 'import sys, json; print(json.load(sys.stdin)["session_id"])')
```

### Création (téléversement) d'un document

Le champ `type=application/pdf` est nécessaire, sinon la requête est refusée avec `400`.

```bash
curl -s -X POST "$BASE/sessions/$SID/documents" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@cahier_des_charges.pdf;type=application/pdf" \
  -F "phase=PREPARATION" \
  -F "category=CPS"
```

### Consultation des documents

```bash
curl -s "$BASE/sessions/$SID/documents" -H "Authorization: Bearer $TOKEN"
```

### Suppression d'un document

```bash
DOC_ID="c9a0d4f1-2e7b-4b3c-8d5e-6f1a2b3c4d5e"
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE \
  "$BASE/sessions/$SID/documents/$DOC_ID" -H "Authorization: Bearer $TOKEN"
```

### Interrogation du système RAG

```bash
curl -s -X POST "$BASE/sessions/$SID/ask" \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"question":"Quel est le montant de la caution provisoire ?"}'
```

### Historique

```bash
curl -s "$BASE/sessions/$SID/messages" -H "Authorization: Bearer $TOKEN"
```

### Déconnexion

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST "$BASE/auth/logout" \
  -H "Authorization: Bearer $TOKEN"
```

Après la déconnexion, toute requête avec ce jeton renvoie `401`.

### Suppression d'une session

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE "$BASE/sessions/$SID" \
  -H "Authorization: Bearer $TOKEN"
```

## 7.6 Conseils pour le client frontend

- Stocker le jeton et l'envoyer à chaque requête protégée. Le frontend utilise `Frontend/src/auth/tokenStore.js`.
- Traiter `401` comme une session expirée : effacer le jeton et rediriger vers la connexion.
- Traiter `503` de `/ask` comme une indisponibilité temporaire : l'utilisateur peut réessayer.
- Le délai côté client doit dépasser le temps de génération du LLM. Le frontend utilise 120 secondes.
- Les questions doivent contenir au moins 3 caractères.
