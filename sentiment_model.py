"""Sentiment-Einschätzung der News-Schlagzeilen.

Zwei Wege, ein Interface (analyze_headlines):

1. Gemini (bevorzugt): ALLE Schlagzeilen in EINEM Batch-Call
   klassifizieren. Das kostet genau 1 Request statt N und schont damit
   das Free-Tier-Limit. Ein LLM versteht außerdem Finanz-Kontext
   ("beats estimates" = positiv), was Wortlisten nicht können.
2. Regelbasierter Fallback (Keyword-Lexikon): funktioniert offline und
   ohne API-Key. Bewusst statt "transformers" gewählt, weil torch ~2 GB
   Dependencies bedeuten würde – unverhältnismäßig für ein Demo-Projekt.
"""

import json
import logging
import re

from errors import LLMError

logger = logging.getLogger(__name__)

VALID_LABELS = ("positive", "negative", "neutral")

# Kleines, finanzspezifisches Lexikon für den Fallback.
POSITIVE_WORDS = {
    "beat", "beats", "surge", "surges", "soar", "soars", "record", "upgrade",
    "upgrades", "rally", "rallies", "growth", "profit", "profits", "strong",
    "gain", "gains", "wins", "win", "outperform", "bullish", "jump", "jumps",
    "rise", "rises", "boost", "boosts", "breakthrough", "buyback", "dividend",
    "expands", "expansion", "raises", "tops", "high",
}
NEGATIVE_WORDS = {
    "miss", "misses", "drop", "drops", "fall", "falls", "plunge", "plunges",
    "lawsuit", "sued", "downgrade", "downgrades", "loss", "losses", "weak",
    "cuts", "cut", "layoff", "layoffs", "recall", "investigation", "probe",
    "fine", "fined", "warns", "warning", "slump", "slumps", "decline",
    "declines", "bearish", "crash", "fraud", "delay", "delays", "risk", "low",
}


def rule_based_sentiment(headlines: list[str]) -> list[str]:
    """Klassifiziert Schlagzeilen über Keyword-Zählung (Fallback ohne API)."""
    labels = []
    for headline in headlines:
        words = set(re.findall(r"[a-z']+", headline.lower()))
        score = len(words & POSITIVE_WORDS) - len(words & NEGATIVE_WORDS)
        if score > 0:
            labels.append("positive")
        elif score < 0:
            labels.append("negative")
        else:
            labels.append("neutral")
    return labels


def _build_prompt(headlines: list[str]) -> str:
    numbered = "\n".join(f"{i + 1}. {title}" for i, title in enumerate(headlines))
    return (
        "Du bist ein Klassifizierer für Finanznachrichten. Bewerte für jede "
        "Schlagzeile, ob sie für Aktionäre des genannten Unternehmens eher "
        "positiv, negativ oder neutral ist.\n\n"
        "Antworte AUSSCHLIESSLICH mit einem JSON-Array in genau diesem Format, "
        "ohne Erklärtext:\n"
        '[{"index": 1, "label": "positive"}, {"index": 2, "label": "neutral"}]\n'
        f'Erlaubte Labels: {", ".join(VALID_LABELS)}.\n\n'
        f"Schlagzeilen:\n{numbered}"
    )


def parse_labels(response_text: str, count: int) -> list[str]:
    """Parst die Gemini-JSON-Antwort robust (Code-Fences, Zusatztext, Lücken)."""
    text = re.sub(r"```(?:json)?", "", response_text).strip("` \n")
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Keine JSON-Liste in der Antwort gefunden.")
    items = json.loads(text[start:end + 1])

    labels = ["neutral"] * count
    for item in items:
        index = int(item.get("index", 0)) - 1
        label = str(item.get("label", "")).lower()
        if 0 <= index < count and label in VALID_LABELS:
            labels[index] = label
    return labels


def gemini_sentiment(headlines: list[str], client) -> list[str]:
    """Klassifiziert alle Schlagzeilen mit einem einzigen Gemini-Call."""
    response = client.generate(_build_prompt(headlines))
    return parse_labels(response, len(headlines))


def aggregate(labels: list[str]) -> dict:
    positive = labels.count("positive")
    negative = labels.count("negative")
    neutral = labels.count("neutral")
    total = len(labels)
    score = round((positive - negative) / total, 2) if total else 0.0
    if score >= 0.25:
        overall = "überwiegend positiv"
    elif score <= -0.25:
        overall = "überwiegend negativ"
    elif positive and negative:
        overall = "gemischt"
    else:
        overall = "neutral"
    return {
        "positive": positive,
        "negative": negative,
        "neutral": neutral,
        "total": total,
        "score": score,
        "overall": overall,
    }


def analyze_headlines(news: list[dict], client=None) -> dict:
    """Bewertet News-Einträge; nutzt Gemini, fällt bei Fehlern auf Regeln zurück."""
    headlines = [item["title"] for item in news]
    if not headlines:
        return {"items": [], "summary": aggregate([]), "method": "keine News"}

    method = "regelbasiert (Fallback)"
    labels = None
    if client is not None:
        try:
            labels = gemini_sentiment(headlines, client)
            method = "gemini"
        except (LLMError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Gemini-Sentiment fehlgeschlagen, nutze Fallback: %s", exc)
    if labels is None:
        labels = rule_based_sentiment(headlines)

    items = [
        {**news_item, "sentiment": label}
        for news_item, label in zip(news, labels)
    ]
    return {"items": items, "summary": aggregate(labels), "method": method}
