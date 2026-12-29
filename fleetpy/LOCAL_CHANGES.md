# FleetPy: base version and local changes

This folder is [FleetPy](https://github.com/TUM-VT/FleetPy) (MIT license, see `LICENSE`), the fleet simulation that
the Multimodal Transportation System Model (MTSM, the rest of this repository) runs for microtransit. This file lists
everything in this folder that differs from upstream FleetPy, so that FleetPy can be updated or replaced without losing
a change, and so that the model's methods can state exactly which FleetPy it uses.

## Base version

**Upstream commit `7019960`** (`70199600297afd8fbc8dc256586dd064e0277599`, 2022-10-10, branch `main`,
"Broker, Reactive Repositioning, Scenario GUI").

How it was found (2026-11-07): every commit on every branch of `https://github.com/TUM-VT/FleetPy` was compared with
this folder, file by file, ignoring line endings. `7019960` contains 90 of the 97 files in `src/` byte for byte; no
commit contains more. No upstream file in `src/`, `data/` or `studies/` is missing here, and no code file was added.
The 7 other `src/` files differ only by the local changes below. Upstream FleetPy has moved on since (latest commit
2026-10-01); this repository has not been updated to it.

Line endings are not counted as a change: the code files here use CRLF, upstream uses LF; `run_examples.py` and the
data files restored from upstream on 2026-11-08 keep upstream's LF.

**Summary (2026-11-08):** this folder differs from upstream `7019960` only by four pandas-2 fixes in `src/`, small
edits to `run_examples.py`, one line in `README.md`, and old files added for MTSM that nothing reads (I-11). It
holds no model parameter or input of MTSM.

**Since 2026-12-23** MTSM uses FleetPy's C++ router (`network_type` `NetworkBasicWithStoreCpp` in the study areas'
constant configs; `NetworkBasicWithStore`, the Python router, before). It has to be compiled on each machine
(`env/README.md`, "FleetPy's C++ router"); the compiled files are git-ignored. The table below has all changes to `src/`.

**Since 2026-11-23:** the old MTSM files are removed (I-11, closed); `data/` and `studies/` hold only upstream files
(tracked), plus the git-ignored files that MTSM stages or writes during a run.

## How MTSM uses FleetPy

- Only `fleetpy_runner.py` (repository root) imports FleetPy. It puts this folder on `sys.path`, because FleetPy
  imports itself as the top-level package `src`.
- FleetPy finds `data/` and `studies/` next to `src/`, so they stay in this folder.
- MTSM's Lemon Grove inputs for FleetPy are kept in `mtsm_data/lemon_grove/fleetpy/` (`fleetpy_inputs/` until 2026-11-24;
  same folder layout as this folder) and copied into this folder before each FleetPy run (`fleetpy_runner.stage_inputs`):
  the road network, the initial vehicle distribution, the vehicle type `lemon_grove_vehtype` (capacity 8) and the
  constant config of the run; since 2026-11-24 the scenario config is written straight into
  `studies/example_study/scenarios/` by `fleetpy_runner.scenario_config_file` (until then it was copied too). The
  copies and the written file are git-ignored. Model inputs belong in `mtsm_data/`, not in this folder.
- In every iteration, MTSM writes the demand for FleetPy into
  `data/demand/lemon_grove_example_demand/matched/lemon_grove_example_network/` and reads FleetPy's results from
  `studies/example_study/results/`. Both are git-ignored. The demand folder holds no tracked file; the run creates
  it at its start (`config.check_run_config`, since 2026-11-23).
- FleetPy runs in the same Python process as MTSM (see `fleetpy_runner.py` for why).

## Local changes to code

| File | Change | Why |
|---|---|---|
| `src/demand/TravelerModels.py:74` | `.iteritems()` → `.items()` (old line kept as a comment) | pandas 2 removed `Series.iteritems` |
| `src/misc/config.py:126` | `pd.read_csv(..., squeeze=True)` → `pd.read_csv(...).squeeze("columns")` (old line kept as a comment) | pandas 2 removed `squeeze=` |
| `src/evaluation/standard.py:132` | same as above | same |
| `src/simulation/Vehicles.py:44` | same as above | same |
| `src/routing/NetworkBasic.py:250` | `.iteritems()` → `.items()` in `load_tt_file` (old line kept as a comment); 2026-11-24 | pandas 2 removed `Series.iteritems`; needed once a network has travel-time folders (`network_dynamics.csv`, MTSM's travel times per period) |
| `src/fleetctrl/repositioning/AlonsoMoraRepositioning.py:157-176` | the four `m.addConstr(expr, GRB.EQUAL / LESS_EQUAL, rhs, name)` → `m.addConstr(expr == rhs, name=...)` / `<=` (old lines kept as comments); 2026-11-27, I-52 | gurobipy 12 (12.0.3 in the model's environment) no longer takes the `(lhs, sense, rhs, name)` form: `TypeError` when repositioning has an idle vehicle and rejected customers. Not changed: three such calls in `src/fleetctrl/pooling/batch/AlonsoMora/AlonsoMoraAssignment.py` (not used by MTSM's scenarios) |
| `src/routing/cpp_router/PyNetwork.pyx:56, 58, 86, 88` | `dtype=np.float` → `dtype=np.float64`; 2026-12-23 | numpy (2.2 in the model's environment) has no `np.float`: the C++ router compiled, but stopped at its first many-to-one search. No value changes (`np.float` was the 64-bit float) |
| `src/routing/cpp_router/Network.cpp:535, 543` (529, 537 before 2026-12-29) | the start costs of the two-way search `0.00000001` and `0.0000001` → `0.0`; 2026-12-23 | they ended up in the result: every 1-to-1 travel time was 0.00000011 s too short, which changed a few assignments against the Python router. With 0 MTSM's reported results are those of the Python router (`docs/progress.md`, "FleetPy's C++ router") |
| `src/routing/cpp_router/Network.cpp:17-25` | `split` drops a trailing `\r` from the line before splitting it; 2026-12-29, I-60 | on Linux a CRLF file keeps the `\r` at the end of each line, so the last header (`edge_tt` of `edges_td_att.csv`) was not found and every travel time was unset after the first travel-time file. On Windows the reading already removed it: no change there (same travel times, same results) |
| `run_examples.py` | `import csv` added (unused); `.astype(object)` added in `read_outputs_for_comparison` (line 157); examples b) to j) commented out, so only example a) runs | avoids a pandas dtype warning in `check_assertions`; only the first example was needed |

