#!/usr/bin/env python3
"""
USM Sunrise-Sunset Street corridor (Kabacan, Cotabato) - SUMO microsimulation.

Builds a SUMO model of the four survey intersections of the Traffic Impact
Assessment (SI Sinamar II, MG Main Gate, ME Mercado/Exit Gate, AB Abellera)
from the turning-movement counts in field_data.json, runs the existing
conditions and the recommended measures for each surveyed hour over several
random seeds, validates the existing-conditions model against the observed
turning counts (GEH), and writes results/summary.csv, results/validation.csv,
results/results.json and figures.

Usage (from this folder):
    python run_tia.py                    # build + run everything
    python run_tia.py --dry-run          # only build SUMO input files
    python run_tia.py --gui S0 wed_pm    # open one case in sumo-gui
    python run_tia.py --cases wed_pm --scenarios S0 S4 --seeds 11

Requirements: Python 3.9+, Eclipse SUMO >= 1.18 (pip install eclipse-sumo works),
scipy (for routeSampler --optimize), matplotlib (figures, optional).
"""
import argparse, csv, json, math, os, random, statistics, subprocess, sys
import xml.etree.ElementTree as ET
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
RESULTS = os.path.join(HERE, "results")

# ----------------------------------------------------------------------------- SUMO lookup
def sumo_home():
    if os.environ.get("SUMO_HOME"):
        return os.environ["SUMO_HOME"]
    try:
        import sumo  # pip install eclipse-sumo
        return sumo.SUMO_HOME
    except ImportError:
        sys.exit("SUMO not found: install Eclipse SUMO and set SUMO_HOME, or `pip install eclipse-sumo`.")

SUMO_HOME = sumo_home()
sys.path.append(os.path.join(SUMO_HOME, "tools"))

def binary(name):
    exe = name + (".exe" if os.name == "nt" else "")
    return os.path.join(SUMO_HOME, "bin", exe)

def load_json(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)

FIELD = load_json("field_data.json")
CFG = load_json("config.json")

def _add_future_cases():
    fu = CFG.get("future")
    if not fu:
        return
    for base in fu["cases"]:
        for yr in fu["horizons"]:
            for tag, g in fu["rates"].items():
                f = (1 + g) ** (yr - fu["base_year"])
                src = FIELD["cases"][base]
                FIELD["cases"][f"{base}_{yr}_{tag}"] = {
                    "label": f"{src['label']} — {yr}, {tag} growth ({g*100:.0f}%/yr, x{f:.2f})",
                    "groups": src["groups"], "growth_factor": f, "base_case": base,
                    "counts": {st: {m: v * f for m, v in mv.items()} for st, mv in src["counts"].items()}}

_add_future_cases()

# ----------------------------------------------------------------------------- network layout
# Corridor runs west -> east: Sunrise outer | SI | D1 | MG | D2 | ME | D3 | AB | Miracle.
# Turn directions in the count sheets are consistent with this layout (right-hand traffic).
G = CFG["geometry"]
X_SI, X_MG = 0, G["spacing_m"]["SI-MG"]
X_ME = X_MG + G["spacing_m"]["MG-ME"]
X_AB = X_ME + G["spacing_m"]["ME-AB"]
L_SIDE = G["side_leg_m"]
NODES = {
    "SIo": (-G["outer_leg_m"], 0), "SI": (X_SI, 0), "D1": ((X_SI + X_MG) / 2, 0), "MG": (X_MG, 0),
    "D2": ((X_MG + X_ME) / 2, 0), "ME": (X_ME, 0), "D3": ((X_ME + X_AB) / 2, 0), "AB": (X_AB, 0),
    "Mir": (X_AB + L_SIDE, 0),
    "SIp": (X_SI, G["pothole_length_m"]), "Sin": (X_SI, L_SIDE),          # Sinamar II (north)
    "Ave": (X_MG, L_SIDE), "Gate": (X_MG, -L_SIDE),                     # USM Avenue (N, in only), Main Gate (S, in only)
    "Mer": (X_ME, L_SIDE), "Exit": (X_ME, -L_SIDE),                     # Mercado (N), Exit Gate (S, out only)
    "Abe": (X_AB, L_SIDE), "Ari": (X_AB, -L_SIDE),                      # Abellera (N), Aringay (S)
    "D1s": ((X_SI + X_MG) / 2, 60), "D2s": ((X_MG + X_ME) / 2, 60), "D3s": ((X_ME + X_AB) / 2, 60),
}
CORRIDOR = [("SIo", "SI"), ("SI", "D1"), ("D1", "MG"), ("MG", "D2"), ("D2", "ME"), ("ME", "D3"), ("D3", "AB")]
TWO_WAY_SIDE = [("Mir", "AB"), ("Sin", "SIp"), ("SIp", "SI"), ("Mer", "ME"), ("Abe", "AB"), ("Ari", "AB"),
                ("D1s", "D1"), ("D2s", "D2"), ("D3s", "D3")]
