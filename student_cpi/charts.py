"""Plotly figures for the app. Each function takes data and returns a figure."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

# Colour follows the series, in every chart: the student basket is always
# blue, and the headline CPI is always grey because it is the benchmark.
BLUE = "#257de0"
NEUTRAL = "#9c9c9c"
SERIES_COLOURS = {"Student basket": BLUE, "Headline CPI (All-items)": NEUTRAL}
GRID = "rgba(128,128,128,0.2)"
ZERO_LINE = "rgba(128,128,128,0.6)"


def _base_layout(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        showlegend=False,
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def _two_lines(
    student: pd.Series, headline: pd.Series, hover: str, label_format: str
) -> go.Figure:
    """Student basket and headline CPI on one axis, with the last value labelled."""
    series = {"Student basket": student.dropna(), "Headline CPI (All-items)": headline.dropna()}
    fig = go.Figure()
    for name, values in series.items():
        fig.add_trace(
            go.Scatter(
                x=values.index,
                y=values.values,
                name=name,
                mode="lines",
                line=dict(color=SERIES_COLOURS[name], width=2),
                hovertemplate=hover,
            )
        )

    # Label only the end of each line. The higher line gets its label above
    # the point and the lower one below, so the two never sit on each other.
    student_is_higher = series["Student basket"].iloc[-1] >= series["Headline CPI (All-items)"].iloc[-1]
    for name, values in series.items():
        above = student_is_higher == (name == "Student basket")
        fig.add_trace(
            go.Scatter(
                x=[values.index[-1]],
                y=[values.iloc[-1]],
                mode="markers",
                marker=dict(color=SERIES_COLOURS[name], size=8),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        fig.add_annotation(
            x=values.index[-1],
            y=values.iloc[-1],
            text=label_format.format(values.iloc[-1]),
            showarrow=False,
            xanchor="left",
            xshift=8,
            yanchor="bottom" if above else "top",
            font=dict(size=12),
        )

    fig = _base_layout(fig)
    fig.update_layout(
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=dict(l=10, r=55, t=50, b=10),  # room on the right for the end labels
    )
    return fig


def index_lines(student: pd.Series, headline: pd.Series, base_month: pd.Timestamp) -> go.Figure:
    """Both price indexes, each set to 100 in the base month."""
    fig = _two_lines(student, headline, hover="%{y:.1f}", label_format="{:.1f}")
    fig.update_yaxes(title_text=f"Index ({base_month:%b %Y} = 100)")
    return fig


def yoy_lines(student_yoy: pd.Series, headline_yoy: pd.Series) -> go.Figure:
    """Year-over-year inflation for the student basket and the headline CPI."""
    fig = _two_lines(student_yoy, headline_yoy, hover="%{y:.1f}%", label_format="{:.1f}%")
    fig.update_yaxes(
        title_text="Change from a year earlier",
        ticksuffix="%",
        zeroline=True,
        zerolinecolor=ZERO_LINE,
        zerolinewidth=1,
    )
    return fig


def contribution_bars(contributions: pd.DataFrame, short_names: dict[str, str]) -> go.Figure:
    """Each component's contribution to the gap, largest at the top.

    One colour for every bar: they all measure the same thing, and the
    direction (left or right of zero) already shows the sign.
    """
    table = contributions.sort_values("contribution")  # plotly draws bottom-up
    labels = [short_names.get(name, name) for name in table["component"]]
    values = table["contribution"]

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=BLUE, cornerradius=4),
            # "+ 0.0" turns a rounded -0.0 into 0.0 so no label reads "-0.0".
            text=[f"{round(v, 1) + 0.0:+.1f}" for v in values],
            textposition="outside",
            textfont=dict(size=12),
            cliponaxis=False,
            customdata=table[["share", "change_pct"]].to_numpy(),
            hovertemplate=(
                "%{y}: %{x:+.2f} points<br>"
                "budget share %{customdata[0]:.0%}, price change %{customdata[1]:+.1f}%"
                "<extra></extra>"
            ),
        )
    )
    fig = _base_layout(fig)
    fig.update_layout(bargap=0.45, hovermode="closest")

    # Horizontal bars: the value axis is x, so the gridlines go there. Pad the
    # axis so the value labels at the bar ends are not cut off.
    span = max(values.max(), 0) - min(values.min(), 0)
    pad = max(span * 0.12, 0.05)
    fig.update_xaxes(
        title_text="Contribution to the gap (percentage points)",
        range=[min(values.min(), 0) - pad, max(values.max(), 0) + pad],
        showgrid=True,
        gridcolor=GRID,
        zeroline=True,
        zerolinecolor=ZERO_LINE,
        zerolinewidth=1,
    )
    fig.update_yaxes(showgrid=False)
    return fig
