# 4. Pages, vues et composants

## 4.1 Vues principales

L'application ne comporte pas de pages distinctes. Elle comporte quatre vues, sélectionnées par l'état d'authentification et par la session active.

| Vue | Condition d'affichage | Composant racine | Contenu |
|---|---|---|---|
| Vérification | `status === "checking"` | `FullScreenSpinner` | Spinner pendant la revalidation du jeton |
| Connexion | `status === "anonymous"` | `LoginPage` | Formulaire de connexion ou de création de compte |
| Accueil | Authentifié, aucune session active | `EmptyState` | Message de bienvenue ou invitation à sélectionner une session |
| Espace de session | Authentifié, session active | `ChatWorkspace` | En-tête, fil de conversation, saisie, tiroir des documents |

## 4.2 Authentification

| Composant | Fichier | Responsabilité |
|---|---|---|
| `LoginPage` | `components/auth/LoginPage.jsx` | Deux modes (`login` et `register`), validation côté client, affichage des erreurs, bascule entre les modes. |
| `UserMenu` | `components/auth/UserMenu.jsx` | Affiche l'initiale et le nom de l'utilisateur, bouton de déconnexion avec état de chargement. |

### Règles de validation de `LoginPage`

| Champ | Règle en création de compte | Règle en connexion |
|---|---|---|
| Nom d'utilisateur | Expression régulière `^[A-Za-z0-9._-]{3,32}$` | Obligatoire |
| Mot de passe | Entre 8 et 128 caractères | Obligatoire |
| Confirmation | Identique au mot de passe | Non demandée |

La validation du frontend est un retour immédiat. Le backend reste l'arbitre : ses schémas `RegisterRequest` et `LoginRequest` appliquent les mêmes contraintes. En cas d'échec, le mot de passe et sa confirmation sont vidés.

## 4.3 Barre latérale

| Composant | Fichier | Responsabilité |
|---|---|---|
| `Sidebar` | `components/sidebar/Sidebar.jsx` | Conteneur : bouton « Nouvelle session », recherche, liste, menu utilisateur. Statique sur bureau, glissant sur mobile. |
| `SearchBar` | `components/sidebar/SearchBar.jsx` | Filtre local des sessions par référence (sans appel réseau). |
| `SessionList` | `components/sidebar/SessionList.jsx` | Liste des sessions avec badge de mode (`Libre` ou `Guidé`). L'élément actif porte `aria-current`. |
| `NewSessionModal` | `components/sidebar/NewSessionModal.jsx` | Saisie de la référence du marché (obligatoire) et choix du mode `CLASSIC` ou `GUIDED`. |

La barre latérale se referme automatiquement sur mobile après la sélection d'une session.

## 4.4 Espace de session

| Composant | Fichier | Responsabilité |
|---|---|---|
| `Header` | `components/layout/Header.jsx` | Référence de la session, badge de mode, bouton « Documents (n) », suppression avec confirmation, bascule de thème. |
| `ChatWorkspace` | `components/session/ChatWorkspace.jsx` | Racine de la session. Connecte les hooks `useDocuments`, `useChat` et le sélecteur d'upload. |
| `ChatArea` | `components/chat/ChatArea.jsx` | Fil des messages : squelettes pendant le chargement de l'historique, état vide, défilement automatique. |
| `QuestionCard` | `components/chat/QuestionCard.jsx` | Affichage d'une question de l'utilisateur. |
| `AnswerCard` | `components/chat/AnswerCard.jsx` | Affichage d'une réponse : erreur, refus, ou contenu Markdown avec sources. |
| `MarkdownRenderer` | `components/chat/MarkdownRenderer.jsx` | Rendu Markdown (`react-markdown` et `remark-gfm`). Les liens s'ouvrent dans un nouvel onglet avec `rel="noopener noreferrer"`. |
| `CitationChip` | `components/chat/CitationChip.jsx` | Pastille « fichier · p.X » ; le type de bloc et le score apparaissent en info-bulle. |
| `LoadingAnimation` | `components/chat/LoadingAnimation.jsx` | Indicateur animé affiché pendant la génération de la réponse. |
| `MessageInput` | `components/chat/MessageInput.jsx` | Zone de saisie. En mode `GUIDED`, sélecteurs de phase et de catégorie. |
| `SuggestedQuestions` | `components/chat/SuggestedQuestions.jsx` | Questions suggérées, affichées quand la conversation est vide. |

### Comportement de `AnswerCard`

`AnswerCard` distingue trois cas :