ONE_WAY = [("Ave", "MG"), ("MG", "Gate"), ("Exit", "ME")]

def eid(a, b):
    return f"{a}2{b}"

# Movement names in field_data.json -> (from edge, to edge)
LEG_IN = {
    "SI": {"USM side": "D12SI", "Sunrise outer": "SIo2SI", "Sinamar II": "SIp2SI"},
    "MG": {"USM Avenue": "Ave2MG", "Sunset": "D22MG", "Sunrise": "D12MG"},
    "ME": {"Main Gate side": "D22ME", "Mercado": "Mer2ME", "Abellera side": "D32ME", "Exit Gate": "Exit2ME"},
    "AB": {"Abellera": "Abe2AB", "Aringay": "Ari2AB", "Miracle": "Mir2AB", "Sunset": "D32AB"},
}
LEG_OUT = {
    "SI": {"USM side": "SI2D1", "Sunrise outer": "SI2SIo", "Sinamar II": "SI2SIp"},
    "MG": {"Main Gate": "MG2Gate", "Sunset": "MG2D2", "Sunrise": "MG2D1"},
    "ME": {"Main Gate side": "ME2D2", "Mercado": "ME2Mer", "Abellera side": "ME2D3"},
    "AB": {"Abellera": "AB2Abe", "Aringay": "AB2Ari", "Miracle": "AB2Mir", "Sunset": "AB2D3"},
}
APPROACHES = {j: list(v.values()) for j, v in LEG_IN.items()}
STATIONS = ["SI", "MG", "ME", "AB"]

def movement_edges(station, name):
    a, b = name.split(">")
    return LEG_IN[station][a], LEG_OUT[station][b]

# ----------------------------------------------------------------------------- vehicle types
VTYPES = {
    "motorcycle": dict(vClass="motorcycle", length="2.0", width="0.8", minGap="0.8", accel="2.5", decel="5.0",
                       maxSpeed="16.7", speedFactor="normc(1.05,0.15,0.7,1.5)", latAlignment="arbitrary",
                       lcSublane="3.0", minGapLat="0.3", impatience="0.5", jmCrossingGap="3", color="1,0.6,0.1"),
    "tricycle": dict(vClass="moped", length="2.8", width="1.4", minGap="1.0", accel="1.3", decel="3.5",
                     maxSpeed="11.1", speedFactor="normc(0.9,0.1,0.6,1.2)", latAlignment="right",
                     minGapLat="0.4", impatience="0.3", color="0.2,0.7,0.4"),
    "traysikad": dict(vClass="bicycle", length="2.5", width="1.3", minGap="0.8", accel="0.6", decel="2.5",
                      maxSpeed="3.6", speedFactor="normc(1.0,0.15,0.6,1.4)", latAlignment="right",
                      minGapLat="0.4", color="0.1,0.5,0.3"),
    "car": dict(vClass="passenger", length="4.5", width="1.8", minGap="2.0", accel="2.0", decel="4.5",
                maxSpeed="16.7", speedFactor="normc(0.95,0.1,0.6,1.3)", latAlignment="center",
                color="0.3,0.55,0.85"),
    "puj": dict(vClass="bus", length="6.5", width="2.0", minGap="2.0", accel="1.0", decel="4.0",
                maxSpeed="13.9", latAlignment="center", color="0.8,0.2,0.6"),
    "truck": dict(vClass="truck", length="7.5", width="2.3", minGap="2.5", accel="0.8", decel="4.0",
                  maxSpeed="13.9", latAlignment="center", color="0.45,0.45,0.45"),
    "bicycle": dict(vClass="bicycle", length="1.7", width="0.6", minGap="0.5", accel="1.0", decel="3.0",
                    maxSpeed="5.0", latAlignment="right", color="0.6,0.6,0.1"),
}
THREE_WHEEL = {"tricycle", "traysikad"}
# Negotiated right of way at unsigned junctions (field: short gaps, horn use, forced gaps; report 3.5, 5.2)
for _t, _a in VTYPES.items():
    _a["impatience"] = CFG["behaviour"]["impatience"]
    _a.update(jmTimegapMinor=CFG["behaviour"]["jmTimegapMinor"], jmCrossingGap=CFG["behaviour"]["jmCrossingGap"])
    if _t in ("motorcycle", "bicycle"):   # two-wheelers filter through gaps between crossing vehicles
        _a.update(jmIgnoreFoeProb=CFG["behaviour"]["two_wheeler_filter_prob"],
                  jmIgnoreFoeSpeed=CFG["behaviour"]["two_wheeler_filter_speed"])
    elif _t in ("tricycle", "traysikad"):
        _a.update(jmIgnoreFoeProb=CFG["behaviour"]["jmIgnoreFoeProb_small"],
                  jmIgnoreFoeSpeed=CFG["behaviour"]["jmIgnoreFoeSpeed"])

