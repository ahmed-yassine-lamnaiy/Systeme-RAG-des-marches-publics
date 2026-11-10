# 5. Ingestion documentaire

## 5.1 Vue d'ensemble

L'ingestion transforme un PDF téléversé en chunks indexés dans la collection Qdrant de la session. Le processus est orchestré par `IngestDocumentUseCase` (`application/ingest_document.py`), en trois méthodes :

| Méthode | Rôle |
|---|---|
| `register()` | Sauvegarde du fichier, comptage des pages, création de la ligne `documents` (statut `recu`). |
| `process()` | Extraction, découpage, embeddings, upsert Qdrant, enregistrement des chunks, statut `indexe`. |
| `execute()` | Enchaîne `register()` puis `process()`, et applique la Saga en cas d'échec. |

Le cas d'usage ne dépend que des ports : `FileStore`, `DocumentParser`, `Chunker`, `Embedder`, `SessionVectorStore`, `DocumentRepository`.

## 5.2 Workflow d'ingestion

Endpoint : `POST /sessions/{session_id}/documents` (`multipart/form-data`, champs `file`, `phase` et `category` optionnels).

```mermaid
flowchart TD
    A["1. Réception du fichier (UploadFile)"] --> B{"2. Content-Type = application/pdf ?"}
    B -- non --> B1["400 Seuls les PDF sont acceptés."]
    B -- oui --> C{"Fichier non vide ?"}
    C -- non --> C1["400 Le fichier PDF est vide."]
    C -- oui --> D["3. Identification : get_session_or_404"]
    E["4. register() : SHA-256, fichier data/raw/session/doc, fitz.open pour nb_pages, INSERT documents (recu)"]
    E --> F["5. process() : statut en_traitement"]
    F --> G["6. PyMuPdfParser.extract() : texte natif, tableaux, OCR"]
    G --> H["7. StructureAwareChunker.split() : chunks typés"]
    H --> I["8. HuggingFaceEmbedder.embed_texts() : bge-m3, 1024 dim."]
    I --> J["9. Qdrant upsert dans session_<id>"]
    J --> K["10. save_chunks() : INSERT chunks"]
    K --> L["11. update_status(indexe)"]
    L --> M["12. 201 Created : document_id, session_id, statut=indexe"]
    E -. échec .-> S["Saga : compensation"]
    F -. échec .-> S
    G -. échec .-> S
    H -. échec .-> S
    I -. échec .-> S
    J -. échec .-> S
    K -. échec .-> S
    S --> S1["Qdrant : delete des points document_id"]
    S1 --> S2["Fichier : suppression du dossier document"]
    S2 --> S3["SQLite : DELETE documents (cascade chunks)"]
    S3 --> R["Exception relancée : 422 si ValueError, sinon 500"]
```

### Étapes détaillées

| # | Étape | Détail technique |
|---|---|---|
| 1 | Réception | `UploadFile` lu intégralement en mémoire (`await file.read()`). |
| 2 | Validation du format | Contrôle de `file.content_type == "application/pdf"`. Ce contrôle repose sur l'en-tête déclaré par le client. Aucune vérification de la signature `%PDF` n'est faite à ce stade. |
| 3 | Identification | `get_session_or_404` valide l'appartenance de la session. |
| 4 | Création de l'enregistrement | `document_id` UUID v4 ; `hash` = SHA-256 du contenu ; fichier écrit en `data/raw/<session>/<document>/original.pdf` ; `fitz.open()` donne `nb_pages` ; `INSERT documents` avec `statut=recu`, `type=numerique`, `phase` et `category` éventuels. |
| 5 | Passage en traitement | `update_status(en_traitement)`. |
| 6 | Extraction | `PyMuPdfParser.extract()` produit une liste de `PageContent` (voir 5.3). |
| 7 | Découpage | `StructureAwareChunker.split()` produit des `Chunk` ordonnés (voir 5.4). Chaque chunk reçoit `nom_fichier`, `phase` et `category` du document. |
| 8 | Embeddings | `embed_texts()` par lots de 32 (`embed_batch_size`), sans préfixe. |
| 9 | Insertion vectorielle | `upsert(session_id, chunks, vectors)` : un `PointStruct` par chunk, `id = chunk.id`. |
| 10 | Enregistrement SQLite | `save_chunks()` insère les lignes `chunks`. |
| 11 | Finalisation | `update_status(indexe)`. |
| 12 | Réponse | `DocumentUploadResponse` : `document_id`, `session_id`, `statut`. Le champ `statut` est toujours `indexe`, car tout échec lève une exception. |

