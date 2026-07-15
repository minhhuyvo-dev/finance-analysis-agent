"""Report-Erstellung: LLM-Analyse (Gemini) + deterministischer Markdown-Rahmen.

Wichtige Design-Entscheidung: Das LLM schreibt NUR den Analyse-Teil
(Einordnung, Chancen/Risiken, Einschätzung). Kennzahlen-Tabellen und
Sentiment-Übersicht werden deterministisch aus den echten Zahlen
gerendert. So können im Zahlenteil keine LLM-Halluzinationen landen und
der Report ist auch ohne funktionierendes LLM noch brauchbar.
"""

import json
import logging
from datetime import datetime

import config
from analyzer import format_number, format_pct
from errors import LLMError

logger = logging.getLogger(__name__)


def build_analysis_prompt(data: dict) -> str:
    """Baut den Gemini-Prompt aus den aufbereiteten Daten (kompaktes JSON)."""
    sentiment = data.get("sentiment", {})
    payload = {
        "unternehmen": data.get("name"),
        "ticker": data.get("ticker"),
        "sektor": data.get("financials", {}).get("sector"),
        "waehrung": data.get("currency"),
        "kennzahlen_letztes_geschaeftsjahr": data.get("trends", {}).get("latest"),
        "trends_pro_jahr": {
            key: value for key, value in data.get("trends", {}).items() if key != "latest"
        },
        "kursentwicklung": data.get("price_summary"),
        "bewertung": {
            "marktkapitalisierung": data.get("financials", {}).get("market_cap"),
            "kgv_trailing": data.get("financials", {}).get("trailing_pe"),
            "kgv_forward": data.get("financials", {}).get("forward_pe"),
        },
        "news_sentiment": sentiment.get("summary"),
        "schlagzeilen": [
            {"titel": item["title"], "sentiment": item.get("sentiment")}
            for item in sentiment.get("items", [])[:10]
        ],
    }
    return (
        "Du bist ein nüchterner Finanzanalyst. Erstelle auf Basis der "
        "folgenden Daten eine strukturierte Analyse auf Deutsch, in Markdown, "
        "mit genau diesen vier Abschnitten (als ###-Überschriften):\n"
        "1. Zusammenfassung (3-4 Sätze)\n"
        "2. Einordnung der Kennzahlen und Trends\n"
        "3. Chancen und Risiken (je 3-4 Stichpunkte)\n"
        "4. Abschließende Einschätzung mit Tendenz "
        "(eher positiv / neutral / eher negativ) und kurzer Begründung\n\n"
        "Regeln: Beziehe dich NUR auf die gelieferten Daten, erfinde keine "
        "Zahlen. Formuliere die Einschätzung ausdrücklich als unverbindliche "
        "Demo-Analyse, nicht als Anlageberatung oder Kauf-/Verkaufsempfehlung.\n\n"
        f"Daten (JSON):\n{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def generate_llm_analysis(data: dict, client) -> str:
    if client is None:
        raise LLMError("Kein Gemini-Client verfügbar.")
    return client.generate(build_analysis_prompt(data))


def _metrics_table(data: dict) -> str:
    financials = data.get("financials", {})
    latest = data.get("trends", {}).get("latest", {}) or {}
    price = data.get("price_summary", {}) or {}
    currency = data.get("currency", "")
    year = latest.get("year") or "?"

    pe = financials.get("trailing_pe")
    rows = [
        ("Sektor / Branche", " / ".join(filter(None, [financials.get("sector"), financials.get("industry")])) or "–"),
        ("Marktkapitalisierung", format_number(financials.get("market_cap"), currency)),
        (f"Umsatz ({year})", format_number(latest.get("revenue"), currency)),
        ("Umsatzwachstum YoY", format_pct(latest.get("revenue_growth_yoy"))),
        (f"Nettogewinn ({year})", format_number(latest.get("net_income"), currency)),
        ("Gewinnwachstum YoY", format_pct(latest.get("net_income_growth_yoy"))),
        ("Bruttomarge", format_pct(latest.get("gross_margin"))),
        ("Nettomarge", format_pct(latest.get("net_margin"))),
        ("Verschuldungsgrad (Debt/Equity)", f"{latest['debt_to_equity']:.2f}".replace(".", ",") if latest.get("debt_to_equity") is not None else "–"),
        (f"Free Cashflow ({year})", format_number(latest.get("free_cash_flow"), currency)),
        ("KGV (trailing)", f"{pe:.1f}".replace(".", ",") if pe else "–"),
        (f"Kursänderung ({price.get('start_date', '?')} – {price.get('end_date', '?')})", format_pct(price.get("change_pct"))),
    ]
    lines = ["| Kennzahl | Wert |", "|---|---|"]
    lines += [f"| {label} | {value} |" for label, value in rows]
    return "\n".join(lines)


def _trend_table(data: dict) -> str:
    trends = data.get("trends", {})
    revenue_by_year = data.get("financials", {}).get("annual", {}).get("revenue", {})
    years = sorted(revenue_by_year)
    if not years:
        return "_Keine historischen Kennzahlen verfügbar._"
    currency = data.get("currency", "")
    lines = ["| Jahr | Umsatz | Umsatzwachstum | Nettomarge | Debt/Equity |", "|---|---|---|---|---|"]
    for year in years:
        de = trends.get("debt_to_equity", {}).get(year)
        lines.append(
            f"| {year} "
            f"| {format_number(revenue_by_year.get(year), currency)} "
            f"| {format_pct(trends.get('revenue_growth_yoy', {}).get(year))} "
            f"| {format_pct(trends.get('net_margin', {}).get(year))} "
            f"| {f'{de:.2f}'.replace('.', ',') if de is not None else '–'} |"
        )
    return "\n".join(lines)


def _sentiment_section(data: dict) -> str:
    sentiment = data.get("sentiment", {})
    summary = sentiment.get("summary", {}) or {}
    items = sentiment.get("items", [])
    if not items:
        return "_Keine aktuellen News gefunden._"
    icons = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}
    lines = [
        f"**Gesamtbild:** {summary.get('overall', '–')} "
        f"(🟢 {summary.get('positive', 0)} / ⚪ {summary.get('neutral', 0)} / "
        f"🔴 {summary.get('negative', 0)}, Score {summary.get('score', 0):+.2f}) — "
        f"Methode: {sentiment.get('method', '–')}",
        "",
    ]
    lines += [
        f"- {icons.get(item.get('sentiment'), '⚪')} {item['title']}"
        for item in items[:10]
    ]
    return "\n".join(lines)


def assemble_report(data: dict, llm_analysis: str | None) -> str:
    """Setzt den finalen Markdown-Report aus allen Bausteinen zusammen."""
    generated = data.get("generated_at") or datetime.now().strftime("%Y-%m-%d %H:%M")
    analysis = llm_analysis or (
        "_Die KI-Analyse konnte nicht erstellt werden (kein API-Key, "
        "Rate-Limit oder Netzwerkfehler). Kennzahlen und Sentiment oben "
        "sind davon nicht betroffen._"
    )
    return "\n".join([
        f"# Investment-Insight-Report: {data.get('name')} ({data.get('ticker')})",
        f"_Erstellt am {generated} · Datenquellen: Yahoo Finance, Google News RSS · "
        f"Analyse: {config.GEMINI_MODEL}_",
        "",
        "## 1. Kennzahlen-Übersicht",
        _metrics_table(data),
        "",
        "## 2. Trend-Einschätzung",
        _trend_table(data),
        "",
        "## 3. News-Sentiment",
        _sentiment_section(data),
        "",
        "## 4. KI-Analyse",
        analysis,
        "",
        "---",
        config.DISCLAIMER,
    ])
