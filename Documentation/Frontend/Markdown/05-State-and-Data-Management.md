# 5. Gestion de l'état et des données

## 5.1 Approche générale

Le frontend n'utilise pas de bibliothèque de gestion d'état globale. L'état est réparti selon sa portée :

| Portée | Mécanisme | Exemples |
|---|---|---|
| Globale à l'application | Contextes React (`ThemeContext`, `AuthProvider`) | Thème, utilisateur connecté, statut d'authentification |
| Globale à l'espace utilisateur | Contexte `UploadProvider` et classe `UploadEngine` | File des téléversements |
| Par domaine | Hooks personnalisés | Sessions (`useSessions`), documents (`useDocuments`), conversation (`useChat`) |
| Locale à un composant | `useState` | Brouillon de question, filtres de phase et de catégorie, ouverture du tiroir, formulaires |
| Persistée dans le navigateur | `sessionStorage` et `localStorage` | Jeton, thème, identifiant de la session active |

La source de vérité des données métier reste le backend. Le frontend recharge les listes depuis l'API, à l'ouverture d'une session ou du tiroir des documents, et après certaines opérations.

## 5.2 Flux de données

```mermaid
flowchart LR
    C["Composant"] -- "appel d'action" --> H["Hook ou AuthProvider"]
    H -- "fonction de services/api.js" --> A["axios + intercepteurs"]
    A -- "HTTP JSON" --> BE["Backend"]
    BE -- "snake_case" --> N["normalisation<br/>services/api.js"]
    N -- "objets camelCase" --> H
    H -- "setState" --> C
```

Les réponses du backend utilisent des clés en `snake_case` (`session_id`, `nom_fichier`, `est_repondu`). Le module `services/api.js` les convertit en objets JavaScript en `camelCase` (`id`, `filename`, `estRepondu`). Les composants ne manipulent jamais les réponses brutes.

## 5.3 Authentification

### Machine d'états

```mermaid
stateDiagram-v2
    [*] --> checking : jeton présent dans sessionStorage
    [*] --> anonymous : aucun jeton valide
    checking --> authenticated : GET /auth/me réussi
    checking --> anonymous : erreur ou jeton rejeté
    anonymous --> authenticated : login ou register réussi
    authenticated --> anonymous : logout
    authenticated --> anonymous : 401 reçu du backend
    authenticated --> anonymous : échéance du jeton atteinte
```

### Stockage du jeton

| Élément | Valeur |
|---|---|
| Emplacement | `sessionStorage`, clé `rag.auth` |
| Contenu | `{ token, expiresAt, user: { id, username } }` |
| Durée de vie navigateur | Conservé au rechargement de la page, effacé à la fermeture de l'onglet |
| Accès | Uniquement via `auth/tokenStore.js` (`loadAuth`, `saveAuth`, `clearAuth`, `getToken`) |
| Lecture par les composants | Aucune. Les composants utilisent `useAuth()`. |

`loadAuth()` supprime et ignore tout état illisible ou expiré. Au rechargement, `AuthProvider` revalide le jeton par `GET /auth/me` avant d'afficher l'espace utilisateur (approche fail-closed).

### Expiration et révocation

- `AuthProvider` programme un `setTimeout` qui déclenche la déconnexion locale à l'instant `expiresAt`, même sans requête en cours.
- Toute réponse HTTP 401 sur une requête portant le jeton courant appelle le gestionnaire enregistré par `AuthProvider` (`setUnauthorizedHandler`). Un toast « Connexion expirée » est alors affiché, une seule fois.
- Les réponses 401 provenant des formulaires `/auth/login` et `/auth/register` ne déclenchent pas cette déconnexion.
- Une requête tardive envoyée avec un jeton d'un compte précédent ne peut pas déconnecter le compte actuel.

## 5.4 Sessions et session active

`useSessions(userId)` gère la liste des sessions de l'utilisateur :

