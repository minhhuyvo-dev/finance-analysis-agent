"""Agenten-Logik: Orchestrierung des gesamten Analyse-Workflows.

Trennung der Verantwortlichkeiten:
- data_fetcher/analyzer/sentiment_model/report_generator = "Werkzeuge"
  (reine Datenbeschaffung und -verarbeitung, kennen einander nicht)
- FinanceAnalysisAgent = Planung, Werkzeug-Aufrufe, Fehlerstrategie,
  Caching. NUR hier wird entschieden, welcher Fehler fatal ist und
  welcher Schritt bei Problemen degradiert weiterläuft.

Fehlerstrategie:
- Fatal (Abbruch mit verständlicher Meldung): ungültiger Ticker,
  keinerlei Finanzdaten.
- Degradierend (Warnung, Pipeline läuft weiter): keine News, Sentiment-
  oder LLM-Fehler, fehlende Kursdaten. Ein Report mit Lücken ist
  nützlicher als gar keiner.
"""

import logging
from datetime import datetime

import config
import data_fetcher
import demo_data
from analyzer import compute_trends, summarize_price
from cache import JsonCache
from errors import AgentError, DataSourceError, LLMError, NewsError
from gemini_client import GeminiClient
from report_generator import assemble_report, generate_llm_analysis
from sentiment_model import analyze_headlines

logger = logging.getLogger(__name__)


class FinanceAnalysisAgent:
    def __init__(self, use_cache: bool = True, demo_mode: bool = False,
                 cache: JsonCache | None = None, gemini_client=None):
        self.use_cache = use_cache
        self.demo_mode = demo_mode
        self.cache = cache or JsonCache()
        self._gemini_client = gemini_client
        self._gemini_init_failed = False

    def _get_gemini(self):
        """Erzeugt den Gemini-Client lazy: Kennzahlen/News funktionieren auch ohne Key."""
        if self._gemini_client is None and not self._gemini_init_failed:
            try:
                self._gemini_client = GeminiClient()
            except LLMError as exc:
                logger.warning("Gemini nicht verfügbar: %s", exc)
                self._gemini_init_failed = True
        return self._gemini_client

    def run(self, query: str) -> dict:
        """Führt den kompletten Workflow aus und gibt das Ergebnis-Dict zurück.

        Wirft AgentError (bzw. Subklassen) bei fatalen Fehlern.
        """
        if self.demo_mode:
            return demo_data.get_demo_result()

        steps: list[dict] = []
        warnings: list[str] = []

        def record(name: str, status: str, detail: str = "") -> None:
            steps.append({"name": name, "status": status, "detail": detail})
            logger.info("[%s] %s %s", status.upper(), name, detail)

        # Schritt 1: Ticker auflösen (fatal bei Fehler)
        ticker, name = data_fetcher.resolve_ticker(query)
        record("Ticker auflösen", "ok", f"{query!r} → {ticker} ({name})")

        # Schritt 2: Cache prüfen
        if self.use_cache:
            cached = self.cache.get(ticker)
            if cached is not None:
                cached["from_cache"] = True
                record("Cache", "ok", f"Treffer für {ticker} – keine API-Aufrufe nötig")
                cached["steps"] = steps + cached.get("steps", [])
                return cached
            record("Cache", "ok", "kein (gültiger) Eintrag, hole frische Daten")

        # Schritt 3: Finanzkennzahlen (fatal bei Fehler)
        financials = data_fetcher.fetch_financials(ticker)
        record("Finanzkennzahlen (yfinance)", "ok",
               f"{sum(1 for v in financials['annual'].values() if v)} Kennzahl-Reihen")

        # Schritt 4: Kursverlauf (degradierend)
        price_history: list[dict] = []
        try:
            price_history = data_fetcher.fetch_price_history(ticker)
            record("Kursverlauf (yfinance)", "ok", f"{len(price_history)} Datenpunkte")
        except DataSourceError as exc:
            warnings.append(str(exc))
            record("Kursverlauf (yfinance)", "fehler", str(exc))

        # Schritt 5: Trends berechnen (lokal, kein I/O)
        trends = compute_trends(financials)
        price_summary = summarize_price(price_history)
        record("Trend-Analyse", "ok")

        # Schritt 6: News (degradierend)
        news: list[dict] = []
        try:
            news = data_fetcher.fetch_news(financials.get("name") or name)
            if news:
                record("News (Google News RSS)", "ok", f"{len(news)} Schlagzeilen")
            else:
                warnings.append(f"Keine aktuellen News zu {name} gefunden.")
                record("News (Google News RSS)", "leer", "keine Treffer")
        except NewsError as exc:
            warnings.append(str(exc))
            record("News (Google News RSS)", "fehler", str(exc))

        # Schritt 7: Sentiment (degradiert intern auf regelbasierten Fallback)
        sentiment = analyze_headlines(news, client=self._get_gemini() if news else None)
        if news:
            record("Sentiment", "ok",
                   f"{sentiment['summary']['overall']} (Methode: {sentiment['method']})")
            if sentiment["method"] != "gemini":
                warnings.append(
                    "Sentiment wurde regelbasiert bestimmt (Gemini nicht verfügbar "
                    "oder Antwort nicht parsebar)."
                )

        result = {
            "query": query,
            "ticker": ticker,
            "name": financials.get("name") or name,
            "currency": financials.get("currency", ""),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "from_cache": False,
            "demo": False,
            "financials": financials,
            "trends": trends,
            "price_history": price_history,
            "price_summary": price_summary,
            "news": news,
            "sentiment": sentiment,
            "warnings": warnings,
        }

        # Schritt 8: LLM-Analyse (degradierend)
        llm_analysis = None
        client = self._get_gemini()
        if client is not None:
            try:
                llm_analysis = generate_llm_analysis(result, client)
                record("KI-Analyse (Gemini)", "ok")
            except LLMError as exc:
                warnings.append(f"KI-Analyse fehlgeschlagen: {exc}")
                record("KI-Analyse (Gemini)", "fehler", str(exc))
        else:
            warnings.append(
                "Kein GEMINI_API_KEY konfiguriert – Report ohne KI-Analyse "
                "erstellt (siehe .env.example)."
            )
            record("KI-Analyse (Gemini)", "übersprungen", "kein API-Key")

        # Schritt 9: Report zusammensetzen und cachen
        result["report_markdown"] = assemble_report(result, llm_analysis)
        result["steps"] = steps
        record("Report", "ok")

        if self.use_cache:
            self.cache.set(ticker, result)

        return result


def run_analysis(query: str, use_cache: bool = True, demo_mode: bool = False) -> dict:
    """Bequemer Einstiegspunkt für CLI und Dashboard."""
    agent = FinanceAnalysisAgent(use_cache=use_cache, demo_mode=demo_mode)
    return agent.run(query)


__all__ = ["FinanceAnalysisAgent", "run_analysis", "AgentError"]
