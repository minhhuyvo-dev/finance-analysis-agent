"""Streamlit-Dashboard: Hauptoberfläche des Finance Analysis Agent.

Start:  streamlit run dashboard.py

Das Dashboard ist eine reine Präsentationsschicht: Die gesamte Logik
liegt im Agenten (agent.py). Dadurch zeigen CLI und Dashboard garantiert
dieselben Ergebnisse und die Logik bleibt ohne UI testbar.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import config
from agent import run_analysis
from analyzer import format_number, format_pct
from errors import AgentError

# Farbrollen (validierte Standard-Palette): Serie 1 = Blau, Serie 2 = Aqua,
# Status: positiv/negativ/neutral. Ein Chart = eine Achse, kein Dual-Axis.
COLOR_SERIES_1 = "#2a78d6"
COLOR_SERIES_2 = "#1baf7a"
COLOR_POSITIVE = "#0ca30c"
COLOR_NEGATIVE = "#d03b3b"
COLOR_NEUTRAL = "#898781"
COLOR_GRID = "#e1e0d9"

st.set_page_config(page_title="Finance Analysis Agent", page_icon="📊", layout="wide")


def _base_layout(fig: go.Figure, height: int = 360) -> go.Figure:
    """Einheitliches, zurückhaltendes Chart-Layout (dezente Grids, keine Ränder)."""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif"),
        hovermode="x unified",
        showlegend=False,
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor=COLOR_GRID, gridwidth=1, zeroline=False)
    return fig


def price_chart(result: dict) -> go.Figure | None:
    history = result.get("price_history") or []
    if not history:
        return None
    df = pd.DataFrame(history)
    fig = go.Figure(go.Scatter(
        x=df["date"], y=df["close"], mode="lines", name="Schlusskurs",
        line=dict(color=COLOR_SERIES_1, width=2),
        hovertemplate="%{x}<br>%{y:.2f}<extra></extra>",
    ))
    fig.update_layout(title=f"Kursverlauf ({result.get('currency') or 'Kurs'})")
    return _base_layout(fig)


def fundamentals_chart(result: dict) -> go.Figure | None:
    """Umsatz (Balken) und Nettomarge (Linie) als zwei gestapelte Panels.

    Bewusst KEIN Dual-Axis-Chart: zwei Messgrößen mit verschiedenen Skalen
    bekommen zwei eigene Achsenbereiche mit gemeinsamer X-Achse.
    """
    annual = result.get("financials", {}).get("annual", {})
    revenue = annual.get("revenue", {})
    if not revenue:
        return None
    years = sorted(revenue)
    margins = result.get("trends", {}).get("net_margin", {})

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14,
                        subplot_titles=("Umsatz pro Jahr", "Nettomarge (%)"))
    fig.add_trace(go.Bar(
        x=years, y=[revenue[y] for y in years], name="Umsatz",
        marker=dict(color=COLOR_SERIES_1, cornerradius=4),
        hovertemplate="%{x}: %{y:,.0f}<extra></extra>",
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=years, y=[margins.get(y) for y in years], name="Nettomarge",
        mode="lines+markers",
        line=dict(color=COLOR_SERIES_2, width=2), marker=dict(size=8),
        hovertemplate="%{x}: %{y:.1f} %<extra></extra>",
    ), row=2, col=1)
    return _base_layout(fig, height=460)


def sentiment_chart(result: dict) -> go.Figure | None:
    summary = result.get("sentiment", {}).get("summary", {}) or {}
    if not summary.get("total"):
        return None
    labels = ["🟢 Positiv", "⚪ Neutral", "🔴 Negativ"]
    values = [summary.get("positive", 0), summary.get("neutral", 0), summary.get("negative", 0)]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h",
        marker=dict(color=[COLOR_POSITIVE, COLOR_NEUTRAL, COLOR_NEGATIVE], cornerradius=4),
        text=values, textposition="outside",
        hovertemplate="%{y}: %{x}<extra></extra>",
    ))
    fig.update_layout(title="News-Sentiment (Anzahl Schlagzeilen)")
    fig = _base_layout(fig, height=240)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(gridcolor=COLOR_GRID)
    fig.update_yaxes(showgrid=False)
    return fig


def metrics_row(result: dict) -> None:
    latest = result.get("trends", {}).get("latest", {}) or {}
    price = result.get("price_summary", {}) or {}
    currency = result.get("currency", "")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(f"Umsatz ({latest.get('year', '?')})",
                format_number(latest.get("revenue"), currency),
                format_pct(latest.get("revenue_growth_yoy")))
    col2.metric("Nettogewinn",
                format_number(latest.get("net_income"), currency),
                format_pct(latest.get("net_income_growth_yoy")))
    col3.metric("Nettomarge", format_pct(latest.get("net_margin")).lstrip("+"))
    col4.metric("Kurs (Periodenende)",
                f"{price.get('end_price', '–')} {currency}",
                format_pct(price.get("change_pct")))


def annual_table(result: dict) -> pd.DataFrame | None:
    annual = result.get("financials", {}).get("annual", {})
    if not annual.get("revenue"):
        return None
    trends = result.get("trends", {})
    years = sorted(annual["revenue"])
    rows = {
        "Umsatz": [format_number(annual["revenue"].get(y), "") for y in years],
        "Umsatzwachstum YoY": [format_pct(trends.get("revenue_growth_yoy", {}).get(y)) for y in years],
        "Nettogewinn": [format_number(annual.get("net_income", {}).get(y), "") for y in years],
        "Bruttomarge": [format_pct(trends.get("gross_margin", {}).get(y)) for y in years],
        "Nettomarge": [format_pct(trends.get("net_margin", {}).get(y)) for y in years],
        "Debt/Equity": [
            f"{v:.2f}".replace(".", ",") if (v := trends.get("debt_to_equity", {}).get(y)) is not None else "–"
            for y in years
        ],
        "Free Cashflow": [format_number(annual.get("free_cash_flow", {}).get(y), "") for y in years],
    }
    return pd.DataFrame(rows, index=years).T


def render_result(result: dict) -> None:
    st.subheader(f"{result.get('name')} ({result.get('ticker')})")
    caption_bits = [f"Erstellt: {result.get('generated_at')}"]
    if result.get("from_cache"):
        caption_bits.append("aus lokalem Cache")
    if result.get("demo"):
        caption_bits.append("DEMO-MODUS – fiktive Daten")
    st.caption(" · ".join(caption_bits))

    for warning in result.get("warnings", []):
        st.warning(warning)

    metrics_row(result)

    chart_col, side_col = st.columns([3, 2])
    with chart_col:
        fig = price_chart(result)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Keine Kursdaten verfügbar.")
    with side_col:
        fig = sentiment_chart(result)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Keine News für die Sentiment-Analyse gefunden.")
        method = result.get("sentiment", {}).get("method")
        if method:
            st.caption(f"Sentiment-Methode: {method}")

    fig = fundamentals_chart(result)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True)

    table = annual_table(result)
    if table is not None:
        st.markdown("**Kennzahlen pro Geschäftsjahr** "
                    f"(in {result.get('currency') or 'Berichtswährung'})")
        st.dataframe(table, use_container_width=True)

    st.divider()
    st.markdown(result.get("report_markdown", "_Kein Report vorhanden._"))

    with st.expander("🔎 Agenten-Schritte (Nachvollziehbarkeit)"):
        for step in result.get("steps", []):
            icon = {"ok": "✅", "fehler": "❌", "leer": "➖", "übersprungen": "⏭️"}.get(step["status"], "•")
            st.write(f"{icon} **{step['name']}** – {step.get('detail') or step['status']}")

    with st.expander("📰 Alle Schlagzeilen mit Links"):
        for item in result.get("sentiment", {}).get("items", []):
            icon = {"positive": "🟢", "negative": "🔴"}.get(item.get("sentiment"), "⚪")
            title = item["title"]
            link = item.get("link")
            source = f" _({item.get('source')})_" if item.get("source") else ""
            st.markdown(f"{icon} [{title}]({link}){source}" if link else f"{icon} {title}{source}")


def main() -> None:
    st.title("📊 Finance Analysis Agent")
    st.caption("Autonomer Investment-Insight-Agent · yfinance + Google News + Gemini "
               "· Lern-/Demo-Projekt")

    with st.sidebar:
        st.header("Einstellungen")
        demo_mode = st.toggle(
            "Demo-Modus", value=False,
            help="Zeigt ein vorgefertigtes Beispielergebnis ohne API-Aufrufe – "
                 "ideal für Vorführungen ohne API-Key oder bei Rate-Limits.")
        use_cache = st.toggle(
            "Lokalen Cache nutzen", value=True,
            help="Wiederholte Anfragen pro Ticker kommen aus dem JSON-Cache und "
                 "schonen das Gemini-Rate-Limit.")
        st.divider()
        st.markdown(config.DISCLAIMER)

    with st.form("analyse_form"):
        query = st.text_input(
            "Firmenname oder Ticker",
            placeholder="z.B. Apple, MSFT, SAP.DE …",
            disabled=demo_mode,
        )
        submitted = st.form_submit_button("🚀 Analyse starten", type="primary",
                                          use_container_width=True)

    if submitted:
        if not demo_mode and not query.strip():
            st.error("Bitte einen Firmennamen oder Ticker eingeben "
                     "(oder den Demo-Modus aktivieren).")
        else:
            try:
                with st.spinner("Agent arbeitet: Daten abrufen → analysieren → "
                                "Sentiment → KI-Report …"):
                    st.session_state["result"] = run_analysis(
                        query.strip() or "demo",
                        use_cache=use_cache,
                        demo_mode=demo_mode,
                    )
            except AgentError as exc:
                st.session_state.pop("result", None)
                st.error(f"{exc}")

    if "result" in st.session_state:
        render_result(st.session_state["result"])
    else:
        st.info("Firmenname oder Ticker eingeben und **Analyse starten** – "
                "oder in der Seitenleiste den **Demo-Modus** aktivieren.")


if __name__ == "__main__":
    main()
