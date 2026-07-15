"""Tests für die Agenten-Orchestrierung – alle Datenquellen gemockt."""

import pytest

import agent as agent_module
from agent import FinanceAnalysisAgent
from cache import JsonCache
from errors import InvalidTickerError, NewsError

FINANCIALS = {
    "ticker": "TEST",
    "name": "Test AG",
    "currency": "EUR",
    "sector": "Technology",
    "industry": "Software",
    "market_cap": 1_000_000_000,
    "trailing_pe": 20.0,
    "forward_pe": None,
    "dividend_yield": None,
    "annual": {
        "revenue": {"2023": 100.0, "2024": 120.0},
        "net_income": {"2023": 10.0, "2024": 15.0},
        "gross_profit": {}, "operating_income": {}, "total_debt": {},
        "equity": {}, "free_cash_flow": {}, "operating_cash_flow": {},
    },
}
PRICES = [
    {"date": "2025-01-01", "close": 10.0},
    {"date": "2025-01-02", "close": 11.0},
    {"date": "2025-01-03", "close": 12.0},
]
NEWS = [{"title": "Test AG beats expectations", "link": "", "published": "", "source": ""}]


@pytest.fixture
def offline_agent(tmp_path, monkeypatch):
    """Agent mit gemockten Datenquellen, eigenem Cache-Dir und ohne Gemini."""
    monkeypatch.setattr(agent_module.data_fetcher, "resolve_ticker",
                        lambda q: ("TEST", "Test AG"))
    monkeypatch.setattr(agent_module.data_fetcher, "fetch_financials",
                        lambda t: dict(FINANCIALS))
    monkeypatch.setattr(agent_module.data_fetcher, "fetch_price_history",
                        lambda t: list(PRICES))
    monkeypatch.setattr(agent_module.data_fetcher, "fetch_news",
                        lambda name: list(NEWS))
    instance = FinanceAnalysisAgent(cache=JsonCache(cache_dir=tmp_path, ttl_seconds=3600))
    instance._gemini_init_failed = True  # Gemini bewusst deaktiviert
    return instance


def test_full_run_without_gemini(offline_agent):
    result = offline_agent.run("Test AG")
    assert result["ticker"] == "TEST"
    assert result["trends"]["latest"]["revenue"] == 120.0
    assert result["price_summary"]["change_pct"] == pytest.approx(20.0)
    assert result["sentiment"]["items"][0]["sentiment"] == "positive"
    assert "Investment-Insight-Report" in result["report_markdown"]
    assert "Anlageberatung" in result["report_markdown"]  # Disclaimer enthalten
    assert any("GEMINI_API_KEY" in w for w in result["warnings"])


def test_second_run_hits_cache(offline_agent):
    first = offline_agent.run("Test AG")
    assert first["from_cache"] is False
    second = offline_agent.run("Test AG")
    assert second["from_cache"] is True
    assert second["report_markdown"] == first["report_markdown"]


def test_invalid_ticker_raises_agent_error(offline_agent, monkeypatch):
    def _raise(query):
        raise InvalidTickerError(f"'{query}' nicht gefunden")
    monkeypatch.setattr(agent_module.data_fetcher, "resolve_ticker", _raise)
    with pytest.raises(InvalidTickerError):
        offline_agent.run("gibtsnicht")


def test_news_failure_degrades_gracefully(offline_agent, monkeypatch):
    def _raise(name):
        raise NewsError("Feed nicht erreichbar")
    monkeypatch.setattr(agent_module.data_fetcher, "fetch_news", _raise)
    result = offline_agent.run("Test AG")
    assert result["news"] == []
    assert any("Feed" in w for w in result["warnings"])
    assert "Investment-Insight-Report" in result["report_markdown"]


def test_demo_mode_needs_no_network():
    result = FinanceAnalysisAgent(demo_mode=True).run("egal")
    assert result["demo"] is True
    assert result["ticker"] == "DEMO"
    assert len(result["price_history"]) == 250
    assert result["sentiment"]["summary"]["total"] == 10
    assert "Anlageberatung" in result["report_markdown"]
