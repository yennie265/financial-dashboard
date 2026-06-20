from dash import Dash, html, dcc, Input, Output, no_update
import plotly.graph_objects as go
from data import get_data, SEGMENTS

app = Dash(__name__)

# ── Dropdown options ──────────────────────────────────────────────────────────

SEGMENT_OPTIONS = [{"label": s, "value": s} for s in SEGMENTS]

PERIOD_OPTIONS = [
    {"label": "Last 3 months",  "value": 3},
    {"label": "Last 6 months",  "value": 6},
    {"label": "Last 12 months", "value": 12},
]

# ── Layout ────────────────────────────────────────────────────────────────────

app.layout = html.Div(
    id="page",
    children=[

        # Header
        html.Header(
            className="header",
            children=[
                html.H1("Financial Risk Dashboard"),
                html.P("Portfolio risk KPIs across banking segments · 2025"),
            ],
        ),

        # Filters row
        html.Div(
            className="filters",
            children=[
                html.Div(
                    className="filter-group",
                    children=[
                        html.Label("Segment", htmlFor="segment-filter"),
                        dcc.Dropdown(
                            id="segment-filter",
                            options=SEGMENT_OPTIONS,
                            value=SEGMENTS,
                            multi=True,
                            placeholder="Select segment(s)…",
                            clearable=False,
                        ),
                    ],
                ),
                html.Div(
                    className="filter-group",
                    children=[
                        html.Label("Time Period", htmlFor="period-filter"),
                        dcc.Dropdown(
                            id="period-filter",
                            options=PERIOD_OPTIONS,
                            value=12,
                            multi=False,
                            clearable=False,
                        ),
                    ],
                ),
            ],
        ),

        # KPI cards
        html.Section(
            className="kpi-row",
            children=[
                html.Div(id="kpi-portfolio", className="kpi-card", children="Portfolio Value"),
                html.Div(id="kpi-npl",       className="kpi-card", children="NPL Rate"),
                html.Div(id="kpi-var",        className="kpi-card", children="VaR"),
                html.Div(id="kpi-car",        className="kpi-card", children="CAR"),
            ],
        ),

        # Charts
        html.Section(
            className="charts",
            children=[
                html.Div(
                    id="chart-portfolio-trend",
                    className="chart-card",
                    children="Chart · Portfolio Value Over Time",
                ),
                html.Div(
                    id="chart-npl-var",
                    className="chart-card",
                    children="Chart · NPL Rate vs VaR by Segment",
                ),
                html.Div(
                    id="chart-car",
                    className="chart-card",
                    children="Chart · Capital Adequacy Ratio Trend",
                ),
            ],
        ),
    ],
)

# ── Formatting helpers ────────────────────────────────────────────────────────

def _fmt_currency(value: float) -> str:
    if abs(value) >= 1_000_000_000:
        return f"£{value / 1_000_000_000:.2f}bn"
    if abs(value) >= 1_000_000:
        return f"£{value / 1_000_000:.1f}m"
    return f"£{value:,.0f}"


def _fmt_pct(value: float) -> str:
    """Format a decimal rate (e.g. 0.032) as a percentage string."""
    return f"{value * 100:.1f}%"


def _fmt_pct_direct(value: float) -> str:
    """Format a value already expressed as a percentage (e.g. 18.0 → '18.0%')."""
    return f"{value:.1f}%"


def _kpi_children(
    label: str,
    value_str: str,
    delta: float,
    is_currency: bool,
    positive_is_good: bool = True,
    pct_direct: bool = False,
) -> list:
    if is_currency:
        delta_abs = _fmt_currency(abs(delta))
    elif pct_direct:
        delta_abs = _fmt_pct_direct(abs(delta))
    else:
        delta_abs = _fmt_pct(abs(delta))
    sign = "+" if delta >= 0 else "−"
    delta_str = f"{sign}{delta_abs}"

    is_good = (delta >= 0) == positive_is_good
    colour = "#2ecc71" if is_good else "#e74c3c"

    return [
        html.P(label,      className="kpi-label"),
        html.P(value_str,  className="kpi-value"),
        html.P(delta_str,  className="kpi-delta", style={"color": colour}),
    ]


# ── Callback ──────────────────────────────────────────────────────────────────

REGULATORY_MIN = 0.125


