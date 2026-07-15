"""Kennzahlen-Analyse: Trends, Margen, Kurs-Zusammenfassung.

Bewusst reine Funktionen ohne I/O und ohne externe Abhängigkeiten:
Eingabe sind die dicts aus data_fetcher, Ausgabe wieder dicts. Dadurch
sind alle Berechnungen deterministisch und ohne Netzwerk/Mocks testbar.
"""

import math


def _clean(series: dict) -> dict[str, float]:
    """Filtert None/NaN heraus und normalisiert Keys auf Strings."""
    out = {}
    for year, value in (series or {}).items():
        if value is None:
            continue
        value = float(value)
        if math.isnan(value):
            continue
        out[str(year)] = value
    return out


def yoy_growth(series: dict) -> dict[str, float]:
    """Wachstum gegenüber Vorjahr in Prozent, pro Jahr mit Vorjahresbasis."""
    data = _clean(series)
    years = sorted(data)
    growth = {}
    for prev, cur in zip(years, years[1:]):
        base = data[prev]
        if base == 0:
            continue
        growth[cur] = round((data[cur] - base) / abs(base) * 100, 2)
    return growth


def margin_series(numerator: dict, revenue: dict) -> dict[str, float]:
    """Marge in Prozent pro Jahr (z.B. Nettomarge = Gewinn / Umsatz)."""
    num, rev = _clean(numerator), _clean(revenue)
    return {
        year: round(num[year] / rev[year] * 100, 2)
        for year in sorted(set(num) & set(rev))
        if rev[year] != 0
    }


def ratio_series(numerator: dict, denominator: dict) -> dict[str, float]:
    """Verhältnis pro Jahr (z.B. Verschuldungsgrad = Schulden / Eigenkapital)."""
    num, den = _clean(numerator), _clean(denominator)
    return {
        year: round(num[year] / den[year], 2)
        for year in sorted(set(num) & set(den))
        if den[year] > 0
    }


def _latest(series: dict) -> tuple[str | None, float | None]:
    data = _clean(series)
    if not data:
        return None, None
    year = max(data)
    return year, data[year]


def compute_trends(financials: dict) -> dict:
    """Berechnet alle Trend-Reihen und einen Snapshot des letzten Geschäftsjahres."""
    annual = financials.get("annual", {})
    revenue = annual.get("revenue", {})
    net_income = annual.get("net_income", {})

    trends = {
        "revenue_growth_yoy": yoy_growth(revenue),
        "net_income_growth_yoy": yoy_growth(net_income),
        "gross_margin": margin_series(annual.get("gross_profit", {}), revenue),
        "operating_margin": margin_series(annual.get("operating_income", {}), revenue),
        "net_margin": margin_series(net_income, revenue),
        "debt_to_equity": ratio_series(annual.get("total_debt", {}), annual.get("equity", {})),
        "fcf_margin": margin_series(annual.get("free_cash_flow", {}), revenue),
    }

    latest_year, latest_revenue = _latest(revenue)
    _, latest_net_income = _latest(net_income)
    _, latest_fcf = _latest(annual.get("free_cash_flow", {}))
    trends["latest"] = {
        "year": latest_year,
        "revenue": latest_revenue,
        "revenue_growth_yoy": trends["revenue_growth_yoy"].get(latest_year) if latest_year else None,
        "net_income": latest_net_income,
        "net_income_growth_yoy": trends["net_income_growth_yoy"].get(latest_year) if latest_year else None,
        "net_margin": trends["net_margin"].get(latest_year) if latest_year else None,
        "gross_margin": trends["gross_margin"].get(latest_year) if latest_year else None,
        "debt_to_equity": trends["debt_to_equity"].get(latest_year) if latest_year else None,
        "free_cash_flow": latest_fcf,
    }
    return trends


def summarize_price(history: list[dict]) -> dict:
    """Fasst den Kursverlauf zusammen: Veränderung, Hoch/Tief, Tagesvolatilität."""
    closes = [point["close"] for point in history if point.get("close") is not None]
    if len(closes) < 2:
        return {}
    daily_returns = [
        (cur - prev) / prev
        for prev, cur in zip(closes, closes[1:])
        if prev != 0
    ]
    mean = sum(daily_returns) / len(daily_returns)
    variance = sum((r - mean) ** 2 for r in daily_returns) / len(daily_returns)
    return {
        "start_date": history[0]["date"],
        "end_date": history[-1]["date"],
        "start_price": round(closes[0], 2),
        "end_price": round(closes[-1], 2),
        "change_pct": round((closes[-1] - closes[0]) / closes[0] * 100, 2),
        "high": round(max(closes), 2),
        "low": round(min(closes), 2),
        "volatility_daily_pct": round(math.sqrt(variance) * 100, 2),
    }


def format_number(value, currency: str = "") -> str:
    """Formatiert große Zahlen lesbar (deutsch): 1,23 Bio. / 45,6 Mrd. / 789 Mio."""
    if value is None:
        return "–"
    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    for threshold, suffix in ((1e12, "Bio."), (1e9, "Mrd."), (1e6, "Mio."), (1e3, "Tsd.")):
        if magnitude >= threshold:
            formatted = f"{magnitude / threshold:.2f}".replace(".", ",")
            return f"{sign}{formatted} {suffix} {currency}".strip()
    formatted = f"{magnitude:.2f}".replace(".", ",")
    return f"{sign}{formatted} {currency}".strip()


def format_pct(value) -> str:
    if value is None:
        return "–"
    return f"{value:+.1f} %".replace(".", ",")
