# 📊 Finance Analysis Agent

Ein autonomer Python-Agent, der für eine beliebige Aktie (Eingabe:
Firmenname **oder** Ticker) einen strukturierten
**Investment-Insight-Report** erstellt – mit Kennzahlen, Trends,
News-Sentiment und einer KI-Analyse über die Google Gemini API.

> ⚠️ **Disclaimer:** Dies ist ein **Lern- und Demo-Projekt** und
> **keine Anlageberatung** und kein Finanzberatungsprodukt. Die Daten
> können unvollständig, veraltet oder fehlerhaft sein. Triff keine
> Investment-Entscheidungen auf Basis dieses Tools.

---

## Problem

Wer sich schnell ein Bild von einer Aktie machen will, muss Informationen
aus mehreren Quellen zusammensuchen: Fundamentaldaten, Kursentwicklung,
aktuelle Nachrichten und deren Stimmung. Dieser Agent automatisiert genau
diesen Rechercheprozess: **eine Eingabe → ein strukturierter Report.**

## Workflow des Agenten

```
Eingabe ("Apple" oder "AAPL")
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│                FinanceAnalysisAgent (agent.py)               │
│   Planung · Tool-Aufrufe · Fehlerstrategie · Caching         │
└─────────────────────────────────────────────────────────────┘
   │ 1. Ticker auflösen        (yfinance-Suche)
   │ 2. Cache prüfen           (cache.py – JSON pro Ticker)
   │ 3. Kennzahlen abrufen     (data_fetcher.py → Yahoo Finance)
   │ 4. Kursverlauf abrufen    (data_fetcher.py → Yahoo Finance)
   │ 5. Trends berechnen       (analyzer.py – pure Funktionen)
   │ 6. News abrufen           (data_fetcher.py → Google News RSS)
   │ 7. Sentiment bestimmen    (sentiment_model.py → Gemini,
   │                            Fallback: Keyword-Lexikon)
   │ 8. KI-Analyse erstellen   (report_generator.py → Gemini Flash)
   │ 9. Report zusammensetzen  (report_generator.py – deterministisch)
   ▼
Markdown-Report  ──►  CLI (main.py)  oder  Streamlit-Dashboard (dashboard.py)
```

## Architektur & Module

| Modul | Verantwortung |
|---|---|
| `agent.py` | **Agenten-Logik**: Orchestrierung, Fehlerstrategie, Cache-Entscheidungen. Kennt alle Werkzeuge, aber keine Implementierungsdetails. |
| `data_fetcher.py` | Einzige Stelle mit Datenquellen-I/O: Yahoo Finance (yfinance) + Google News RSS (feedparser). Gibt nur JSON-serialisierbare dicts zurück. |
| `analyzer.py` | Reine Berechnungsfunktionen (Wachstum, Margen, Verschuldung, Kurs-Statistik) – ohne I/O, dadurch trivial testbar. |
| `sentiment_model.py` | Sentiment der Schlagzeilen: 1 Gemini-Batch-Call für alle Headlines, regelbasierter Fallback ohne API. |
| `report_generator.py` | Prompt-Bau + Zusammensetzen des Markdown-Reports (Zahlen-Teile deterministisch, nur die Analyse vom LLM). |
| `gemini_client.py` | Wrapper um `google-generativeai`: Throttling, Retries bei Rate-Limit, Fehlerübersetzung. |
| `cache.py` | Lokaler JSON-Cache (eine Datei pro Ticker, TTL 6 h). |
| `demo_data.py` | Vorgefertigtes, fiktives Beispielergebnis für den Demo-Modus. |
| `main.py` | CLI-Einstieg. |
| `dashboard.py` | Streamlit-Dashboard (Hauptoberfläche). |
| `config.py` / `errors.py` | Zentrale Konfiguration (.env) / eigene Exception-Hierarchie. |
| `tests/` | pytest-Tests, komplett offline (Netzwerk gemockt). |

