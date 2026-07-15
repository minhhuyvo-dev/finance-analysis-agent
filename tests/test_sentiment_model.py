"""Tests für Sentiment: regelbasierter Fallback, Gemini-Parsing, Aggregation."""

import pytest

import sentiment_model
from errors import LLMError
from sentiment_model import (
    aggregate,
    analyze_headlines,
    parse_labels,
    rule_based_sentiment,
)


def test_rule_based_sentiment_labels():
    labels = rule_based_sentiment([
        "Company beats earnings estimates, shares surge",
        "Company faces lawsuit after product recall",
        "Company to hold annual shareholder meeting",
    ])
    assert labels == ["positive", "negative", "neutral"]


def test_parse_labels_with_code_fences():
    response = """```json
    [{"index": 1, "label": "positive"}, {"index": 2, "label": "negative"}]
    ```"""
    assert parse_labels(response, 2) == ["positive", "negative"]


def test_parse_labels_fills_gaps_with_neutral():
    response = '[{"index": 2, "label": "negative"}]'
    assert parse_labels(response, 3) == ["neutral", "negative", "neutral"]


def test_parse_labels_ignores_invalid_entries():
    response = '[{"index": 99, "label": "positive"}, {"index": 1, "label": "quatsch"}]'
    assert parse_labels(response, 2) == ["neutral", "neutral"]


def test_parse_labels_raises_without_json():
    with pytest.raises(ValueError):
        parse_labels("Hier ist leider kein JSON.", 2)


def test_aggregate_overall():
    summary = aggregate(["positive", "positive", "positive", "neutral"])
    assert summary["overall"] == "überwiegend positiv"
    assert summary["score"] == pytest.approx(0.75)

    summary = aggregate(["negative", "negative", "positive", "positive", "neutral"])
    assert summary["overall"] == "gemischt"

    summary = aggregate(["negative", "negative", "negative", "neutral"])
    assert summary["overall"] == "überwiegend negativ"

    assert aggregate([])["total"] == 0


class _FakeClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def generate(self, prompt):
        if self.error:
            raise self.error
        return self.response


def test_analyze_headlines_uses_gemini():
    news = [{"title": "Anything at all"}]
    client = _FakeClient(response='[{"index": 1, "label": "positive"}]')
    result = analyze_headlines(news, client=client)
    assert result["method"] == "gemini"
    assert result["items"][0]["sentiment"] == "positive"


def test_analyze_headlines_falls_back_on_llm_error():
    news = [{"title": "Company beats estimates"}]
    client = _FakeClient(error=LLMError("Rate-Limit"))
    result = analyze_headlines(news, client=client)
    assert result["method"] == "regelbasiert (Fallback)"
    assert result["items"][0]["sentiment"] == "positive"


def test_analyze_headlines_without_news():
    result = analyze_headlines([], client=None)
    assert result["items"] == []
    assert result["summary"]["total"] == 0