> **Statut `echec`.** Le statut `echec` est défini dans `DocumentStatut`, mais aucun code ne le persiste : la Saga supprime la ligne `documents` en cas d'échec. Un document en erreur n'apparaît donc pas dans la liste. Un document reste en `recu` ou `en_traitement` uniquement si le processus est interrompu (arrêt du serveur) avant la fin de `execute()`.

## 5.3 Extraction du texte et des tableaux (`PyMuPdfParser`)

Le parseur (`infrastructure/parsing/pdf_parser.py`) traite chaque page indépendamment. Le résultat est une liste de `PageContent`, chacune contenant des `LayoutElement` typés.

### Décision OCR par page

La couche de texte native est évaluée à partir de plusieurs indicateurs :

| Indicateur | Calcul | Seuil ou règle |
|---|---|---|
| Nombre de caractères | Somme des longueurs des mots | Inférieur à `min_chars_for_text=20` : OCR (« texte natif absent ou trop court »). |
| Qualité | Caractères valides et mots plausibles | Inférieure à 0,6 : OCR (« texte natif illisible »). |
| Couverture image | Surface des images / surface de la page | Au moins 0,6 **et** couche OCR invisible (ratio au moins 0,5) : OCR. |
| Étendue verticale | Hauteur du texte / hauteur de la page | Au moins 0,6 (scan) et inférieure à 0,5 : OCR (« texte natif limité à une zone »). |

Si l'OCR est déclenché, le texte natif est **conservé** lorsqu'il possède au moins 90 % des mots plausibles produits par l'OCR. Sinon, le résultat OCR remplace le texte natif.

Pour une page native fiable, les grandes images (au moins 20 % de la page) contenant peu de mots natifs (au plus 5) sont également passées à l'OCR, zone par zone.

### Tableaux

| Source | Méthode | Résultat |
|---|---|---|
| PDF natif | `page.find_tables()` puis `table.to_markdown()` | Élément `TABLE` au format Markdown. Les mots du tableau sont retirés du texte courant. |
| Scan | Détection des traits de grille dans l'image (`_extract_rules`, `_grids_from_rules`), cellules relues une à une | Élément `TABLE` en Markdown. |
| Alignement spatial | Détection de « rivières » de blanc entre colonnes (`_spatial_tables`) | Élément `TABLE` en Markdown si la structure est tabulaire. |

### OCR Tesseract

- Rendu de la page à 300 DPI, prétraitement avant lecture (fond normalisé, contraste, binarisation d'Otsu, débruitage, redressement de l'inclinaison entre 0,5° et 5°, suppression des traits de tableau).
- L'encre colorée (stylo, tampons) est séparée de l'encre imprimée et lue à part.
- Langues : variable `OCR_LANGUAGES` (défaut `fra+ara`). Tesseract ne lit jamais les deux langues dans une seule passe : une passe est faite pour les langues de gauche à droite, une autre pour les langues de droite à gauche (`ara`). Les segments peu fiables sont relus en arabe. Les nombres sont départagés avec le modèle `eng`.
- Configuration Tesseract : `--psm 11 --dpi 300 -c tessedit_do_invert=0`, avec un délai de 180 secondes par appel.
- L'ordre de lecture est reconstruit à partir des coordonnées, avec un algorithme bidi simplifié.
- Si Tesseract ou une langue est absent, l'OCR est désactivé avec un avertissement dans les logs, et le texte natif est utilisé.

### Types d'éléments

| Type (`ElementType`) | Origine | Règle de détection |
|---|---|---|
| `TABLE` | Détection de tableau (natif ou scan) | Bloc tabulaire en Markdown. |
| `HEADING` | Texte court | Moins de 15 mots, au plus 2 lignes, texte en majuscules ou en casse titre. |
| `KEY_VALUE` | Texte structuré | Au moins 2 lignes, dont au moins 2 contiennent `:`. |
| `PARAGRAPH` | Par défaut | Tout le reste. |

Le texte de chaque élément est nettoyé : normalisation Unicode NFKC, recollement des mots coupés en fin de ligne (`-\n`), réduction des espaces. Les éléments d'une page sont triés par position verticale puis horizontale.

## 5.4 Découpage en chunks (`StructureAwareChunker`)

Le découpage dépend du type de l'élément :

| Type | Stratégie | Taille maximale | Particularité |
|---|---|---|---|
| `HEADING` | Fusionné avec l'élément suivant | — | Le titre est ajouté au début du bloc suivant (séparé par un saut de ligne). Un titre orphelin devient un `PARAGRAPH`. |
| `TABLE` | Découpage par lignes de données | 1 600 caractères (2 × `CHUNK_SIZE`) | Si le tableau dépasse la taille, il est découpé par lignes. Les deux premières lignes (en-tête Markdown) sont répétées en tête de chaque chunk. |
| `KEY_VALUE` | Regroupement de lignes | 800 caractères | Les lignes sont regroupées sans les couper. |
| `PARAGRAPH` | `SentenceSplitter` de llama-index | `CHUNK_SIZE` = 800 et `CHUNK_OVERLAP` = 150 | Découpage par phrases avec chevauchement. La taille est exprimée dans l'unité du splitter (tokens), contrairement aux autres types qui sont mesurés en caractères. |

