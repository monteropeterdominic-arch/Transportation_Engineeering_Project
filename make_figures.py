#!/usr/bin/env python3
"""Report figures (docs/) and result figures (results/) for the USM Sunrise-Sunset corridor TIA."""
import csv, json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle, Circle, Patch
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
DOCS = os.path.join(HERE, "docs")
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT2, GRID = "#191919", "#5a5a5a", "#e6e6e6"
STATIONS = ["SI", "MG", "ME", "AB"]
NAMES = {"SI": "Sinamar II", "MG": "Main Gate", "ME": "Mercado / Exit Gate", "AB": "Abellera"}
SHORT = {"S0": "S0 Existing", "S1": "S1 Signs", "S2": "S2 Curbside", "S3": "S3 Aide at MG", "S4": "S4 Combined"}
# LOS: one sequential ramp, light (good) to dark (poor)
LOS_COL = {"A": "#e8f1fb", "B": "#c3dbf5", "C": "#8fbdec", "D": "#5a9be0", "E": "#2f74c4", "F": "#173f75"}
LOS_TXT = {"A": TEXT, "B": TEXT, "C": TEXT, "D": "white", "E": "white", "F": "white"}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": TEXT2,
                     "axes.labelcolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.7, "axes.axisbelow": True,
                     "axes.titlesize": 10.5, "axes.titleweight": "bold", "legend.frameon": False})

def save(fig, name, folder):
    os.makedirs(folder, exist_ok=True)
    fig.savefig(os.path.join(folder, name), dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(fig)

def los_unsig(d):
    for lim, g in [(10, "A"), (15, "B"), (25, "C"), (35, "D"), (50, "E")]:
        if d <= lim:
            return g
    return "F"

def los_sig(d):
    for lim, g in [(10, "A"), (20, "B"), (35, "C"), (55, "D"), (80, "E")]:
        if d <= lim:
            return g
    return "F"

# ---------------------------------------------------------------- Chapter 4 figures
COUNTS = [("SI", "Wed AM", 968), ("SI", "Thu AM", 931), ("SI", "Wed PM", 1096), ("SI", "Thu PM", 971),
          ("MG", "Wed AM", 2061), ("MG", "Thu AM", 2371), ("MG", "Wed PM", 2646), ("MG", "Thu PM", 2200),
          ("ME", "Wed AM", 2327), ("ME", "Thu AM", 1852), ("ME", "Wed PM", 2467), ("ME", "Thu PM", 2318),
          ("AB", "Wed AM", 2285), ("AB", "Thu AM", 4264), ("AB", "Wed PM", 2552), ("AB", "Thu PM", 2839)]

def fig_volumes():
    periods = ["Wed AM", "Thu AM", "Wed PM", "Thu PM"]
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    w = 0.2
    for k, p in enumerate(periods):
        for i, st in enumerate(STATIONS):
            v = next(c[2] for c in COUNTS if c[0] == st and c[1] == p)
            x = i + (k - 1.5) * w
            out = v == 4264
            ax.bar(x, v, width=w - 0.025, color="white" if out else SERIES[k], edgecolor=SERIES[k],
                   hatch="////" if out else None, linewidth=1.2 if out else 0, zorder=2,
                   label=p if i == 0 else None)
            ax.text(x, v + 50, f"{v:,}", ha="center", va="bottom", fontsize=7, color=TEXT2, rotation=90)
    ax.annotate("A-G7 count treated\nas an outlier", xy=(3 - 0.5 * w, 4264), xytext=(2.1, 4300),
                fontsize=8, color=TEXT2, ha="right", va="center",
                arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.7))
    ax.set_xticks(range(4)); ax.set_xticklabels([f"{s}\n{NAMES[s]}" for s in STATIONS])
    ax.set_ylabel("Vehicles in survey hour (veh/h)"); ax.set_ylim(0, 5000)
    ax.legend(ncol=4, loc="upper left", fontsize=9, handlelength=1.2)
    ax.grid(axis="x", visible=False)
    ax.set_yticks(range(0, 5001, 1000)); ax.set_yticklabels([f"{v:,}" for v in range(0, 5001, 1000)])
    save(fig, "fig4_1_survey_hour_volumes_v2.png", DOCS)