## Setup

Voraussetzung: Python 3.10+

```bash
# 1. Repository klonen und hinein wechseln
git clone <repo-url> && cd finance-analysis-agent

# 2. Virtuelle Umgebung anlegen und aktivieren
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Abhängigkeiten installieren
pip install -r requirements.txt

# 4. API-Key konfigurieren
cp .env.example .env
# → .env öffnen und GEMINI_API_KEY eintragen
```

**Kostenlosen Gemini-API-Key bekommen:**
1. https://aistudio.google.com öffnen und mit Google-Konto anmelden.
2. Oben links auf **„Get API key"** → **„Create API key"** klicken.
3. Den Key in die `.env`-Datei eintragen: `GEMINI_API_KEY=AIza...`

Der Free Tier reicht für dieses Projekt aus (bei Flash-Modellen
ca. 10 Anfragen/Minute – der Agent braucht **maximal 2 Anfragen pro
Analyse** und drosselt sich selbst). Standardmodell ist
`gemini-3-flash-preview`; ein anderes Modell lässt sich über
`GEMINI_MODEL` in der `.env` einstellen.

## Nutzung

**Dashboard (empfohlen):**
```bash
streamlit run dashboard.py
```
Firmenname oder Ticker eingeben → **Analyse starten**. In der
Seitenleiste lassen sich **Demo-Modus** und **Cache** umschalten.

**CLI:**
```bash
python main.py "Apple"                 # Firmenname
python main.py MSFT --save report.md   # Ticker + Report speichern
python main.py SAP.DE --no-cache -v    # frische Daten + Logs
python main.py --demo                  # Demo ohne API-Aufrufe
```

**Tests:**
```bash
pytest
```

## Beispiel (gekürzt)

Eingabe: `python main.py "Apple"`

```markdown
# Investment-Insight-Report: Apple Inc. (AAPL)
_Erstellt am 2026-07-12 14:30 · Datenquellen: Yahoo Finance, Google News RSS · Analyse: gemini-3-flash-preview_

## 1. Kennzahlen-Übersicht
| Kennzahl | Wert |
|---|---|
| Marktkapitalisierung | 3,10 Bio. USD |
| Umsatz (2025) | 416,16 Mrd. USD |
| Umsatzwachstum YoY | +6,4 % |
| Nettomarge | +27,0 % |
| ...

## 2. Trend-Einschätzung
| Jahr | Umsatz | Umsatzwachstum | Nettomarge | Debt/Equity |
| 2023 | 383,29 Mrd. USD | -2,8 % | +25,3 % | 1,99 |
| ...

## 3. News-Sentiment
**Gesamtbild:** überwiegend positiv (🟢 6 / ⚪ 2 / 🔴 2, Score +0.40) — Methode: gemini
- 🟢 Apple beats quarterly earnings estimates ...

## 4. KI-Analyse
### Zusammenfassung
Apple zeigt nach einem schwächeren Geschäftsjahr wieder klares Wachstum ...

---
⚠️ Disclaimer: ... keine Anlageberatung ...
```

Ohne API-Key oder im Demo-Modus wird derselbe Report-Aufbau erzeugt –
nur die KI-Analyse fehlt bzw. ist vorgefertigt.

## Design-Entscheidungen (und warum)

**Agent von Werkzeugen getrennt.** `agent.py` orchestriert nur:
Reihenfolge, Fehlerstrategie, Caching. Die Fachmodule (Fetcher, Analyzer,
Sentiment, Report) kennen einander nicht. → Jede Schicht ist isoliert
testbar, und man kann z.B. die Datenquelle austauschen, ohne den Agenten
anzufassen.

**Fehlerstrategie „degradieren statt abstürzen".** Nur zwei Fehler sind
fatal (ungültiger Ticker, gar keine Finanzdaten). Alles andere – keine
News, Gemini nicht erreichbar, Rate-Limit – erzeugt eine Warnung und der
Report wird mit dem erstellt, was da ist. → Ein Report mit Lücken ist
nützlicher als eine Fehlermeldung.