| Opération | Comportement |
|---|---|
| Chargement au montage | `GET /sessions`. Si l'identifiant de session active mémorisé n'existe plus, il est effacé. |
| Création | `POST /sessions`, puis la session devient active. Une référence vide est refusée localement. |
| Suppression | `DELETE /sessions/{id}`. Si la session supprimée était active, la première session restante devient active. |
| Sélection | Mise à jour de l'état et de `localStorage`. |

Clés `localStorage` utilisées :

| Clé | Contenu | Portée |
|---|---|---|
| `rag.activeSessionId.<userId>` | Identifiant de la session active | Un par utilisateur |
| `rag.theme` | `light`, `dark` ou `system` | Poste de travail |
| `rag.activeSessionId` | Ancienne clé globale | Supprimée au premier montage de `useSessions` |

Seuls l'identifiant de session active et le thème sont persistés localement. Ni les messages ni les documents ne sont conservés dans le navigateur.

## 5.5 Documents

`useDocuments(sessionId)` charge la liste des documents de la session par `GET /sessions/{id}/documents`. Elle est rechargée :

- à l'ouverture du tiroir des documents ;
- au changement de session (le composant `ChatWorkspace` est remonté par clé).

Lorsqu'un téléversement réussit, le moteur d'upload émet un événement `indexé`. `useDocuments.addLocal` ajoute alors le document à la liste, sans nouvel appel réseau. L'ajout est dédupliqué par identifiant.

## 5.6 Conversation

`useChat(sessionId)` gère le fil de messages :

| Étape | Action |
|---|---|
| Ouverture de la session | `GET /sessions/{id}/messages` alimente le fil. Ces messages ont `fromHistory: true` et n'ont ni passages ni score. |
| Envoi d'une question | La question est ajoutée immédiatement au fil, puis `POST /sessions/{id}/ask` est appelé. |
| Réponse | Le message assistant reçoit `content`, `passages`, `answered` et `confidence`. |
| Erreur | Un toast est affiché, et un message d'erreur est ajouté au fil. |

Pendant une requête `ask`, l'envoi d'une nouvelle question est bloqué (`isLoading`). La réponse est complète : il n'existe pas de flux progressif.

## 5.7 Formulaires et validation

| Formulaire | Champs | Validation locale | Retour en cas d'erreur |
|---|---|---|---|
| `LoginPage` | Nom d'utilisateur, mot de passe, confirmation | Voir [4.2](04-Pages-and-Components.md#règles-de-validation-de-loginpage) | Message sous le formulaire (`role="alert"`) |
| `NewSessionModal` | Référence, mode | Référence obligatoire après `trim()` | Bouton désactivé, toast d'erreur |
| `MessageInput` | Question | Au moins 3 caractères après `trim()`, pas d'envoi pendant une réponse | Bouton désactivé |
| `UploadDropzone` | Fichiers, phase, catégorie | Voir la validation du moteur ci-dessous | Toast et statut par fichier |

### Validation du moteur d'upload

Chaque fichier est validé avant tout appel réseau :

| Contrôle | Règle | Message |
|---|---|---|
| Format | Type `application/pdf` ou extension `.pdf` | « Format non supporté (PDF uniquement). » |
| Taille vide | `size > 0` | « Fichier vide. » |
| Taille maximale | `MAX_FILE_SIZE_MB = 50` | « Fichier trop volumineux (max 50 Mo). » |
| Doublon actif | Même session, même nom, même taille et même date de modification, statut `queued` ou `uploading` | « Déjà en cours dans cette session. » |

La valeur `MAX_FILE_SIZE_MB` est une constante du frontend. Elle n'est pas lue depuis le backend, qui ne définit pas de limite dans le code de ce dépôt.

## 5.8 Persistance

| Donnée | Lieu | Durée |
|---|---|---|
| Jeton et utilisateur | `sessionStorage` (`rag.auth`) | Onglet courant |
| Identifiant de session active | `localStorage` (`rag.activeSessionId.<userId>`) | Persistant |
| Thème | `localStorage` (`rag.theme`) | Persistant |
| Sessions, documents, messages | Mémoire React uniquement | Rechargés depuis le backend |
| File des téléversements | Mémoire (`UploadEngine`) | Supprimée à la déconnexion |
