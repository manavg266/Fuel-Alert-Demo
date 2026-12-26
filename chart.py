"""Draws one truck's fuel level, with parked periods and alerts marked."""
import matplotlib.dates as mdates
import pandas as pd
from matplotlib.figure import Figure

INK, MUTED, GRID = "#1f1f1e", "#6b6a66", "#e6e5e0"


LABELS = {"Sensor fault": "Sensor fault", "Short refuel": "{:.0f} L short"}


def fuel_chart(df, alerts):
    # Missing readings become gaps in the line
    every = pd.date_range(df["time"].min(), df["time"].max(), freq="5min", name="time")
    df = df.set_index("time").reindex(every).reset_index()
    df[["truck", "speed_kmh"]] = df[["truck", "speed_kmh"]].ffill()
    fig = Figure(figsize=(10, 4.2), dpi=150, layout="constrained")
    ax = fig.subplots()
    ax.fill_between(df["time"], 0, 1, where=df["speed_kmh"] <= 2, color="#eeede9",
                    transform=ax.get_xaxis_transform(), linewidth=0, label="Parked")
    ax.plot(df["time"], df["fuel_litres"], color="#2a78d6", linewidth=1.6, label="Fuel reading")

    for i, (_, a) in enumerate(alerts.iterrows()):
        y = df.loc[df["time"] == a["end"], "fuel_litres"].iloc[0]
        ax.plot(a["end"], y, "v", color="#d03b3b", markersize=11, markeredgecolor="white",
                label="Alert" if i == 0 else None, zorder=5, clip_on=False)
        # Keep the label clear of the line
        offset, align = {"Sensor fault": ((12, 12), "left"), "Short refuel": ((0, 10), "center"),
                         "Slow loss": ((4, -26), "right")}.get(a["type"], ((0, -26), "center"))
        ax.annotate(LABELS.get(a["type"], "{:.0f} L lost").format(a["litres"]), (a["end"], y), xytext=offset, ha=align,
                    textcoords="offset points", color=INK, fontsize=10, fontweight="bold")

    ax.set_ylim(0, 310)
    ax.set_xlim(df["time"].iloc[0], df["time"].iloc[-1])
    ax.set_ylabel("Fuel (litres)", color=MUTED)
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.set_title(f"{df['truck'].iloc[0]}: simulated data", loc="left", color=INK, fontsize=12)
    ax.legend(loc="lower right", bbox_to_anchor=(1, 1), ncol=3, frameon=False, fontsize=9)
    return fig