def fig_composition():
    comp = {"SI": [56.2, 30.1, 10.8, 0.5, 0.3, 2.0], "MG": [45.9, 40.4, 11.3, 0.7, 0.1, 1.6],
            "ME": [48.2, 38.8, 10.4, 0.6, 0.1, 1.9], "AB": [61.8, 27.7, 8.4, 0.2, 0.6, 1.3]}
    labels = ["Motorcycle", "Three-wheelers", "Car / 4-wheel", "PUJ / utility", "Truck / bus", "Bicycle / e-bike"]
    cols = SERIES[:6]
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for i, st in enumerate(STATIONS[::-1]):
        left = 0
        for k, v in enumerate(comp[st]):
            ax.barh(i, v, left=left, color=cols[k], edgecolor="white", linewidth=1.5, height=0.62,
                    label=labels[k] if i == 0 else None, zorder=2)
            if v >= 8:
                ax.text(left + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=9,
                        color="white" if k != 2 else TEXT, fontweight="bold")
            left += v
        ax.text(101, i, f"{comp[st][0] + comp[st][1] + comp[st][5]:.0f}% two- and\nthree-wheelers",
                va="center", fontsize=7.5, color=TEXT2)
    ax.set_yticks(range(4)); ax.set_yticklabels([f"{s}  {NAMES[s]}" for s in STATIONS[::-1]])
    ax.set_xlim(0, 100); ax.set_xlabel("Share of vehicles counted (%)"); ax.grid(axis="y", visible=False)
    ax.legend(ncol=6, loc="upper center", bbox_to_anchor=(0.5, -0.24), fontsize=8, handlelength=1, columnspacing=1)
    save(fig, "fig4_2_composition_v2.png", DOCS)

