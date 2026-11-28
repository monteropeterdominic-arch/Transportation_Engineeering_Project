#!/usr/bin/env python3
"""Record vehicle and pedestrian positions from SUMO runs and write sim.html, an animated playback.

Runs existing conditions (S0) and the combined measures (S4) for the chosen survey hour and seed,
records positions every second for a window of the analysis hour (SUMO fcd output), and embeds
them in a self-contained page that plays both side by side.

    python tools/make_animation.py                # wed_pm, seed 11, 10-minute window
    python tools/make_animation.py --case wed_am --start 1500 --minutes 10
"""
import argparse, json, os, subprocess, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import run_tia as R  # noqa: E402

TYPE_CODE = {"motorcycle": 0, "tricycle": 1, "traysikad": 2, "car": 3, "puj": 4, "truck": 5, "bicycle": 6}

def record(scn, case, seed, t0, t1):
    out = os.path.join(R.BUILD, scn)
    net = os.path.join(out, "net.net.xml")
    if not os.path.exists(net):
        R.build_net(scn, out)
    common = os.path.join(R.BUILD, "demand"); os.makedirs(common, exist_ok=True)
    cand = os.path.join(common, "candidates.rou.xml")
    if not os.path.exists(cand):
        R.candidate_routes(net, common)
    sampled = os.path.join(common, f"sampled_{case}_{seed}.rou.xml")
    if not os.path.exists(sampled):
        R.sample_routes(case, seed, cand, common)
    d = os.path.join(out, f"anim_{case}_{seed}"); os.makedirs(d, exist_ok=True)
    demand = R.write_demand(case, seed, sampled, scn, d, net)
    add = R.write_additional(scn, d)
    sim = R.CFG["simulation"]
    cmd = [R.binary("sumo"), "-n", net, "-r", demand, "-a", add, "--begin", "0", "--end", str(t1),
           "--step-length", str(sim["step_length_s"]), "--lateral-resolution", str(sim["lateral_resolution_m"]),
           "--seed", str(seed), "--time-to-teleport", str(sim["time_to_teleport_s"]), "--collision.action", "warn",
           "--time-to-impatience", str(R.CFG["behaviour"]["time_to_impatience_s"]), "--ignore-junction-blocker", "20",
           "--pedestrian.model", "striping", "--pedestrian.striping.jamtime", "60",
           "--fcd-output", "fcd.xml", "--device.fcd.begin", str(t0), "--device.fcd.period", "1",
           "--no-step-log", "true", "--no-warnings", "true", "--duration-log.disable", "true"]
    subprocess.run(cmd, cwd=d, check=True)
    vtype = {}
    for v in ET.parse(demand).getroot().iter("vehicle"):
        vtype[v.get("id")] = TYPE_CODE.get(v.get("type"), 3)
    frames = []
    for _, el in ET.iterparse(os.path.join(d, "fcd.xml")):
        if el.tag == "timestep":
            t = float(el.get("time"))
            if t0 <= t < t1 and abs(t - round(t)) < 1e-6:
                f = []
                for v in el.findall("vehicle"):
                    f += [round(float(v.get("x")) * 2), round(float(v.get("y")) * 2), vtype.get(v.get("id"), 3)]
                for p in el.findall("person"):
                    f += [round(float(p.get("x")) * 2), round(float(p.get("y")) * 2), 9]
                frames.append(f)
            el.clear()
    return net, frames

def lanes(net_file):
    import sumolib
    net = sumolib.net.readNet(net_file, withInternal=True, withPedestrianConnections=True)
    roads, walks = [], []
    for e in net.getEdges(withInternal=True):
        for ln in e.getLanes():
            shp = [[round(x * 2), round(y * 2)] for x, y in ln.getShape()]
            item = {"s": shp, "w": round(ln.getWidth() * 2)}
            if ln.allows("passenger"):
                roads.append(item)
            elif ln.allows("pedestrian"):
                walks.append(item)
    nodes = {}
    for j in ("SI", "MG", "ME", "AB"):
        try:
            x, y = net.getNode(j).getCoord(); nodes[j] = [round(x * 2), round(y * 2)]
        except KeyError:
            pass
    return {"roads": roads, "walks": walks, "nodes": nodes}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="wed_pm")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--start", type=int, default=1500)
    ap.add_argument("--minutes", type=int, default=10)
    a = ap.parse_args()
    t0, t1 = a.start, a.start + a.minutes * 60
    data = {"case": R.FIELD["cases"][a.case]["label"], "t0": t0, "nodes": {k: [v[0] * 2, v[1] * 2] for k, v in R.NODES.items()},
            "scenarios": {}}
    for scn in ("S0", "S4"):
        net, frames = record(scn, a.case, a.seed, t0, t1)
        if "net" not in data:
            data["net"] = lanes(net)
        data["scenarios"][scn] = {"name": R.CFG["scenarios"][scn]["name"], "frames": frames}
        print(scn, len(frames), "frames")
    tpl = open(os.path.join(HERE, "tools", "sim_template.html"), encoding="utf-8").read()
    out = tpl.replace("/*__SIM__*/null", json.dumps(data, separators=(",", ":")))
    open(os.path.join(HERE, "sim.html"), "w", encoding="utf-8").write(out)
    print("sim.html written", round(len(out) / 1e6, 1), "MB")

if __name__ == "__main__":
    main()
