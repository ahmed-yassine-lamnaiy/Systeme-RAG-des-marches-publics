# 2. Architecture du frontend

## 2.1 Vue d'ensemble

Le frontend suit une organisation en couches simples, sans routeur ni gestionnaire d'état global. Chaque couche a une responsabilité unique :

| Couche | Emplacement | Responsabilité |
|---|---|---|
| Point d'entrée | `src/main.jsx` | Monte l'application et enveloppe l'arbre dans les fournisseurs globaux |
| Fournisseurs globaux | `context/ThemeContext.jsx`, `auth/AuthProvider.jsx` | Thème, état d'authentification |
| Garde d'authentification et racine | `src/App.jsx` | Choisit entre écran de chargement, écran de connexion et espace utilisateur |
| Moteur d'upload | `upload/uploadEngine.js`, `upload/UploadProvider.jsx` | File d'attente des téléversements, indépendante du cycle de rendu React |
| Hooks métier | `hooks/useSessions.js`, `hooks/useDocuments.js`, `hooks/useChat.js` | Logique de données d'un domaine (sessions, documents, conversation) |
| Services | `services/api.js` | Client HTTP unique, normalisation des réponses, messages d'erreur en français |
| Composants | `components/` | Présentation et interactions utilisateur |
| Persistance locale | `auth/tokenStore.js` | Accès unique au jeton (`sessionStorage`) |

## 2.2 Arbre des fournisseurs et des composants

```mermaid
flowchart TB
    M["main.jsx<br/>React.StrictMode"] --> TP["ThemeProvider"]
    TP --> AP["AuthProvider"]
    AP --> APP["App<br/>garde d'authentification"]
    APP -- "status = checking" --> SP["FullScreenSpinner"]
    APP -- "status = anonymous" --> LP["LoginPage"]
    APP -- "status = authenticated" --> UP["UploadProvider<br/>key = user.id"]
    UP --> AA["AuthenticatedApp"]
    AA --> SB["Sidebar<br/>sessions, recherche, UserMenu"]
    AA -- "aucune session active" --> ES["EmptyState"]
    AA -- "session active" --> CW["ChatWorkspace<br/>key = session.id"]
    CW --> HD["Header"]
    CW --> CA["ChatArea"]
    CW --> MI["MessageInput"]
    CW --> DD["DocumentsDrawer"]
    DD --> UD["UploadDropzone"]
    DD --> DI["DocumentItem"]
```

## 2.3 Séquence de démarrage

Au chargement de la page, le frontend vérifie d'abord le jeton stocké, avant d'afficher quoi que ce soit de protégé :

```mermaid
sequenceDiagram
    participant B as Navigateur
    participant M as main.jsx
    participant AP as AuthProvider
    participant TS as tokenStore
    participant API as services/api.js
    participant BE as Backend
    B->>M: chargement de index.html
    M->>AP: rendu des fournisseurs
    AP->>TS: loadAuth() (sessionStorage rag.auth)
    alt aucun jeton valide
        AP-->>B: status = anonymous, LoginPage
    else jeton présent
        AP-->>B: status = checking, FullScreenSpinner
        AP->>API: getMe()
        API->>BE: GET /auth/me (Bearer)
        alt 200 OK
            BE-->>API: UserResponse
            AP-->>B: status = authenticated, espace utilisateur
        else erreur ou 401
            AP->>TS: clearAuth()
            AP-->>B: status = anonymous, LoginPage
        end
    end
```

## 2.4 Routage et navigation

Le frontend ne contient pas de routeur. La « navigation » repose sur l'état React :

| Condition | Vue affichée | Composant |
|---|---|---|
| `status === "checking"` | Spinner plein écran | `FullScreenSpinner` (dans `App.jsx`) |
| `status === "anonymous"` | Connexion ou création de compte | `LoginPage` |
| `status === "authenticated"`, aucune session active | Message d'accueil | `EmptyState` (dans `App.jsx`) |
| `status === "authenticated"`, session active | Espace de conversation | `ChatWorkspace` |

La session active est mémorisée par utilisateur dans `localStorage` (clé `rag.activeSessionId.<userId>`), ce qui permet de la restaurer après un rechargement de page. Le chapitre [5](05-State-and-Data-Management.md) détaille ce mécanisme.

## 2.5 Isolation par clés React

Deux clés React garantissent qu'aucun état ne survit à un changement de contexte :

| Élément | Clé | Effet |
|---|---|---|
| `UploadProvider` | `user.id` | Un changement d'utilisateur démonte le moteur d'upload. `cancelAll()` annule et purge tous les téléversements. |
| `ChatWorkspace` | `session.id` | Un changement de session réinitialise les hooks `useDocuments`, `useChat` et l'état local (brouillon, filtres, tiroir). |

## 2.6 Architecture du moteur d'upload

Le moteur d'upload est une classe impérative (`UploadEngine`). Sa file d'attente est la source de vérité opérationnelle ; l'interface s'y abonne par `useSyncExternalStore`.

```mermaid
flowchart LR
    UI["UploadDropzone"] -- "enqueue(entries)" --> ENG["UploadEngine<br/>_byId, _queue, _controllers"]
    ENG -- "validation PDF, taille, doublon" --> ENG
    ENG -- "drain : au plus 2 envois" --> UPL["uploadDocument()<br/>POST /sessions/{id}/documents"]
    UPL -- "onProgress 0..100" --> ENG
    ENG -- "snapshot immuable" --> UI
    ENG -- "subscribeIndexed" --> HOOK["useDocuments.addLocal"]
```

Le moteur capture le `sessionId` au moment de l'ajout. Un téléversement reste donc rattaché à la session d'origine, même si l'utilisateur change de session pendant l'envoi.

## 2.7 Styles et thème

- Les styles sont écrits en classes utilitaires Tailwind CSS. Le fichier `src/index.css` ne contient que les directives `@tailwind` et quelques règles de base (police, fond, texte).
- Le mode sombre est piloté par la classe `dark` ajoutée à l'élément `<html>` par `ThemeContext`.
- Les classes `prose` (plugin `@tailwindcss/typography`) mettent en forme les réponses Markdown, en clair comme en sombre (`dark:prose-invert`).
- Les composants utilisent la fonction `cn()` (`utils/cn.js`), qui s'appuie sur `clsx`, pour composer les classes conditionnelles.
