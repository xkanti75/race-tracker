"""Plotly figures. Each function takes prepared data and returns a figure."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from race_tracker.config import DISTANCES
from race_tracker.formatting import format_date, format_time, to_unit_pace, unit_label
from race_tracker.metrics import PersonalRecord

# A distance keeps its color whatever the filters show. The order was checked for
# color-blind separation; markers differ in shape too, so color is never the only cue.
DISTANCE_COLORS = dict(zip(DISTANCES, ["#257de0", "#f47230", "#00b894", "#f2a600"]))
_SYMBOLS = dict(zip(DISTANCES, ["circle", "square", "diamond", "triangle-up"]))

_INK, _MUTED, _GRID, _AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
_FASTER, _SLOWER = "#257de0", "#ec4647"
_FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def _layout(figure: go.Figure, height: int, y_title: str) -> go.Figure:
    figure.update_layout(
        height=height,
        margin={"l": 8, "r": 16, "t": 32, "b": 8},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": _FONT, "color": _MUTED, "size": 13},
        hoverlabel={"bgcolor": "#ffffff", "bordercolor": _AXIS, "font": {"color": _INK}},
        legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
    )
    figure.update_xaxes(showgrid=False, linecolor=_AXIS, automargin=True)
    figure.update_yaxes(
        title={"text": y_title}, gridcolor=_GRID, zeroline=False, automargin=True
    )
    return figure


def _pace_ticks(low: float, high: float, target: int = 6) -> dict:
    """Tick marks on round m:ss values, since Plotly has no duration axis."""
    step = next((s for s in (5, 10, 15, 30, 60, 120, 300) if (high - low) / s <= target), 600)
    values = np.arange(np.floor(low / step) * step, high + step, step)
    return {"tickvals": values, "ticktext": [format_time(v) if v else "0" for v in values]}


def pace_over_time(
    races: pd.DataFrame, records: dict[str, PersonalRecord], units: str
) -> go.Figure:
    unit = unit_label(units)
    figure = go.Figure()
    for distance in DISTANCES:
        runs = races[races["distance"] == distance].sort_values("date", kind="stable")
        if runs.empty:
            continue
        is_pr = runs.index == records[distance].index
        pace = to_unit_pace(runs["pace"], units)
        figure.add_scatter(
            x=runs["date"],
            y=pace,
            name=distance,
            mode="lines+markers+text",
            line={"color": DISTANCE_COLORS[distance], "width": 2},
            marker={
                "symbol": ["star" if pr else _SYMBOLS[distance] for pr in is_pr],
                "size": [18 if pr else 12 for pr in is_pr],
                "opacity": 1,
                "color": DISTANCE_COLORS[distance],
                "line": {"color": "#ffffff", "width": 2},
            },
            text=[
                f"PR {format_time(seconds)}" if pr else ""
                for seconds, pr in zip(runs["finish_seconds"], is_pr)
            ],
            textposition="top center",
            textfont={"color": _INK, "size": 12},
            cliponaxis=False,
            customdata=[
                (name, format_date(day), format_time(seconds), format_time(p), course)
                for name, day, seconds, p, course in zip(
                    runs["race_name"], runs["date"], runs["finish_seconds"], pace,
                    runs["course_type"],
                )
            ],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>"
                f"{distance} in %{{customdata[2]}}<br>%{{customdata[3]}} /{unit}, "
                "%{customdata[4]}<extra></extra>"
            ),
        )
    _layout(figure, 460, f"Pace (min/{unit}), faster is higher")
    paces = to_unit_pace(races["pace"], units)
    figure.update_yaxes(autorange="reversed", **_pace_ticks(paces.min(), paces.max()))
    figure.update_layout(showlegend=True, hovermode="closest")
    return figure


def course_bars(table: pd.DataFrame, units: str) -> go.Figure:
    """Average pace by course type. `table` comes from metrics.pace_by_course."""
    unit = unit_label(units)
    pace = to_unit_pace(table["pace"], units)
    labels = [format_time(value) for value in pace]
    figure = go.Figure(
        go.Bar(
            x=table.index,
            y=pace,
            width=min(0.35, 0.09 * len(table)),
            marker={"color": _FASTER, "cornerradius": 4},
            text=labels,
            textposition="outside",
            constraintext="none",
            textfont={"color": _INK},
            cliponaxis=False,
            customdata=table["races"],
            hovertemplate=f"<b>%{{x}}</b><br>%{{text}} /{unit}<br>Races: %{{customdata}}<extra></extra>",
        )
    )
    _layout(figure, 360, f"Average pace (min/{unit})")
    top = pace.max()
    figure.update_yaxes(range=[0, top * 1.12], **_pace_ticks(0, top))
    return figure


def temperature_bars(table: pd.DataFrame, units: str) -> go.Figure:
    """Pace versus average by band. `table` comes from metrics.pace_by_temperature."""
    unit = unit_label(units)
    difference = to_unit_pace(table["difference"], units)
    labels = [
        f"{abs(value):.0f} s {'slower' if value > 0 else 'faster'}" if round(value) else "Average"
        for value in difference
    ]
    figure = go.Figure(
        go.Bar(
            x=table.index,
            y=difference,
            width=min(0.35, 0.09 * len(table)),
            marker={
                "color": [_SLOWER if value > 0 else _FASTER for value in difference],
                "cornerradius": 4,
            },
            text=labels,
            textposition="outside",
            constraintext="none",
            textfont={"color": _INK},
            cliponaxis=False,
            customdata=table["races"],
            hovertemplate=f"<b>%{{x}}</b><br>%{{text}} per {unit}<br>Races: %{{customdata}}<extra></extra>",
        )
    )
    _layout(figure, 360, f"Seconds per {unit} vs my average")
    reach = max(abs(difference).max(), 1)
    low, high = min(difference.min(), 0), max(difference.max(), 0)
    figure.update_yaxes(
        range=[low - reach * 0.2, high + reach * 0.2],
        zeroline=True, zerolinecolor=_AXIS, zerolinewidth=1,
    )
    figure.update_xaxes(showline=False)
    return figure
