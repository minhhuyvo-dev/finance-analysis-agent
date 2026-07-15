"""Datenbeschaffung: Yahoo Finance (Kennzahlen, Kurse) und Google News RSS.

Dieses Modul ist die einzige Stelle mit Netzwerk-I/O zu den Datenquellen.
Es liefert ausschließlich einfache, JSON-serialisierbare Strukturen
(dicts/lists) zurück – dadurch lassen sich die Ergebnisse direkt cachen
und die nachgelagerte Analyse bleibt frei von pandas-/yfinance-Details.
"""

import logging
import re
import urllib.parse

import feedparser
import pandas as pd
import yfinance as yf

import config
from errors import DataSourceError, InvalidTickerError, NewsError

logger = logging.getLogger(__name__)

# Zeilen-Labels in den yfinance-Statements variieren je nach Unternehmen
# leicht; deshalb pro Kennzahl eine Liste möglicher Labels.
_INCOME_ROWS = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "net_income": ["Net Income", "Net Income Common Stockholders"],
    "gross_profit": ["Gross Profit"],
    "operating_income": ["Operating Income", "Total Operating Income As Reported"],
}
_BALANCE_ROWS = {
    "total_debt": ["Total Debt"],
    "equity": ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"],
    "cash": ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"],
}
_CASHFLOW_ROWS = {
    "free_cash_flow": ["Free Cash Flow"],
    "operating_cash_flow": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
}


def _looks_like_ticker(query: str) -> bool:
    """Heuristik: sieht die Eingabe wie ein Ticker-Symbol aus?

    Ja bei kurzen Eingaben (<= 5 Zeichen, z.B. "aapl"), bei Symbolzeichen
    (SAP.DE, ^GDAXI, BRK-B) oder bei reiner Großschreibung (GOOGL).
    Mixed-Case-Wörter wie "Microsoft" sind vermutlich Firmennamen und
    gehen direkt in die Namenssuche, ohne einen Ticker-Versuch zu kosten.
    """
    query = query.strip()
    if not re.fullmatch(r"[A-Za-z0-9.^\-]{1,10}", query):
        return False
    return len(query) <= 5 or bool(re.search(r"[.^\-\d]", query)) or query.isupper()


def _ticker_exists(symbol: str) -> bool:
    try:
        history = yf.Ticker(symbol).history(period="5d")
        return not history.empty
    except Exception:  # noqa: BLE001 - Netzwerk-/Parsingfehler => "existiert nicht"
        return False


def _company_name(symbol: str) -> str | None:
    try:
        info = yf.Ticker(symbol).info or {}
        return info.get("longName") or info.get("shortName")
    except Exception:  # noqa: BLE001
        return None


def resolve_ticker(query: str) -> tuple[str, str]:
    """Löst einen Firmennamen oder Ticker zu (Ticker, Firmenname) auf.

    Strategie: erst die Eingabe direkt als Ticker probieren (schnellster
    Weg für "AAPL"), dann die Yahoo-Finance-Suche für Firmennamen wie
    "Apple" oder "Siemens".
    """
    query = query.strip()
    if not query:
        raise InvalidTickerError("Bitte einen Firmennamen oder Ticker eingeben.")

    if _looks_like_ticker(query):
        candidate = query.upper()
        if _ticker_exists(candidate):
            return candidate, _company_name(candidate) or candidate

    try:
        results = yf.Search(query, max_results=5).quotes or []
    except Exception as exc:  # noqa: BLE001
        logger.warning("Yahoo-Suche fehlgeschlagen: %s", exc)
        results = []

    # Aktien (EQUITY) bevorzugen, damit "Apple" nicht bei einem ETF landet.
    results.sort(key=lambda q: 0 if q.get("quoteType") == "EQUITY" else 1)
    for quote in results:
        symbol = quote.get("symbol")
        if symbol and _ticker_exists(symbol):
            name = quote.get("longname") or quote.get("shortname") or symbol
            return symbol, name

    raise InvalidTickerError(
        f"'{query}' konnte keinem gültigen Ticker zugeordnet werden. "
        "Bitte Schreibweise prüfen oder direkt das Ticker-Symbol eingeben "
        "(z.B. AAPL, MSFT, SAP.DE)."
    )


