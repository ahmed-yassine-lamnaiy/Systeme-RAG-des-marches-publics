# 4. Authentification et sessions

Ce chapitre décrit deux notions distinctes qui portent le même nom dans l'API :

- la **session d'authentification**, représentée par un jeton d'accès (section 4.1 à 4.4) ;
- la **session de marché**, qui regroupe les documents d'un marché public (section 4.5).

## 4.1 Création des comptes (inscription)

Endpoint : `POST /auth/register` (public).

1. **Réception** du corps JSON `RegisterRequest` : `username` (regex `^[A-Za-z0-9._-]{3,32}$`) et `password` (8 à 128 caractères).
2. **Validation** par Pydantic. Une valeur invalide renvoie `422`.
3. **Contrôle de la politique** : si `AUTH_ALLOW_REGISTRATION=false`, `RegistrationDisabledError` est levée et la réponse est `403`.
4. **Normalisation** du nom : `strip()` puis `lower()` (`normalize_username()`). `Alice` et `alice` désignent le même compte.
5. **Hachage** du mot de passe avec Argon2id (`Argon2PasswordHasher.hash()`).
6. **Insertion** de la ligne `users`. Un doublon déclenche `UsernameTakenError`, converti en `409`.
7. **Réponse** `201 Created` avec `UserResponse` (`id`, `username`). Aucun jeton n'est émis : le client doit appeler `/auth/login`.

## 4.2 Connexion

Endpoint : `POST /auth/login` (public).

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as routes/auth.py
    participant A as AuthService
    participant U as SqliteUserRepository
    participant H as Argon2PasswordHasher
    participant T as SqliteAuthTokenRepository
    C->>R: POST /auth/login {username, password}
    R->>A: login(username, password)
    A->>A: normalize_username() puis _ensure_not_locked()
    alt 5 échecs ou plus dans les 15 dernières minutes
        A-->>R: TooManyLoginAttemptsError
        R-->>C: 429 Too Many Requests
    end
    A->>U: get_by_username(name)
    alt compte inconnu
        A->>H: verify(_dummy_hash, password)
        A->>A: _record_failure(name)
        A-->>R: InvalidCredentialsError
        R-->>C: 401 Identifiants invalides.
    else mot de passe faux
        A->>H: verify(password_hash, password) = False
        A->>A: _record_failure(name)
        A-->>R: InvalidCredentialsError
        R-->>C: 401 Identifiants invalides.
    else identifiants corrects
        A->>A: _clear_failures(name)
        opt hash obsolète
            A->>U: update_password_hash(user.id, rehash)
        end
        A->>T: purge_expired(now)
        A->>A: raw = secrets.token_urlsafe(32)
        A->>T: add(AuthToken(sha256(raw), user.id, now, now + TTL))
        A-->>R: IssuedToken(raw, expires_at, user)
        R-->>C: 200 TokenResponse (jeton brut, une seule fois)
    end
```

### Étapes détaillées

| Étape | Détail |
|---|---|
| Réception | `LoginRequest` : `username` 1 à 64 caractères, `password` 1 à 128 caractères. La validation est volontairement souple pour ne pas révéler la politique de création. |
| Anti brute-force | `_ensure_not_locked()` compte les échecs de la fenêtre glissante `AUTH_LOCKOUT_MINUTES` (15 par défaut). Au seuil `AUTH_MAX_FAILED_LOGINS` (5 par défaut), la requête est refusée **même si le mot de passe est correct**. |
| Recherche | `get_by_username()` sur le nom normalisé. |
| Vérification | Pour un compte inconnu, un hash factice est vérifié afin que le temps de réponse soit comparable. Le même message d'erreur est renvoyé dans les deux cas. |
| Rehash | Si `check_needs_rehash()` est vrai, le hash est recalculé avec les paramètres courants et enregistré. |
| Purge | Les jetons expirés sont supprimés (`purge_expired`). |
| Émission | `secrets.token_urlsafe(32)` produit un jeton brut d'environ 256 bits. Seul son SHA-256 est enregistré dans `auth_tokens`. |
| Réponse | `TokenResponse` : `access_token`, `token_type` (`bearer`), `expires_at` (UTC explicite, suffixe `Z`), `user`. |

> **Portée du compteur d'échecs.** Le compteur est en mémoire, par processus, et réinitialisé au redémarrage. Il n'est pas partagé entre plusieurs workers Uvicorn ; le script de lancement utilise un seul worker.

## 4.3 Utilisation et vérification du jeton

Toute route protégée attend l'en-tête :

```http
Authorization: Bearer <access_token>
```

Vérification (`get_current_user()` puis `AuthService.authenticate()`) :

1. Absence ou schéma différent de `Bearer` : `401` avec `WWW-Authenticate: Bearer`.
2. Calcul de `sha256(jeton)` et lecture de `auth_tokens`.
3. Jeton absent : `None`, donc `401`.
4. Jeton expiré (`expires_at <= now`) : la ligne est supprimée, puis `401`.
5. Jeton valide : retour de l'utilisateur propriétaire (`users.get()`).

Un jeton ne peut être utilisé que par son propriétaire. Il n'existe pas de jeton de rafraîchissement : à l'expiration, l'utilisateur doit se reconnecter. La durée est fixée par `AUTH_TOKEN_TTL_MINUTES` (480 minutes par défaut, soit 8 heures).

## 4.4 Cycle de vie d'un jeton d'accès

```mermaid
stateDiagram-v2
    [*] --> Emis : login() réussi
    Emis --> Actif : première requête authentifiée
    Actif --> Actif : requête authentifiée\n(expires_at > now)
    Actif --> Revoque : POST /auth/logout
    Actif --> Expire : expires_at atteint
    Expire --> Supprime : authenticate() ou purge_expired()
    Revoque --> [*]
    Supprime --> [*]
