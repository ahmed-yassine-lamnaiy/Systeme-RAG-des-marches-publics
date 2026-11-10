# 7. Installation et exécution du frontend

## 7.1 Prérequis

| Élément | Exigence |
|---|---|
| Node.js | `^20.19.0` ou `>=22.12.0`. Cette plage est imposée par Vite 8.3.5 et par `@vitejs/plugin-react` 6.1.2 (champ `engines` de leurs `package.json` installés). Versions testées : Node.js 22.13.1 et 22.14.0 (build de production et tests du moteur d'upload réussis). Node.js 18.20.5 échoue au build (`SyntaxError` sur `styleText` de `node:util`). |
| npm | Fourni avec Node.js. Le dépôt contient un `package-lock.json`, utilisé par `npm ci`. |
| Backend | Le backend FastAPI doit être lancé sur l'URL définie par `VITE_API_URL`. Voir [Backend/Markdown/08-Installation.md](../../Backend/Markdown/08-Installation.md). |
| Navigateur | Navigateur moderne prenant en charge les modules ES, `sessionStorage` et `localStorage`. |

## 7.2 Dépendances

Les dépendances de production et de développement sont listées dans `package.json` ([1.4](01-Introduction.md#14-stack-technologique)).

## 7.3 Variables d'environnement

Le fichier `Frontend/.env` contient :

```dotenv
VITE_API_URL=http://localhost:8000
```

| Variable | Valeur par défaut | Rôle |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | URL de base de l'API backend. Lue par `services/api.js` via `import.meta.env`. |

Toute modification de `.env` exige de relancer le serveur Vite, car ces valeurs sont intégrées au code au démarrage ou à la compilation.

## 7.4 Installation

Depuis le dossier `Frontend/` :

```bash
cd Frontend
npm ci
```

`npm ci` installe les versions exactes du fichier `package-lock.json`. Pour mettre à jour l'arbre de dépendances, utiliser `npm install`.

## 7.5 Démarrage en développement

1. Démarrer le backend (voir [Backend/Markdown/08-Installation.md](../../Backend/Markdown/08-Installation.md)).
2. Démarrer le serveur Vite :

```bash
npm run dev
```

3. Ouvrir `http://localhost:5173` dans le navigateur.

Le port `5173` est imposé par `vite.config.js`. Il correspond à l'origine autorisée par le backend (CORS). Un autre port nécessite de modifier la configuration CORS du backend.

## 7.6 Compilation de production

```bash
npm run build
```

La compilation produit le dossier `dist/`. Pour le tester localement :

```bash
npm run preview
```

Le dossier `dist/` contient des fichiers statiques. Ils peuvent être servis par n'importe quel serveur HTTP statique, à condition que l'origine soit autorisée par le backend.

## 7.7 Tests du moteur d'upload

```bash
node src/upload/uploadEngine.test.mjs
```

Le script ne requiert aucune dépendance supplémentaire. Il affiche une coche par test réussi.

## 7.8 Configuration récapitulative

| Élément | Emplacement | Modification |
|---|---|---|
| URL du backend | `Frontend/.env` (`VITE_API_URL`) | Relancer Vite |
| Port du serveur de développement | `vite.config.js` (`server.port`) | Modifier aussi la configuration CORS du backend |
| Proxy `/api` | `vite.config.js` (`server.proxy`) | Non utilisé par le code actuel |
| Taille maximale d'un PDF | `src/upload/uploadEngine.js` (`MAX_FILE_SIZE_MB`) | Modifier le code, à aligner avec le backend |
| Concurrence des envois | `src/upload/uploadEngine.js` (`MAX_CONCURRENT_UPLOADS`) | Modifier le code |
| Phases et catégories | `src/constants/guided.js` | Modifier le code, à aligner avec les valeurs attendues par le backend |
| Questions suggérées | `src/constants/guided.js` | Modifier le code |

## 7.9 Dépannage rapide

| Symptôme | Cause probable | Action |
|---|---|---|
| « Backend injoignable » | Backend arrêté, mauvaise `VITE_API_URL` ou CORS | Vérifier le backend et `.env` |
| Requêtes bloquées dans la console | Origine différente de `http://localhost:5173` | Utiliser le port 5173 ou adapter CORS |
| Modification de `.env` sans effet | Serveur Vite non relancé | Arrêter et relancer `npm run dev` |
| « Le modèle local (Ollama) est indisponible » | Ollama non lancé (erreur 503 de `/ask`) | Lancer Ollama ([Backend/Markdown/08-Installation.md](../../Backend/Markdown/08-Installation.md)) |
