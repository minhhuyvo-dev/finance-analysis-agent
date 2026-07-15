"""Demo-Modus: vorgefertigtes Beispielergebnis ohne echte API-Aufrufe.

Nützlich für Live-Vorführungen, wenn das Gemini-Rate-Limit ausgeschöpft
ist oder kein Netz verfügbar ist. Die Daten sind FIKTIV (an Apple
angelehnte Größenordnungen) und klar als Demo gekennzeichnet.

Als Python-Modul statt statischer JSON-Datei umgesetzt, damit der
Kursverlauf (250 Handelstage) deterministisch generiert werden kann,
statt hunderte Zahlenzeilen einzuchecken.
"""

import math
from datetime import date, timedelta

import config
from analyzer import compute_trends, summarize_price
from report_generator import assemble_report
from sentiment_model import aggregate

_DEMO_FINANCIALS = {
    "ticker": "DEMO",
    "name": "Demo Tech Corp. (fiktive Beispieldaten)",
    "currency": "USD",
    "sector": "Technology",
    "industry": "Consumer Electronics",
    "market_cap": 2_950_000_000_000,
    "trailing_pe": 31.4,
    "forward_pe": 27.8,
    "dividend_yield": 0.005,
    "annual": {
        "revenue": {"2022": 394_300_000_000, "2023": 383_300_000_000,
                    "2024": 391_000_000_000, "2025": 416_200_000_000},
        "net_income": {"2022": 99_800_000_000, "2023": 97_000_000_000,
                       "2024": 93_700_000_000, "2025": 112_400_000_000},
        "gross_profit": {"2022": 170_800_000_000, "2023": 169_100_000_000,
                         "2024": 180_700_000_000, "2025": 195_300_000_000},
        "operating_income": {"2022": 119_400_000_000, "2023": 114_300_000_000,
                             "2024": 123_200_000_000, "2025": 133_100_000_000},
        "total_debt": {"2022": 132_500_000_000, "2023": 123_900_000_000,
                       "2024": 119_100_000_000, "2025": 115_600_000_000},
        "equity": {"2022": 50_700_000_000, "2023": 62_100_000_000,
                   "2024": 66_800_000_000, "2025": 74_500_000_000},
        "free_cash_flow": {"2022": 111_400_000_000, "2023": 99_600_000_000,
                           "2024": 108_800_000_000, "2025": 118_200_000_000},
        "operating_cash_flow": {"2022": 122_200_000_000, "2023": 110_500_000_000,
                                "2024": 118_300_000_000, "2025": 129_900_000_000},
    },
}

_DEMO_HEADLINES = [
    ("Demo Tech beats quarterly earnings estimates on strong services growth", "positive"),
    ("Demo Tech unveils next-generation AI chip for consumer devices", "positive"),
    ("Analysts raise price targets after record holiday sales", "positive"),
    ("Demo Tech faces antitrust investigation in the EU", "negative"),
    ("Supply chain delays could hit Demo Tech hardware shipments", "negative"),
    ("Demo Tech announces $90 billion share buyback program", "positive"),
    ("Demo Tech stock steady as market awaits product launch event", "neutral"),
    ("Regulators review Demo Tech app store policies", "negative"),
    ("Demo Tech expands manufacturing footprint in Southeast Asia", "neutral"),
    ("Demo Tech services revenue hits all-time high", "positive"),
]

_DEMO_ANALYSIS = """### Zusammenfassung
Demo Tech Corp. zeigt nach einem schwächeren Geschäftsjahr 2023 wieder klares Wachstum: Der Umsatz stieg 2025 um rund 6,4 % auf 416,2 Mrd. USD, der Nettogewinn legte überproportional um knapp 20 % zu. Die Margen sind hoch und stabil, die Verschuldung sinkt kontinuierlich. Das News-Sentiment ist überwiegend positiv, getrieben von starken Quartalszahlen und Produktankündigungen.

### Einordnung der Kennzahlen und Trends
Die Nettomarge von rund 27 % und die Bruttomarge von rund 47 % liegen auf einem für Hardware-lastige Technologiekonzerne sehr hohen Niveau. Der Verschuldungsgrad (Debt/Equity) hat sich von 2,61 (2022) auf 1,55 (2025) deutlich verbessert. Der Free Cashflow von über 118 Mrd. USD finanziert Rückkäufe und Dividende komfortabel. Das KGV von gut 31 preist allerdings bereits weiteres Wachstum ein.

### Chancen und Risiken
**Chancen:**
- Wachsendes, margenstarkes Servicegeschäft mit Rekordumsätzen
- Neue KI-Chip-Generation als möglicher Produktzyklus-Treiber
- Hoher Free Cashflow ermöglicht Buybacks (90 Mrd. USD angekündigt)

**Risiken:**
- Laufende Antitrust-Untersuchung in der EU mit regulatorischem Risiko
- Mögliche Lieferkettenverzögerungen bei Hardware
- Ambitionierte Bewertung (KGV > 30) lässt wenig Raum für Enttäuschungen

### Abschließende Einschätzung
Tendenz: **eher positiv** – solides Wachstum, starke Margen und positives Sentiment stehen einer sportlichen Bewertung und regulatorischen Risiken gegenüber. Dies ist eine unverbindliche Demo-Analyse auf Basis fiktiver Beispieldaten und ausdrücklich keine Anlageberatung.
"""


def _demo_price_history(days: int = 250, start_price: float = 182.0) -> list[dict]:
    """Deterministischer, plausibel aussehender Kursverlauf (kein Zufalls-Seed nötig)."""
    history = []
    current_day = date.today() - timedelta(days=int(days * 1.45))
    price = start_price
    i = 0
    while len(history) < days:
        current_day += timedelta(days=1)
        if current_day.weekday() >= 5:  # Wochenende überspringen
            continue
        # Aufwärtstrend + zwei überlagerte Wellen + kleine "Pseudo-Zufalls"-Komponente
        drift = 0.055
        wave = 2.4 * math.sin(i / 17) + 1.3 * math.sin(i / 5.3)
        noise = 1.1 * math.sin(i * 12.9898)
        price = start_price + drift * i + wave + noise
        history.append({"date": current_day.isoformat(), "close": round(price, 2)})
        i += 1
    return history


def get_demo_result() -> dict:
    """Baut das komplette Demo-Ergebnis im selben Schema wie ein echter Lauf."""
    financials = _DEMO_FINANCIALS
    price_history = _demo_price_history()
    trends = compute_trends(financials)
    labels = [label for _, label in _DEMO_HEADLINES]
    sentiment = {
        "items": [
            {"title": title, "link": "", "published": "", "source": "Demo News",
             "sentiment": label}
            for title, label in _DEMO_HEADLINES
        ],
        "summary": aggregate(labels),
        "method": "demo (vorgefertigt)",
    }

    result = {
        "query": "demo",
        "ticker": financials["ticker"],
        "name": financials["name"],
        "currency": financials["currency"],
        "generated_at": "Demo-Modus (statisches Beispiel)",
        "from_cache": False,
        "demo": True,
        "financials": financials,
        "trends": trends,
        "price_history": price_history,
        "price_summary": summarize_price(price_history),
        "news": [item for item in sentiment["items"]],
        "sentiment": sentiment,
        "warnings": [
            "Demo-Modus aktiv: Alle Daten sind fiktiv, es wurden keine "
            "APIs aufgerufen."
        ],
        "steps": [{"name": "Demo-Modus", "status": "ok",
                   "detail": "vorgefertigtes Beispielergebnis geladen"}],
    }
    result["report_markdown"] = assemble_report(result, _DEMO_ANALYSIS)
    return result
