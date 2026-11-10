# 6. Intégration avec le backend

## 6.1 Configuration du client HTTP

Le client est défini dans `src/services/api.js` :

```js
const baseURL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
export const api = axios.create({ baseURL, timeout: 120000 });
```

| Paramètre | Valeur | Remarque |
|---|---|---|
| `baseURL` | `VITE_API_URL` ou `http://localhost:8000` | Lue au moment de la compilation par Vite |
| `timeout` (par défaut) | 120 000 ms | Appliqué à toutes les requêtes sauf `ask` |
| `timeout` (`ask`) | 300 000 ms | La génération locale sur CPU est longue |

### Intercepteur de requête

Le jeton est relu depuis `tokenStore` à chaque requête. Si un jeton existe, l'en-tête `Authorization: Bearer <jeton>` est ajouté. Le module ne conserve jamais le jeton en cache.

### Intercepteur de réponse

Une réponse HTTP 401 déclenche le gestionnaire `onUnauthorized`, sauf si :

- la requête concerne `/auth/login` ou `/auth/register` ;
- le jeton envoyé ne correspond plus au jeton courant.

L'erreur est ensuite propagée à l'appelant.

## 6.2 Endpoints utilisés

| Fonction (`api.js`) | Méthode et route | Appelée par | Corps envoyé | Réponse utilisée |
|---|---|---|---|---|
| `register` | `POST /auth/register` | `AuthProvider.register` | `{ username, password }` | `UserResponse` |
| `login` | `POST /auth/login` | `AuthProvider.login` | `{ username, password }` | `access_token`, `expires_at`, `user` |
| `logout` | `POST /auth/logout` | `AuthProvider.logout` | Aucun | Ignorée (erreurs avalées) |
| `getMe` | `GET /auth/me` | `AuthProvider` au rechargement | Aucun | `UserResponse` |
| `createSession` | `POST /sessions` | `useSessions.create` | `{ reference, mode }` | `SessionResponse` |
| `listSessions` | `GET /sessions` | `useSessions.refresh` | Aucun | Liste de `SessionResponse` |
| `getSession` | `GET /sessions/{id}` | Aucun composant | Aucun | Non utilisée |
| `deleteSession` | `DELETE /sessions/{id}` | `useSessions.remove` | Aucun | 204 |
| `listDocuments` | `GET /sessions/{id}/documents` | `useDocuments.refresh` | Aucun | Liste de `DocumentSummary` |
| `uploadDocument` | `POST /sessions/{id}/documents` | `UploadEngine` | `multipart/form-data` : `file`, `phase?`, `category?` | `DocumentUploadResponse` |
| `deleteDocument` | `DELETE /sessions/{id}/documents/{documentId}` | `useDocuments.remove` | Aucun | 204 |
| `askQuestion` | `POST /sessions/{id}/ask` | `useChat.ask` | `{ question, phase?, category? }` | `AskResponse` |
| `getMessages` | `GET /sessions/{id}/messages` | `useChat` au chargement | Aucun | Liste de `MessageResponse` |
| `healthCheck` | `GET /health` | Aucun composant | Aucun | Non utilisée |

Les champs `phase` et `category` sont envoyés uniquement en mode `GUIDED` et seulement s'ils sont renseignés.

## 6.3 Normalisation des réponses

| Champ backend | Propriété frontend |
|---|---|
| `session_id` | `id` |
| `created_at`, `updated_at` | `createdAt`, `updatedAt` |
| `nom_fichier` | `filename` (documents) ou `fichier` (passages) |
| `nb_pages` | `nbPages` |
| `est_repondu` | `estRepondu` |
| `score_confiance` | `scoreConfiance` |
| `element_type` | `elementType` |
| `document_id` (upload) | `documentId` |
| `access_token`, `expires_at` | `token`, `expiresAt` |

## 6.4 Gestion des erreurs

Toute erreur axios passe par la fonction `toMessage()`, qui choisit le message à afficher dans cet ordre :

1. Requête annulée (`AbortController`) : « Upload annulé. »
2. Champ `detail` renvoyé par le backend, s'il est une chaîne non vide : ce texte est affiché tel quel.
3. Délai dépassé (`ECONNABORTED`) : « Délai dépassé — la réponse a mis trop de temps. Réessayez. »
4. Erreur réseau (`Network Error`) : « Backend injoignable (serveur arrêté ou CORS non activé ?). »
5. Repli par code HTTP :

| Code | Message affiché |
|---|---|
| 400 | Requête invalide. |
| 401 | Connexion expirée — reconnectez-vous. |
| 403 | Action non autorisée. |
| 404 | Ressource introuvable (session ou document supprimé ?). |
| 409 | Conflit : cette ressource existe déjà. |
| 413 | Fichier trop volumineux pour le serveur. |
| 415 | Type de fichier non supporté (PDF attendu). |
| 422 | Données invalides (vérifiez le fichier ou les champs). |
| 429 | Trop de tentatives — réessayez dans quelques minutes. |
| 500 | Erreur interne du serveur. Réessayez plus tard. |
| 503 | Le modèle local (Ollama) est indisponible. Vérifiez qu'il est lancé. |
| autre | Une erreur inattendue est survenue. |