# ----------------------------------------------------------------------------- build network
def kmh(v):
    return f"{v / 3.6:.2f}"

def build_net(scn_id, out):
    scn = CFG["scenarios"][scn_id]
    pc, curb, aide = scn["priority_control"], scn["curbside"], scn["aide_MG"]
    os.makedirs(out, exist_ok=True)
    sp = G["speed_kmh"]
    w_norm, w_park = G["lane_width_m"], G["lane_width_with_roadside_parking_m"]
    friction_edges = {"D12MG", "D22MG", "MG2D1", "MG2D2", "D22ME", "ME2D2"}

    # node control
    types = {n: "priority" for n in NODES}
    for n in ("SIo", "Mir", "Sin", "Ave", "Gate", "Mer", "Exit", "Abe", "Ari", "D1s", "D2s", "D3s"):
        types[n] = "dead_end"
    if pc:
        types.update(SI="priority", MG="priority", ME="priority_stop", AB="priority_stop")
    else:  # no signs or markings: informal priority (straight-through streams), negotiated gaps (see vTypes)
        types.update(SI="priority", MG="priority", ME="priority", AB="priority")
    if aide:
        types["MG"] = "traffic_light"

    with open(os.path.join(out, "net.nod.xml"), "w") as f:
        f.write("<nodes>\n")
        for n, (x, y) in NODES.items():
            f.write(f'  <node id="{n}" x="{x}" y="{y}" type="{types[n]}"/>\n')
        f.write("</nodes>\n")

    def prio(e):
        if not pc:
            return 1  # equal priority on every leg: netconvert picks the straight road as the informal major
        # S1/S4 priority roads: Sunrise/Sunset through SI and ME, USM Avenue->Sunset at MG, Sunset-Aringay at AB
        if e in ("Ave2MG", "MG2D2", "MG2Gate"):
            return 4
        if e in ("D32AB", "AB2D3", "Ari2AB", "AB2Ari"):
            return 3
        if e in ("D12MG", "D22MG"):
            return 1
        return 2 if e in corridor_ids else 1

    corridor_ids = {eid(a, b) for a, b in CORRIDOR} | {eid(b, a) for a, b in CORRIDOR} | {"AB2Mir", "Mir2AB"}
    edges = []
    for a, b in CORRIDOR + [("AB", "Mir")]:
        edges += [(a, b, sp["corridor"]), (b, a, sp["corridor"])]
    for a, b in TWO_WAY_SIDE:
        if (a, b) == ("Mir", "AB"):
            continue
        s = sp["side"]
        if (a, b) == ("SIp", "SI"):
            s = sp["side"] if curb else sp["pothole"]
        edges += [(a, b, s), (b, a, s)]
    for a, b in ONE_WAY:
        edges.append((a, b, sp["gate"]))
    with open(os.path.join(out, "net.edg.xml"), "w") as f:
        f.write("<edges>\n")
        for a, b, s in edges:
            e = eid(a, b)
            w = w_park if (e in friction_edges and not curb) else w_norm
            f.write(f'  <edge id="{e}" from="{a}" to="{b}" numLanes="1" speed="{kmh(s)}" '
                    f'priority="{prio(e)}" width="{w}" sidewalkWidth="1.5"/>\n')
        f.write("</edges>\n")

    # pedestrian crossings (MG crosswalk is marked; vehicles must yield there)
    mg_prio = "false"  # faded crosswalk; in practice pedestrians cross in gaps or force their way (jamtime)
    with open(os.path.join(out, "net.con.xml"), "w") as f:
        f.write("<connections>\n")
        f.write(f'  <crossing node="MG" edges="MG2D2 D22MG" priority="{mg_prio}" width="3"/>\n')
        f.write(f'  <crossing node="MG" edges="MG2D1 D12MG" priority="{mg_prio}" width="3"/>\n')
        f.write(f'  <crossing node="MG" edges="Ave2MG" priority="{mg_prio}" width="3"/>\n')
        f.write('  <crossing node="ME" edges="ME2D2 D22ME" priority="false"/>\n')
        f.write('  <crossing node="SI" edges="SI2D1 D12SI" priority="false"/>\n')
        f.write('  <crossing node="AB" edges="AB2D3 D32AB" priority="false"/>\n')
        f.write("</connections>\n")

    cmd = [binary("netconvert"), "-n", "net.nod.xml", "-e", "net.edg.xml", "-x", "net.con.xml",
           "-o", "net.net.xml", "--no-turnarounds", "true", "--sidewalks.guess", "true",
           "--sidewalks.guess.min-speed", "0", "--sidewalks.guess.max-speed", "50",
           "--walkingareas", "true", "--opposites.guess", "true", "--junctions.corner-detail", "5",
           "--tls.cycle.time", str(CFG["simulation"]["traffic_aide_cycle_s"]),
           "--no-warnings", "true"]
    subprocess.run(cmd, cwd=out, check=True)
    return os.path.join(out, "net.net.xml")

