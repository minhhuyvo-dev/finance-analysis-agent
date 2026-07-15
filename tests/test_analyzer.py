"""Tests für die reinen Berechnungsfunktionen in analyzer.py."""

import pytest

from analyzer import (
    compute_trends,
    format_number,
    format_pct,
    margin_series,
    summarize_price,
    yoy_growth,
)


def test_yoy_growth_basic():
    series = {"2022": 100.0, "2023": 110.0, "2024": 99.0}
    growth = yoy_growth(series)
    assert growth["2023"] == pytest.approx(10.0)
    assert growth["2024"] == pytest.approx(-10.0)
    assert "2022" not in growth  # kein Vorjahr vorhanden


def test_yoy_growth_ignores_zero_base_and_none():
    assert yoy_growth({"2022": 0.0, "2023": 50.0}) == {}
    assert yoy_growth({"2022": None, "2023": 50.0}) == {}
    assert yoy_growth({}) == {}


def test_margin_series():
    margins = margin_series({"2023": 25.0, "2024": 30.0}, {"2023": 100.0, "2024": 120.0})
    assert margins["2023"] == pytest.approx(25.0)
    assert margins["2024"] == pytest.approx(25.0)


def test_margin_series_skips_missing_years():
    margins = margin_series({"2023": 25.0}, {"2024": 100.0})
    assert margins == {}


def test_compute_trends_latest_snapshot():
    financials = {
        "annual": {
            "revenue": {"2023": 100.0, "2024": 120.0},
            "net_income": {"2023": 10.0, "2024": 18.0},
            "gross_profit": {"2024": 48.0},
            "operating_income": {},
            "total_debt": {"2024": 50.0},
            "equity": {"2024": 25.0},
            "free_cash_flow": {"2024": 15.0},
        }
    }
    trends = compute_trends(financials)
    latest = trends["latest"]
    assert latest["year"] == "2024"
    assert latest["revenue"] == pytest.approx(120.0)
    assert latest["revenue_growth_yoy"] == pytest.approx(20.0)
    assert latest["net_income_growth_yoy"] == pytest.approx(80.0)
    assert latest["net_margin"] == pytest.approx(15.0)
    assert latest["debt_to_equity"] == pytest.approx(2.0)


def test_compute_trends_empty_financials():
    trends = compute_trends({"annual": {}})
    assert trends["latest"]["year"] is None
    assert trends["revenue_growth_yoy"] == {}


def test_summarize_price():
    history = [
        {"date": "2025-01-01", "close": 100.0},
        {"date": "2025-01-02", "close": 105.0},
        {"date": "2025-01-03", "close": 110.25},
    ]
    summary = summarize_price(history)
    assert summary["change_pct"] == pytest.approx(10.25)
    assert summary["high"] == pytest.approx(110.25)
    assert summary["low"] == pytest.approx(100.0)
    assert summary["start_date"] == "2025-01-01"


def test_summarize_price_too_short():
    assert summarize_price([]) == {}
    assert summarize_price([{"date": "2025-01-01", "close": 100.0}]) == {}


def test_format_number_german_units():
    assert format_number(1_230_000_000, "USD") == "1,23 Mrd. USD"
    assert format_number(-2_500_000) == "-2,50 Mio."
    assert format_number(None) == "–"


def test_format_pct():
    assert format_pct(12.34) == "+12,3 %"
    assert format_pct(-5.0) == "-5,0 %"
    assert format_pct(None) == "–"