```

| Événement | Effet |
|---|---|
| Émission | Ligne créée avec `created_at`, `expires_at = now + TTL`. |
| Requête authentifiée | Vérification de `expires_at`. Aucune prolongation : la durée est fixe. |
| `POST /auth/logout` | Suppression de la ligne. Le jeton devient inutilisable immédiatement. L'opération est idempotente. |
| Expiration | Refus au prochain usage (`401`). La ligne est supprimée à ce moment. |
| Purge | `purge_expired_tokens()` au démarrage, et `purge_expired(now)` à chaque connexion réussie. |

### Logout

`POST /auth/logout` exige un jeton valide (`get_bearer_token` et `get_current_user`), puis révoque ce jeton. La réponse est `204 No Content`.

### Profil

`GET /auth/me` retourne `UserResponse` (`id`, `username`) pour le jeton fourni.

## 4.5 Cycle de vie d'une session de marché

Une session de marché (table `sessions`, collection `session_<id>`, dossier `data/raw/<id>/`) est créée et supprimée sur deux systèmes indépendants : SQLite et Qdrant. Il n'existe pas de transaction distribuée. La cohérence est assurée par une compensation à la création et par un ordre de suppression sûr.

### Création

Endpoint : `POST /sessions` (`SessionCreate` : `reference` non vide, `mode` `CLASSIC` ou `GUIDED`).

```mermaid
sequenceDiagram
    autonumber
    participant R as routes/sessions.py
    participant S as SessionService
    participant DB as SqliteSessionRepository
    participant Q as QdrantSessionVectorStore
    R->>S: create(user.id, reference, mode)
    S->>DB: create(Session) : INSERT sessions
    S->>Q: create_collection(session.id)
    alt succès
        S-->>R: Session
        R-->>R: 201 Created (SessionResponse)
    else échec Qdrant
        S->>DB: delete(session.id) : compensation
        S-->>R: exception
        R-->>R: 500 Échec de création de la session
    end
```

### Consultation et liste

- `GET /sessions` retourne uniquement les sessions de l'utilisateur (`list_by_user`), triées par date de création décroissante.
- `GET /sessions/{session_id}` passe par `get_session_or_404` : une session d'autrui donne `404`.

### Suppression

Endpoint : `DELETE /sessions/{session_id}` (`204`).

Ordre imposé par `SessionService.delete()` :

1. **Qdrant** : `delete_collection(session_id)`. Une erreur réelle est propagée et **SQLite n'est pas modifié** : la session reste intacte et la suppression peut être réessayée.
2. **Fichiers** : `delete_session(session_id)` supprime `data/raw/<session_id>/`.
3. **SQLite** : suppression de la ligne `sessions`. Les cascades suppriment documents, chunks et messages.

La route convertit toute erreur en `500 Échec de suppression de la session ... État conservé, réessayez.`

## 4.6 Isolation côté session

Chaque route qui porte un `session_id` obtient la session via `get_session_or_404`, qui vérifie l'appartenance à l'utilisateur courant (voir [3.2](03-Data-Model.md#32-isolation-des-données)). Le même contrôle s'applique à `documents`, `ask` et `messages`.

## 4.7 Journalisation et sécurité des jetons

- Le jeton brut n'apparaît ni en base, ni dans les logs. Les logs `auth_service` mentionnent uniquement le nom d'utilisateur normalisé.
- Le client doit conserver le jeton côté frontend (le frontend utilise `tokenStore.js`).
- Une fuite de la base ne permet pas de rejouer un jeton : seul son hash est stocké.