Chaque chunk reçoit un `id` UUID v4, son `document_id`, sa `page`, sa `position` (ordre global dans le document) et son `element_type`. Les chunks vides sont ignorés.

### Différence entre texte courant et tableaux

- Un **paragraphe** est découpé en phrases avec chevauchement : le contexte est préservé entre chunks adjacents.
- Un **tableau** n'est jamais coupé au milieu d'une ligne. Chaque chunk reste un tableau Markdown valide grâce à la répétition de l'en-tête. Le system prompt demande au LLM de traiter un bloc `TABLE` comme des données tabulaires.

## 5.5 Embeddings

`HuggingFaceEmbedder` (`infrastructure/embeddings/embedder.py`) enveloppe `HuggingFaceEmbedding` de llama-index avec le modèle `BAAI/bge-m3` :

| Paramètre | Valeur | Source |
|---|---|---|
| Modèle | `BAAI/bge-m3` | `EMBEDDING_MODEL` |
| Dimension | 1024 | `EMBEDDING_DIM` (vérifiée par `scripts/offline_assets.py --check`) |
| Périphérique | `cpu` | `EMBEDDING_DEVICE` |
| Normalisation | `True` (valeur par défaut du code, non configurable par `.env`) | `normalize` |
| Taille de lot | 32 | valeur par défaut du code |
| Préfixes | Aucun (chaînes vides) | `query_prefix`, `passage_prefix` |

Les passages sont vectorisés avec `get_text_embedding_batch`, la question avec `get_query_embedding`.

## 5.6 Stockage Qdrant

L'upsert écrit un point par chunk dans `session_<session_id>`. Le payload contient `chunk_id`, `document_id`, `filename`, `page`, `position`, `element_type`, `phase`, `category` et `texte` (voir [3.3](03-Data-Model.md#33-stockage-vectoriel-qdrant)).

## 5.7 Saga de compensation

Le principe est documenté dans `IngestDocumentUseCase` : aucune transaction ne couvre SQLite, Qdrant et le disque. Chaque étape ayant créé une ressource est annulée en cas d'échec ultérieur.

### Compensation dans `register()`

Si `fitz.open()` ou l'insertion SQLite échoue, le dossier `data/raw/<session>/<document>/` est supprimé et l'exception est relancée. Aucun PDF orphelin ne subsiste.

### Compensation dans `execute()`

Si `process()` échoue, `_compensate()` exécute, dans cet ordre et de façon best-effort :

1. `vector_store.delete_document()` : supprime **uniquement** les points de ce document. La collection est conservée.
2. `file_store.delete_document()` : supprime le dossier du document.
3. `document_repo.delete_document()` : supprime la ligne `documents`, et les chunks par cascade.

Chaque étape est protégée par `try/except` et journalisée. L'exception initiale est ensuite relancée.

### Cas traités

| Panne | Conséquence |
|---|---|
| PDF invalide ou non lisible | `fitz.open` échoue dans `register()` : fichier supprimé, `500`. |
| Parseur, OCR ou chunker en erreur | Saga : `500` (ou `422` si `ValueError`). |
| Embeddings en erreur | Saga : aucun point Qdrant créé, fichier et ligne supprimés. |
| Qdrant indisponible pendant l'upsert | Saga : `delete_document` peut lui-même échouer et est journalisé. |
| SQLite en erreur après l'upsert (`save_chunks`) | Saga : les points Qdrant du document sont supprimés. |

> **Comportement en cas d'échec de la compensation.** Si la compensation Qdrant échoue (Qdrant injoignable pendant la Saga), des points orphelins peuvent subsister dans la collection. Le code ne contient pas de nettoyage automatique de ces points.

## 5.8 Suppression d'un document

Endpoint : `DELETE /sessions/{session_id}/documents/{document_id}` (`204`).

1. Vérification que le document existe dans la session (`get_document`), sinon `404`.
2. `IngestDocumentUseCase.delete()` : Qdrant (`delete_document`), puis fichier, puis SQLite (`delete_document`, cascade).

Si Qdrant échoue, l'exception se propage avant toute écriture SQLite : la ligne reste et l'opération peut être réessayée. La route renvoie alors `500`.

## 5.9 Liste des documents

`GET /sessions/{session_id}/documents` retourne pour chaque document : `id`, `nom_fichier`, `statut`, `nb_pages`, `phase`, `category`. Les documents sont triés par date de création décroissante.
