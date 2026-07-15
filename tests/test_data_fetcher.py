"""Tests für data_fetcher – Netzwerkzugriffe werden gemockt."""

import pandas as pd
import pytest

import data_fetcher
from errors import InvalidTickerError, NewsError


def test_looks_like_ticker():
    assert data_fetcher._looks_like_ticker("AAPL")
    assert data_fetcher._looks_like_ticker("aapl")
    assert data_fetcher._looks_like_ticker("SAP.DE")
    assert data_fetcher._looks_like_ticker("^GDAXI")
    assert data_fetcher._looks_like_ticker("GOOGL")
    assert not data_fetcher._looks_like_ticker("Microsoft")  # Mixed-Case-Wort = Name
    assert not data_fetcher._looks_like_ticker("Apple Incorporated")
    assert not data_fetcher._looks_like_ticker("")


def test_resolve_ticker_empty_input():
    with pytest.raises(InvalidTickerError):
        data_fetcher.resolve_ticker("   ")


def test_resolve_ticker_direct_hit(monkeypatch):
    monkeypatch.setattr(data_fetcher, "_ticker_exists", lambda s: s == "AAPL")
    monkeypatch.setattr(data_fetcher, "_company_name", lambda s: "Apple Inc.")
    ticker, name = data_fetcher.resolve_ticker("aapl")
    assert ticker == "AAPL"
    assert name == "Apple Inc."


def test_resolve_ticker_not_found(monkeypatch):
    monkeypatch.setattr(data_fetcher, "_ticker_exists", lambda s: False)

    class _EmptySearch:
        quotes = []

    monkeypatch.setattr(data_fetcher.yf, "Search", lambda *a, **kw: _EmptySearch())
    with pytest.raises(InvalidTickerError, match="XYZNICHTDA"):
        data_fetcher.resolve_ticker("XYZNICHTDA")


def test_rows_by_year_extracts_and_falls_back_to_alias():
    df = pd.DataFrame(
        {
            pd.Timestamp("2024-09-30"): [400.0, 90.0],
            pd.Timestamp("2023-09-30"): [380.0, float("nan")],
        },
        index=["Total Revenue", "Net Income Common Stockholders"],
    )
    out = data_fetcher._rows_by_year(df, {
        "revenue": ["Total Revenue"],
        "net_income": ["Net Income", "Net Income Common Stockholders"],
        "gross_profit": ["Gross Profit"],
    })
    assert out["revenue"] == {"2024": 400.0, "2023": 380.0}
    assert out["net_income"] == {"2024": 90.0}  # NaN wird ausgelassen
    assert out["gross_profit"] == {}  # Label existiert nicht


class _FakeFeed:
    def __init__(self, entries, bozo=False):
        self.entries = entries
        self.bozo = bozo
        self.bozo_exception = "kaputt" if bozo else None


def test_fetch_news_parses_entries(monkeypatch):
    entries = [
        {"title": "Apple stock rises", "link": "https://example.com/1",
         "published": "Fri, 11 Jul 2026", "source": {"title": "Example News"}},
        {"title": "", "link": "https://example.com/2"},  # leerer Titel wird verworfen
    ]
    monkeypatch.setattr(data_fetcher.feedparser, "parse",
                        lambda url: _FakeFeed(entries))
    news = data_fetcher.fetch_news("Apple", limit=5)
    assert len(news) == 1
    assert news[0]["title"] == "Apple stock rises"
    assert news[0]["source"] == "Example News"


def test_fetch_news_unreadable_feed(monkeypatch):
    monkeypatch.setattr(data_fetcher.feedparser, "parse",
                        lambda url: _FakeFeed([], bozo=True))
    with pytest.raises(NewsError):
        data_fetcher.fetch_news("Apple")


def test_fetch_news_empty_feed_returns_empty_list(monkeypatch):
    monkeypatch.setattr(data_fetcher.feedparser, "parse",
                        lambda url: _FakeFeed([]))
    assert data_fetcher.fetch_news("Apple") == []