# ---------------------------------------------------------------- corridor schematic
def fig_schematic():
    fig, ax = plt.subplots(figsize=(7.6, 4.1))
    ax.set_xlim(-260, 1010); ax.set_ylim(-285, 235); ax.set_aspect("equal"); ax.axis("off")
    road, edge = "#6b6b6b", "#3a3a3a"
    X = {"SI": 0, "MG": 200, "ME": 400, "AB": 700}
    def rd(x0, y0, x1, y1, w=14):
        ax.plot([x0, x1], [y0, y1], color=edge, lw=w + 1.6, solid_capstyle="butt", zorder=1)
        ax.plot([x0, x1], [y0, y1], color=road, lw=w, solid_capstyle="butt", zorder=2)
        ax.plot([x0, x1], [y0, y1], color="white", lw=0.8, ls=(0, (6, 6)), zorder=3)
    rd(-240, 0, 960, 0)
    rd(0, 0, 0, 170, 10)
    rd(200, 0, 200, 175, 10); rd(200, 0, 200, -150, 10)
    rd(400, 0, 400, 175, 10); rd(400, 0, 400, -150, 10)
    rd(700, 0, 700, 185, 10); rd(700, 0, 700, -185, 10)
    ax.add_patch(Rectangle((110, -284), 380, 92, facecolor="#e9f3e6", edgecolor="#8fb98a", lw=1, zorder=0))
    ax.text(300, -222, "USM main campus", ha="center", va="center", fontsize=9, color="#3d6b38", fontweight="bold")
    def arrow(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=13,
                                     color="#f2a600", lw=2.2, zorder=5))
    arrow(214, 150, 214, 40); arrow(214, -40, 214, -130); arrow(414, -130, 414, -40)
    for k, x in X.items():
        ax.add_patch(Circle((x, 0), 24, facecolor="white", edgecolor=SERIES[0], lw=2.2, zorder=6))
        ax.text(x, 0, k, ha="center", va="center", fontsize=9.5, fontweight="bold", color=SERIES[0], zorder=7)
    L = dict(fontsize=8.2, color=TEXT, zorder=8)
    ax.text(-240, 22, "Sunrise St\n(outer)", ha="left", va="bottom", **L)
    ax.text(960, 22, "Miracle St", ha="right", va="bottom", **L)
    ax.text(8, 172, "Sinamar II St", ha="left", va="top", **L)
    ax.text(222, 178, "USM Avenue\n(one-way in)", ha="left", va="top", **L)
    ax.text(222, -150, "Main Gate\n(in only)", ha="left", va="bottom", **L)
    ax.text(422, 178, "Mercado St", ha="left", va="top", **L)
    ax.text(422, -150, "Exit Gate\n(out only)", ha="left", va="bottom", **L)
    ax.text(708, 188, "Abellera St", ha="left", va="top", **L)
    ax.text(684, -185, "Aringay Rd", ha="right", va="bottom", **L)
    ax.text(100, -20, "Sunrise St", ha="center", va="top", fontsize=7.5, color=TEXT2, style="italic")
    ax.text(550, -20, "Sunset St", ha="center", va="top", fontsize=7.5, color=TEXT2, style="italic")
    for a, b, t in [(0, 200, "~200 m"), (200, 400, "~200 m"), (400, 700, "~300 m")]:
        ax.annotate("", xy=(a + 28, 95), xytext=(b - 28, 95), arrowprops=dict(arrowstyle="<->", color=TEXT2, lw=0.8))
        ax.text((a + b) / 2, 101, t, ha="center", va="bottom", fontsize=8, color=TEXT2)
    ax.add_patch(FancyArrowPatch((212, -168), (388, -168), connectionstyle="arc3,rad=0.25", arrowstyle="-|>",
                                 mutation_scale=11, color="#3d6b38", lw=1.2, ls="--", zorder=4))
    ax.text(300, -258, "vehicles enter at MG and\nleave at ME (campus loop)", va="center", ha="center", fontsize=7, color="#3d6b38")
    hs = [plt.Line2D([], [], color=road, lw=6), plt.Line2D([], [], color="#f2a600", lw=2.2, marker=">", ms=6),
          plt.Line2D([], [], marker="o", ls="", mfc="white", mec=SERIES[0], mew=2, ms=10)]
    ax.legend(hs, ["Two-way local street (unmarked, concrete)", "One-way access", "Survey intersection (no traffic control)"],
              loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, fontsize=7.4, handlelength=2.0)
    ax.text(-250, -205, "Schematic, not to scale.\nSpacing estimated from\nStreet View coordinates.",
            fontsize=7, color=TEXT2, style="italic")
    save(fig, "fig2_1_corridor_schematic.png", DOCS)

# ---------------------------------------------------------------- simulation figures
def load(p):
    p = os.path.join(RES, p)
    return json.load(open(p)) if os.path.exists(p) else None

HOUR_LAB = {"wed_am": "Wed 11 Nov, 6:30–7:30 AM", "wed_pm": "Wed 11 Nov, 4:30–5:30 PM", "thu_pm": "Thu 12 Nov, 4:30–5:30 PM"}
GRID_LAB = {"wed_am": "Wed AM (6:30–7:30)", "wed_pm": "Wed PM (4:30–5:30)", "thu_pm": "Thu PM (4:30–5:30)"}

def fig_validation(R):
    fig, ax = plt.subplots(figsize=(4.8, 4.4))
    mx = 900
    xs = np.linspace(1, mx, 300)
    m = np.linspace(0, mx * 1.6, 4000)
    lo, up = [], []
    for c in xs:
        g = np.sqrt(2 * (m - c) ** 2 / (m + c + 1e-9)); ok = m[g <= 5]; lo.append(ok.min()); up.append(ok.max())
    ax.fill_between(xs, lo, up, color="#e8f1fb", zorder=0, label="GEH < 5 band")
    ax.plot([0, mx], [0, mx], color=TEXT2, lw=0.8, ls="--", zorder=1)
    for k, c in enumerate(R["validation"]):
        V = R["validation"][c]
        ok = sum(r["GEH"] < 5 for r in V)
        ax.scatter([r["observed"] for r in V], [r["simulated"] for r in V], s=28, color=SERIES[k],
                   edgecolor="white", linewidth=0.7, zorder=3, label=f"{HOUR_LAB.get(c, c)}  ({ok}/{len(V)})")
    ax.set_xlim(0, mx); ax.set_ylim(0, mx)
    ax.set_xlabel("Observed turning volume (veh/h)"); ax.set_ylabel("Simulated, existing conditions (veh/h)")
    ax.legend(loc="upper left", fontsize=7.8, title="Survey hour (movements with GEH < 5)", title_fontsize=7.5)
    save(fig, "fig_validation_v2.png", RES)