def _rows_by_year(df: pd.DataFrame | None, label_map: dict[str, list[str]]) -> dict[str, dict[str, float]]:
    """Extrahiert Kennzahlen-Zeilen aus einem yfinance-Statement als {jahr: wert}."""
    out: dict[str, dict[str, float]] = {key: {} for key in label_map}
    if df is None or df.empty:
        return out
    for key, labels in label_map.items():
        for label in labels:
            if label not in df.index:
                continue
            row = df.loc[label]
            for col, value in row.items():
                if pd.isna(value):
                    continue
                year = str(col.year) if hasattr(col, "year") else str(col)
                out[key][year] = float(value)
            if out[key]:
                break
    return out


def fetch_financials(ticker: str) -> dict:
    """Holt Stammdaten + Jahres-Kennzahlen (GuV, Bilanz, Cashflow)."""
    stock = yf.Ticker(ticker)
    try:
        info = stock.info or {}
    except Exception:  # noqa: BLE001 - info ist notorisch fragil, Rest reicht oft
        info = {}

    annual: dict[str, dict[str, float]] = {}
    try:
        annual.update(_rows_by_year(stock.income_stmt, _INCOME_ROWS))
        annual.update(_rows_by_year(stock.balance_sheet, _BALANCE_ROWS))
        annual.update(_rows_by_year(stock.cashflow, _CASHFLOW_ROWS))
    except Exception as exc:  # noqa: BLE001
        raise DataSourceError(
            f"Finanzdaten für {ticker} konnten nicht abgerufen werden "
            f"(Yahoo Finance nicht erreichbar?): {exc}"
        ) from exc

    if not annual.get("revenue") and not info:
        raise DataSourceError(
            f"Für {ticker} liefert Yahoo Finance keine Kennzahlen. "
            "Eventuell ist das Symbol kein Unternehmen (ETF/Index?)."
        )

    return {
        "ticker": ticker,
        "name": info.get("longName") or info.get("shortName") or ticker,
        "currency": info.get("financialCurrency") or info.get("currency") or "",
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "market_cap": info.get("marketCap"),
        "trailing_pe": info.get("trailingPE"),
        "forward_pe": info.get("forwardPE"),
        "dividend_yield": info.get("dividendYield"),
        "annual": annual,
    }


def fetch_price_history(ticker: str, period: str = config.PRICE_PERIOD) -> list[dict]:
    """Kursverlauf als Liste von {date, close} – JSON-serialisierbar für den Cache."""
    try:
        history = yf.Ticker(ticker).history(period=period)
    except Exception as exc:  # noqa: BLE001
        raise DataSourceError(f"Kursdaten für {ticker} nicht abrufbar: {exc}") from exc
    if history.empty:
        raise DataSourceError(f"Keine Kursdaten für {ticker} gefunden.")
    return [
        {"date": index.strftime("%Y-%m-%d"), "close": round(float(row["Close"]), 4)}
        for index, row in history.iterrows()
    ]


def fetch_news(company_name: str, limit: int = config.NEWS_LIMIT) -> list[dict]:
    """Aktuelle Schlagzeilen über den Google-News-RSS-Feed (kostenlos, ohne Key).

    Englische Ergebnisse (hl=en-US), weil Finanz-News-Abdeckung und
    Sentiment-Bewertung auf Englisch am zuverlässigsten sind.
    """
    query = urllib.parse.quote(f"{company_name} stock")
    url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    try:
        feed = feedparser.parse(url)
    except Exception as exc:  # noqa: BLE001
        raise NewsError(f"Google-News-Feed nicht erreichbar: {exc}") from exc

    if getattr(feed, "bozo", False) and not feed.entries:
        raise NewsError(f"Google-News-Feed nicht lesbar: {getattr(feed, 'bozo_exception', 'unbekannt')}")

    news = []
    for entry in feed.entries[:limit]:
        title = (entry.get("title") or "").strip()
        if not title:
            continue
        news.append({
            "title": title,
            "link": entry.get("link", ""),
            "published": entry.get("published", ""),
            "source": (entry.get("source") or {}).get("title", ""),
        })
    return news
