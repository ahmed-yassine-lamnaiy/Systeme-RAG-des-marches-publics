# 6. Pipeline RAG

## 6.1 Vue d'ensemble

Le pipeline RAG est implémenté par `AnswerQuestionUseCase` (`application/answer_question.py`). Il reçoit une question, recherche les passages pertinents dans la collection de la session, puis demande au LLM local une réponse fondée uniquement sur ces passages.

## 6.2 Workflow d'interrogation

Endpoint : `POST /sessions/{session_id}/ask`.

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend
    participant API as routes/ask.py
    participant AQ as AnswerQuestionUseCase
    participant MR as SqliteMessageRepository
    participant EM as HuggingFaceEmbedder (bge-m3)
    participant QD as QdrantSessionVectorStore
    participant LLM as OllamaLLM
    participant OL as Ollama (llama3.2:3b)
    FE->>API: POST /sessions/{id}/ask {question, phase?, category?}
    API->>API: get_current_user + get_session_or_404 (authentification et autorisation)
    API->>AQ: execute(session.id, question, phase, category)
    AQ->>MR: add(Message role=user)
    AQ->>EM: embed_query(question) : vecteur 1024 dim.
    AQ->>QD: search(session_id, vecteur, top_k=5, phase, category)
    QD-->>AQ: Passage[] avec score cosinus
    AQ->>AQ: filtre score >= 0.37
    alt aucun passage pertinent
        AQ->>MR: add(Message role=assistant, refus)
        AQ-->>API: Reponse(est_repondu=false, score=0.0)
    else passages pertinents
        AQ->>AQ: build_user_prompt(question, passages)
        AQ->>LLM: generate(SYSTEM_PROMPT, user_prompt)
        LLM->>OL: POST /api/chat (stream=false)
        OL-->>LLM: message.content
        LLM-->>AQ: texte
        AQ->>AQ: score_confiance = moyenne des scores, est_repondu
        AQ->>MR: add(Message role=assistant)
        AQ-->>API: Reponse
    end
    API-->>FE: 200 AskResponse {reponse, est_repondu, score_confiance, passages[]}
```

### Étapes détaillées

| # | Étape | Détail |
|---|---|---|
| 1 | Réception | `AskRequest` : `question` (au moins 3 caractères), `phase` et `category` optionnels. |
| 2 | Authentification | `get_current_user` (jeton Bearer). |
| 3 | Autorisation | `get_session_or_404` : la session doit appartenir à l'utilisateur. |
| 4 | Trace de la question | Un `Message` `role=user` est enregistré **avant** la recherche. |
| 5 | Embedding | `embed_query(question)` avec bge-m3, sans préfixe. |
| 6 | Recherche | `query_points` dans `session_<id>`, `limit=top_k` (5 par défaut), `with_payload=True`. |
| 7 | Filtrage secondaire | Si `phase` ou `category` est fourni, un filtre `must` est ajouté (voir 6.4). |
| 8 | Seuil | Seuls les passages dont le score est au moins `SCORE_THRESHOLD` (0,37 par défaut) sont conservés. |
| 9 | Contexte | `build_user_prompt()` assemble les passages. |
| 10 | Génération | `OllamaLLM.generate()` appelle `POST /api/chat`. |
| 11 | Évaluation | `score_confiance` = moyenne des scores retenus, arrondie à 3 décimales. `est_repondu` vaut `false` si la réponse contient « je ne sais pas » (insensible à la casse). |
| 12 | Persistance et réponse | Un `Message` `role=assistant` est enregistré. La réponse `AskResponse` contient les passages retenus. |

## 6.3 Embeddings et métrique

| Élément | Valeur |
|---|---|
| Modèle | `BAAI/bge-m3` (embeddings denses) |
| Dimension | 1024 |
| Métrique | Similarité cosinus (`Distance.COSINE`). Un score élevé signifie un passage plus proche de la question. |
| Normalisation | Activée : les vecteurs ont une norme de 1. |
| Préfixes | Aucun, ni pour la requête ni pour les passages. |

La recherche est uniquement dense. Le mode hybride (dense et sparse) n'est pas implémenté, même si `FlagEmbedding` figure dans `requirements.txt`.

## 6.4 Filtrage par utilisateur et par phase

- **Utilisateur.** Le filtrage par utilisateur n'a pas lieu dans la requête vectorielle : il est garanti en amont. Seule une session appartenant à l'utilisateur est interrogée, et la collection est choisie uniquement à partir du `session_id` validé.
- **Phase et catégorie.** Les champs optionnels `phase` et `category` de la requête sont transformés en filtre Qdrant :

```python
# infrastructure/vectorstore/qdrant_store.py
Filter(must=[
    FieldCondition(key="phase", match=MatchValue(value=phase)),
    FieldCondition(key="category", match=MatchValue(value=category)),
])
```

Les valeurs attendues pour `phase` sont celles de l'énumération `Phase` (`PREPARATION`, `PUBLICATION`, `DEPOT`, `EVALUATION`, `ATTRIBUTION`), mais l'API ne les valide pas : la valeur doit correspondre à celle enregistrée lors du téléversement. Les valeurs `category` (par exemple `CPS`, `PV`, `RC`) sont également libres. Un passage dont le payload ne contient pas la valeur demandée est exclu.

## 6.5 Construction du contexte et du prompt

### Prompt système (`SYSTEM_PROMPT`)

Le prompt système, en français, impose les règles suivantes :

- répondre **uniquement** à partir du contexte fourni ;
- citer chaque affirmation au format `[fichier, p.X]` ;
- traiter un bloc annoté `TABLE` comme des données tabulaires en Markdown ;
- répondre exactement « Je ne sais pas d'après les documents fournis. » si l'information est absente ;
- ne jamais inventer de montant, de nom, de date ou de référence.

### Prompt utilisateur

`build_user_prompt()` produit le texte suivant :

```text
CONTEXTE :
[marche_cps.pdf, p.4] (TABLE)
| Lot | Désignation | Montant |
|---|---|---|
...

