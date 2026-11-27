#!/usr/bin/env python3
"""Figures for the TIA report and the README (field data and SUMO results)."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
DOCS = os.path.join(HERE, "docs")
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e5e5e5"
STATIONS = ["SI", "MG", "ME", "AB"]
NAMES = {"SI": "Sinamar II", "MG": "Main Gate", "ME": "Mercado/Exit Gate", "AB": "Abellera"}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": TEXT2,
                     "axes.labelcolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True})

def save(fig, name, folder):
    os.makedirs(folder, exist_ok=True)
    fig.savefig(os.path.join(folder, name), dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)

# ---------------------------------------------------------------- field-data figures (report Ch. 4)
def field_figures():
    counts = [("B-G1", "SI", "Wed AM", 968), ("A-G1", "SI", "Thu AM", 931), ("B-G2", "SI", "Wed PM", 1096), ("A-G2", "SI", "Thu PM", 971),
              ("B-G3", "MG", "Wed AM", 2061), ("A-G3", "MG", "Thu AM", 2371), ("B-G4", "MG", "Wed PM", 2646), ("A-G4", "MG", "Thu PM", 2200),
              ("B-G5", "ME", "Wed AM", 2327), ("A-G5", "ME", "Thu AM", 1852), ("B-G6", "ME", "Wed PM", 2467), ("A-G6", "ME", "Thu PM", 2318),
              ("B-G7", "AB", "Wed AM", 2285), ("A-G7", "AB", "Thu AM", 4264), ("B-G8", "AB", "Wed PM", 2552), ("A-G8", "AB", "Thu PM", 2839)]
    periods = ["Wed AM", "Thu AM", "Wed PM", "Thu PM"]
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    w = 0.19
    for k, p in enumerate(periods):
        xs, ys = [], []
        for i, st in enumerate(STATIONS):
            v = next(c[3] for c in counts if c[1] == st and c[2] == p)
            xs.append(i + (k - 1.5) * w); ys.append(v)
        bars = ax.bar(xs, ys, width=w - 0.02, color=SERIES[k], label=p, zorder=2)
        for x, y in zip(xs, ys):
            if y == 4264:
                ax.annotate("4,264\n(outlier)", (x, y), xytext=(0, 2), textcoords="offset points",
                            ha="center", va="bottom", fontsize=7, color=TEXT2)
    ax.set_xticks(range(4)); ax.set_xticklabels([f"{s}\n{NAMES[s]}" for s in STATIONS])
    ax.set_ylabel("Vehicles in survey hour (veh/h)"); ax.set_ylim(0, 4900)
    ax.legend(ncol=4, frameon=False, loc="upper left", fontsize=8)
    ax.grid(axis="x", visible=False)
    save(fig, "fig4_1_survey_hour_volumes.png", DOCS)

    comp = {"SI": [56.2, 30.1, 10.8, 0.5, 0.3, 2.0], "MG": [45.9, 40.4, 11.3, 0.7, 0.1, 1.6],
            "ME": [48.2, 38.8, 10.4, 0.6, 0.1, 1.9], "AB": [61.8, 27.7, 8.4, 0.2, 0.6, 1.3]}
    labels = ["Motorcycle", "Three-wheelers", "Car/4-wheel", "PUJ/utility", "Truck/bus", "Bicycle/e-bike"]
    fig, ax = plt.subplots(figsize=(6.5, 2.6))
    for i, st in enumerate(STATIONS[::-1]):
        left = 0
        for k, v in enumerate(comp[st]):
            ax.barh(i, v, left=left, color=SERIES[k], edgecolor="white", linewidth=1.2, height=0.6,
                    label=labels[k] if i == 0 else None, zorder=2)
            if v >= 8:
                ax.text(left + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=7.5, color="white")
            left += v
    ax.set_yticks(range(4)); ax.set_yticklabels(STATIONS[::-1]); ax.set_xlim(0, 100)
    ax.set_xlabel("Share of vehicles counted (%)"); ax.grid(axis="y", visible=False)
    ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.28), fontsize=8)
    save(fig, "fig4_2_composition.png", DOCS)

# ---------------------------------------------------------------- network schematic
def network_figure():
    try:
        import sumolib
    except ImportError:
        return
    net_file = os.path.join(HERE, "build", "S0", "net.net.xml")
    if not os.path.exists(net_file):
        return
    net = sumolib.net.readNet(net_file, withInternal=True, withPedestrianConnections=True)
    fig, ax = plt.subplots(figsize=(6.5, 2.9))
    for e in net.getEdges(withInternal=True):
        for ln in e.getLanes():
            xs, ys = zip(*ln.getShape())
            ped = ln.allows("pedestrian") and not ln.allows("passenger")
            ax.plot(xs, ys, color="#bbbbbb" if ped else "#555555", lw=0.6 if ped else 1.6, solid_capstyle="round",
                    zorder=1 if ped else 2)
    for c in net.getEdges(withInternal=True):
        if c.getFunction() == "crossing":
            for ln in c.getLanes():
                xs, ys = zip(*ln.getShape())
                ax.plot(xs, ys, color=SERIES[1], lw=2.2, zorder=3)
    lab = {"SI": "SI", "MG": "MG", "ME": "ME", "AB": "AB", "Ave": "USM Avenue (in)", "Gate": "Main Gate (in)",
           "Exit": "Exit Gate (out)", "Mer": "Mercado St", "Sin": "Sinamar II St", "Abe": "Abellera St",
           "Ari": "Aringay Rd", "Mir": "Miracle St", "SIo": "Sunrise St (outer)"}
    for nid, t in lab.items():
        x, y = net.getNode(nid).getCoord()
        big = nid in STATIONS
        if big:
            ax.annotate(t, (x, y), xytext=(6, 8), textcoords="offset points", fontsize=9, fontweight="bold", color=TEXT)
        elif nid in ("SIo", "Mir"):
            ax.annotate(t, (x, y), xytext=(0, 6), textcoords="offset points", fontsize=7, color=TEXT, ha="center")
        else:
            ax.annotate(t, (x, y), xytext=(5, -4 if y > 0 else 0), textcoords="offset points", fontsize=7, color=TEXT,
                        ha="left", va="top" if y > 0 else "bottom")
    for nid in ("D1s", "D2s", "D3s"):
        x, y = net.getNode(nid).getCoord()
        ax.annotate("mid-block\naccess", (x, y), xytext=(4, 0), textcoords="offset points", fontsize=6, color=TEXT2, va="top")
    ax.set_aspect("equal"); ax.axis("off")
    ax.plot([], [], color="#555555", lw=1.6, label="Vehicle lane (one per direction)")
    ax.plot([], [], color="#bbbbbb", lw=0.8, label="Sidewalk / walking area (model)")
    ax.plot([], [], color=SERIES[1], lw=2.2, label="Pedestrian crossing")
    ax.legend(frameon=False, fontsize=7, loc="lower right", ncol=3, bbox_to_anchor=(1, -0.15))
    save(fig, "fig6_1_sumo_network.png", DOCS)

# ---------------------------------------------------------------- simulation results
def result_figures():
    p = os.path.join(RES, "results.json")
    if not os.path.exists(p):
        return
    R = json.load(open(p))
    cases = list(R["summary"])
    scen = list(R["scenarios"])
    # validation scatter
    if R["validation"]:
        fig, ax = plt.subplots(figsize=(3.6, 3.4))
        mx = 0
        for k, c in enumerate(R["validation"]):
            o = [r["observed"] for r in R["validation"][c]]; s = [r["simulated"] for r in R["validation"][c]]
            mx = max(mx, max(o + s))
            ax.scatter(o, s, s=16, color=SERIES[k], label=R["cases"][c], edgecolor="white", linewidth=0.6, zorder=3)
        ax.plot([0, mx * 1.05], [0, mx * 1.05], color=TEXT2, lw=0.8, ls="--", zorder=1)
        ax.set_xlabel("Observed (veh/h)"); ax.set_ylabel("Simulated, existing conditions (veh/h)")
        ax.set_xlim(0, mx * 1.05); ax.set_ylim(0, mx * 1.05)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
        save(fig, "fig_validation.png", RES)
    # intersection delay by scenario, one panel per case
    fig, axes = plt.subplots(1, len(cases), figsize=(7.0, 2.9), sharey=True)
    if len(cases) == 1:
        axes = [axes]
    w = 0.8 / len(scen)
    for a, c in zip(axes, cases):
        for k, s in enumerate(scen):
            rec = R["summary"][c].get(s)
            if not rec:
                continue
            ys = [rec["delay"][j][0] for j in STATIONS]
            a.bar([i + (k - (len(scen) - 1) / 2) * w for i in range(4)], ys, width=w * 0.92, color=SERIES[k],
                  label=f"{s} {R['scenarios'][s]}", zorder=2)
        a.set_xticks(range(4)); a.set_xticklabels(STATIONS); a.set_title(R["cases"][c], fontsize=8.5, color=TEXT)
        a.grid(axis="x", visible=False)
    axes[0].set_ylabel("Mean delay per vehicle (s)")
    axes[0].legend(frameon=False, fontsize=7, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.13))
    save(fig, "fig_delay.png", RES)
    # corridor time loss
    fig, ax = plt.subplots(figsize=(6.5, 2.8))
    w = 0.8 / len(cases)
    for k, c in enumerate(cases):
        ys = [R["summary"][c][s]["time_loss"][0] for s in scen]
        er = [R["summary"][c][s]["time_loss"][1] for s in scen]
        ax.bar([i + (k - (len(cases) - 1) / 2) * w for i in range(len(scen))], ys, yerr=er, width=w * 0.92,
               color=SERIES[k], label=R["cases"][c], capsize=2, error_kw={"lw": 0.7, "ecolor": TEXT2}, zorder=2)
    short = {"S0": "S0 Existing", "S1": "S1 Signs", "S2": "S2 Curbside", "S3": "S3 Aide at MG", "S4": "S4 Combined"}
    ax.set_xticks(range(len(scen))); ax.set_xticklabels([short.get(s, s) for s in scen], fontsize=8)
    ax.set_ylabel("Mean time loss (s/veh)"); ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=7.5, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    save(fig, "fig_time_loss.png", RES)

def main():
    field_figures()
    network_figure()
    result_figures()

if __name__ == "__main__":
    main()
