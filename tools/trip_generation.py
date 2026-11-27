#!/usr/bin/env python3
"""Campus trip generation and distribution from the gate counts, and LOS from simulated delay."""
import csv, json, os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = json.load(open(os.path.join(HERE, "field_data.json"), encoding="utf-8"))
OUT = os.path.join(HERE, "results")

# observed survey hours, incl. Thursday AM at MG/ME (A-G3, A-G5) which the model does not simulate
THU_AM = {"MG": {"USM Avenue>Main Gate": 549, "Sunset>Main Gate": 400, "Sunrise>Main Gate": 251},
          "ME": {"Exit Gate>Mercado": 189, "Exit Gate>Main Gate side": 222, "Exit Gate>Abellera side": 147}}
HOURS = [("Wed AM", F["cases"]["wed_am"]["counts"]), ("Thu AM", THU_AM),
         ("Wed PM", F["cases"]["wed_pm"]["counts"]), ("Thu PM", F["cases"]["thu_pm"]["counts"])]

def gen():
    rows = []
    for h, c in HOURS:
        inn = {k.split(">")[0]: v for k, v in c["MG"].items() if k.endswith(">Main Gate")}
        out = {k.split(">")[1]: v for k, v in c["ME"].items() if k.startswith("Exit Gate>")}
        ti, to = sum(inn.values()), sum(out.values())
        rows.append({"hour": h, "entering_main_gate": ti, "leaving_exit_gate": to, "total": ti + to,
                     "pct_entering": round(100 * ti / (ti + to)), "net_accumulation": ti - to,
                     **{f"in_from_{k}": v for k, v in inn.items()}, **{f"out_to_{k}": v for k, v in out.items()},
                     **{f"in_share_{k}": round(100 * v / ti) for k, v in inn.items()},
                     **{f"out_share_{k}": round(100 * v / to) for k, v in out.items()}})
    return rows

HCM_UNSIG = [(10, "A"), (15, "B"), (25, "C"), (35, "D"), (50, "E")]
HCM_SIG = [(10, "A"), (20, "B"), (35, "C"), (55, "D"), (80, "E")]
def los(d, signal=False):
    for lim, g in (HCM_SIG if signal else HCM_UNSIG):
        if d <= lim:
            return g
    return "F"

def los_table(results_path, label):
    if not os.path.exists(results_path):
        return []
    R = json.load(open(results_path))
    rows = []
    for c, S in R["summary"].items():
        for s, r in S.items():
            aide = s in ("S3", "S4")
            row = {"set": label, "case": c, "scenario": s}
            for j in ("SI", "MG", "ME", "AB"):
                d = r["delay"][j][0]
                row[f"{j}_delay_s"] = round(d, 1)
                row[f"{j}_LOS"] = los(d, signal=(aide and j == "MG"))
            row["time_loss_s"] = round(r["time_loss"][0], 1)
            rows.append(row)
    return rows

def write(rows, name):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)

if __name__ == "__main__":
    g = gen(); write(g, "trip_generation.csv")
    for r in g:
        print(r)
    rows = los_table(os.path.join(OUT, "results.json"), "existing")
    rows += los_table(os.path.join(OUT, "future", "results.json"), "future_base")
    rows += los_table(os.path.join(OUT, "future_high", "results.json"), "future_high")
    write(rows, "los.csv")
    for r in rows:
        print(r["set"], r["case"], r["scenario"], [(j, r[f"{j}_delay_s"], r[f"{j}_LOS"]) for j in ("SI", "MG", "ME", "AB")], r["time_loss_s"])
