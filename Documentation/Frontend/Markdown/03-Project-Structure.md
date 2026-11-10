# 3. Structure du projet frontend

## 3.1 Arborescence

```text
Frontend/
├── index.html                  Page HTML unique, point de montage #root
├── package.json                Dépendances et scripts npm
├── package-lock.json           Versions figées des dépendances
├── vite.config.js              Configuration Vite (port 5173, proxy /api optionnel)
├── tailwind.config.js          Configuration Tailwind (contenu analysé, plugin typography)
├── postcss.config.js           Chaîne PostCSS (Tailwind, Autoprefixer)
├── .env                        Variable VITE_API_URL
└── src/
    ├── main.jsx                Point d'entrée React
    ├── App.jsx                 Garde d'authentification et racine de l'espace utilisateur
    ├── index.css               Directives Tailwind et règles de base
    ├── auth/
    │   ├── AuthProvider.jsx    Contexte d'authentification (status, user, login, register, logout)
    │   └── tokenStore.js       Lecture et écriture du jeton dans sessionStorage
    ├── components/
    │   ├── auth/               LoginPage.jsx, UserMenu.jsx
    │   ├── chat/               AnswerCard, ChatArea, CitationChip, LoadingAnimation,
    │   │                       MarkdownRenderer, MessageInput, QuestionCard, SuggestedQuestions
    │   ├── documents/          DocumentItem, DocumentsDrawer, UploadDropzone
    │   ├── layout/             Header.jsx
    │   ├── session/            ChatWorkspace.jsx
    │   ├── sidebar/            NewSessionModal, SearchBar, SessionList, Sidebar
    │   ├── ui/                 Modal, Skeleton, Spinner
    │   └── ThemeToggle.jsx
    ├── constants/
    │   └── guided.js           Phases, catégories, questions suggérées
    ├── context/
    │   └── ThemeContext.jsx    Préférence de thème et thème résolu
    ├── hooks/
    │   ├── useChat.js          Historique et envoi des questions d'une session
    │   ├── useDocuments.js     Liste et suppression des documents d'une session
    │   └── useSessions.js      Liste, création, sélection et suppression des sessions
    ├── services/
    │   └── api.js              Client axios, appels REST, normalisation, erreurs
    ├── upload/
    │   ├── UploadProvider.jsx  Contexte du moteur d'upload et sélecteur par session
    │   ├── uploadEngine.js     Classe UploadEngine (file, concurrence, annulation)
    │   └── uploadEngine.test.mjs  Tests exécutables avec node
    └── utils/
        └── cn.js               Fusion conditionnelle des classes CSS
```

## 3.2 Responsabilités des fichiers importants

| Fichier | Responsabilité |
|---|---|
| `src/main.jsx` | Monte `<App />` sous `React.StrictMode`, `ThemeProvider` puis `AuthProvider`. |
| `src/App.jsx` | Affiche le spinner, l'écran de connexion ou l'espace utilisateur. Contient `AuthenticatedApp`, `EmptyState` et `FullScreenSpinner`. |
| `src/services/api.js` | Seul module qui appelle `axios`. Expose une fonction par opération REST et traduit les erreurs en messages français. |
| `src/auth/tokenStore.js` | Seul module qui lit ou écrit le jeton. Le jeton est stocké dans `sessionStorage` sous la clé `rag.auth`. |
| `src/auth/AuthProvider.jsx` | Gère l'état d'authentification, la revalidation au rechargement, l'expiration et la déconnexion. |
| `src/upload/uploadEngine.js` | Gère la file d'attente, la validation locale, la concurrence et l'annulation des téléversements. |
| `src/upload/UploadProvider.jsx` | Crée une instance unique de `UploadEngine` par utilisateur et fournit le sélecteur `useSessionUploads`. |
| `src/hooks/useSessions.js` | Charge les sessions, crée et supprime une session, mémorise la session active. |
| `src/hooks/useDocuments.js` | Charge les documents d'une session et ajoute ou supprime un document. |
| `src/hooks/useChat.js` | Charge l'historique et envoie les questions. |
| `src/constants/guided.js` | Liste des phases (`PHASES`), catégories fréquentes (`COMMON_CATEGORIES`) et questions suggérées. |

## 3.3 Points d'entrée

| Point d'entrée | Rôle |
|---|---|
| `index.html` | Charge `src/main.jsx` et définit la langue `fr`. |
| `src/main.jsx` | Crée la racine React sur l'élément `#root`. |
| `src/App.jsx` | Racine fonctionnelle de l'application. |

## 3.4 Fichiers de configuration

| Fichier | Contenu utile |
|---|---|
| `.env` | `VITE_API_URL=http://localhost:8000`. Les variables préfixées `VITE_` sont exposées au code par Vite. |
| `vite.config.js` | Port `5173`, plugin React, proxy `/api` vers `http://localhost:8000` avec réécriture du préfixe. |
| `tailwind.config.js` | Analyse `./index.html` et `./src/**/*.{js,jsx}`, ajoute le plugin `@tailwindcss/typography`. |
| `postcss.config.js` | Chaîne de traitement CSS de Tailwind et d'Autoprefixer. |

> **Remarque sur le proxy.** Le proxy `/api` est configuré dans `vite.config.js`, mais `services/api.js` construit ses URL à partir de `VITE_API_URL` et non de `/api`. Le proxy n'est donc pas utilisé par le code actuel. Les requêtes partent directement vers le backend, qui autorise l'origine `http://localhost:5173`.

## 3.5 Fichiers non exécutés par l'application

| Fichier | Usage |
|---|---|
| `src/upload/uploadEngine.test.mjs` | Tests unitaires du moteur d'upload, lancés avec `node src/upload/uploadEngine.test.mjs`. |