`call()` relance ensuite une `Error` portant ce message. Les composants n'ont donc à afficher que `error.message`.

## 6.5 États de chargement

| Opération | Indicateur affiché |
|---|---|
| Vérification du jeton au rechargement | `FullScreenSpinner` |
| Liste des sessions | Squelettes dans la barre latérale |
| Historique de la session | Squelettes dans `ChatArea` |
| Question en cours | `LoadingAnimation` ; saisie et envoi désactivés |
| Liste des documents | Squelettes dans le tiroir |
| Téléversement | Pourcentage réel dans la file (`onUploadProgress`) |
| Connexion ou création de compte | Spinner sur le bouton, champs de mot de passe vidés en cas d'erreur |
| Création de session | Spinner dans la modale |

## 6.6 Téléversement

### Envoi

`uploadDocument(sessionId, file, meta, { onProgress, signal })` construit un `FormData` avec le champ `file` et, si renseignés, `phase` et `category`. Le `signal` de l'`AbortController` permet l'annulation. `onUploadProgress` transmet le pourcentage réel au moteur.

### Séquence

```mermaid
sequenceDiagram
    participant U as UploadDropzone
    participant E as UploadEngine
    participant A as api.js
    participant BE as Backend
    participant D as useDocuments
    U->>E: enqueue([{ file, phase, category }], { sessionId, mode })
    E->>E: validation PDF, taille, doublon
    E->>E: file d'attente, au plus 2 envois simultanés
    E->>A: uploadDocument(sessionId, file, meta, { signal, onProgress })
    A->>BE: POST /sessions/{id}/documents (multipart)
    loop pendant l'envoi
        BE-->>A: progression
        A-->>E: onProgress(0..100)
        E-->>U: pourcentage affiché
    end
    BE-->>A: 201 { document_id, session_id, statut }
    A-->>E: { documentId, statut }
    E-->>U: statut = success, libellé Indexé
    E->>D: événement indexé (addLocal)
```

Le backend traite le document de façon synchrone : la réponse `201` n'arrive qu'après l'indexation. Le libellé « Indexé » est donc affiché une fois la réponse reçue.

### Annulation et relance

| Action | Effet |
|---|---|
| Annuler un envoi en cours | `AbortController.abort()`, statut `cancelled` |
| Annuler un fichier en attente | Retrait de la file, statut `cancelled` |
| Réessayer | Remise en file uniquement pour les statuts `error` et `cancelled` |
| Supprimer une session | `cancelSession` annule et purge tous ses téléversements |
| Déconnexion | `cancelAll` annule et purge tous les téléversements |

## 6.7 Questions et réponses

### Séquence

```mermaid
sequenceDiagram
    participant MI as MessageInput
    participant C as useChat
    participant A as api.js
    participant BE as Backend
    participant AC as AnswerCard
    MI->>C: ask(question, { phase?, category? })
    C->>C: ajout immédiat de la question au fil
    C->>A: askQuestion(sessionId, question, meta)
    A->>BE: POST /sessions/{id}/ask (timeout 300 s)
    BE-->>A: 200 { reponse, est_repondu, score_confiance, passages }
    A-->>C: { reponse, estRepondu, scoreConfiance, passages }
    C->>AC: message assistant avec passages
    AC->>AC: Markdown + pastilles de sources, ou message de refus
```

### Format de la réponse

| Champ | Type | Usage frontend |
|---|---|---|
| `reponse` | Chaîne | Contenu Markdown du message |
| `est_repondu` | Booléen | `false` : affichage du message de refus |
| `score_confiance` | Nombre | Transmis dans le message, non affiché |
| `passages[]` | Liste | Pastilles `fichier · p.page`, info-bulle avec type et score |

## 6.8 Authentification

| Étape | Requête | Stockage côté client |
|---|---|---|
| Connexion | `POST /auth/login` | Jeton, date d'expiration et utilisateur dans `sessionStorage` |
| Rechargement | `GET /auth/me` avec le jeton stocké | Mise à jour de l'utilisateur |
| Déconnexion | `POST /auth/logout` (erreurs ignorées) | Suppression de `rag.auth`, quelle que soit la réponse |

La déconnexion locale a toujours lieu, même si le backend est injoignable. Le jeton expiré n'est donc jamais conservé.

## 6.9 Points de vigilance pour l'intégration

- Le backend doit être démarré et accepter l'origine du frontend, sinon le navigateur bloque les requêtes et le message « Backend injoignable » apparaît.
- Le frontend n'envoie jamais de `user_id` : l'identité est déduite du jeton côté backend.
- Les messages rechargés depuis l'historique ne contiennent pas les passages. Les sources ne sont donc visibles que pour les réponses reçues pendant la session courante.
- `getSession` et `healthCheck` sont exportées par `api.js` mais ne sont appelées par aucun composant.