def los_grid(ax, R, cases, scen, title_fn):
    nrow = len(scen)
    for ci, c in enumerate(cases):
        for si, s in enumerate(scen):
            rec = R["summary"][c].get(s)
            if not rec:
                continue
            for j, st in enumerate(STATIONS):
                x = ci * 4.4 + j; y = nrow - 1 - si
                d = rec["delay"][st][0]
                g = los_sig(d) if (s in ("S3", "S4") and st == "MG") else los_unsig(d)
                ax.add_patch(Rectangle((x, y), 0.94, 0.9, facecolor=LOS_COL[g], edgecolor="white", lw=1.5))
                ax.text(x + 0.47, y + 0.58, g, ha="center", va="center", fontsize=10.5, fontweight="bold", color=LOS_TXT[g])
                ax.text(x + 0.47, y + 0.24, f"{d:.0f} s", ha="center", va="center", fontsize=6.8, color=LOS_TXT[g])
        for j, st in enumerate(STATIONS):
            ax.text(ci * 4.4 + j + 0.47, nrow + 0.1, st, ha="center", va="bottom", fontsize=8.5, color=TEXT2)
        ax.text(ci * 4.4 + 2, nrow + 0.65, title_fn(c), ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=TEXT)
    for si, s in enumerate(scen):
        ax.text(-0.15, nrow - 1 - si + 0.45, SHORT.get(s, s), ha="right", va="center", fontsize=9, color=TEXT)
    ax.set_xlim(-2.6, len(cases) * 4.4); ax.set_ylim(-0.2, nrow + 1.3); ax.axis("off")

def los_legend(fig, y=0.0):
    hs = [Patch(facecolor=LOS_COL[g], edgecolor="#bbbbbb", label=f"LOS {g}") for g in "ABCDEF"]
    fig.legend(handles=hs, loc="lower center", ncol=6, bbox_to_anchor=(0.55, y), fontsize=8, handlelength=1.2)

def fig_los_existing(R):
    cases = list(R["summary"]); scen = list(R["scenarios"])
    fig, ax = plt.subplots(figsize=(7.8, 3.4))
    los_grid(ax, R, cases, scen, lambda c: GRID_LAB.get(c, c))
    los_legend(fig, -0.05)
    save(fig, "fig_los_existing.png", RES)

def fig_los_future(Rb):
    if not Rb:
        return
    R0 = load("results.json")
    cases = ["wed_am", "wed_am_2031_base", "wed_am_2036_base", "wed_pm", "wed_pm_2031_base", "wed_pm_2036_base"]
    merged = {"summary": {}}
    for c in cases:
        merged["summary"][c] = (R0 if c in R0["summary"] else Rb)["summary"][c]
    scen = ["S0", "S2", "S4"]
    def lab(c):
        y = "2026" if "_20" not in c else c.split("_")[2]
        return ("AM " if "am" in c else "PM ") + y
    fig, ax = plt.subplots(figsize=(7.9, 2.6))
    nrow = len(scen)
    for ci, c in enumerate(cases):
        for si, s in enumerate(scen):
            rec = merged["summary"][c][s]
            for j, st in enumerate(STATIONS):
                x = ci * 4.4 + j; y = nrow - 1 - si
                d = rec["delay"][st][0]
                g = los_sig(d) if (s == "S4" and st == "MG") else los_unsig(d)
                ax.add_patch(Rectangle((x, y), 0.94, 0.9, facecolor=LOS_COL[g], edgecolor="white", lw=1.2))
                ax.text(x + 0.47, y + 0.45, g, ha="center", va="center", fontsize=8.5, fontweight="bold", color=LOS_TXT[g])
        for j, st in enumerate(STATIONS):
            ax.text(ci * 4.4 + j + 0.47, nrow + 0.08, st, ha="center", va="bottom", fontsize=6.8, color=TEXT2)
        ax.text(ci * 4.4 + 2, nrow + 0.6, lab(c), ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=TEXT)
    for si, s in enumerate(scen):
        ax.text(-0.15, nrow - 1 - si + 0.45, SHORT[s], ha="right", va="center", fontsize=8.5, color=TEXT)
    ax.set_xlim(-2.8, len(cases) * 4.4); ax.set_ylim(-0.2, nrow + 1.2); ax.axis("off")
    los_legend(fig, -0.09)
    save(fig, "fig_los_future.png", RES)

