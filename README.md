# USM Sunrise–Sunset Street corridor: Traffic Impact Assessment and SUMO microsimulation

Field data, a SUMO microsimulation and a web dashboard for the Traffic Impact Assessment (TIA) of four unsignalised intersections beside the University of Southern Mindanao (USM) main campus in Kabacan, Cotabato, Philippines:

| Code | Intersection |
|---|---|
| SI | Sinamar II – Sunrise St junction |
| MG | USM Main Gate junction |
| ME | Mercado St – Sunset St / USM Exit Gate junction |
| AB | Abellera – Aringay – Sunset – Miracle intersection |

![SUMO representation of the corridor](docs/fig6_1_sumo_network.png)

Turning-movement counts were made by Sections A and B on 11 and 12 November 2026 (6:30–7:30 AM and 4:30–5:30 PM). The model reproduces the counted turning movements and compares the measures recommended in the report.

## Watch the simulation

- Animated playback (S0 existing vs S4 combined, Wed PM peak): `sim.html`
- Results dashboard: `index.html`

Open either file in a browser after downloading, or view them online through GitHub Pages once it is enabled (Settings → Pages → Deploy from branch `main`, folder `/root`). Rebuild the playback with `python tools/make_animation.py`.

## Contents

| File | Purpose |
|---|---|
| `field_data.json` | Turning-movement counts (veh/h) per survey hour and station, vehicle mix, pedestrian crossings, roadside friction |
| `config.json` | Corridor geometry, behaviour parameters, simulation settings and scenario definitions. Values not measured in the field are marked as assumptions |
| `run_tia.py` | Builds the SUMO networks, samples routes to match the counts (routeSampler), runs every scenario, hour and seed, validates the existing-conditions model with GEH and writes `results/` |
| `make_figures.py` | Report figures (`docs/`) and result figures (`results/`) |
| `tools/build_dashboard.py` | Writes `index.html`, a self-contained dashboard of the counts and results |
| `RUN_SIMULATION.bat` | One-click run on Windows |

## Running the model

Requirements: Python 3.9+, [Eclipse SUMO](https://eclipse.dev/sumo/) 1.18 or later (`pip install eclipse-sumo` works, or set `SUMO_HOME`), `scipy` and `matplotlib`.

```bash
python run_tia.py                      # all hours, scenarios and seeds (~45 runs)
python run_tia.py --cases wed_pm --scenarios S0 S4 --seeds 11
python run_tia.py --gui S0 wed_pm      # watch one case in sumo-gui
python tools/build_dashboard.py        # refresh index.html
```

Outputs in `results/`: `validation.csv` (observed vs simulated turning volumes with GEH), `summary.csv` (time loss, travel time, delay and longest queue at each intersection, pedestrian time loss and CO₂ per scenario and hour; mean of seeds), `results.json` and figures.

## How the field data drive the model

| Field data | Model element |
|---|---|
| Turning-movement counts (Tables 4.3–4.6 of the report) | Routes sampled with SUMO routeSampler so that every counted movement is matched. One unobserved side access per corridor link absorbs the imbalance between counts made by different groups |
| Vehicle composition (Table 4.1) | Motorcycle 53.3%, motor-tricycle 11.2%, traysikad 23.1%, car 10.0%, PUJ 0.5%, truck 0.3%, bicycle 1.6% |
| Pedestrian crossings (A-G4 and site maxima) | Pedestrian flows across each leg, in groups of five (assumed) |
| Tricycle loading at MG (B-G3: 21 per hour) | On-lane stops of 25 s (assumed) at the MG and ME aprons |
| Parked vehicles at MG and ME | Effective width reduced from 3.5 m to 3.0 m on those approaches (assumed widths) |
| Potholes at the Sinamar II mouth (A-G2) | 10 km/h over 20 m |
| Short gaps, horn use, forced turns (A-G2) | Motorcycles and bicycles filter between crossing vehicles; three-wheelers accept short gaps at low speed |

## Scenarios

| ID | Scenario | Report recommendations |
|---|---|---|
| S0 | Existing conditions | — |
| S1 | Priority signs and markings | R4, R5, R6.1, R7, R10 |
| S2 | Curbside management and pavement repair | R1, R12, R13 |
| S3 | Peak-hour traffic aide and crosswalk at MG | R6.2, R8 |
| S4 | Combined (S1 + S2 + S3) | all of the above |

## Results (3 seeds per case)

Validation of the existing-conditions model: 90 of 102 counted movements (88%) have GEH < 5 (Wed AM 91%, Wed PM 79%, Thu PM 94%). Every miss is an under-estimate on the heaviest gate and USM Avenue movements, so simulated delays are likely higher than real ones. They are meant for comparing scenarios, not as a measured Level of Service.

Change in corridor time loss compared with S0:

| Survey hour | S1 Signs | S2 Curbside | S3 Aide at MG | S4 Combined |
|---|---|---|---|---|
| Wed 11 Nov, 6:30–7:30 AM | +17% | −4% | −20% | −17% |
| Wed 11 Nov, 4:30–5:30 PM | +31% | −16% | −8% | −6% |
| Thu 12 Nov, 4:30–5:30 PM | +23% | −5% | +6% | +14% |

* Curbside management and pavement repair (S2) reduced time loss in every hour, and delay at ME by 9–20%.
* The traffic aide at MG (S3) reduced pedestrian time loss at the crossings by 40–55%.
* Signs alone (S1) increased delay, most of all at the Exit Gate on Wednesday afternoon.
* No tested package reliably reduced afternoon delay at ME and AB.

![Delay by intersection](results/fig_delay.png)

## Limitations

Road widths, delays and queues were not measured. The widths, dwell times and pedestrian group size are assumptions set in `config.json`. Replace them with field values and rerun when the data listed in Section 5.5 of the report are collected.

## Citation

Montero, P. D. C. (2026). *SUMO microsimulation of the USM Sunrise–Sunset Street corridor* [Computer software and data]. https://github.com/monteropeterdominic-arch/Transportation_Engineeering_Project