@app.callback(
    Output("kpi-portfolio",         "children"),
    Output("kpi-npl",               "children"),
    Output("kpi-var",               "children"),
    Output("kpi-car",               "children"),
    Output("chart-portfolio-trend", "children"),
    Output("chart-npl-var",         "children"),
    Output("chart-car",             "children"),
    Input("segment-filter",         "value"),
    Input("period-filter",          "value"),
)
def update_dashboard(segments: list, n_months: int) -> tuple:
    """Update all KPI cards and charts from dropdown selections."""
    if not segments:
        return (no_update,) * 7

    df = get_data(segments=segments, n_months=n_months)
    sorted_months = sorted(df["month"].unique())
    latest_month, previous_month = sorted_months[-1], sorted_months[-2]

    monthly = df.groupby("month", sort=True).agg(
        portfolio_value=("portfolio_value", "sum"),
        npl_rate=("npl_rate", "mean"),
        var=("var", "mean"),
        car=("car", "mean"),
    )
    latest   = monthly.loc[latest_month]
    previous = monthly.loc[previous_month]

    # KPI cards
    kpi_portfolio = _kpi_children(
        "Portfolio Value", _fmt_currency(latest["portfolio_value"]),
        latest["portfolio_value"] - previous["portfolio_value"],
        is_currency=True, positive_is_good=True,
    )
    kpi_npl = _kpi_children(
        "NPL Rate", _fmt_pct(latest["npl_rate"]),
        latest["npl_rate"] - previous["npl_rate"],
        is_currency=False, positive_is_good=False,
    )
    kpi_var = _kpi_children(
        "Value at Risk (VaR)", _fmt_pct_direct(latest["var"]),
        latest["var"] - previous["var"],
        is_currency=False, positive_is_good=False, pct_direct=True,
    )
    kpi_car = _kpi_children(
        "Capital Adequacy Ratio", _fmt_pct(latest["car"]),
        latest["car"] - previous["car"],
        is_currency=False, positive_is_good=True,
    )

    # Chart 1 — Portfolio value line chart per segment
    fig_portfolio = go.Figure()
    for seg in segments:
        seg_df = df[df["segment"] == seg].sort_values("month")
        fig_portfolio.add_trace(go.Scatter(
            x=seg_df["month"], y=seg_df["portfolio_value"] / 1e9,
            mode="lines+markers", name=seg,
        ))
    fig_portfolio.update_layout(
        title="Portfolio Value Over Time",
        xaxis_title="Month", yaxis_title="Portfolio Value",
        yaxis_tickprefix="£", yaxis_ticksuffix="bn", yaxis_tickformat=".2f",
        legend_title="Segment", hovermode="x unified",
    )

    # Chart 2 — VaR bar chart per segment
    fig_var = go.Figure()
    for seg in segments:
        seg_df = df[df["segment"] == seg].sort_values("month")
        fig_var.add_trace(go.Bar(
            x=seg_df["month"], y=seg_df["var"], name=seg,
        ))
    fig_var.update_layout(
        title="Value at Risk (VaR) by Segment",
        xaxis_title="Month", yaxis_title="VaR (%)",
        yaxis_tickformat=".1f", yaxis_ticksuffix="%", barmode="group",
        legend_title="Segment", hovermode="x unified",
    )

    # Chart 3 — CAR line chart with regulatory minimum
    fig_car = go.Figure()
    for seg in segments:
        seg_df = df[df["segment"] == seg].sort_values("month")
        fig_car.add_trace(go.Scatter(
            x=seg_df["month"], y=seg_df["car"],
            mode="lines+markers", name=seg,
        ))
    fig_car.add_hline(
        y=REGULATORY_MIN, line_dash="dash", line_color="red",
        annotation_text="Regulatory minimum (12.5%)",
        annotation_position="bottom right",
    )
    fig_car.update_layout(
        title="Capital Adequacy Ratio (CAR) Over Time",
        xaxis_title="Month", yaxis_title="CAR",
        yaxis_tickformat=".1%",
        legend_title="Segment", hovermode="x unified",
    )

    return (
        kpi_portfolio,
        kpi_npl,
        kpi_var,
        kpi_car,
        dcc.Graph(figure=fig_portfolio),
        dcc.Graph(figure=fig_var),
        dcc.Graph(figure=fig_car),
    )


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True)
