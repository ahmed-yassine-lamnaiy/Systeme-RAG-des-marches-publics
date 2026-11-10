# fichier: app/application/prompt_builder.py   —   INCHANGÉ (V2)
from app.domain.entities import Passage

SYSTEM_PROMPT = (
    "Tu es un assistant d'audit des marchés publics marocains. "
    "Réponds UNIQUEMENT à partir du CONTEXTE fourni ci-dessous. "
    "Chaque affirmation doit s'appuyer sur un passage du contexte et citer sa source "
    "au format [fichier, p.X]. "
    "Un passage peut être annoté par son type entre parenthèses (TABLE, KEY_VALUE, "
    "HEADING) : traite un bloc TABLE comme des données tabulaires en Markdown. "
    "Si le contexte ne contient pas l'information, réponds EXACTEMENT : "
    '"Je ne sais pas d\'après les documents fournis." '
    "N'invente jamais de montant, de nom, de date ni de référence."
)


def build_context(passages: list[Passage]) -> str:
    return "\n\n---\n\n".join(_format_passage(p) for p in passages)


def _format_passage(passage: Passage) -> str:
    entete = f"[{passage.fichier}, p.{passage.page}]"
    if passage.element_type:
        entete += f" ({passage.element_type})"
    return f"{entete}\n{passage.extrait}"


def build_user_prompt(question: str, passages: list[Passage]) -> str:
    contexte = build_context(passages)
    return (
        f"CONTEXTE :\n{contexte}\n\n"
        f"QUESTION : {question}\n\n"
        "RÉPONSE (avec citations [fichier, p.X]) :"
    )