def fig_time_loss_change(R):
    cases = list(R["summary"]); scen = [s for s in R["scenarios"] if s != "S0"]
    lab = {"wed_am": "Wed AM", "wed_pm": "Wed PM", "thu_pm": "Thu PM"}
    fig, ax = plt.subplots(figsize=(7.0, 3.1))
    for k, c in enumerate(cases):
        b = R["summary"][c]["S0"]["time_loss"][0]
        for i, s in enumerate(scen):
            v = (R["summary"][c][s]["time_loss"][0] / b - 1) * 100
            y = len(scen) - 1 - i - (k - 1) * 0.24
            ax.plot([0, v], [y, y], color=SERIES[k], lw=1.6, zorder=2)
            ax.scatter(v, y, s=40, color=SERIES[k], edgecolor="white", linewidth=0.8, zorder=3, label=lab[c] if i == 0 else None)
            ax.text(v + (1.3 if v >= 0 else -1.3), y, f"{v:+.0f}%", va="center", ha="left" if v >= 0 else "right", fontsize=7.5, color=TEXT2)
    ax.axvline(0, color=TEXT, lw=0.9)
    ax.set_yticks(range(len(scen))); ax.set_yticklabels([SHORT[s] for s in scen[::-1]])
    ax.set_xlabel("Change in corridor time loss per vehicle vs. existing conditions (%)")
    ax.set_xlim(-36, 44); ax.set_ylim(-0.6, len(scen) - 0.1); ax.grid(axis="y", visible=False)
    ax.text(-35, len(scen) - 0.35, "← less delay", fontsize=8, color=TEXT2)
    ax.text(43, len(scen) - 0.35, "more delay →", fontsize=8, color=TEXT2, ha="right")
    ax.legend(loc="lower right", fontsize=8.5, title="Survey hour", title_fontsize=8)
    save(fig, "fig_time_loss_change.png", RES)

def fig_trip_generation():
    p = os.path.join(RES, "trip_generation.csv")
    if not os.path.exists(p):
        return
    rows = list(csv.DictReader(open(p)))
    hrs = [r["hour"] for r in rows]
    fig, axes = plt.subplots(1, 3, figsize=(8.0, 3.2), gridspec_kw={"width_ratios": [1.15, 1, 1]})
    ax = axes[0]
    x = np.arange(len(hrs))
    inn = [int(r["entering_main_gate"]) for r in rows]; out = [int(r["leaving_exit_gate"]) for r in rows]
    ax.bar(x - 0.2, inn, 0.38, color=SERIES[0], label="Entering (Main Gate)", zorder=2)
    ax.bar(x + 0.2, out, 0.38, color=SERIES[1], label="Leaving (Exit Gate)", zorder=2)
    for i in range(len(hrs)):
        ax.text(x[i] - 0.2, inn[i] + 20, f"{inn[i]:,}", ha="center", fontsize=6.8, color=TEXT2, rotation=90, va="bottom")
        ax.text(x[i] + 0.2, out[i] + 20, f"{out[i]:,}", ha="center", fontsize=6.8, color=TEXT2, rotation=90, va="bottom")
    ax.set_xticks(x); ax.set_xticklabels([h.replace(" ", "\n") for h in hrs], fontsize=8.5); ax.set_ylim(0, 1750)
    ax.set_ylabel("Campus vehicle trips (veh/h)"); ax.grid(axis="x", visible=False)
    ax.set_title("a) Trips at the two gates", loc="left")
    ax.legend(fontsize=7.3, loc="upper center", ncol=1, bbox_to_anchor=(0.5, -0.2))
    def stack(ax, keys, labels, title, cols):
        for i, r in enumerate(rows):
            left = 0
            for k, key in enumerate(keys):
                v = int(r[key])
                ax.barh(len(rows) - 1 - i, v, left=left, color=cols[k], edgecolor="white", lw=1.2, height=0.62,
                        label=labels[k] if i == 0 else None, zorder=2)
                if v >= 12:
                    ax.text(left + v / 2, len(rows) - 1 - i, f"{v}", ha="center", va="center", fontsize=7.8, color="white")
                left += v
        ax.set_yticks(range(len(rows))); ax.set_yticklabels(hrs[::-1], fontsize=8.5); ax.set_xlim(0, 100)
        ax.set_xlabel("Share (%)"); ax.grid(axis="y", visible=False); ax.set_title(title, loc="left")
        ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=1)
    stack(axes[1], ["in_share_USM Avenue", "in_share_Sunset", "in_share_Sunrise"],
          ["from USM Avenue", "from Sunset St", "from Sunrise St"], "b) Entering, by approach", [SERIES[0], SERIES[2], SERIES[5]])
    stack(axes[2], ["out_share_Mercado", "out_share_Main Gate side", "out_share_Abellera side"],
          ["to Mercado St", "to Sunset St (Main Gate side)", "to Sunset St (Abellera side)"], "c) Leaving, by direction", [SERIES[1], SERIES[6], SERIES[7]])
    fig.tight_layout(w_pad=1.2)
    save(fig, "fig_trip_generation.png", RES)

