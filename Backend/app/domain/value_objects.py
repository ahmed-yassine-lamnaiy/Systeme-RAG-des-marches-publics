# fichier: app/domain/value_objects.py   —   INCHANGÉ (V2)
from enum import Enum


class DocumentType(str, Enum):
    NUMERIQUE = "numerique"
    SCANNE = "scanne"


class DocumentStatut(str, Enum):
    RECU = "recu"
    EN_TRAITEMENT = "en_traitement"
    INDEXE = "indexe"
    ECHEC = "echec"


class SessionMode(str, Enum):
    """Mode d'une session : CLASSIC (upload libre) ou GUIDED (documents par phase)."""

    CLASSIC = "CLASSIC"
    GUIDED = "GUIDED"


class Phase(str, Enum):
    """Phases d'un marché public (mode GUIDED). Filtrage SECONDAIRE dans une session."""

    PREPARATION = "PREPARATION"
    PUBLICATION = "PUBLICATION"
    DEPOT = "DEPOT"
    EVALUATION = "EVALUATION"
    ATTRIBUTION = "ATTRIBUTION"