The model's environment has pandas 2.2.3 (`env/`), so the four pandas changes are required (five since 2026-11-24).
MTSM's runner stages a study area's `network_dynamics.csv` and travel-time folders into
`data/networks/<area>_example_network/` when the area has them, and names the file in the scenario file
(`nw_dynamic_f`); before each staging it removes such folders left there, because FleetPy reads every integer-named
folder of a network when the scenario names no `network_dynamics` file.

Removed on 2026-11-07 (they were commented-out debug prints, no effect): extra lines in `src/FleetSimulationBase.py`,
`src/routing/NetworkBasic.py`, `src/routing/routing_imports/Router.py` and two in `run_examples.py`. These three
`src/` files are now identical to upstream.

`README.md` has one added line at the end (a command to run `src/evaluation/temporal.py`).

FleetPy's own example a) (`python run_examples.py` in this folder) runs, but serves 90 users where its check
expects 88 (I-12).

**Expected value of example a) here: 90 users** (2026-11-23, I-12 closed). Upstream `7019960`, unchanged, in an
environment with FleetPy's original versions (Python 3.8, numpy 1.19.5, pandas 1.2.0) also serves 90, with the same
`standard_eval.csv` values as this folder in the model's environment; the hash seed changes nothing. Upstream's
check value 88 does not match upstream's own code and data. `run_examples.py` keeps the 88 (user's choice: no change
to FleetPy for this), so it prints a mismatch for 90; that mismatch is the expected result.

FleetPy's original `requirements.txt` (numpy 1.19.5, pandas 1.2.0, ...) is not in this folder. The repository root's
`requirements.txt` points to `env/`, the model's locked environment; the original list is in the git history
(commit `6d311ee`).

## Local changes to data

Current state (2026-11-23): `data/` and `studies/` match upstream; the 91 files below were removed (`git rm`; they
are in the git history, the last commit that has them is `91c7486`). Before their removal, every tracked file in the
repository was searched for their names: only the 13 configs (which name the old demand files) and old scripts in
`standalone_scripts/` refer to them; nothing the model run, the optimizer or `tools/` uses. (`standalone_scripts/`
was removed on 2026-11-25; it is in the git history.)

State on 2026-11-08: `data/` and `studies/` matched upstream, except for files added for MTSM that the run does not
read:

- **Added files** (not in upstream; none of them is read by the Lemon Grove run; I-11; removed 2026-11-23):
  - `data/demand/lemon_grove_example_demand/matched/lemon_grove_example_network/`: 69 old files;
  - `data/demand/example_demand/matched/example_network/`: 9 `lemon_grove_zonal_partition's effect on ...` plots;
  - `studies/example_study/scenarios/`: 13 old scenario configs whose study area is unknown,
    `example_ir_only_{5,10,15,20,30,40,50}_veh.csv` and `debug_example_ir_only*.csv` (6). They use
    `rq_file=fleetpy_demand.csv`, a name that existed in both the downtown and the Lemon Grove demand folder, and no
    code names them.

Earlier changes to FleetPy's data, all undone (details in `docs/progress.md` and `docs/open_issues.md`):

- **Vehicle types restored (2026-11-08):** `data/vehicles/default_vehtype.csv` and `low_range_vehtype.csv` had
  `maximum_passengers` changed from 4 to 8, because the Lemon Grove run used `default_vehtype`. Both are back to
  upstream. The model now has its own vehicle type, `lemon_grove_vehtype` (capacity 8), in
  `mtsm_data/lemon_grove/fleetpy_inputs/data/vehicles/`, copied into `data/vehicles/` before each run (I-09).
- **Downtown San Diego removed (2026-11-08):** the downtown configs had used FleetPy's `example_network` and
  `example_demand`, so FleetPy's example data had been overwritten. The 14 overwritten files (example network,
  demand `example_100/200/400`, initial vehicle distribution, depots, charging stations, zone mapping, 5 example
  configs) were restored from upstream `7019960`, byte for byte. Deleted: 283 downtown demand files (and plots),
  7 downtown network files, 33 downtown scenario configs (`downtown_sd_*` and `example_pool_1000_rq_*`), and 10
  files that only existed because the originals had been overwritten (`data/demand/example_demand_Munich/`,
  `node_zone_info_backup.csv`, `example_ir_heuristics_repositioning_origin.csv`). The last commit that has them is
  tagged `last-with-downtown-sd`.
- **Moved out of this folder (2026-11-07):** the Lemon Grove network (`data/networks/lemon_grove_example_network/`),
  its initial vehicle distribution and the 28 `lemon_grove_*` scenario configs, to
  `mtsm_data/lemon_grove/fleetpy_inputs/`.