**Eigene Exception-Hierarchie (`errors.py`).** CLI und Dashboard fangen
genau *eine* Basisklasse (`AgentError`) und zeigen deren Text an. Echte
Programmierfehler schlagen weiter durch und bleiben beim Entwickeln
sichtbar.

**Sentiment über Gemini statt `transformers`.** Ein lokales
Transformer-Modell hätte ~2 GB an torch-Dependencies gekostet – für ein
Demo-Projekt unverhältnismäßig. Stattdessen klassifiziert **ein einziger
Gemini-Batch-Call** alle Schlagzeilen (1 Request statt 1 pro Headline,
schont das Rate-Limit). Fällt Gemini aus, greift ein regelbasiertes
Keyword-Lexikon – Sentiment funktioniert damit sogar komplett offline.

**LLM schreibt nur die Analyse, nie die Zahlen.** Kennzahlen-Tabellen und
Sentiment-Übersicht werden deterministisch aus den echten Daten
gerendert; Gemini bekommt die Zahlen als JSON und liefert nur Einordnung,
Chancen/Risiken und Einschätzung. → LLM-Halluzinationen können nicht als
falsche Kennzahlen im Report landen.

**Rate-Limit-Schutz zentral im `GeminiClient`.** Mindestabstand von 6 s
zwischen Calls (Free Tier: ~10/min) plus Retry mit 30 s Wartezeit bei
429/Quota-Fehlern. Da der Client die einzige Stelle ist, die Gemini
aufruft, kann kein Modul das Limit versehentlich umgehen.

**Cache als JSON-Datei pro Ticker (TTL 6 h).** Wiederholte Anfragen
kosten 0 API-Requests. Bewusst kein Redis/SQLite: eine Datei pro Ticker
ist mit jedem Editor inspizierbar und ohne Infrastruktur löschbar –
genau richtig für die Projektgröße.

**Demo-Modus als Python-Modul.** `demo_data.py` erzeugt ein komplettes,
fiktives Ergebnis im selben Schema wie ein echter Lauf (inkl. 250
generierter Kurspunkte). → Live-Vorführungen funktionieren ohne Netz,
ohne Key und unabhängig vom Rate-Limit-Status.

**Dashboard als reine Präsentationsschicht.** `dashboard.py` ruft
dieselbe `run_analysis()`-Funktion wie die CLI auf und rendert nur.
Im Chart-Bereich bewusst **kein Dual-Axis-Chart** (Umsatz und Marge haben
verschiedene Skalen → zwei gestapelte Panels mit gemeinsamer X-Achse).

**Tests komplett offline.** Alle Netzwerkzugriffe (yfinance, feedparser,
Gemini) werden gemockt. → Tests sind schnell, deterministisch und laufen
auch in CI ohne Keys und ohne Internet.

## Troubleshooting

**Streamlit stürzt beim Öffnen im Browser ab (Segfault / Exit-Code 139,
macOS):** Das ist ein bekanntes Problem des in pyarrow eingebauten
mimalloc-Allocators, der beim Serialisieren der ersten Tabelle crashen
kann. Abhilfe: den System-Allocator erzwingen:

```bash
ARROW_DEFAULT_MEMORY_POOL=system streamlit run dashboard.py
```

## Grenzen

- Yahoo Finance ist eine inoffizielle Datenquelle; Feldnamen und
  Verfügbarkeit können sich ändern (deshalb Label-Alias-Listen im Fetcher).
- Das News-Sentiment basiert nur auf Schlagzeilen, nicht auf Artikeltexten.
- Die KI-Analyse ist so gut wie die gelieferten Daten – sie ist eine
  sprachliche Einordnung, **keine Anlageberatung**.
