"""Charts for the README, drawn from the output tables."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import OUT_DIR, ROOT

IMG = ROOT / "images"
TEXT, MUTED, GRID, BLUE = "#191919", "#666666", "#e5e5e5", "#257de0"
GROUPS = {"LOW_DISCHARGED": ("Low urgency, sent home (4 h)", BLUE),
          "HIGH_DISCHARGED": ("High urgency, sent home (8 h)", "#f47230"),
          "ADMITTED": ("Admitted (8 h)", "#00b894")}


def style(ax, grid="y"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis=grid, color=GRID, linewidth=.8)
    ax.set_axisbelow(True)


def title(fig, main, sub):
    fig.text(.02, .965, main, fontsize=12.5, fontweight="bold", color=TEXT, va="top")
    fig.text(.02, .905, sub, fontsize=9.5, color=MUTED, va="top")


def crowding():
    d = pd.read_csv(OUT_DIR / "crowding.csv")
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.bar(d.boarders_band, d.mean_wait_h, width=.55, color=BLUE)
    for x, (h, n) in enumerate(zip(d.mean_wait_h, d.visits)):
        ax.text(x, h + .1, f"{h:.1f} h", ha="center", color=TEXT, fontsize=10)
    ax.set_xticks(range(len(d)), [f"{b}\n{n:,} visits" for b, n in zip(d.boarders_band, d.visits)])
    ax.set_xlabel("Admitted patients still waiting for a bed when the new patient was triaged", color=MUTED, fontsize=9.5)
    ax.set_ylabel("Hours", color=MUTED, fontsize=9)
    style(ax)
    title(fig, f"With 20 or more patients stuck waiting for beds, the wait for a doctor reaches {d.mean_wait_h.iloc[-1]:.1f} hours",
          "Average time from triage to first assessment. Simulated emergency department, Oct 2025 to Sep 2026")
    fig.subplots_adjust(top=.82, bottom=.2, left=.08, right=.98)
    fig.savefig(IMG / "crowding.png", dpi=150)


def by_hour():
    d = pd.read_csv(OUT_DIR / "by_hour.csv")
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for g, (name, c) in GROUPS.items():
        s = d[d.patient_group == g].sort_values("arrival_hour")
        ax.plot(s.arrival_hour, s.within_target * 100, color=c, linewidth=2, marker="o", markersize=4, label=name)
    ax.axhline(90, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(23.4, 96.5, "Target 90%", ha="right", color=MUTED, fontsize=9)
    ax.set_ylim(0, 102)
    ax.set_xticks(range(0, 24, 3), ["12 a.m.", "3", "6", "9", "12 p.m.", "3", "6", "9"])
    ax.set_xlabel("Hour of arrival", color=MUTED, fontsize=9.5)
    ax.set_ylabel("Percent within target", color=MUTED, fontsize=9)
    style(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.16), ncol=3, frameon=False, fontsize=9, labelcolor=TEXT)
    low = d[d.patient_group == "LOW_DISCHARGED"].set_index("arrival_hour").within_target
    title(fig, f"Only {low[0]:.0%} of low-urgency patients arriving at midnight finish in time",
          "Share of visits finished within Ontario's target time, by hour of arrival. Simulated")
    fig.subplots_adjust(top=.83, bottom=.24, left=.08, right=.98)
    fig.savefig(IMG / "by_hour.png", dpi=150)


def scenarios():
    d = pd.read_csv(OUT_DIR / "scenario_summary.csv")
    d = d[d.scenario != "Today"].sort_values("adm_within_change")
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 4.4), sharey=True, sharex=True)
    for ax, (k, name) in zip(axes, [("adm", "Admitted, within 8 h"), ("high", "High urgency, within 8 h"),
                                    ("low", "Low urgency, within 4 h")]):
        v, e = d[f"{k}_within_change"] * 100, d[f"{k}_within_change_se"] * 196
        ax.barh(d.scenario, v, height=.5, color=BLUE, xerr=e, error_kw={"ecolor": TEXT, "elinewidth": 1})
        ax.axvline(0, color=MUTED, linewidth=1)
        for y, (a, b) in enumerate(zip(v, e)):
            right = a >= 0
            ax.text(a + (b + .35 if right else -b - .35), y, f"{a:+.1f}", va="center", ha="left" if right else "right",
                    color=TEXT, fontsize=9)
        ax.set_title(name, fontsize=10, color=TEXT, loc="left")
        style(ax, "x")
    axes[0].set_xlim(-6, 14)
    axes[0].tick_params(axis="y", labelcolor=TEXT)
    fig.supxlabel("Change in the share within target, percentage points (line: 95% interval over 20 simulated years)",
                  fontsize=9, color=MUTED)
    title(fig, "More inpatient beds help every group; a second overnight doctor helps low-urgency patients about as much",
          "Each change tested alone against today, on the same simulated patients")
    fig.subplots_adjust(top=.78, bottom=.16, left=.27, right=.99, wspace=.08)
    fig.savefig(IMG / "scenarios.png", dpi=150)


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    crowding(), by_hour(), scenarios()