| Cas | Condition | Affichage |
|---|---|---|
| Erreur | `message.error` renseigné | Message d'erreur en rouge (`role="alert"`) |
| Refus | `message.answered === false` | Texte « Je ne sais pas : aucune information pertinente n'a été trouvée dans les documents de ce marché. » |
| Réponse | Sinon | Contenu Markdown, puis pastilles de sources si des passages existent |

Les messages rechargés depuis l'historique ne contiennent que `role` et `content`. Ils n'affichent donc jamais de pastilles de sources ni de score.

## 4.5 Documents

| Composant | Fichier | Responsabilité |
|---|---|---|
| `DocumentsDrawer` | `components/documents/DocumentsDrawer.jsx` | Tiroir latéral droit (portail dans `document.body`), fermeture par clic sur le fond ou par la touche Échap. |
| `UploadDropzone` | `components/documents/UploadDropzone.jsx` | Zone de dépôt, sélection multiple, file des téléversements avec statut, relance, annulation et retrait. |
| `DocumentItem` | `components/documents/DocumentItem.jsx` | Ligne d'un document : nom, statut, nombre de pages, phase et catégorie, suppression en deux temps. |

### Parcours de l'upload

- En mode `CLASSIC`, les fichiers sont envoyés dès leur sélection.
- En mode `GUIDED`, les fichiers sont d'abord placés dans une zone de préparation. Pour chaque fichier, l'utilisateur choisit une phase et peut saisir une catégorie. Le bouton « Téléverser (n) » lance l'envoi.
- Le statut de chaque fichier est affiché : `En attente`, pourcentage pendant l'envoi, `Indexé`, `Annulé` ou message d'erreur.

## 4.6 Composants transverses

| Composant | Fichier | Usage |
|---|---|---|
| `Modal` | `components/ui/Modal.jsx` | Fenêtre modale à titre, pilotée par les props `open`, `onClose` et `title`. Utilisée par `NewSessionModal` et par la confirmation de suppression de session. |
| `Skeleton` | `components/ui/Skeleton.jsx` | Bloc de chargement animé pendant la récupération de l'historique et de la liste des documents. |
| `Spinner` | `components/ui/Spinner.jsx` | Indicateur de chargement, taille paramétrable. |
| `ThemeToggle` | `components/ThemeToggle.jsx` | Sélecteur segmenté Clair, Sombre, Système. Présent dans l'en-tête de session, dans `EmptyState` et dans `LoginPage`. |

## 4.7 Relations entre composants

```mermaid
flowchart TB
    AA["AuthenticatedApp"] --> SB["Sidebar"]
    SB --> SRB["SearchBar"]
    SB --> SL["SessionList"]
    SB --> NSM["NewSessionModal"]
    SB --> UM["UserMenu"]
    AA --> CW["ChatWorkspace"]
    CW --> HD["Header"]
    CW --> CA["ChatArea"]
    CW --> SQ["SuggestedQuestions"]
    CW --> MI["MessageInput"]
    CW --> DD["DocumentsDrawer"]
    CA --> QC["QuestionCard"]
    CA --> AC["AnswerCard"]
    CA --> LA["LoadingAnimation"]
    AC --> MR["MarkdownRenderer"]
    AC --> CC["CitationChip"]
    DD --> UDZ["UploadDropzone"]
    DD --> DI["DocumentItem"]
```

## 4.8 Interactions utilisateur

| Action | Composant | Résultat |
|---|---|---|
| Créer une session | `NewSessionModal` | Appel `POST /sessions`, la session créée devient active |
| Sélectionner une session | `SessionList` | Mise à jour de la session active et de `localStorage` |
| Rechercher une session | `SearchBar` | Filtre local sur la référence |
| Poser une question | `MessageInput` | Appel `POST /sessions/{id}/ask`, réponse ajoutée au fil |
| Cliquer sur une question suggérée | `SuggestedQuestions` | Remplit le brouillon, sans envoi automatique |
| Ouvrir les documents | `Header` | Ouvre `DocumentsDrawer` et recharge la liste |
| Téléverser un ou plusieurs PDF | `UploadDropzone` | Ajout à la file du moteur d'upload |
| Supprimer un document | `DocumentItem` | Confirmation en deux temps, puis `DELETE` |
| Supprimer une session | `Header` | Confirmation, puis `DELETE /sessions/{id}` |
| Changer de thème | `ThemeToggle` | Mise à jour de la classe `dark` et de `localStorage` |
| Se déconnecter | `UserMenu` | Révocation côté serveur, puis purge locale |