def fig_future(Rb, Rh):
    if not Rb:
        return
    years = [2026, 2031, 2036]
    R0 = load("results.json")
    fig, axes = plt.subplots(1, 2, figsize=(7.9, 3.3), sharey=True)
    for a, base in zip(axes, ["wed_am", "wed_pm"]):
        for k, st in enumerate(["MG", "ME", "AB"]):
            ys = [R0["summary"][base]["S0"]["delay"][st][0]] + [Rb["summary"][f"{base}_{y}_base"]["S0"]["delay"][st][0] for y in years[1:]]
            a.plot(years, ys, marker="o", color=SERIES[k], lw=2, ms=6, label=f"{st}, existing layout (S0)", zorder=3)
            ys4 = [R0["summary"][base]["S4"]["delay"][st][0]] + [Rb["summary"][f"{base}_{y}_base"]["S4"]["delay"][st][0] for y in years[1:]]
            a.plot(years, ys4, marker="s", color=SERIES[k], lw=1.3, ls="--", ms=5, mfc="white", label=f"{st}, with measures (S4)", zorder=3)
            if Rh:
                a.scatter([2036.7], [Rh["summary"][f"{base}_2036_high"]["S0"]["delay"][st][0]], marker="^", color=SERIES[k], s=36, zorder=4)
        a.axhspan(0, 50, color="#f1f1f1", zorder=0); a.text(2025.6, 25, "LOS A–E\n(≤ 50 s)", fontsize=7.5, color=TEXT2, va="center")
        a.set_xticks(years); a.set_xlim(2025.3, 2037.3); a.set_ylim(0, 320)
        a.set_title("Wed 6:30–7:30 AM" if base == "wed_am" else "Wed 4:30–5:30 PM", loc="left")
        a.grid(axis="x", visible=False)
    axes[0].set_ylabel("Simulated delay per vehicle (s)")
    h, l = axes[0].get_legend_handles_labels()
    h.append(plt.Line2D([], [], marker="^", ls="", color=TEXT2)); l.append("2036 at 5%/yr growth (S0)")
    fig.legend(h, l, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.13), fontsize=7.3)
    fig.tight_layout()
    save(fig, "fig_future_delay.png", RES)

def main():
    fig_volumes(); fig_composition(); fig_schematic(); fig_trip_generation()
    R = load("results.json")
    if R:
        fig_validation(R); fig_los_existing(R); fig_time_loss_change(R)
    fig_future(load("future/results.json"), load("future_high/results.json"))
    fig_los_future(load("future/results.json"))

if __name__ == "__main__":
    main()
