"""Eigene Exception-Hierarchie.

Eine gemeinsame Basisklasse (AgentError) erlaubt es CLI und Dashboard,
alle *erwarteten* Fehler mit einer verständlichen Meldung abzufangen,
während echte Programmierfehler (KeyError, TypeError, ...) weiterhin
laut durchschlagen und beim Debuggen sichtbar bleiben.
"""


class AgentError(Exception):
    """Basisklasse für alle erwarteten, benutzerfreundlich meldbaren Fehler."""


class InvalidTickerError(AgentError):
    """Eingabe konnte keinem gültigen Ticker zugeordnet werden."""


class DataSourceError(AgentError):
    """Yahoo Finance nicht erreichbar oder liefert keine brauchbaren Daten."""


class NewsError(AgentError):
    """Google-News-Feed nicht erreichbar oder nicht parsebar."""


class LLMError(AgentError):
    """Gemini-Aufruf fehlgeschlagen (Auth, Netzwerk, leere Antwort, ...)."""


class RateLimitError(LLMError):
    """Gemini-Rate-Limit auch nach Wartezeiten und Retries noch aktiv."""