# ----------------------------------------------------------------------------- demand
def candidate_routes(net_file, out):
    import sumolib
    net = sumolib.net.readNet(net_file, withPedestrianConnections=False)
    sources = [e for e in net.getEdges() if e.getFromNode().getType() == "dead_end" and e.allows("passenger")]
    sinks = {e.getID() for e in net.getEdges() if e.getToNode().getType() == "dead_end" and e.allows("passenger")}
    routes = []

    def dfs(edge, path, nodes):
        if edge.getID() in sinks and len(path) > 1:
            routes.append(list(path))
            return
        for nxt in edge.getOutgoing():
            if not nxt.allows("passenger"):
                continue
            n = nxt.getToNode().getID()
            if n in nodes:
                continue
            path.append(nxt.getID()); nodes.add(n)
            dfs(nxt, path, nodes)
            path.pop(); nodes.discard(n)

    for s in sources:
        dfs(s, [s.getID()], {s.getFromNode().getID(), s.getToNode().getID()})
    f = os.path.join(out, "candidates.rou.xml")
    with open(f, "w") as fh:
        fh.write("<routes>\n")
        for i, r in enumerate(routes):
            fh.write(f'  <route id="c{i}" edges="{" ".join(r)}"/>\n')
        fh.write("</routes>\n")
    return f, len(routes)

def turn_file(case, out):
    sim = CFG["simulation"]
    T = sim["warmup_s"] + sim["period_s"]
    scale = T / 3600.0
    f = os.path.join(out, f"turns_{case}.xml")
    with open(f, "w") as fh:
        fh.write(f'<data>\n  <interval id="{case}" begin="0" end="{T}">\n')
        for st in STATIONS:
            for name, v in FIELD["cases"][case]["counts"][st].items():
                a, b = movement_edges(st, name)
                fh.write(f'    <edgeRelation from="{a}" to="{b}" count="{round(v * scale)}"/>\n')
        fh.write("  </interval>\n</data>\n")
    return f