---

[marche_cps.pdf, p.7]
Le délai d'exécution est fixé à ...

QUESTION : <question de l'utilisateur>

RÉPONSE (avec citations [fichier, p.X]) :
```

Chaque passage est précédé de son en-tête `[fichier, p.X]`, suivi de son type entre parenthèses lorsqu'il est connu. Les passages sont séparés par `---`.

## 6.6 Chemin de refus

Si aucun passage n'atteint le seuil, le backend :

1. n'appelle **pas** le LLM ;
2. retourne `est_repondu=false`, `score_confiance=0.0`, `passages=[]` et le texte `Je ne sais pas d'après les documents fournis.` ;
3. enregistre cette réponse dans l'historique.

## 6.7 Appel du LLM local (`OllamaLLM`)

### Requête

`POST {OLLAMA_BASE_URL}/api/chat` avec le corps suivant :

```json
{
  "model": "llama3.2:3b",
  "stream": false,
  "keep_alive": "30m",
  "options": {"temperature": 0.1, "num_predict": 1024, "num_ctx": 8192},
  "messages": [
    {"role": "system", "content": "<SYSTEM_PROMPT>"},
    {"role": "user", "content": "<prompt utilisateur>"}
  ]
}
```

| Paramètre | Variable | Valeur par défaut | Effet |
|---|---|---|---|
| `temperature` | `OLLAMA_TEMPERATURE` | 0.1 | Réponses peu variables |
| `num_predict` | `OLLAMA_NUM_PREDICT` | 1024 | Longueur maximale de la réponse |
| `num_ctx` | `OLLAMA_NUM_CTX` | 8192 | Taille de la fenêtre de contexte. Explicite, car la valeur par défaut d'Ollama tronquerait le prompt RAG. |
| `keep_alive` | `OLLAMA_KEEP_ALIVE` | `30m` | Durée de maintien du modèle en mémoire |
| Timeout | `OLLAMA_TIMEOUT_S` | 300 s | Délai de lecture. La connexion a un délai fixe de 5 s. |

### Gestion des erreurs

| Situation | Traitement | Résultat HTTP |
|---|---|---|
| Connexion refusée ou délai de connexion dépassé | Une nouvelle tentative après 1 s (`tenacity`, 2 tentatives au total) | `503` après échec |
| Délai de génération dépassé | Aucune nouvelle tentative (une génération complète serait relancée) | `503` |
| Autre erreur de transport | Aucune nouvelle tentative | `503` |
| Modèle absent (HTTP 404) | — | `503` avec la commande `ollama pull <modèle>` |
| Erreur HTTP 400 et plus | — | `503` avec le code et les 200 premiers caractères de la réponse |
| Réponse non JSON ou contenu vide | — | `503` |

Les erreurs de ce tableau sont toutes des `LLMUnavailableError`, convertie en `503` par la route `ask`.

### Préchauffage et disponibilité

- `is_ready()` appelle `GET /api/tags` (délai de 3 s) et vérifie la présence du modèle, avec ou sans le suffixe `:latest`.
- `warm_up()` appelle `POST /api/generate` sans prompt pour charger le modèle au démarrage (voir [2.4](02-Architecture.md#24-initialisation-du-backend)).

## 6.8 Persistance de l'historique

- La question est enregistrée avant la recherche. **En cas d'erreur du LLM, la question reste donc dans l'historique sans réponse associée.**
- La réponse, y compris le refus, est enregistrée en tant que `Message` `role=assistant`.
- `GET /sessions/{session_id}/messages` retourne l'ensemble, dans l'ordre chronologique.

## 6.9 Réponse retournée

```json
{
  "reponse": "Le délai d'exécution est de 90 jours calendaires [marche_cps.pdf, p.7].",
  "est_repondu": true,
  "score_confiance": 0.612,
  "passages": [
    {
      "texte": "Le délai d'exécution est fixé à quatre-vingt-dix jours calendaires...",
      "nom_fichier": "marche_cps.pdf",
      "page": 7,
      "position": 23,
      "score": 0.648,
      "element_type": "PARAGRAPH",
      "phase": "PREPARATION",
      "category": "CPS"
    }
  ]
}
```

Les valeurs ci-dessus sont des exemples de forme : elles ne correspondent à aucun document réel.

## 6.10 Paramètres de recherche

| Paramètre | Variable | Valeur par défaut |
|---|---|---|
| Nombre de passages (`top_k`) | `TOP_K` | 5 |
| Seuil de similarité | `SCORE_THRESHOLD` | 0.37 |
| Taille des chunks | `CHUNK_SIZE` | 800 |
| Chevauchement | `CHUNK_OVERLAP` | 150 |

Le seuil de 0,37 est fixé par défaut dans `Settings` et dans le constructeur de `AnswerQuestionUseCase`. Il est calibré pour la métrique cosinus utilisée par la collection.
