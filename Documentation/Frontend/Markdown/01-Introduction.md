# 1. Présentation générale du frontend

## 1.1 Présentation

Le frontend est une application web monopage (SPA) développée avec React 18 et construite par Vite. Elle constitue l'interface utilisateur de l'assistant RAG dédié aux marchés publics au Maroc. Son code se situe dans le dossier `Frontend/`, et son point d'entrée est `src/main.jsx`.

L'utilisateur s'authentifie, crée des **sessions** (une session représente un marché public), téléverse les documents PDF de ce marché, puis pose des questions en langage naturel. Les réponses sont affichées au format Markdown, accompagnées des sources citées.

## 1.2 Rôle dans le système

Le frontend est la seule interface utilisateur de l'application. Il ne communique jamais directement avec SQLite, Qdrant ou Ollama : toutes les opérations passent par l'API REST du backend, en JSON, avec un jeton d'authentification transmis dans l'en-tête `Authorization: Bearer`.

```mermaid
flowchart LR
    U["Utilisateur<br/>navigateur"] --> FE["Frontend React / Vite<br/>http://localhost:5173"]
    FE -- "HTTP JSON<br/>Authorization: Bearer" --> BE["Backend FastAPI<br/>http://localhost:8000"]
    BE --> DB[("SQLite, Qdrant, fichiers, Ollama")]
```

L'URL du backend est lue depuis la variable `VITE_API_URL` (valeur par défaut `http://localhost:8000`). Le backend n'accepte les requêtes navigateur que depuis `http://localhost:5173` et `http://127.0.0.1:5173`.

## 1.3 Fonctionnalités principales

| Domaine | Fonctionnalité | Détail dans le code |
|---|---|---|
| Authentification | Connexion, création de compte, déconnexion | `LoginPage`, `AuthProvider`, `services/api.js` |
| Sessions | Création (mode `CLASSIC` ou `GUIDED`), liste, recherche locale, sélection, suppression | `Sidebar`, `NewSessionModal`, `useSessions` |
| Documents | Glisser-déposer, envoi multiple, file d'attente, annulation, relance, suppression | `DocumentsDrawer`, `UploadDropzone`, `uploadEngine.js` |
| Questions | Saisie, questions suggérées, réponse Markdown, pastilles de sources | `ChatWorkspace`, `MessageInput`, `AnswerCard`, `useChat` |
| Historique | Rechargement des messages persistés de la session | `useChat`, `GET /sessions/{id}/messages` |
| Apparence | Thème clair, sombre ou système | `ThemeContext`, `ThemeToggle` |

## 1.4 Stack technologique

| Technologie | Version déclarée (`package.json`) | Rôle dans le frontend |
|---|---|---|
| React / react-dom | `^18.3.1` | Construction de l'interface par composants et hooks |
| Vite | `^8.3.5` | Serveur de développement, compilation de production |
| @vitejs/plugin-react | `^6.1.2` | Prise en charge de JSX et du rafraîchissement à chaud |
| Tailwind CSS | `^3.4.19` | Styles utilitaires, mode sombre par classe `dark` |
| @tailwindcss/typography | `^0.5.20` | Classes `prose` du rendu Markdown |
| PostCSS, Autoprefixer | `^8.5.32`, `^10.6.2` | Traitement CSS (`postcss.config.js`) |
| axios | `^1.21.0` | Client HTTP, intercepteurs de requêtes et de réponses |
| react-markdown, remark-gfm | `^10.1.0`, `^4.0.1` | Rendu Markdown des réponses, tableaux GFM |
| framer-motion | `^14.7.0` | Animations (tiroir des documents, modales, apparition des messages) |
| lucide-react | `^1.62.0` | Icônes |
| react-hot-toast | `^2.6.1` | Notifications (succès, erreurs) |
| clsx | `^2.1.1` | Composition conditionnelle des classes (`utils/cn.js`) |

Le projet n'utilise ni bibliothèque de routage (pas de `react-router`), ni bibliothèque de gestion d'état globale (pas de Redux ou Zustand). Les choix de navigation et d'état sont décrits dans les chapitres [2](02-Architecture.md) et [5](05-State-and-Data-Management.md).

## 1.5 Scripts npm

| Commande | Action |
|---|---|
| `npm run dev` | Démarre le serveur Vite sur le port `5173` |
| `npm run build` | Produit la version de production dans `dist/` |
| `npm run preview` | Sert localement le contenu de `dist/` |
| `node src/upload/uploadEngine.test.mjs` | Exécute les tests du moteur d'upload, sans dépendance supplémentaire |

## 1.6 Notions clés

| Terme | Signification dans le frontend |
|---|---|
| Session | Un marché public. Chaque session possède ses documents et son historique côté backend. |
| Mode `CLASSIC` | Téléversement direct, sans phase ni catégorie imposées. |
| Mode `GUIDED` | Téléversement en deux temps (préparation puis envoi) avec choix de la phase et de la catégorie. Les questions peuvent être filtrées par phase et catégorie. |
| Jeton d'accès | Jeton opaque conservé dans `sessionStorage`, envoyé à chaque requête. |
| Moteur d'upload | Gestionnaire impératif de la file des fichiers à téléverser (`UploadEngine`). |
| Source (passage) | Extrait de document renvoyé avec une réponse, affiché sous forme de pastille. |

Pour l'installation et le démarrage, voir le chapitre [7](07-Installation.md).
