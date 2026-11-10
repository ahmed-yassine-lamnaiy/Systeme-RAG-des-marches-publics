# Documentation du frontend

Documentation technique du frontend de l'assistant RAG pour les marchés publics. Le frontend est une application web monopage React 18, construite avec Vite, qui permet de s'authentifier, de gérer les sessions (marchés publics), de téléverser des documents PDF et d'interroger leur contenu.

## Fonctionnalités

- Connexion, création de compte et déconnexion.
- Création, recherche, sélection et suppression de sessions, en mode `CLASSIC` ou `GUIDED`.
- Téléversement de plusieurs PDF avec file d'attente, progression, annulation et relance.
- Questions en langage naturel, réponses au format Markdown, sources citées sous forme de pastilles.
- Questions suggérées et historique de conversation par session.
- Thème clair, sombre ou système.

## Technologies

React 18, Vite 8, Tailwind CSS 3 (plugin typography), axios, react-markdown et remark-gfm, framer-motion, lucide-react, react-hot-toast. La liste complète et les versions figurent dans [01-Introduction.md](Markdown/01-Introduction.md#14-stack-technologique).

## Architecture en bref

Le frontend se compose d'un point d'entrée (`main.jsx`), de deux fournisseurs (thème et authentification), d'une garde d'authentification (`App.jsx`) et d'un espace de session. Il ne contient pas de routeur : la navigation repose sur l'état React. Le frontend communique avec le backend uniquement par l'API REST, avec un jeton Bearer. Le détail figure dans [02-Architecture.md](Markdown/02-Architecture.md).

## Documentation Markdown

| Chapitre | Contenu |
|---|---|
| [01-Introduction.md](Markdown/01-Introduction.md) | Présentation, fonctionnalités, technologies, scripts |
| [02-Architecture.md](Markdown/02-Architecture.md) | Couches, fournisseurs, démarrage, moteur d'upload |
| [03-Project-Structure.md](Markdown/03-Project-Structure.md) | Arborescence, rôle des fichiers, configuration |
| [04-Pages-and-Components.md](Markdown/04-Pages-and-Components.md) | Vues, composants et interactions utilisateur |
| [05-State-and-Data-Management.md](Markdown/05-State-and-Data-Management.md) | État, persistance, authentification, formulaires |
| [06-Backend-Integration.md](Markdown/06-Backend-Integration.md) | Client HTTP, endpoints, erreurs, séquences d'échanges |
| [07-Installation.md](Markdown/07-Installation.md) | Prérequis, installation, démarrage, build, dépannage |

## Documentation PDF

La version PDF est générée à partir des sources LaTeX : [PDF/documentation.pdf](PDF/documentation.pdf).

## Installation et démarrage

Le backend doit être lancé sur `http://localhost:8000` (voir [Backend/README.md](../Backend/README.md)).

```bash
cd Frontend
npm ci
npm run dev
```

L'application est disponible sur `http://localhost:5173`. Pour la compilation de production : `npm run build`. Le détail figure dans [07-Installation.md](Markdown/07-Installation.md).

## Liens connexes

- [Documentation générale](../README.md)
- [Documentation du backend](../Backend/README.md)
- [Documentation du système](../System/README.md)
