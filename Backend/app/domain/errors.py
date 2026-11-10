# fichier: app/domain/errors.py   —   NOUVEAU V3
"""Erreurs métier. Le domaine signale QUOI ; la couche API choisit le code HTTP.

Volontairement indépendantes de ValueError : routes/documents.py traduit déjà
ValueError en 422, ce qui masquerait ces erreurs.
"""


class DomainError(Exception):
    """Base des erreurs métier traduites en codes HTTP par la couche API."""


class LLMUnavailableError(DomainError):
    """LLM local injoignable, modèle absent, délai dépassé ou réponse vide (-> 503)."""


class InvalidCredentialsError(DomainError):
    """Nom d'utilisateur OU mot de passe incorrect, sans préciser lequel (-> 401)."""


class UsernameTakenError(DomainError):
    """Nom d'utilisateur déjà utilisé, insensible à la casse (-> 409)."""


class RegistrationDisabledError(DomainError):
    """Création de compte désactivée par la configuration (-> 403)."""


class TooManyLoginAttemptsError(DomainError):
    """Trop d'échecs de connexion récents pour ce nom d'utilisateur (-> 429)."""
