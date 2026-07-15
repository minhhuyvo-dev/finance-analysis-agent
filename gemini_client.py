"""Dünner Wrapper um die Gemini API.

Kapselt drei Querschnitts-Themen an einer Stelle, damit die fachlichen
Module (Sentiment, Report) sie nicht jeweils selbst lösen müssen:

1. Throttling: Mindestabstand zwischen Calls, um unter dem Free-Tier-
   Limit (~10 Anfragen/Minute bei gemini-2.5-flash) zu bleiben.
2. Retry mit Wartezeit, falls trotzdem ein 429/Quota-Fehler kommt.
3. Übersetzung aller Fehler in unsere eigene LLMError-Hierarchie,
   damit der Rest des Codes keine Google-Exceptions kennen muss.
"""

import logging
import time

import google.generativeai as genai

import config
from errors import LLMError, RateLimitError

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self, api_key: str | None = None,
                 model_name: str | None = None,
                 min_interval: float = config.GEMINI_MIN_INTERVAL_SECONDS,
                 max_retries: int = config.GEMINI_MAX_RETRIES,
                 retry_wait: float = config.GEMINI_RETRY_WAIT_SECONDS):
        api_key = api_key if api_key is not None else config.GEMINI_API_KEY
        if not api_key:
            raise LLMError(
                "Kein GEMINI_API_KEY gefunden. Lege eine .env-Datei an "
                "(siehe .env.example) – einen kostenlosen Key gibt es auf "
                "https://aistudio.google.com/apikey"
            )
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model_name or config.GEMINI_MODEL)
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.retry_wait = retry_wait
        self._last_call: float = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_call
        if elapsed < self.min_interval:
            wait = self.min_interval - elapsed
            logger.info("Rate-Limit-Schutz: warte %.1fs vor dem nächsten Gemini-Call", wait)
            time.sleep(wait)

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> bool:
        text = f"{type(exc).__name__} {exc}".lower()
        return any(marker in text for marker in
                   ("429", "quota", "rate limit", "resourceexhausted", "resource_exhausted"))

    def generate(self, prompt: str) -> str:
        """Schickt einen Prompt an Gemini und gibt den Antworttext zurück."""
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                self._last_call = time.monotonic()
                response = self._model.generate_content(prompt)
                text = response.text  # wirft, wenn die Antwort geblockt wurde
                if not text or not text.strip():
                    raise ValueError("Gemini hat eine leere Antwort geliefert.")
                return text.strip()
            except Exception as exc:  # noqa: BLE001 - bewusst breit, wird übersetzt
                last_exc = exc
                if self._is_rate_limit_error(exc):
                    if attempt < self.max_retries:
                        logger.warning(
                            "Gemini-Rate-Limit erreicht (Versuch %d/%d), warte %.0fs ...",
                            attempt + 1, self.max_retries + 1, self.retry_wait)
                        time.sleep(self.retry_wait)
                        continue
                    raise RateLimitError(
                        "Gemini-Rate-Limit auch nach mehreren Versuchen aktiv. "
                        "Bitte kurz warten oder den Demo-Modus verwenden."
                    ) from exc
                raise LLMError(f"Gemini-Aufruf fehlgeschlagen: {exc}") from exc
        raise LLMError(f"Gemini-Aufruf fehlgeschlagen: {last_exc}") from last_exc