def sample_routes(case, seed, cand, out):
    turns = turn_file(case, out)
    T = CFG["simulation"]["warmup_s"] + CFG["simulation"]["period_s"]
    f = os.path.join(out, f"sampled_{case}_{seed}.rou.xml")
    cmd = [sys.executable, os.path.join(SUMO_HOME, "tools", "routeSampler.py"), "-r", cand,
           "--turn-files", turns, "-o", f, "--optimize", "full", "--minimize-vehicles", "0.3", "-b", "0", "-e", str(T),
           "--seed", str(seed), "--write-flows", "number", "--prefix", f"{case}_"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    return f

def write_demand(case, seed, sampled, scn_id, out, net_file):
    """Expand sampled route flows into individual vehicles with types and loading stops."""
    rng = random.Random(seed * 7919 + hash(case) % 1000)
    comp = {k: v for k, v in FIELD["composition"].items() if not k.startswith("_")}
    types, weights = zip(*comp.items())
    sim = CFG["simulation"]
    T = sim["warmup_s"] + sim["period_s"]
    curb = CFG["scenarios"][scn_id]["curbside"]
    dwell = CFG["friction"]["loading_dwell_s"]
    zones = CFG["friction"]["loading_zone_edges"]
    loads = FIELD["friction"]["tricycle_loading_events_per_h"]

    vehicles = []
    root = ET.parse(sampled).getroot()
    route_edges = {r.get("id"): r.get("edges") for r in root.iter("route") if r.get("id")}
    for fl in root.iter("flow"):
        edges = fl.find("route").get("edges") if fl.find("route") is not None else route_edges[fl.get("route")]
        n = int(fl.get("number"))
        for k in range(n):
            vehicles.append((rng.uniform(0, T), edges))
    vehicles.sort()
    # probability that a three-wheeler passing a gate apron stops to load/unload
    n3 = {st: sum(1 for _, e in vehicles if zones[st] in e.split()) * (comp["tricycle"] + comp["traysikad"])
          for st in zones}
    p_stop = {st: min(1.0, loads[st] * T / 3600.0 / max(n3[st], 1)) for st in zones}

    f = os.path.join(out, f"demand_{scn_id}_{case}_{seed}.rou.xml")
    with open(f, "w") as fh:
        fh.write("<routes>\n")
        for t, a in VTYPES.items():
            a = dict(a)
            if CFG["scenarios"][scn_id]["priority_control"] and "jmIgnoreFoeProb" in a:
                a["jmIgnoreFoeProb"] = CFG["behaviour"]["jmIgnoreFoeProb_with_signs"] if a["vClass"] not in ("motorcycle",) or True else a["jmIgnoreFoeProb"]
                if t in ("motorcycle", "bicycle"):
                    a["jmIgnoreFoeProb"] = CFG["behaviour"]["two_wheeler_filter_prob_with_signs"]
            attrs = " ".join(f'{k}="{v}"' for k, v in a.items())
            fh.write(f'  <vType id="{t}" {attrs}/>\n')
        # pedestrians (written first: route files must be sorted by departure time)
        import sumolib
        net = sumolib.net.readNet(net_file, withPedestrianConnections=True)
        pid = 0
        for st, flows in FIELD["pedestrians"].items():
            if st.startswith("_"):
                continue
            for name, v in flows.items():
                if name.startswith("_"):
                    continue
                ods = ped_od(st, name)
                for a, b in ods:
                    ea, eb = net.getEdge(a), net.getEdge(b)
                    pa = 3.0 if ea.getFromNode().getID() == st else ea.getLength() - 3.0
                    pb = 3.0 if eb.getFromNode().getID() == st else eb.getLength() - 3.0
                    num = max(1, round(v * FIELD["cases"][case].get("growth_factor", 1.0) * T / 3600 / len(ods) / CFG["friction"]["pedestrian_group_size"]))
                    fh.write(f'  <personFlow id="p{pid}" begin="0" end="{T}" number="{num}" departPos="{pa:.1f}">'
                             f'<walk from="{a}" to="{b}" arrivalPos="{pb:.1f}"/></personFlow>\n')
                    pid += 1
        for i, (dep, edges) in enumerate(vehicles):
            vt = rng.choices(types, weights)[0]
            stops = ""
            if vt in THREE_WHEEL:
                for st, z in zones.items():
                    if z in edges.split() and rng.random() < p_stop[st]:
                        if curb:
                            stops += f'<stop parkingArea="load_{st}" duration="{dwell}"/>'
                        else:
                            stops += f'<stop lane="{z}_1" endPos="-8" duration="{dwell}"/>'
            fh.write(f'  <vehicle id="v{i}" type="{vt}" depart="{dep:.1f}" departLane="best" '
                     f'departSpeed="max" departPosLat="random"><route edges="{edges}"/>{stops}</vehicle>\n')
        fh.write("</routes>\n")
    return f

def ped_od(st, name):
    """Sidewalk origin/destination edges that force the walk across the named leg."""
    if st == "MG":
        if name.startswith("across Sunset, gate"):
            return [("MG2D2", "D22MG")]
        if name.startswith("across Sunset, Avenue"):
            return [("D22MG", "MG2D2")]
        if name == "across Sunrise":
            return [("MG2D1", "D12MG"), ("D12MG", "MG2D1")]
        if name == "across USM Avenue":
            return [("MG2D1", "D22MG"), ("D22MG", "MG2D1")]
    if st == "ME":
        return [("ME2D2", "D22ME"), ("D22ME", "ME2D2")]
    if st == "SI":
        return [("SI2D1", "D12SI"), ("D12SI", "SI2D1")]
    if st == "AB":
        return [("AB2D3", "D32AB"), ("D32AB", "AB2D3")]
    raise KeyError(name)

def write_additional(scn_id, out):
    sim = CFG["simulation"]
    b, e = sim["warmup_s"], sim["warmup_s"] + sim["period_s"]
    f = os.path.join(out, "add.xml")
    with open(f, "w") as fh:
        fh.write("<additional>\n")
        # loading bays (off the travelled lane) are only present with curbside management
        for st, z in CFG["friction"]["loading_zone_edges"].items():
            fh.write(f'  <parkingArea id="load_{st}" lane="{z}_1" startPos="40" endPos="-10" '
                     f'roadsideCapacity="6" onRoad="false" width="2.5"/>\n')
        fh.write(f'  <edgeData id="ed" file="edgedata.xml" begin="{b}" end="{e}" withInternal="true" excludeEmpty="true"/>\n')
        fh.write("</additional>\n")
    return f

# ----------------------------------------------------------------------------- run + parse
def run_case(scn_id, case, seed, gui=False):
    out = os.path.join(BUILD, scn_id)
    net = os.path.join(out, "net.net.xml")
    if not os.path.exists(net):
        build_net(scn_id, out)
    common = os.path.join(BUILD, "demand")
    os.makedirs(common, exist_ok=True)
    cand = os.path.join(common, "candidates.rou.xml")
    if not os.path.exists(cand):
        candidate_routes(os.path.join(BUILD, "S0", "net.net.xml") if os.path.exists(os.path.join(BUILD, "S0", "net.net.xml"))
                         else build_net("S0", os.path.join(BUILD, "S0")), common)
    sampled = os.path.join(common, f"sampled_{case}_{seed}.rou.xml")
    if not os.path.exists(sampled):
        sample_routes(case, seed, cand, common)
    run_dir = os.path.join(out, f"{case}_{seed}")
    os.makedirs(run_dir, exist_ok=True)
    demand = write_demand(case, seed, sampled, scn_id, run_dir, net)
    add = write_additional(scn_id, run_dir)
    sim = CFG["simulation"]
    T = sim["warmup_s"] + sim["period_s"]
    cmd = [binary("sumo-gui" if gui else "sumo"), "-n", net, "-r", demand, "-a", add,
           "--begin", "0", "--end", str(T + 1800), "--step-length", str(sim["step_length_s"]),
           "--lateral-resolution", str(sim["lateral_resolution_m"]), "--seed", str(seed),
           "--time-to-teleport", str(sim["time_to_teleport_s"]), "--collision.action", "warn", "--time-to-impatience", str(CFG["behaviour"]["time_to_impatience_s"]), "--ignore-junction-blocker", "20",
           "--pedestrian.model", "striping", "--pedestrian.striping.jamtime", "60",
           "--device.emissions.probability", "1",
           "--tripinfo-output", "tripinfo.xml", "--tripinfo-output.write-unfinished", "true",
           "--vehroute-output", "vehroutes.xml", "--vehroute-output.exit-times", "true",
           "--queue-output", "queue.xml", "--statistic-output", "stats.xml",
           "--no-step-log", "true", "--no-warnings", "true", "--duration-log.disable", "true"]
    if gui:
        subprocess.run(cmd, cwd=run_dir)
        return None
    subprocess.run(cmd, cwd=run_dir, check=True)
    return parse_run(run_dir)

def junction_of(edge_id):
    if edge_id.startswith(":"):
        j = edge_id[1:].split("_")[0]
        return j if j in STATIONS else None
    for j, eds in APPROACHES.items():
        if edge_id in eds:
            return j
    return None

def glob_one(d, pat):
    import glob
    return glob.glob(os.path.join(d, pat))[0]

def parse_run(d):
    sim = CFG["simulation"]
    b, e = sim["warmup_s"], sim["warmup_s"] + sim["period_s"]
    res = {}
    # corridor-wide trip measures for vehicles departing in the analysis hour
    tl, tt, co2, unfinished = [], [], [], 0
    ped_wait = []
    for _, el in ET.iterparse(os.path.join(d, "tripinfo.xml")):
        if el.tag == "tripinfo":
            dd = float(el.get("departDelay", 0))
            wanted = float(el.get("depart")) - dd  # scheduled departure (insertion backlog counts as delay)
            if b <= wanted < e:
                if float(el.get("arrival", -1)) < 0:
                    unfinished += 1
                tl.append(float(el.get("timeLoss")) + dd); tt.append(float(el.get("duration")) + dd)
                em = el.find("emissions")
                if em is not None:
                    co2.append(float(em.get("CO2_abs")) / 1000.0)  # g
            el.clear()
        elif el.tag == "personinfo":
            if b <= float(el.get("depart")) < e:
                ped_wait.append(sum(float(x.get("timeLoss", 0)) for x in el.findall("walk")))
            el.clear()
    # vehicles scheduled in the analysis hour that were never inserted
    sched = 0
    for _, el in ET.iterparse(glob_one(d, "demand_*.rou.xml")):
        if el.tag == "vehicle":
            if b <= float(el.get("depart")) < e:
                sched += 1
            el.clear()
    res["scheduled"] = sched
    res["not_inserted"] = sched - len(tl)
    res["veh"] = len(tl)
    res["time_loss"] = statistics.mean(tl) if tl else 0
    res["travel_time"] = statistics.mean(tt) if tt else 0
    res["co2_g"] = statistics.mean(co2) if co2 else 0
    res["unfinished"] = unfinished
    res["ped_time_loss"] = statistics.mean(ped_wait) if ped_wait else 0
    # intersection delay: time loss on approach edges + junction internal edges, per vehicle served
    loss, served = defaultdict(float), defaultdict(float)
    root = ET.parse(os.path.join(d, "edgedata.xml")).getroot()
    for iv in root.iter("interval"):
        for ed in iv.iter("edge"):
            j = junction_of(ed.get("id"))
            if not j:
                continue
            loss[j] += float(ed.get("timeLoss", 0))  # summed over vehicles
            if not ed.get("id").startswith(":"):
                served[j] += float(ed.get("left", 0))
    res["delay"] = {j: (loss[j] / served[j] if served[j] else 0) for j in STATIONS}
    # max queue on approaches
    q = defaultdict(float)
    for _, el in ET.iterparse(os.path.join(d, "queue.xml")):
        if el.tag == "data":
            t = float(el.get("timestep"))
            if b <= t < e:
                for ln in el.iter("lane"):
                    j = junction_of(ln.get("id").rsplit("_", 1)[0])
                    if j:
                        q[j] = max(q[j], float(ln.get("queueing_length")))
            el.clear()
    res["max_queue"] = {j: q[j] for j in STATIONS}
    st = ET.parse(os.path.join(d, "stats.xml")).getroot()
    tel = st.find("teleports")
    res["teleports"] = int(tel.get("total")) if tel is not None else 0
    # simulated turning counts in the analysis hour (from exit times)
    turns = defaultdict(int)
    for _, el in ET.iterparse(os.path.join(d, "vehroutes.xml")):
        if el.tag == "vehicle":
            r = el.find("route")
            if r is not None and r.get("exitTimes"):
                eds, ex = r.get("edges").split(), [float(x) for x in r.get("exitTimes").split()]
                for i in range(len(eds) - 1):
                    if b <= ex[i] < e:
                        turns[(eds[i], eds[i + 1])] += 1
            el.clear()
    res["turns"] = {f"{a}|{c}": v for (a, c), v in turns.items()}
    return res

# ----------------------------------------------------------------------------- summary
def geh(m, c):
    return math.sqrt(2 * (m - c) ** 2 / (m + c)) if (m + c) > 0 else 0.0

def summarise(all_res, cases, scenarios):
    os.makedirs(RESULTS, exist_ok=True)
    out = {"cases": {c: FIELD["cases"][c]["label"] for c in cases},
           "scenarios": {s: CFG["scenarios"][s]["name"] for s in scenarios}, "summary": {}, "validation": {}}
    rows = []
    for c in cases:
        for s in scenarios:
            runs = all_res.get((s, c), [])
            if not runs:
                continue
            def ms(key, j=None):
                vals = [r[key][j] if j else r[key] for r in runs]
                return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else 0.0)
            rec = {"veh": ms("veh"), "time_loss": ms("time_loss"), "travel_time": ms("travel_time"),
                   "co2_g": ms("co2_g"), "ped_time_loss": ms("ped_time_loss"), "teleports": ms("teleports"),
                   "unfinished": ms("unfinished"), "scheduled": ms("scheduled"), "not_inserted": ms("not_inserted"),
                   "delay": {j: ms("delay", j) for j in STATIONS}, "max_queue": {j: ms("max_queue", j) for j in STATIONS}}
            out["summary"].setdefault(c, {})[s] = rec
            row = {"case": c, "scenario": s, "name": CFG["scenarios"][s]["name"], "seeds": len(runs),
                   "vehicles": round(rec["veh"][0]), "time_loss_s": f"{rec['time_loss'][0]:.1f}",
                   "time_loss_sd": f"{rec['time_loss'][1]:.1f}", "travel_time_s": f"{rec['travel_time'][0]:.1f}",
                   "co2_g_per_veh": f"{rec['co2_g'][0]:.1f}", "ped_time_loss_s": f"{rec['ped_time_loss'][0]:.1f}",
                   "teleports": f"{rec['teleports'][0]:.1f}", "scheduled": round(rec["scheduled"][0]),
                   "not_inserted": round(rec["not_inserted"][0])}
            for j in STATIONS:
                row[f"delay_{j}_s"] = f"{rec['delay'][j][0]:.1f}"
                row[f"maxq_{j}_m"] = f"{rec['max_queue'][j][0]:.0f}"
            rows.append(row)
        # validation of S0 against observed turning counts
        if ("S0", c) in all_res:
            runs = all_res[("S0", c)]
            vrows = []
            for stn in STATIONS:
                for name, obs in FIELD["cases"][c]["counts"][stn].items():
                    a, b = movement_edges(stn, name)
                    sim = statistics.mean(r["turns"].get(f"{a}|{b}", 0) for r in runs)
                    vrows.append({"station": stn, "movement": name, "observed": obs, "simulated": round(sim, 1),
                                  "GEH": round(geh(sim, obs), 2)})
            out["validation"][c] = vrows
    with open(os.path.join(RESULTS, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    with open(os.path.join(RESULTS, "validation.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "station", "movement", "observed", "simulated", "GEH"])
        for c, vr in out["validation"].items():
            for r in vr:
                w.writerow([c, r["station"], r["movement"], r["observed"], r["simulated"], r["GEH"]])
    with open(os.path.join(RESULTS, "results.json"), "w") as f:
        json.dump(out, f, indent=1)
    return out

# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--gui", nargs=2, metavar=("SCENARIO", "CASE"))
    ap.add_argument("--cases", nargs="*", default=[c for c in FIELD["cases"] if "growth_factor" not in FIELD["cases"][c]])
    ap.add_argument("--future", action="store_true", help="run the future-year cases in config.json[future]")
    ap.add_argument("--out", default="results")
    ap.add_argument("--scenarios", nargs="*", default=list(CFG["scenarios"]))
    ap.add_argument("--seeds", nargs="*", type=int, default=CFG["simulation"]["seeds"])
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    global RESULTS
    if a.future:
        fu = CFG["future"]
        if a.cases == [c for c in FIELD["cases"] if "growth_factor" not in FIELD["cases"][c]]:
            a.cases = [f"{b}_{y}_base" for b in fu["cases"] for y in fu["horizons"]]
        if a.scenarios == list(CFG["scenarios"]):
            a.scenarios = fu["scenarios"]
        RESULTS = os.path.join(HERE, "results", "future")
    if a.out != "results":
        RESULTS = os.path.join(HERE, a.out)

    for s in a.scenarios:
        build_net(s, os.path.join(BUILD, s))
    common = os.path.join(BUILD, "demand"); os.makedirs(common, exist_ok=True)
    cand, n = candidate_routes(os.path.join(BUILD, a.scenarios[0], "net.net.xml"), common)
    print(f"{n} candidate routes")
    for c in a.cases:
        for sd in a.seeds:
            sample_routes(c, sd, cand, common)
    if a.dry_run:
        return
    if a.gui:
        run_case(a.gui[0], a.gui[1], a.seeds[0], gui=True)
        return
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(s, c, sd) for c in a.cases for s in a.scenarios for sd in a.seeds]
    all_res = defaultdict(list)
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        futs = {ex.submit(run_case, *j): j for j in jobs}
        for fu in futs:
            s, c, sd = futs[fu]
            r = fu.result()
            all_res[(s, c)].append(r)
            print(f"{s} {c} seed {sd}: time loss {r['time_loss']:.1f} s/veh, teleports {r['teleports']}", flush=True)
    summarise(all_res, a.cases, a.scenarios)
    if not a.future:
        try:
            import make_figures
            make_figures.main()
        except ImportError:
            pass

if __name__ == "__main__":
    main()
