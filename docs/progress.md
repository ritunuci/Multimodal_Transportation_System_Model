# Reproducibility work: progress log

Goal: make the results we report for the research reproducible, and make the codebase self-contained (no
dependency on any folder outside `FleetPy_SanDiego`). Study area: **Lemon Grove only**.
Reported results: `mtsm_data/lemon_grove/output/`. Before 2026-10-23 they were written to
`D:\Ritun\Siwei_Micro_Transit\Bayesian_Optimization\lemon_grove\output_folder\`.
Entry point: `run_examples_new_parking.py`, run in the `fleetpy` conda env
(`C:\Users\Autonomicity\.conda\envs\fleetpy`, Python 3.10.19).

Newest entries go at the bottom of each phase. In the "Baseline findings" section, paths are relative to
`D:\Ritun\Siwei_Micro_Transit\` (the locations before `mtsm_data/`). Elsewhere they are relative to the codebase root.

Names: on 2026-11-07 the data folder `mtsm/` was renamed to `mtsm_data/` and the optimizer
`test_file_backup_latest.py` to `Bayesian_optimization_script.py`. This log uses the new names throughout, also for
earlier entries; commits before that date use the old names.

---

## Plan overview

| Phase | What | Status |
|---|---|---|
| 1 | Make a single run deterministic: seed, hash seed, PYTHONPATH, Gurobi check | Done, verified 2026-10-23 |
| 1b | Self-contained codebase: frozen, checksummed inputs and all outputs under `mtsm_data/` (former step 2.3); reference results; guard for unsupported configurations | Done, verified 2026-10-23 |
| 1c | Optimizer (`Bayesian_optimization_script.py`) reads and writes `mtsm_data/` instead of outside folders | Done 2026-10-23 (compiled, not run) |
| 2 | Freeze code (git: two-step commit, then GitHub repo) and environment (conda export, lock files) | Done 2026-10-23 and pushed (`65861ec`): git (Phase 2a); stale paths, env lock, rebuild test passed (Phase 2b). No `v2` tag (user's decision) |
| 2c | FleetPy as a separate module: `fleetpy/`, `fleetpy_runner.py`, inputs copied from `mtsm_data/` | Done 2026-11-08 (open: I-11, I-12) |
| 2d | Remove downtown San Diego: code (also commented), inputs and outputs | Done 2026-11-08 (left by decision: I-13, I-14) |
| 2e | Remove the `TRPartA`, `BayesianOptimization` and `debug_mode` branches (columns kept in the input file) | Done 2026-11-09 (open: I-15) |
| 2f | Restructure the entry script into a package (`docs/entry_script_refactor_plan.md`) | Done 2026-11-09 (open: I-16, I-17) |
| 2g | Only fare scenario 10: drop fare scenarios 0-9, the fare-scenario loop and the path cache (column kept) | Done 2026-11-09 (open: I-15, I-19) |
| 2h | Remove unused code from `network_algorithms.py` (skim functions left untouched) | Done 2026-11-09 (open: I-20) |
| 2i | Faster least-cost path search (`docs/path_search_speedup_plan.md`): run 18 -> 7 min | Done 2026-11-10 |
| 2j | Reuse the car and FRT paths across iterations: run 7 -> 5 min | Done 2026-11-10 |
| 2k | Move the helper modules from the root to `mtsm_model/helpers/` | Done 2026-11-10 |
| 2l | One parameter file `mtsm_constant_configurations.csv` (replaces `input_parameter.csv` and the values in the code) | Done 2026-11-10 |
| 2m | Delete the unused skim scripts and their five functions in `network_algorithms.py` (I-20) | Done 2026-11-11 |
| 2n | Transfers FRT <-> microtransit checked: discounted FRT fare no longer charged on alighting (I-23) | Done 2026-11-11 (open: I-22, I-24) |
| 2o | Transfer penalty `bt_f_trfer` per transfer behind a switch (off); link type 3 removed | Done 2026-11-11 (open: I-25, I-31) |
| 2p | Runs with `--config` (the optimizer's candidates) work again: FleetPy no longer gets the command line (I-26) | Done 2026-11-11 |
| 2q | Representative super-network script `pre_process/build_super_network.py` (not used by the model yet) | Done 2026-11-11 |
| 2r | Optimizer runs again: MKL threading set to sequential in `Bayesian_optimization_script.py` (I-27) | Done 2026-11-12 (open: I-03) |
| 2s | Base case's subsidy at the base FRT headway (I-28); reference updated (evaluation file) | Done 2026-11-12 |
| 2t | Evaluation file with one line per metric and the columns `FRT_only`, `FRT_and_micro`; the optimizer reads it by name (I-29); reference updated | Done 2026-11-12 (open: I-30) |
| 3 | Per-run provenance: `run_manifest.json`, one output folder per run, guard against two runs at once | To do |
| 4 | Check the results before reporting them (see "Open questions") | To do |
| 5 | Regression test against reference outputs (tool and reference done in 1b); reproduce on a second machine | Partly done |
| 6 | Report the spread over several seeds; use common seeds for optimization candidates | To do |

---

## Baseline findings (2026-10-22/23)

### How a run behaves
- A run takes about 30 min and converges at iteration 5 for the current `input_parameter.csv` (lemon_grove, fleet 2, headway 10, scenario 10).
- Every run rebuilds its networks from the `base_*` files. Nothing is read before the same run writes it, so no state carries over between runs.
- The script and FleetPy run in one process (`n_parallel_sim=1`).
- The optimizer is **`Bayesian_optimization_script.py`** (codebase root). `New folder/MOBO_for_micro.py` is an older
  variant, kept but not used. The optimizer launches the run with `subprocess.run([fleetpy python, script])`. It edits
  `input_parameter.csv` **by column index** (5–13) and reads the evaluation CSV by index (`rows[3][30]`, `rows[3][50]`,
  `rows[2][...]`, all of row 3 except indices 0–9 and 72). So new columns must be appended at the end of
  `input_parameter.csv`, and the evaluation CSV's columns must not change. (Corrected 2026-10-23: earlier entries
  wrongly named `MOBO_for_micro.py` as the optimizer.)

### Files read (inputs), from an I/O trace of a full run
- `Bayesian_Optimization\Input_parameter\input_parameter.csv`
- `Bayesian_Optimization\demand_data\lemon_grove\lemon_grove_trips_nodes_study_area_with_beta.csv`
- `Bayesian_Optimization\lemon_grove\initial_network_folder\initial_network\`: `auto_edges.csv`,
  `base_super_network_lemon_grove_micro_hw_10_virstop_75.csv`, `base_super_network_lemon_grove_non_micro_hw_10.csv`,
  `initial_super_network_non_micro_hw_20.csv`
- `Data\0719_input\`: `pre_nodes.csv`, `final_land_use.csv`, `activitysim_output\lemon_grove_mgra_pop_inc.csv`,
  `activitysim_output\lemon_grove_mgra_adj.csv`, `lemon_grove\initial_network\initial_super_network_micro_hw_20_virstop_100.csv`
- `Ritun\lemon grove\`: `super_network_transit_edges.csv`, `network_folder\pre_nodes.csv`, `mgra_node_mapping\nodes_mgra_mapping.csv`
- `FleetPy_SanDiego\studies\example_study\scenarios\`: `lemon_grove_constant_config_ir_repo.csv`,
  `lemon_grove_example_ir_heuristics_repositioning_2_veh.csv`
- `FleetPy_SanDiego\data\`: `networks\lemon_grove_example_network\base\{nodes.csv, edges.csv, crs.info}`,
  `vehicles\{default_vehtype.csv, low_range_vehtype.csv}`,
  `fleetctrl\initial_vehicle_distribution\lemon_grove_example_network\imbalanced.csv`

### Files written (outputs)
- **Reported results:** `Bayesian_Optimization\lemon_grove\output_folder\`. This holds
  `lemon_grove_evaluation_zonal_partition_False.csv`, `individual_results_{micro,non_micro}_M_…_scen_10.csv`,
  `debug_False_acc_super_network_*.csv` and `debug_False_lemon_grove_{micro,non_micro}_…_transit_edges_rders_scen_10.csv`.
- **Intermediate files** (rewritten every iteration):
  - `Bayesian_Optimization\lemon_grove\final_network_folder\final_super_network_micro_…_{AM,MD,PM,EV}_….csv`
  - `Bayesian_Optimization\lemon_grove\initial_network_folder\initial_network\initial_super_network_{micro_hw_10_virstop_75,non_micro_hw_10}.csv`
  - `FleetPy_SanDiego\data\demand\lemon_grove_example_demand\matched\lemon_grove_example_network\{lemon_grove_debug_False_fleetpy_demand.csv, debug_False_F_transit_demand_….csv}`
  - `FleetPy_SanDiego\studies\example_study\results\example_pool_repo_AM_sc_1\*`, which FleetPy empties before each simulation
- **Other:** `Data\0719_input\indiv_output_folder\iter_{n}_1_user-stats.csv`,
  `Data\0719_input\lemon_grove\initial_network\initial_super_network_*_hw_10*.csv`, `FleetPy_SanDiego\standard_bugfix.log`

### Why results changed from run to run
1. **Main cause (confirmed):** the mode choice draws `random.random()` per agent, and the script never seeded `random`.
   FleetPy re-seeds `random`/`np.random` with `random_seed` (0, from the constant config) at the start of each simulation, so iterations 1 and later were
   seeded by accident. Iteration 0 was not, and its draws carried through to the final results.
   - The values differ between seeds. See the seed table under Phase 1 → Verification.
   - Two runs with `random.seed(42)`, `np.random.seed(42)` and `PYTHONHASHSEED=0` were **byte-identical on every file in
     `output_folder\`**. Only `00_simulation.log` and the timing column of `3-0_op-dyn_atts.csv` differed.
2. **Possible cause:** `network_algorithms.read_network` keeps text node IDs in a `set`. String hashing changes per process, so
   Dijkstra could break ties between equal-cost paths differently. This is fixed by `PYTHONHASHSEED=0`. (The super-network uses integer IDs, which hash the same way in every process.)
3. **Possible cause:** AlonsoMora repositioning calls Gurobi 12.0.3 with `TimeLimit=120` s
   (`src/fleetctrl/repositioning/AlonsoMoraRepositioning.py:130`). A solve that hits the limit on a slower machine skips
   repositioning. The baseline run had no such solves.
4. **Environment:** `PYTHONPATH` contains `C:/Users/Danny/PhD_Thesis_Project_27` (which doesn't exist) and SUMO's tools folder.
   They could shadow modules.

### Harmless noise
- The `[WinError 32] ... 00_simulation.log` messages come from FleetPy's log file still being open from the previous iteration,
  so it can't be deleted and keeps growing. Result files are not affected.

---

## Phase 1: make a single run deterministic

### Changes (2026-10-23)
- `run_examples_new_parking.py`:
  - **Relaunch guard** at the top of `__main__`: if `PYTHONHASHSEED != "0"`, the script relaunches itself with
    `PYTHONHASHSEED=0` and without `PYTHONPATH`, then exits with the child's exit code. This works for runs from the IDE, the terminal
    and the optimizer's subprocess.
  - **Seed:** reads `random_seed` from `input_parameter.csv` (defaults to `0` if the column is missing), calls
    `random.seed` and `np.random.seed`, and prints the seed.
  - **One seed for everything:** `run_scenarios(..., random_seed=...)` overrides FleetPy's `random_seed` from the constant
    config, so a single number controls the mode-choice draws and the simulation.
  - **Gurobi check:** `warn_non_optimal_repositioning()` runs after each FleetPy run and prints a red warning if any
    `70_repo_am_opt_model_infeasible_*.lp` files exist. AlonsoMora writes one whenever Gurobi does not reach an optimal solution, including when it hits the time limit.
- `Bayesian_Optimization\Input_parameter\input_parameter.csv`: added `random_seed` as the **last** column, value `0`.
  The original is saved as `input_parameter.csv.bak_before_seed` in the same folder. The optimizer keeps the extra column when it rewrites the file.

### Effect on results
- FleetPy's seed was already 0, so iterations 1 and later use the same seed as before. Iteration 0 is now seeded too, so
  results will differ from earlier unseeded runs. The earlier runs were themselves one random draw, so this doesn't make
  them wrong, but numbers from before and after this change are not comparable.

### Verification (2026-10-23): passed
- Two runs (C, D) with the new code, launched like the optimizer does (plain `fleetpy` python, inherited
  `PYTHONPATH`, no `PYTHONHASHSEED`). Both logged `random_seed: 0 PYTHONHASHSEED: 0`, so the relaunch works. Each took about 30 min and
  converged at iteration 5. No Gurobi warnings.
- **33 of 35 output files were byte-identical, including every file in `output_folder\`.** The only differences were
  `00_simulation.log` (timestamps) and the timing column of `3-0_op-dyn_atts.csv`. Neither is a result.
- The evaluation CSV has 3 data rows. Rows 1–2 are the fixed-route-only baseline (`FRT_only_scen`, `non_micro`).
  Row 3 is the microtransit scenario, and it is the row the optimizer reads (`rows[3]`).
- Row 3 (microtransit scenario), same input parameters, different seeds:

| Metric | unseeded | seed 42 (A = B) | **seed 0 (C = D), reference** |
|---|---|---|---|
| `tot_sub ($)` (optimizer objective 1) | 7579.70 | 7793.54 | **7781.654254** |
| `tt_mob_lgsm_inc_with_micro` (optimizer objective 2) | 857.47 | 1008.29 | **903.047435** |
| car mode share | 0.91395 | 0.920363 | 0.920363 |
| `M_trips` / `F_trips` | 77 / 26 | 66 / 23 | 68 / 22 |
| `M_avg_wait_time (s)` | 229.9 | 171.0 | 209.4 |
| `M_VMT (mi)` | 165.8 | 136.7 | 136.9 |

- Same seed gives identical values. A different seed moves objective 2 by up to about ±8% and objective 1 by about ±1.5% with
  nothing else changed. This is why Phase 6 matters, especially for the optimizer.

---

## Phase 1b: self-contained codebase (`mtsm_data/`)

### Layout (2026-10-23)
Each folder outside the codebase that the run used now has exactly one folder in `mtsm_data/`. No folder was split and no
file was renamed, so the code still builds the same file names. The folder constants are in `mtsm_paths.py`
(imported as `mtsm`). They are derived from the location of that file, so the codebase still works if it is moved.

| `mtsm_data/` folder | Former location (under `D:\Ritun\Siwei_Micro_Transit\`) | Contents |
|---|---|---|
| `input_parameter/` | `Bayesian_Optimization\Input_parameter` | `input_parameter.csv` (frozen input) |
| `region/` | `Data\0719_input` | `pre_nodes.csv`, `final_land_use.csv` (frozen) |
| `region/activitysim_output/` | `Data\0719_input\ActivitySim_output` | `lemon_grove_MGRA_pop_inc.csv`, `lemon_grove_MGRA_adj.csv` (frozen) |
| `lemon_grove/demand_data/` | `Bayesian_Optimization\demand_data\lemon_grove` | agent demand (frozen) |
| `lemon_grove/initial_network/` | `Bayesian_Optimization\lemon_grove\initial_network_folder\initial_network` | 4 frozen inputs plus 2 networks rebuilt each run |
| `lemon_grove/initial_network_0719/` | `Data\0719_input\lemon_grove\initial_network` | `..._hw_20_virstop_100.csv` (frozen) plus copies of the rebuilt networks, which the metrics code reads back |
| `lemon_grove/transit/` (+ `network_folder/`, `mgra_node_mapping/`) | `Ritun\Lemon Grove` (+ `Network_folder`, `MGRA_Node_Mapping`) | transit edges, road nodes, node→MGRA mapping (frozen) |
| `lemon_grove/final_network/` | `Bayesian_Optimization\lemon_grove\final_network_folder` | generated each iteration |
| `lemon_grove/indiv_output/` | `Data\0719_input\indiv_output_folder` | generated each iteration |
| `lemon_grove/output/` | `Bayesian_Optimization\lemon_grove\output_folder` | **reported results** |

- **Frozen inputs:** 14 files, copied unchanged. `mtsm_data/MANIFEST.csv` holds path, size, SHA-256 and role.
  `python tools/check_inputs.py` verifies them; `--write` regenerates the manifest. Only regenerate it after a deliberate
  input change, and record that change here.
- **FleetPy's own folders stay where FleetPy expects them:** `data/` and `studies/`. They were already inside the codebase, and are now
  referenced through `mtsm_paths` (`LG_FLEETPY_DEMAND_DIR`, `FLEETPY_RESULTS_DIR`) instead of absolute `D:/` paths.
- The old folders outside the codebase were **not modified or deleted**. The code no longer reads or writes them.

### Code changes (2026-10-23)
- `mtsm_paths.py`: new. All folder constants, derived from its own location.
- Rewired to `mtsm_paths`: only folder strings that a run actually uses, found with an I/O trace that recorded the
  calling line of every file access outside the codebase.
  - `folder_directory.py`: the lemon_grove branch of `TRPartA` + `BayesianOptimization` returns the `mtsm` folders.
  - `pre_process/process_network.py`: `update_initial_net_with_bayesian_headway()`, lemon_grove branch.
  - `output_performance_metrics.py`: module-level `network_folder` and `asim_output_folder`;
    `create_nodes_emp_dict()`, `accessibility_calculation()`, `all_scenario_fixed_acc_calculation()`,
    `get_fleetpy_eval_output_metrics()`, `get_transit_line_dist()`, `get_transit_link_info()`,
    `write_fixed_transit_link_vmt()` (lemon_grove / `TRPartA` + `BayesianOptimization` branches).
  - `update_network_files.py`: `copy_csv()` (user-stats copies), FleetPy results folder, initial and final network folders.
  - `get_microtransit_skims.py`: `get_node_ct()`, lemon_grove branch.
  - `run_examples_new_parking.py`: input-parameter folder, FleetPy results folder, and `standard_bugfix.log`, which now always
    goes to the codebase root instead of the current working directory.
- `run_examples_new_parking.py`, new startup block:
  - **Configuration guard.** The run stops with an error unless every `test_area` is `lemon_grove`, `TRPartA` and
    `BayesianOptimization` are TRUE, and `debug_mode_list` is FALSE. Other configurations still point to folders outside the
    codebase. `zonal_partition` is hard-coded to `False` in the script, so it can't be selected.
  - **Frozen-input check.** Prints a red warning (the run continues) if `check_inputs()` finds a missing or changed input.
  - **Output folders** in `mtsm_data/` are created if missing, since git does not keep empty folders.
- Not changed: absolute paths on branches the guard blocks (downtown_sd, `TR_PartA`, non-optimizer, zonal, debug), and unused
  variables on the active branches, such as `demand_folder` in `update_network_files.py` and `network_folder` in the main
  script. They no longer cause any file access.
- Line endings: the codebase uses CRLF; edited and new files are kept in CRLF.

### Reference results (2026-10-23)
- `docs/reference_results/lemon_grove_seed0/`: the outputs of the verified seed-0 run C from Phase 1, made
  **before** the restructuring. It holds the 9 reported files (`output/`) and 23 intermediate files (`intermediate/`), which help locate where
  a difference starts. `00_simulation.log` and `3-0_op-dyn_atts.csv` are left out because they change on every run.
  The README there lists the exact input parameters and how to check a code change.
- `tools/compare_reference.py`: compares the last run's files with the reference byte for byte. It ends with `REPRODUCED` or
  `NOT REPRODUCED` (exit code 0/1). FleetPy's `00_config.json` contains the codebase's absolute path, so in that one file
  the code root is replaced by a placeholder before comparing.
- **Rule from now on:** after any code change, do a full run with the reference inputs and seed, then
  `python tools/compare_reference.py` must report `REPRODUCED`.

### Verification (2026-10-23): passed
- Full run of the restructured code (seed 0) under the I/O tracer, about 30 min.
  - `tools/compare_reference.py`: **32 identical, 0 differing/missing, `REPRODUCED`**.
  - **No file access outside the codebase** except non-data items: matplotlib's font cache
    (`C:\Users\Autonomicity\.matplotlib`), the Windows null device opened while importing a library, and one directory listing of the
    tracer's own folder (it was on the import path only because the tracer lives there).
- Guard test: with `test_area=downtown_sd` and `debug_mode_list=TRUE`, the run stopped at startup with
  `ERROR: configuration ... is not self-contained (mtsm_data/) yet: test_area=['downtown_sd'] (only lemon_grove), debug_mode_list=True`
  and exit code 1. The parameter file was restored afterwards, and `check_inputs.py` passes.

### Optimizer note
- Addressed in Phase 1c, for the actual optimizer `Bayesian_optimization_script.py`.

---

## Phase 1c: optimizer reads and writes `mtsm_data/`

### Changes (2026-10-23), `Bayesian_optimization_script.py`
| What | Before | Now |
|---|---|---|
| Parameter file (read + written each call) | `Bayesian_Optimization/Input_parameter/input_parameter.csv` | `mtsm_data/input_parameter/input_parameter.csv` |
| Evaluation file (read) | `Bayesian_Optimization/lemon_grove/output_folder/lemon_grove_evaluation_zonal_partition_False.csv` | `mtsm_data/lemon_grove/output/` (same name) |
| Individual results (read) | `Bayesian_Optimization/lemon_grove/output_folder/individual_results_micro_M_…_scen_10.csv` | `mtsm_data/lemon_grove/output/` (same name) |
| Optimizer outputs (`per_call_results.csv`, `run_log.txt`, `indv_res/`, `per_itr_agg_sim_output/`, result CSVs, `indiv_call_timings_eval.csv`) | `Bayesian_Optimization/optimization_output/<folder_name>/` | `mtsm_data/lemon_grove/optimization_output/<folder_name>/` (`folder_name` is still `LG_submission_results_R2`) |
| Model launch | `run_examples_new_parking.py`, relative to the current working directory | absolute path in the codebase, `cwd` set to the codebase root, so the optimizer works from any working directory |

- New constant `mtsm_paths.LG_OPTIMIZATION_OUTPUT_DIR`. The script imports `mtsm_paths as mtsm`.
- Unchanged: the model's Python interpreter `C:/Users/Autonomicity/.conda/envs/fleetpy/python` (the environment is
  outside the codebase by nature; see Phase 2), all optimizer logic, column indices and file names.
- `New folder/MOBO_for_micro.py`: kept unchanged. It still points to the old folders.
- Earlier optimizer results in `Bayesian_Optimization/optimization_output/` were **not** moved. New optimizer runs start in
  `mtsm_data/lemon_grove/optimization_output/`.

### Verification
- The script compiles, CRLF line endings are kept, and no `D:/` path is left outside comments. **Not run.** A run takes many
  model evaluations and overwrites the parameter file.

### Consequence to keep in mind
- The optimizer overwrites `mtsm_data/input_parameter/input_parameter.csv`, which is a frozen input. After an optimizer
  session, the parameter file holds the last candidate's values. `tools/check_inputs.py` and the model's startup check will
  then report it as changed, and `tools/compare_reference.py` will not reproduce until the reference parameters are restored
  (they are listed in `docs/reference_results/README.md`). Long-term fix (Phase 3): give each run its own parameter
  file instead of editing the frozen one.
- `mtsm_data/lemon_grove/optimization_output/` is generated and git-ignored (Phase 2a).

---

## Phase 2a: git repository

### Repository (2026-10-23)
- Remote: `https://github.uci.edu/rituns/Multimodal_Transportation_System_Model`, branch `main`.
- Author for all commits: **Ritun Saha `<rituns@uci.edu>`**, set per repository (`git config user.name/user.email`).
  The machine's global git identity is a different user, so **set the identity again in every new clone**.
- Moved 2026-11-11: the repository is now `https://github.com/ritunuci/Multimodal_Transportation_System_Model`
  (clone `D:\Ritun\MTSM_project`), author **Ritun Saha `<ritunsaha95@gmail.com>`**. The old clone
  `D:\Ritun\Multimodal_Transportation_System_Model` has no remote and is kept only as an archive. The new clone was
  checked: all tracked files byte-identical to the old one, full seed-0 run **`REPRODUCED`**, `check_inputs.py` passes.
- Old clone deleted 2026-11-11 after a check: no commits, tags, stashes or untracked files were missing from the new
  clone; its git-ignored outputs were identical to the new clone's, apart from FleetPy's last-run log, config and timings.
- Two commits:
  1. **Baseline**: the codebase as found, before this reproducibility work. It still reads and writes folders outside the codebase.
  2. **Phases 1, 1b, 1c**: the current state, tagged **`v1-reproducible`**.
- The baseline's 7 changed files were reconstructed by undoing every recorded edit in reverse (a scratchpad script; each
  replacement had to match exactly once). Checks:
  - `run_examples_new_parking.py` came back to exactly 2204 lines and `Bayesian_optimization_script.py` to 640, as
    measured before any edit.
  - The changed lines sit at the same line numbers (154, 283, 2051) as read before any edit.
  - The diff between the two commits contains only the edits listed in Phases 1, 1b and 1c.
  - One unavoidable uncertainty: `folder_directory.py` is assumed to have started with one empty line (as first read),
    since the editing tool dropped it when the import was added at the top.
- No `Co-Authored-By` line in the commits (decided by the user). This document records what was changed and why.
- Line endings: `.gitattributes` contains `* -text`, so git stores and checks out **every file byte for byte**, whatever a
  machine's `core.autocrlf` is. Without it, a clone with different settings (or on Linux/macOS) could get LF versions of the
  frozen inputs and reference files, which would then fail the checksum and byte-for-byte checks. Files in the repo are CRLF.

### `.gitignore` (replaces the one inherited from FleetPy)
- Rule: **every input a run reads is tracked; everything a run writes is ignored**, so a fresh clone can reproduce
  `docs/reference_results/`.
- Ignored as run output: `studies/*/results/`, the per-iteration FleetPy demand files in
  `data/demand/lemon_grove_example_demand/matched/lemon_grove_example_network/`, the contents of
  `mtsm_data/lemon_grove/{output,final_network,indiv_output,optimization_output}/` (the folders stay via `.gitkeep`), and the networks
  rebuilt every run in `mtsm_data/lemon_grove/initial_network*/`. Exceptions keep the two frozen networks
  (`initial_super_network_non_micro_hw_20.csv` and `initial_super_network_micro_hw_20_virstop_100.csv`) tracked.
- Also ignored: `eval_output_dir/` (2023 outputs), `*.log`, the stray root `lemon_grove_debug_*_fleetpy_demand.csv`, IDE folders,
  and FleetPy's compiled C++ router (not used by this run). FleetPy's generic Python rules are kept.
- FleetPy's `data/` rules (which would have dropped the Lemon Grove network) were removed, so all of `data/`, including FleetPy's
  upstream example data, is tracked.
- Checked before committing:
  - All 23 files that the verified run reads before writing are tracked, and none of them is ignored.
  - The complete list of ignored files (570, of which 197 in the FleetPy demand folder are outputs of earlier runs) was
    reviewed: nothing else.

### Clone test (2026-10-23): passed
- Fresh clone of the two local commits into `D:\Ritun\mtsm_clone_test`: 716 tracked files, and `tools/check_inputs.py` passed.
- Full seed-0 run in the clone, under the I/O tracer: `tools/compare_reference.py` reported **32 identical, `REPRODUCED`**;
  the frozen inputs still matched afterwards; **`git status` was clean** (every generated file is ignored).
- **No access outside the clone**, and in particular none to the old `D:\Ritun\Siwei_Micro_Transit\FleetPy_SanDiego`
  folder. The only items were matplotlib's font cache, the Windows null device and the tracer's own folder. So no
  leftover absolute path into the old codebase is used.
- This result was recorded by amending commit 2 before the first push. The code tested is unchanged by the amendment.

---

## Phase 2b: environment freeze

### Plan
1. Stale-path cleanup and optimizer interpreter (below). **Done.**
2. Capture the `fleetpy` env in `env/`: `conda list --explicit --md5` (conda packages, win-64), `pip freeze` (102 of the
   135 packages come from pip, including pandas, gurobipy, networkx), `conda env export --no-builds` (readable fallback).
   `requirements.txt` is FleetPy's original and wrong for this model (numpy 1.19.5 / pandas 1.2.0 vs 2.2.6 / 2.2.3);
   replace it with a pointer to `env/`. **Done** (below).
3. Record what is outside the env: Gurobi 12.0.3 license, Windows 10. **Done** (below).
4. Optional: startup check that prints key package versions and warns if they differ from the lock. **Skipped**
   (user's decision, 2026-10-23); `python tools/export_env.py` does the full check on demand.
5. Rebuild test: new env from `env/` only, full run in a fresh clone, `REPRODUCED`. **Done, passed** (below).
6. Docs, commit, push. **Done** (`65861ec`). No `v2-env-locked` tag (user's decision).

### Step 1: stale hardcoded paths (2026-10-23)
- Scope: the modules the run imports, plus the optimizer. Standalone scripts the run never imports (`plotting_code.py`,
  `equity_analysis*.py`, `temp.py`, `result_process.py`, `pre_process/zonal_partition.py`,
  `pre_process/process_network_trial_edit.py`, `New folder/*`, `plotting_codes_old/*`, ...) still contain absolute
  paths and were **not** changed (decided by the user).
- Paths the run uses were already under the repo root since Phase 1b. What remained were about 170 live (uncommented) absolute
  paths on branches the run does not take.
- Rule applied:
  - An unused assignment on the active branch is commented out with a `# STALE:` prefix.
  - A branch or function whose folders are outside the codebase now calls `mtsm.not_self_contained(what)` (new in
    `mtsm_paths.py`), which raises `NotImplementedError` with a message pointing here. Its old lines stay as
    `# STALE:` comments. `grep -rn "STALE:"` lists them all.
- Files: `folder_directory.py`, `update_network_files.py`, `output_performance_metrics.py`, `get_microtransit_skims.py`,
  `inte_sys_mode_choice.py`, `network_algorithms.py`, `run_examples_new_parking.py` (one unused variable),
  `pre_process/process_network.py`, `pre_process/generate_demand_files.py`.
- Now stopped (with a clear error, instead of reading or writing old folders): downtown_sd, `TRPartA=False`,
  `BayesianOptimization=False` and zonal branches; the preprocessing functions that built today's frozen inputs
  (`create_mgra_pop_income_table`, `create_adjacent_MGRA_file`, `get_transit_link_route`, `construct_initial_network`,
  the demand-preparation functions in `generate_demand_files.py`); old downtown_sd functions (`MNL_choice`,
  `get_demand_nodes`, `get_microtransit_skims()`); and the files' own `__main__` test blocks.
  Note: `create_mgra_pop_income_table` would have overwritten the frozen `lemon_grove_MGRA_pop_inc.csv`; it now stops first.
- `accessibility_calculation()`: on the active branch, the fixed-route network folder (read only for
  `microtransit="non_micro"`, which the run never passes) was a stale path. It is now `None`, and that case stops.
- `create_nodes_emp_dict()`: removed a dead `super_network_emp` path built from a stale `output_folder` (never opened).
- `Bayesian_optimization_script.py`: the model is launched with `sys.executable` instead of
  `C:/Users/Autonomicity/.conda/envs/fleetpy/python`. Checked: only the `fleetpy` env has ax/torch/botorch/gurobipy
  (`fleetpy_ax` is empty), so the optimizer runs in `fleetpy` and the model gets the same interpreter as before.
- Not changed: `tools/compare_reference.py`'s `REFERENCE_CODE_ROOT` (data: where the reference run was made) and FleetPy's
  upstream `src/` example paths.

### Verification (2026-10-23): passed
- No live absolute path left in the edited files. All compile, CRLF kept, the run's modules import.
- pyflakes: every new "undefined name" comes after a `not_self_contained()` call in the same function (checked one by one).
- `determine_dolders` stops for downtown_sd, `BayesianOptimization=False` and `TRPartA=False`, and returns the `mtsm_data/`
  folders for the reference configuration.
- Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py` passes
  afterwards. Outside the codebase only matplotlib's font cache, the null device and the tracer's folder.

### Standalone scripts moved to `standalone_scripts/` (2026-10-23)
- Moved with `git mv`, unchanged (history kept): every `.py` file at the root and in `pre_process/` that the run, the
  optimizer and `tools/` do not import, plus the folders `New folder/` and `plotting_codes_old/`. 30 files in all.
  **Afterwards, the user moved the four FleetPy tools back to the root:** `run_examples.py`, `replay_pyplot.py`,
  `ScenarioCreatorGUI.py` and `scenario_creator.py` (which the GUI imports), so 26 files remain moved. The reproducibility
  check was not rerun for this (user's decision); the run imports none of them, and they are byte-identical to before.
  Subfolders keep their names (`standalone_scripts/New folder/`, `standalone_scripts/pre_process/`, ...), so earlier
  entries in this log that name `New folder/...` or `pre_process/zonal_partition.py` now mean the same files under
  `standalone_scripts/`.
  - Root (still moved): `agent_mode_path_choice_decision.py`, `equity_analysis.py`, `equity_analysis_part_2.py`,
    `headway_chek_TBD.py`, `plotting_code.py`, `result_process.py`, `temp.py`,
    `test_integrated_sys.py`, `testing_scenario_creation_backup.py`.
  - `pre_process/`: `generate_configs.py`, `process_network_trial_edit.py`, `zonal_partition.py`.
- Kept at the root: the 14 modules the run and the optimizer use (plus 3 in `pre_process/`) (static import closure, imports inside functions
  included), the empty `__init__.py`, and non-script files (`README.md`, `Input_Parameters.md`, the `.docx`/`.txt` notes).
  (2026-11-11: the `.docx`, `Micro Transit Code changing.docx`, was deleted; it held only its title, made
  2022-11-16, and nothing read it.)
- Checked before moving: no non-import references from staying code (file names in strings, `.gitignore`, `importlib`).
  `src/scenario_gui/` imports `ScenarioCreatorGUI` only under `TYPE_CHECKING`.
- Moved scripts import repo modules by name; run them from the root with `PYTHONPATH=.` (see `standalone_scripts/README.md`).
- Verification: full seed-0 run under the I/O tracer, `compare_reference.py` **32 identical, `REPRODUCED`**,
  `check_inputs.py` passes, no access to `standalone_scripts/` and nothing outside the codebase but the usual three items.
  A moved file that the run needed would have failed with `ImportError`, since it no longer exists at its old path.

### Step 2: environment lock files (2026-10-23)
- New `tools/export_env.py` (same pattern as `check_inputs.py`): `--write` creates `env/` from the running environment;
  without arguments it compares the running environment with `env/` (exit code 1 if anything differs).
  Run it with the env's own interpreter.
- `env/` (written from the `fleetpy` env, Python 3.10.19, win-64; conda 22.9.0 from `C:\ProgramData\Anaconda3`):
  - `fleetpy.conda-explicit.txt`: the 34 conda packages, URL + MD5 of each build (`conda list --explicit --md5`).
  - `fleetpy.pip.txt`: the 102 packages pip installed, `name==version`. Selected by each package's `INSTALLER`
    record (`pip`), which matches the 102 `pypi` rows of `conda list`. Not plain `pip freeze`: that writes conda's
    packages as `name @ file:///D:/bld/...` build paths, which cannot be installed elsewhere. Install with
    `pip install --no-deps` after the conda file.
  - `fleetpy.environment.yml`: `conda env export --no-builds` without the machine-specific `prefix:` line; readable,
    not exact, not used by the check.
  - `README.md`: how to recreate and check the env.
- Checked: `pip check` reports no broken requirements (so `--no-deps` gives a complete env); no pip package came from a
  local path or git URL (no `direct_url.json`); torch is PyPI's `2.9.0` (CPU build on Windows). `tzdata` is in both
  files on purpose: conda's `tzdata 2025b` (time-zone database) and pip's `tzdata 2025.2` are different packages
  (`conda list` shows one row per name, hence 135 rows for 136 packages).
- `python tools/export_env.py` right after `--write`: `environment ... matches ...` (exit code 0).
- `requirements.txt`: replaced by a comment pointing to `env/`. FleetPy's original list (numpy 1.19.5, pandas 1.2.0,
  networkx 2.3, geopandas 0.7.0, matplotlib 3.1.1, ...) is in the git history (commit `6d311ee`). FleetPy's `README.md`
  still says `conda install --file requirements.txt`; that now installs nothing.
- `.gitignore`: FleetPy's rules `env/` and `ENV/` (virtualenvs; git on Windows matches case-insensitively) ignored the new
  folder. Added `!/env/` so the repo-root `env/` is tracked.
- No model code changed, so no model run was needed. The real test of the lock files is step 5 (new env from `env/`
  only, full run in a fresh clone, `REPRODUCED`).

### Step 3: what is outside the environment (2026-10-23)
- `tools/export_env.py --write` now also writes `env/fleetpy.system.txt`: OS, CPU, Python, conda, BLAS, gurobipy, and
  the Gurobi license file's location, `TYPE`, `VERSION` and `EXPIRATION` (never the key, user name or host name).
  Regenerating left the three lock files byte-identical; the check still passes.
- `env/README.md`, new section "Outside the environment". Facts on the reference machine:
  - Windows 10 10.0.19045 (64-bit), Intel CPU (Family 6 Model 79), 12 logical CPUs; conda 22.9.0.
  - BLAS: numpy/scipy are built against Intel MKL 2024.2.2 (conda-forge `libblas ... _mkl`). MKL can choose
    CPU-dependent code paths; if a second machine does not reproduce, compare with `MKL_CBWR=COMPATIBLE`.
  - Gurobi: `ACADEMIC` license for version 12, `gurobi.lic` in the user's home folder.
    **Expired on 2026-10-21** (`GurobiError: License expired 2026-10-21` when an environment is started).
  - FleetPy's `n_cpu_per_sim` is 1, so a Gurobi solve uses one thread.
- **Why the runs of 2026-10-23 still reproduced with an expired license:** AlonsoMora repositioning
  (`AlonsoMoraRepositioning.determine_and_create_repositioning_plans`) returns before `_solve_gurobi` when no request
  was rejected since the last step. In the reference run, all 68 requests in every iteration (`indiv_output/iter_0..4`)
  have an operator and a pickup time: no rejections, so Gurobi is never started. The reference results do not depend on
  Gurobi at all.
- Consequence: any parameter set that causes rejections stops with the license error until the license is renewed.
  Renewing it is the user's action (academic license from gurobi.com, `grbgetkey`); see "Phase 2b: open issues found".

---

## Phase 2b: open issues found
- **Gurobi license expired (2026-10-21).** Renew it before any optimizer session or any scenario with rejections.
  The user will renew it.
  Renewed 2026-11-12 (expires 2027-11-12; I-01 closed, `env/fleetpy.system.txt` updated).
- ~~**Optimizer uses stale results when a model run fails.**~~ **Fixed 2026-10-23** (below). `run_script()` ignored the
  model's exit code, and `collect_output()` then read `lemon_grove_evaluation_zonal_partition_False.csv`. If a run
  stopped before writing it (e.g. the Gurobi license error), that file still held the **previous candidate's**
  results, which were recorded for the new candidate without any warning.

### Fix: optimizer stops on a failed model run (2026-10-23), `Bayesian_optimization_script.py`
- New `model_output_files(values)`: the two files `collect_output()` reads for a candidate (the evaluation file and
  `individual_results_micro_M_fsize_{d}_op_hr_15_hw_{f}_virstop_75_scen_10.csv`). `collect_output()` now uses it too.
- `run_script(values)` (was `run_script()`):
  - deletes both files **before** the model starts. The model rewrites both on every successful run (`open(..., 'w+')`),
    so this changes nothing for a good run. The individual-results file is named after fleet size and headway, so
    without this an earlier candidate with the same two values could also leave a matching stale file;
  - **after** the run raises `RuntimeError` (naming the candidate and pointing to `per_call_results.csv`) if the exit
    code is not 0, if either file is missing, or if the evaluation file has fewer than 4 rows (`collect_output()`
    reads rows 2 and 3; the model opens this file early in the run, so a crash can leave a partial one).
- Stopping (rather than skipping the candidate) keeps the optimizer honest: every candidate evaluated so far is already
  in `per_call_results.csv`, and skipping would need changes to the Bayesian-optimization loop.
- Checked that a model failure reaches the optimizer as a non-zero exit code: no `bugfix` parameter in the scenario
  configs and `run_scenarios` is called without `continue_next_after_error` (both would swallow FleetPy exceptions);
  the `except` around the convergence step re-raises; the relaunch guard passes the child's exit code on
  (`sys.exit(subprocess.call(...))`; exit code 1 shown in the Phase 1b guard test).
- Test (scratchpad, without importing the optimizer, because its import overwrites `per_call_results.csv`): the two
  functions taken from the source and run against a fake model process. Stale files were deleted before the fake model
  started; crash, crash with a partial evaluation file, exit 0 without individual results, and exit 0 with an
  incomplete evaluation file all stop with the expected message; a complete run returns normally. Compiles, CRLF kept,
  pyflakes clean. The optimizer itself was not run (Gurobi license), and the model code is unchanged, so no reference
  run was needed.
- After an optimizer session the model output folder holds the last candidate's files (as before).

### Step 5: rebuild test (2026-10-23): passed
- Fresh clone of commit `09e0684` into `D:\Ritun\mtsm_lock_test` (723 tracked files; lock files byte-exact, CRLF).
- New env built **only from the clone's `env/`**, on another drive and under another name than the original:
  `conda create -p D:\Ritun\envs\fleetpy_lock_test --file env/fleetpy.conda-explicit.txt`, then
  `python -m pip install --no-deps -r env/fleetpy.pip.txt` (`PYTHONPATH` unset, `PYTHONNOUSERSITE=1`).
- **Finding: the conda file brings no pip.** pip had upgraded itself to 25.2 in the original env, so pip counts as
  a pip package (it is in `fleetpy.pip.txt`, not in the conda file), and the new env had no pip to install the pip
  list with. Fix: `python -m ensurepip` first (installs Python's bundled pip 23.0.1; it did not touch conda's
  setuptools 80.9.0 / wheel 0.45.1), then the pip list, which replaced it with pip 25.2. `env/README.md` now has
  this step.
- Checks on the new env: `pip check`: no broken requirements; `python tools/export_env.py`:
  `environment D:\Ritun\envs\fleetpy_lock_test matches D:\Ritun\mtsm_lock_test\env` (all 34 conda and 102 pip
  packages identical). No user site-packages folder exists (`AppData\Roaming\Python\Python310`), so none leaked in.
- `tools/check_inputs.py` in the clone: all frozen inputs match.
- Full seed-0 run in the clone with the new env's Python, under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes afterwards; the clone's `git status` is clean.
- Trace: no access to the original `fleetpy` env, to the original repo or to `Siwei_Micro_Transit`; outside the clone
  only matplotlib's font cache, the null device and the tracer's folder.
- What this proves: `env/` fully describes a working environment, and the run depends only on the repo plus that
  environment. Not proven: another machine (same CPU, Windows and MKL here); that is Phase 5.
- The test env and the test clone were deleted afterwards; the original `fleetpy` env was not touched.

---

## FleetPy as a separate module (`fleetpy/`)

### Plan (2026-11-07, decisions by the user)
- FleetPy moves into `fleetpy/`. `fleetpy_runner.py` is the only MTSM module that imports it.
- FleetPy keeps running in the same Python process. A separate process would change the results: FleetPy re-seeds
  `random`/`np.random` during a simulation (`fleetpy/src/FleetSimulationBase.py:163`,
  `fleetpy/src/fleetctrl/repositioning/RepositioningBase.py:228`), and the mode choice of the next iteration continues
  from that state.
- MTSM keeps its FleetPy-format inputs in `mtsm_data/` and copies them into `fleetpy/` before each FleetPy run.
- Steps:
  1. Compare with upstream FleetPy.
  2. Move FleetPy, add the runner and the copied inputs, remove the debug-only edits.
  3. Give the model its own vehicle type (capacity 8), with a checked reference update (I-09). Done 2026-11-08.
  4. Restore FleetPy's example data, archive the downtown San Diego data, run FleetPy's own example (I-10).
     Done 2026-11-08 as step 1 of "Removing downtown San Diego" (downtown data deleted instead of archived).
  5. Docs. Done 2026-11-08.
- Not in this pass: deleting the old, unused MTSM files inside `fleetpy/` (I-11).

### Step 1: comparison with upstream (2026-11-07)
- Upstream `https://github.com/TUM-VT/FleetPy` was downloaded read-only into the scratchpad. Base: commit `7019960`
  (2022-10-10, `main`). It contains 90 of the 97 `src/` files byte for byte (line endings ignored), more than any
  other commit. Details and all differences: `fleetpy/LOCAL_CHANGES.md`.
- Code: 4 pandas-2 fixes; 3 files with commented-out debug prints only; no change to FleetPy's logic.
  `run_examples.py` (replaced by the user, commit `13fdc29`) is FleetPy's runner with small edits.
- Data: `data/vehicles/default_vehtype.csv` has capacity 8 instead of 4 and is used by the run (I-09); FleetPy's
  example data was overwritten with downtown San Diego data (I-10); 464 files were added (I-11).

### Step 2: move, runner, copied inputs (2026-11-07)
- Moved with `git mv` (history kept) into `fleetpy/`: `src/`, `data/`, `studies/`, `run_examples.py`,
  `replay_pyplot.py`, `scenario_creator.py`, `ScenarioCreatorGUI.py`, `README.md`, `LICENSE`, `Input_Parameters.md`,
  `__init__.py`. `requirements.txt` (points to `env/`) stays at the root.
- Moved to `mtsm_data/lemon_grove/fleetpy_inputs/` (same folder layout as `fleetpy/`):
  `data/networks/lemon_grove_example_network/` (11 files),
  `data/fleetctrl/initial_vehicle_distribution/lemon_grove_example_network/imbalanced.csv` and the 28 `lemon_grove_*`
  scenario configs.
- `fleetpy_runner.py` (new):
  - puts `fleetpy/` on `sys.path` and imports `src.*`;
  - holds the functions moved unchanged from the entry script: `run_single_simulation`, `run_scenarios` (with the
    `random_seed` override), `read_outputs_for_comparison`, `warn_non_optimal_repositioning`, `check_assertions` (now
    gets the log file as an argument) and `create_config_files`;
  - new `stage_inputs(cc, sc)`: copies the two config files and `LG_STAGED_INPUTS` (network nodes, edges, `crs.info`,
    initial vehicle distribution) from `mtsm_data/lemon_grove/fleetpy_inputs/` into `fleetpy/` and returns the paths of the
    copied config files. The copies are git-ignored.
- `run_examples_new_parking.py`:
  - `import os` (it used to come from FleetPy's `from src.misc.globals import *`) and `import fleetpy_runner as fleetpy`
    instead of the `src` imports; the unused `traceback` import removed;
  - scenario configs are read from, or created in, `mtsm.LG_FLEETPY_SCENARIOS_DIR`;
  - `fleetpy.stage_inputs(cc, sc)` before each FleetPy run;
  - the old FleetPy example branch (`test_repositioning=True`, never taken) points to `fleetpy/`.
- `mtsm_paths.py`: new `FLEETPY_DIR`, `LG_FLEETPY_INPUTS_DIR`, `LG_FLEETPY_SCENARIOS_DIR`; `LG_FLEETPY_DEMAND_DIR` and
  `FLEETPY_RESULTS_DIR` are now under `fleetpy/`.
- `tools/check_inputs.py`, `mtsm_data/MANIFEST.csv`: 6 new frozen inputs (the FleetPy inputs the reference run reads), 20
  in all. The 14 existing rows are unchanged.
- `tools/compare_reference.py`: in `00_config.json`, FleetPy's root folder (the code root when the reference was made,
  now `fleetpy/`) is replaced by a placeholder.
- `.gitignore`: FleetPy's rules now start with `fleetpy/`; the copied inputs are ignored.
- Removed the commented-out debug prints (decision D7) in `src/FleetSimulationBase.py`, `src/routing/NetworkBasic.py`
  and `src/routing/routing_imports/Router.py` (all three now identical to upstream) and two lines in `run_examples.py`.
  `fleetpy/run_examples.py` keeps the LF line endings it was committed with.
- New `fleetpy/LOCAL_CHANGES.md`: base version and every local change.

### Verification (2026-11-07): passed
- pyflakes on the entry script: no new warnings (the only undefined names are the old `pre_node` and `wait_times`).
  The runner is clean. Everything compiles; CRLF kept.
- The generated outputs of earlier runs were moved to the scratchpad first, so every compared file was written by this
  run.
- Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py`
  passes; `git status` shows no generated files.
- Trace: FleetPy reads only inside `fleetpy/`, and its Lemon Grove inputs are the copies; nothing is read under the old
  root `src/`, `data/` or `studies/`, or in `standalone_scripts/`; outside the repo only matplotlib's font cache, the
  null device and the tracer's folder.

### Renames (2026-11-07)
- `mtsm/` -> `mtsm_data/` (it holds the model's data: frozen inputs and outputs, no code) and
  `test_file_backup_latest.py` -> `Bayesian_optimization_script.py`, both with `git mv`.
- Code: one line, `MTSM_DIR` in `mtsm_paths.py`; all paths are built from it. The module `mtsm_paths` (imported as
  `mtsm`) keeps its name. The optimizer needs no change (it uses `mtsm_paths` only and does not name itself).
- `.gitignore` rules, comments, messages and docs updated. `MANIFEST.csv` (paths relative to the folder) and the
  reference results (they contain no `mtsm/` path) are unchanged.
- Verification (2026-11-07): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes; no generated files in `git status`; nothing read or written under `mtsm/`.

### Step 3: the model's own vehicle type (2026-11-08)
- New frozen input `mtsm_data/lemon_grove/fleetpy_inputs/data/vehicles/lemon_grove_vehtype.csv`: FleetPy's
  `default_vehtype.csv` as it was here (capacity 8, daily cost 2500 cent, 25 cent/km, 50 kWh, 10000 km), with only the
  name changed. `fleetpy_runner.stage_inputs` copies it into `fleetpy/data/vehicles/` (git-ignored).
- The 26 Lemon Grove scenario configs in `mtsm_data/` and `fleetpy_runner.create_config_files` use
  `lemon_grove_vehtype:N` instead of `default_vehtype:N`.
- `fleetpy/data/vehicles/default_vehtype.csv` and `low_range_vehtype.csv` restored from upstream `7019960`, byte
  for byte (capacity 4).
- `tools/check_inputs.py` and `mtsm_data/MANIFEST.csv`: the vehicle file added (21 frozen inputs); the checksum of
  `lemon_grove_example_ir_heuristics_repositioning_2_veh.csv` updated (only the type name changed). Before
  `--write`, `check_inputs.py` reported exactly that one config as changed.
- Verification (2026-11-08): full seed-0 run under the I/O tracer. `compare_reference.py`: 28 identical, 4 differing,
  exactly the 4 FleetPy files that contain the vehicle-type name (`00_config.json`, `2-0_op-stats.csv`,
  `2_vehicle_types.csv`, `standard_mod-0_veh_eval.csv`; 280 occurrences). Each was byte-identical to the run after
  replacing the old name with the new one, so the reference was updated by that replacement (documented in
  `docs/reference_results/README.md`). Then **32 identical, `REPRODUCED`**; `check_inputs.py` passes; no generated
  files in `git status`. The 9 reported results never differed. The trace shows FleetPy reading the copied
  `lemon_grove_vehtype.csv`.

### Step 5: docs and result (2026-11-08)
- `fleetpy/LOCAL_CHANGES.md` final: a summary of how this FleetPy differs from upstream `7019960`, the current state
  of its data first, then the history of the undone data changes; line endings described as they are.
- "Continuing work in a fresh clone": rules for `fleetpy/` added.
- Result: FleetPy is upstream `7019960` with four pandas-2 fixes, small `run_examples.py` edits and one README line;
  it holds no MTSM parameter or input. MTSM reaches it only through `fleetpy_runner.py`, in the same process, and
  copies its own inputs (network, initial vehicle distribution, vehicle type, scenario configs) from
  `mtsm_data/lemon_grove/fleetpy_inputs/` into `fleetpy/` before each run. Still open: old unused MTSM files inside
  `fleetpy/` (I-11) and FleetPy's own example a) serving 90 instead of 88 users (I-12).
- Docs only, no run needed.

---

## Removing downtown San Diego

### Plan (2026-11-08, decisions by the user)
- Goal: remove all downtown San Diego code (also commented code) and its input and output files; the model is
  Lemon Grove only. The Lemon Grove reference run must still reproduce after each step.
- Steps: 0) mark the last commit with downtown; 1) FleetPy data; 2) code in the run; 3) docs.
- Decisions: tag the last commit with downtown (D1); `standalone_scripts/` is not touched, since nothing runs it
  (D2); other dead branches (`TRPartA=False`, `BayesianOptimization=False`, debug mode) are left for later (D3); git
  history is kept, so the files can be recovered (D4). Step 1 replaces step 4 of the FleetPy separation (D6 there):
  the downtown files are deleted instead of archived.

### Step 0: marker (2026-11-08)
- Annotated tag `last-with-downtown-sd` on `4329154`, the last commit with downtown San Diego code and data. It is
  local until pushed (`git push origin last-with-downtown-sd`).

### Step 1: FleetPy data (2026-11-08)
- Every file in `fleetpy/data/` and `fleetpy/studies/` was compared with upstream `7019960`. The downtown files had
  FleetPy's example names (`example_network`, `example_demand`), so they were identified by node IDs: the downtown
  network has nodes 0-731, FRT stops 732-871 and microtransit nodes from 872 (FleetPy's Munich network: 7,617 nodes;
  Lemon Grove: 0-2269).
- Restored from upstream, byte for byte: the 14 overwritten example files (I-10, closed).
- Deleted (`git rm`): 283 downtown demand files and plots, 7 downtown network files, 33 downtown scenario configs
  (`downtown_sd_*`, and `example_pool_1000_rq_*`, whose demand `example_1000.csv` has only downtown node IDs), and
  10 files that only existed because the originals had been overwritten (FleetPy's moved-aside Munich demand and
  two backups).
- Kept: 13 old scenario configs whose study area could not be determined (I-11), the Lemon Grove leftovers (I-11)
  and FleetPy's vehicle files (vehicle-type step, I-09).
- After this step, `fleetpy/` differs from upstream only by the code changes in `fleetpy/LOCAL_CHANGES.md`, the
  vehicle files and the files listed under I-11.
- FleetPy's own example a) runs on the restored data, but serves 90 users where its check expects 88, also with
  upstream's vehicle capacity (I-12).
- Verification (2026-11-08): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes; no generated files in `git status`; FleetPy read no example or
  downtown file (only the copied Lemon Grove inputs and the vehicle types).

### Step 2: code in the run (2026-11-08)
- Removed from the files the run executes: every `study_area == "downtown_sd"` branch, the downtown-only constants
  (node ranges 731/732-871/872-1603, accessibility thresholds 34986/43787, fallback employment values, per-route
  speeds), the flag `dt_sd_full_trnst_ntwk` (from 11 function definitions and their calls), and the `# STALE:` and
  other comments that held downtown paths (`Data/0719_input/` outside `lemon_grove/`, `Downtown_SD_*`,
  `Bayesian_Optimization/downtown_sd`). Files: `run_examples_new_parking.py`, `folder_directory.py`,
  `network_algorithms.py`, `output_performance_metrics.py` (also its `__main__` test now names `lemon_grove`),
  `update_network_files.py`, `get_microtransit_skims.py`, `Bayesian_optimization_script.py` (comments only), and
  the independent downtown blocks in `pre_process/generate_demand_files.py` and `pre_process/process_network.py`.
- Where Lemon Grove was the `else:` of a downtown `if` (microtransit node mapping in the entry script), the Lemon
  Grove code now runs unconditionally; the run only allows `lemon_grove`.
- Left, for a decision: (a) the old mode-choice functions marked "old downtown_sd version" in
  `inte_sys_mode_choice.py` (`get_demand_nodes`, `MNL_choice` and the functions that use them) and
  `get_microtransit_skims.get_microtransit_skims`; nothing calls them. (b) Preprocessing in `pre_process/` that
  builds both areas: `process_network.get_transit_link_route`, `construct_initial_network` and the `__main__`
  network construction (`new_downtown_sd=True`), and `generate_demand_files.py`'s `__main__`. (c) The `micro_only`
  branch of `update_network_files.update_network_files` uses the downtown limit `from_node <= 731` without a study
  area check; the run never takes it (`microtransit_running_scenarios = ["micro"]`).
- Checks: compiles; pyflakes reports no new warnings (4 old undefined names went away with a deleted block); CRLF
  kept.
- Verification (2026-11-08): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes; no generated files in `git status`.

### Step 2b: decisions on what step 2 left (2026-11-08, decisions by the user)
- Old mode-choice code deleted: `inte_sys_mode_choice.py` (a 3-mode multinomial / nested logit for downtown San
  Diego, superseded by the binary logit in `binary_choice.py`), and `get_microtransit_skims()` and
  `get_dmd_node_vir_stop()` in `get_microtransit_skims.py`. Nothing called them. Removed the imports that were then
  unused (`mt`, `inte_sys_mode_choice`, `auto`, `wt` in the entry script; `auto`, `mt`, `wt` in `binary_choice.py`;
  `math` in `get_microtransit_skims.py`). `get_auto_skims.py` and `get_walk_transit_skims.py` are kept but no run
  code imports them now.
- `pre_process/process_network.py` split: `update_initial_net_with_bayesian_headway`, the only function a run uses
  (sets the FRT headway in the initial super-networks), moved unchanged (byte-identical) to the new root module
  `update_initial_network.py`; the entry script imports it from there. `process_network.py` keeps the one-time
  network preprocessing (and loses its now unused `shutil` import).
- The `micro_only` branch with the downtown node limit is left as it is: I-13.
- The downtown parts of the preprocessing (`process_network.py`, `generate_demand_files.py` `__main__`) are kept
  unchanged, as the record of how the frozen inputs were made (user's decision): I-14.

### Step 3: docs (2026-11-08)
- `README.md`: the study-area note says downtown San Diego was removed (tag `last-with-downtown-sd`) and points to
  I-14; the layout table lists `update_initial_network.py` (updated in step 2b).
- `docs/open_issues.md`: I-05 names the new location of `update_initial_net_with_bayesian_headway()`; I-10 closed
  (step 1); I-13 and I-14 added (step 2b).
- `fleetpy/LOCAL_CHANGES.md`: updated in step 1.
- `standalone_scripts/` and `READ_ME_THIS_IS_IMPORTANT.txt` (the record of the TR Part A submission) are not
  changed. Docs only, no run needed.
- Removing downtown San Diego is done.
- Checks: compiles; pyflakes reports no new warnings; CRLF kept.
- Verification (2026-11-08): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes; no generated files in `git status`.

---

## Removing the TRPartA, BayesianOptimization and debug_mode branches (2026-11-09)

- Decision by the user: simplify the code to the one configuration it runs (`TRPartA=TRUE`,
  `BayesianOptimization=TRUE`, `debug_mode_list=FALSE`), but keep the three columns in `input_parameter.csv`, because
  the optimizer writes its parameters by column position. Removing the columns and changing the optimizer is a later
  step (I-15).
- What the flags did: `BayesianOptimization` only chose folders (`FALSE` = old `TR_PartA/Data` folders, already
  refused). `TRPartA` also chose folders, and its `FALSE` branches were an older evaluation mode: other evaluation
  file name, other individual-results columns, FRT-only base case computed per scenario combination instead of
  once in the first test scenario. `debug_mode` chose `debug_*` input and config files and smaller scenario lists.
  All three were always TRUE / TRUE / FALSE (input file, startup check; the optimizer never changes them).
- Code: every `if TRPartA == True` / `if BayesianOptimization == True` block replaced by its `TRUE` branch, every
  `if debug_mode == True` block by its `else` branch (`run_examples_new_parking.py`, `output_performance_metrics.py`,
  `update_network_files.py`, `folder_directory.py`); the four combined conditions
  `(... and TRPartA==False) or (TRPartA==True and test_scenario==TRPartA_test_scenario_list[0])` became
  `test_scenario == TRPartA_test_scenario_list[0]`; the loop `for debug_mode in debug_mode_list:` removed (its body
  un-indented by 4 spaces); the flags removed from 9 function signatures and their calls, including
  `fleetpy_runner.create_config_files`. File names keep the text `debug_False` (it was `debug_%s` with
  `debug_mode=False`), so every output name is unchanged.
- Kept: reading the three columns and the startup check, which still refuses other values (message now "not
  supported"). The `__main__` test harnesses of `output_performance_metrics.py` and `update_network_files.py` keep
  their own local `debug_mode` variable (debug tools, not the run's flag).
- Checks: compiles; pyflakes reports no new warnings; CRLF kept; reviewed with `git diff -w`.
- Verification (2026-11-09): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes; no generated files in `git status`.

## Restructuring the entry script (2026-11-09)

- Plan, decisions and the details of each step: `docs/entry_script_refactor_plan.md`.
- Result: `run_examples_new_parking.py` went from 1,921 lines (one `__main__` block, nested up to 18 levels) to 43
  lines; the model is in the package `mtsm_model/` (code map: `README.md`). The entry script keeps its name, so the
  optimizer is unchanged.
- Decisions by the user: remove `test_repositioning`, `iteration_debug`, `zonal_partition` and the commented-out
  code; keep the aggregate convergence test (commented, unfinished: I-16), `micro_only` and `non_micro`, the
  ability to run several scenarios, and the commented-out "Ritun added" demand-upscaling block with its `syn_rq`
  import (now in `mtsm_model/microtransit.py`).
- Method: 9 small steps, each only moving code into functions. Before each move, the variables the code reads and
  sets were listed with Python's `ast` module, to find values carried over from an earlier traveler, iteration or
  scenario; the order of the random draws, of dict insertions and of floating-point sums was kept.
- Found and recorded, not changed: I-16 (aggregate convergence test unfinished), I-17 (travelers who keep their
  transit choice resubmit only their last leg), I-18 (in later fare scenarios, the parking values of one traveler
  are used for all); the location of the duplicate base-case row (I-04).
- Commits: `1e38609` (plan), `e94e2f4`, `65e975c`, `f7a13f3`, `8d92eb0`, `e95d484`, `4045d72`, `171d243`, `6cbc0eb`
  (steps 1-8), step 9 (docs).
- Verification: after each of steps 1-8 a full seed-0 run under the I/O tracer: `compare_reference.py` **32
  identical, `REPRODUCED`**; `check_inputs.py` passes; no new pyflakes warnings. Step 9 is docs only.

## Only fare scenario 10 (2026-11-09)

- Decision by the user: the model uses only fare scenario 10 from now on. Drop scenarios 0-9, the fare-scenario loop
  and the path cache; keep the column `TRPartA_test_scenario_list` in `input_parameter.csv` (the optimizer writes the
  file by column position), with an open item to drop it later (I-15).
- What the other scenarios did (for the record; the last version with them is commit `3c11671`): 0 base fares;
  1 low-income discount; 2 time-based and 3 accessibility-based fare (both behaved like 0, because a later block
  reset their factor to 1); 4 transfer discounts; 5 microtransit flat fare; 6 start + distance fare; 7 = 4 + 6;
  8 time-based without peak surcharge; 9 accessibility-based without surcharge.
- Code: `network_algorithms.generalized_cost_dijsktra_OD_heap` has no `test_scenario` parameter any more and applies
  scenario 10's rules (peak factor `PkFareFactor` / `OffPkFareFactor`; `Micro2FixedFactor` on the FRT fare after
  microtransit; `Fixed2MicroFactor` on the distance fare after FRT and on the start fare; rejection penalty).
  The car path used to pass scenario 0: the car network has only link type 7, which no fare rule touches. The
  FRT-only base case has no microtransit links. `low_income_factor` and `acc_factor` (always 1 in scenario 10) were
  removed from the distance fare: multiplying by 1 is exact. The fare-scenario loop in `mtsm_model/scenarios.py`,
  `paths.PathCache` and the "first fare scenario" conditions in `results.py` were removed (the base-case rows are
  written as before; I-18 closed). The number 10 stays as `config.FARE_SCENARIO` in the output file names
  (`..._scen_10`, read by the optimizer) and the evaluation rows. The startup check refuses any other value in the
  column.
- Found: the start fare always gets `Fixed2MicroFactor` (I-19, not changed).
- Verification (2026-11-09): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes; no new pyflakes warnings; `network_algorithms.py` reviewed with
  `git diff -w`.

## Unused code removed from `network_algorithms.py` (2026-11-09)

- Which parts a run uses was found from the import graph of the entry script and the attributes each importer
  uses: `read_request` (+ `Agent`), `read_super_network` (+ `Link`), `getTrajectory_O_to_D`,
  `generalized_cost_dijsktra_OD_heap` (+ `get_link_type_from_O_to_D`).
- Removed: class `Node`, `distance()` and `generalized_dijsktra_source_to_all()` (used nowhere, also not by the
  standalone scripts); the `__main__` test harness (it stopped at once and used an old signature); 22 of 27 import
  statements (duplicates and unused: pandas, numpy, scipy, matplotlib, setuptools, Cython, ...; the environment is
  unchanged); in the functions the run uses: the `verbose` print blocks (every caller passes `verbose=False`; the
  parameter stays), no-op `aaa = ...` lines, two unused locals (`rq_id`, `num_transit_links`) and two in
  `read_super_network`, and commented-out code. 858 -> 596 lines.
- Not changed (user's decision): the five functions only the skim modules use, and class `Link` (I-20).
- Checks: the five skim functions and `Link` are byte-identical to before; `Agent`, `read_request` and the two
  trajectory functions are identical in code (comments only removed); in `read_super_network` and
  `generalized_cost_dijsktra_OD_heap` the only code differences are the removed lines listed above;
  `get_auto_skims` and `get_walk_transit_skims` still import; CRLF kept.
- Verification (2026-11-09): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes.

## Faster least-cost path search (2026-11-10)

- Why: a timed run showed that `network_algorithms.generalized_cost_dijsktra_OD_heap` takes 86% of the run time
  (926 of 1,077 s; 67,356 calls). Plan, measurements and the user's decisions: `docs/path_search_speedup_plan.md`.
- Code (only this function; same signature and return values): the two path flags for the transfer discounts
  (`IsMicroLink`, `IsFixedLink`) are carried along the path instead of walking back to the origin for every node
  (`get_link_type_from_O_to_D` removed); outdated heap entries of settled nodes are skipped; each network's links
  are read once into lists (`out_links`, kept on the graph); the unused set of all nodes is no longer built;
  `Heap_Node` is at module level with `__slots__`, its comparison unchanged (ties come out as before). New guard:
  a negative generalized link cost stops the run with a `ValueError` (the search relies on costs >= 0).
- Console only: the debug line `WAITING LINK = 180` can appear fewer times (outdated entries are not processed
  again); the reference run prints it 0 times.
- Verification (2026-11-10): passed. Equivalence test against the old function: 3,742 travelers × 14 cases, 52,388
  calls, 0 differing (dicts also in key order). Full seed-0 run under the I/O tracer: **6 min 58 s** (before
  17 min 53 s); `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py` passes.

## Car and FRT paths reused across iterations (2026-11-10)

- Why: the car and FRT paths of a traveler are the same in every iteration. Their networks do not change (the car
  network is read once; the FRT-only network `initial_super_network_non_micro_hw_20.csv` is re-read but never
  written during a run, checked with the I/O trace), nor do the traveler and the fares. Of the arguments that change
  between iterations, `total_rejection_penalty` acts only on microtransit waiting links (type 5), which the FRT
  network does not have, and `iteration` only on the debug print on those links. The search draws no random numbers.
  Searching them once removes about 55% of the searches.
- Decisions by the user (all as recommended): (1) keep only the values read later (the full results would take
  about 1.9 GB: 0.24 MB per traveler for the car path, 0.26 MB for the FRT path); (2) the microtransit path is
  still searched every iteration, also outside the operating periods, where it runs on the FRT network (it would
  save about 5–7 s, for a second condition); (3) the store lasts one scenario, so nothing is carried from one
  scenario to the next (the kind of carry-over of I-18); (4) a guard on the FRT network.
- Code: `mtsm_model/model.py` `run_scenario` creates `fixed_paths = {}` (rq_id -> parking_dur, bt_c_gas, car path,
  FRT path) before the iteration loop and passes it to `run_iteration`. `mtsm_model/iteration.py` searches the two
  paths only for a traveler not yet in the store, then reads them from it. `mtsm_model/paths.py`: `dest_only` keeps
  the four destination values (as one-entry dicts, so the callers are unchanged) and the trajectories and drops
  `path` / `time_path`; `check_frt_network_reusable` stops the run with a `ValueError` if the FRT-only network has a
  link of type 5 (checked when the store is empty).
- Verification (2026-11-10): passed. Full seed-0 run (with stage timers): **5 min 08 s** (before 6 min 58 s); car and
  FRT searches 3,742 each (before 22,452); `compare_reference.py` **32 identical, `REPRODUCED`**;
  `check_inputs.py` passes; no pyflakes warnings in the three files.

## Helper modules moved to `mtsm_model/helpers/` (2026-11-10)

- Moved with `git mv` (history kept): the 10 helper modules a run uses, `network_algorithms`, `binary_choice`,
  `convergence_test`, `folder_directory`, `fleetpy_runner`, `output_performance_metrics`,
  `testing_scenario_creation`, `update_initial_network`, `update_network_files`, `get_microtransit_skims`; new
  `mtsm_model/helpers/__init__.py`.
- Kept at the root (user's decisions, as recommended): the entry script and `Bayesian_optimization_script.py`;
  `mtsm_paths.py`, because it derives every folder from its own location (`CODE_ROOT`) and is also used by
  `tools/`, `pre_process/` and the optimizer; `get_auto_skims.py` and `get_walk_transit_skims.py`, left for the I-20
  decision.
- Imports: every whole-line `import X as Y` of these modules became `from mtsm_model.helpers import X as Y` (aliases
  kept, so no other code changed): 52 lines, in `mtsm_model/` (13), the moved modules (4), the two skim scripts (2)
  and, by the user's decision, `standalone_scripts/` (33: the four `New folder/run_examples_new*.py` and
  `test_integrated_sys.py`; only import lines). Commented-out imports were left as they were. None of the moved
  modules depends on its own location (`__file__` is used only in `mtsm_paths.py` and `tools/`).
- Docs: README layout table and code map (new helper table), `mtsm_model/__init__.py`, `standalone_scripts/README.md`,
  I-20. Historical entries in this file keep the old paths.
- Verification (2026-11-10): passed. All model and helper modules and the two skim scripts import; the edited
  standalone scripts compile; no import of the old root names is left. Full seed-0 run under the I/O tracer:
  4 min 43 s; `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py` passes.

## One parameter file (2026-11-10)

Plan, decisions and the details of each step: `docs/constant_config_plan.md`.

- `mtsm_data/input_parameter/mtsm_constant_configurations.csv`: all 53 MTSM parameters, one row each
  (`parameter_name,parameter_value,description`; no code reads the description). Keys and types:
  `mtsm_model/mtsm_global_parameters.py` (`G_<NAME> = "<name>"`, `PARAMETER_TYPES`). A frozen input.
- `config.read_constant_config()` reads it once at import into `config.PARAMETERS` and stops on a wrong header, an
  unknown, repeated or missing key, or a value of the wrong type. The constants of `config.py` keep their names and
  take their values from it; the values that were written into the code (costs, node ranges, operating hours, FRT
  line duration, default waiting time, accessibility thresholds, ...) are read as `config.PARAMETERS[gp.G_<NAME>]`
  or from derived constants in `config.py` (`LAST_WALK_NODE`, ..., `microtransit_operating_hours()`).
- Left where they were (user's decision): the FleetPy check "expected 88 users", the betas and parking durations in
  the demand file, FleetPy's constant config and scenario files, the vehicle type. Also left: the literals in the
  `__main__` blocks and in functions the run does not call, the `/ 2` rules, the `"lemon_grove"` name checks.
- `run_examples_new_parking.py --config <file>` runs with another parameter file (passed to `config.py` in
  `MTSM_CONFIG_FILE`); the startup prints which values differ from the frozen file. The optimizer writes each
  candidate's copy by parameter name into `<folder_name>/candidate_configs/` and never changes the frozen file.
  `input_parameter.csv` was deleted; I-02 and I-15 closed.
- Kept apart, to keep the results identical: meters per mile 1609.34, 1609 and 1.609 km (three keys; merging them
  changes results and needs a new reference; open item `docs/open_issues.md`, I-21).
- Verification: after each of the four code steps a full seed-0 run printed `REPRODUCED` (32 files, about 4:45);
  `tools/check_constant_config.py` compared every value and type with the old ones (`SAME: 53 parameters`; deleted
  with this step); the old and the new optimizer writer gave the same values and types on three candidates.

## Skim scripts deleted (2026-11-11)

- Deleted (user's decision, I-20 option 3; git keeps the history): `get_auto_skims.py` and
  `get_walk_transit_skims.py` (all-to-all shortest paths), and the five functions of
  `mtsm_model/helpers/network_algorithms.py` only they used: `read_network`, `read_walking_network`,
  `read_network_dist`, `dijsktra_source_to_all`, `dijsktra_all_to_all`; also the imports `OrderedDict` and
  `collections`, used only by these. Class `Link` stays (`read_super_network` uses it). 186 lines removed.
- Before: no code imported the two modules except the four `standalone_scripts/New folder/run_examples_new*.py`,
  which never call them; no skim file is an input. Those four scripts now fail at the import (they were already
  broken by the old `determine_folders` signature; `standalone_scripts/` left untouched).
- Docs: README layout table, I-20 closed.
- Verification (2026-11-11): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes.

## FRT <-> microtransit transfers checked (2026-11-11)

- Checked with a read-only script on the reference run's final networks (AM-PM, 3,472 travelers): the model's path
  search, rewritten with the same link costs (same costs as the model's function), against an exact search with one
  label per (node, microtransit used, FRT used, previous link FRT waiting).
- Any number of transfers is possible (they go through a walk node). Reference paths: walk 1597, FRT 1075,
  microtransit 629, microtransit -> FRT 117, FRT -> microtransit 39, microtransit -> FRT -> microtransit 15. No
  transfer penalty; the networks have no transfer links (type 3), so `bt_f_trfer` has no effect.
- Found: the search can miss the least-cost path when a transfer discount applies (I-22, open; 405 travelers with
  the reference factors); the discounted FRT fare after microtransit was also charged on alighting (I-23).
- Fixed I-23 (`network_algorithms.py`): the discount is set only on boarding (walk node -> stop). With both factors
  0.5, microtransit -> FRT paths now pay 0.5 x the FRT fare instead of 1.0 x.
- Fare rules to decide (I-24): the discount holds for the whole trip after the other mode, and a re-boarding
  after an alighting is free without microtransit but charged the discounted fare after it.
- Verification (2026-11-11): passed. Full seed-0 run under the I/O tracer: `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes (the reference has `micro2fixed_factor` 0, so the fix changes nothing in it).

## Transfer penalty behind a switch; link type 3 removed (2026-11-11)

- User's decisions (all as recommended): a transfer is every transit boarding after the first (FRT <-> microtransit,
  FRT -> FRT, microtransit -> microtransit) and a route change at a shared stop; each costs `bt_f_trfer` in the
  generalized cost; behind the new parameter `enable_num_transfer_penalty` (`False`: results unchanged; I-25 is the
  reminder to turn it on with a new reference).
- `mtsm_constant_configurations.csv`: new row `enable_num_transfer_penalty,False` (key
  `G_ENABLE_NUM_TRANSFER_PENALTY`, BOOL); `MANIFEST.csv` regenerated (only this file's size and checksum changed).
- `network_algorithms.generalized_cost_dijsktra_OD_heap`: reads the switch once; when on, adds `bt_f_trfer` at an FRT
  or microtransit boarding of a path that used FRT or microtransit before, and at an FRT link after an FRT link of
  another route. The mode choice takes the search's cost, so the penalty reaches it without other changes.
- Link type 3 (FRT transfer link) removed: no network had one, so its branch never ran and `bt_f_trfer` had no
  effect. Removed the branch in the search and the `== 3` checks and the type 3 text in `trip_legs.py`;
  `network_algorithms.KNOWN_LINK_TYPES = {0, 1, 2, 4, 5, 7}`, and `read_super_network` stops on any other type
  (without the guard, an unknown link type would get the previous link's cost).
- Checks: with the switch on (a `--config` copy) and off, on the final networks, every path's cost equals its link
  costs plus `bt_f_trfer` x the transfers counted on it (6,944 paths each); transfer counts in I-25. Full seed-0 run
  with the switch off under the I/O tracer: `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py`
  passes. A full run with the switch on stopped after 11 s in FleetPy, not because of the penalty: any run with
  `--config` did (`scenarios.py` handed the command line to FleetPy; fixed in the next section, I-26).
- 2026-11-13: a full run with the switch on was compared with the reference (21 of 32 files differ; FRT trips with
  microtransit 22 -> 10, microtransit + FRT users 6 -> 0, FRT-only users in the base case 19 -> 14; numbers in
  I-25). User's decision: the switch stays off, because the route labels of the FRT links cannot be checked without
  the raw transit file: routes 916, 917 and 936 each end at a stop in the middle of route 856, which may be the
  effect of keeping only the first route of a shared link (new open item I-31). To be taken up when the
  super-network is rebuilt from the raw files. Nothing in the code, the frozen inputs or the reference changed.

## Runs with `--config` fixed (2026-11-11)

- `scenarios.scenarios()` called `fleetpy.run_scenarios(*sys.argv)` when the program had any command-line argument
  (a leftover of FleetPy's example script), so every run with `--config` stopped at once, and with it every
  optimizer candidate since config step 4 (2026-11-10). Branch removed; the scenario always runs (I-26).
- Verification (2026-11-11): passed. Full seed-0 runs: without `--config` under the I/O tracer **`REPRODUCED`**
  (`check_inputs.py` passes); with `--config` and a copy of the frozen file **`REPRODUCED`** (the optimizer's way
  of starting the model); with `--config` and `enable_num_transfer_penalty=True`: runs to the end, results differ
  (numbers in I-25).

## Super-network script (2026-11-11)

- `pre_process/build_super_network.py` builds a super-network from a road network (walk and microtransit: nodes
  with coordinates, edges with distance and car travel time) and an FRT network (stops with coordinates, edges with
  distance, travel time and route); variants `micro` and `non_micro`, the FRT headway, the virtual stops (a list,
  or a share with a seed). No model code uses it yet (user's request); it is not a frozen input. Usage and the
  layers, link types and link order: the module docstring.
- How the frozen Lemon Grove super-networks are built (found from the data): walk nodes 0-1098 = FleetPy's nodes;
  FRT stops after them; microtransit node = walk node + offset. Walk links: every road edge, time = distance /
  1.251 m/s (the old `process_network.py` says 1.6). Microtransit links: every road edge, time = car time x 1.4
  (all 2,816; four "exceptions" reported earlier came from a comparison that matched parallel links by node
  pair). FRT waiting: boarding half the headway, alighting 0 s. Microtransit waiting: 180 s at the virtual
  stops (75 %: 815 nodes), alighting 0 s. No transfer links. CRLF, values written as Python floats.
- User's decisions: (1) each stop is joined to the nearest walk node by coordinates (both files have coordinates for
  all nodes); (2) only stops with FRT links are numbered (for Lemon Grove the offset would be 1170, not 1171: stop
  1159 has no link); (3) walk speed 1.251 m/s and factor 1.4 as defaults; (4) see above; (5) compare the content.
  Also: a tie in the nearest node goes to the smaller node number; with a share, the virtual stops are drawn with
  `random.Random(seed)` (the old code drew them without a seed).
- Check (2026-11-11, a scratch script): inputs made from the frozen data (FleetPy's nodes.csv / edges.csv; FRT edges
  = the type 1 links of the super-network, which have more digits than `super_network_transit_edges.csv`; each stop
  at its walk node's coordinates, stop 1159 added without links; the virtual stops from the type 5 links). The four
  frozen super-networks (micro hw 10 / 75 %, non_micro hw 10, non_micro hw 20, micro hw 20 / 100 %) were rebuilt
  **byte for byte**, with every node number above 1159 lowered by one. Stops moved off their node by 40 % of the
  distance to the next node (8-194 ft) gave the same network; a share with the same seed gives the same file, another
  seed another one. The frozen data has no stop coordinates (the old code read them from an outside folder), so the
  nearest-node step was checked only this way.
- Added the same day (user's request): the variant `micro_only` (microtransit without FRT: types 0, 4, 5; nodes
  numbered like `micro`, the stops without links, because the model has one `microtransit_node_offset`) and the
  car network (`--auto-out`: every road edge, type 7, route -1; the model reads it as `auto_edges.csv`). Checked:
  the car network equals `initial_network/auto_edges.csv` byte for byte; `micro_only` equals the frozen micro
  network (hw 10, 75 %) without its type 1 and 2 links, after the same renumbering (there is no frozen
  `micro_only` network). The four checks above still pass.
- 2026-11-13 (user's request): the script was compared with the old construction code, `process_network_trial_edit.py`
  and its SacRT notebook (`standalone_scripts/Supernetwork_construction_SacRT_final.ipynb`, kept locally, in
  `.gitignore`). The notebook's own functions and the script, run on the same small made-up network (30 road nodes,
  7 stops, 2 routes; walk speed 1.6, the notebook's virtual stops), give the same links in the same order for all 15
  files (5 headways x 3 shares; values compared as numbers: the notebook writes `0`, the script `0.0`). No code was
  changed. The module docstring now states the idea of the super-network, what differs from the old code on purpose,
  and what the inputs must already have (the road network in FleetPy's form, the study area's FRT network in m with
  one route number per link). Not a model code change, so no reference run.

## Optimizer: first session since the changes, MKL crash fixed (2026-11-12)

- Test session (user's request): `Bayesian_optimization_script.py` with 5 Sobol samples and 2 optimization iterations,
  through a scratch launcher that replaces `N_BATCH`, `n_samples` and `folder_name` in memory (the script's own values,
  390 / 170 / `LG_submission_results_R2`, are unchanged).
- First try: the 5 Sobol candidates ran (parameter files written, model started with `--config`, results collected);
  then the process ended with exit code 127 at the first Gaussian-process fit. Cause: numpy/scipy LAPACK calls crash in
  the `fleetpy` env with MKL's default threading (I-27). The model never calls LAPACK.
- Fix (user's decision): the optimizer sets `MKL_THREADING_LAYER=SEQUENTIAL` before importing numpy; a value already
  set in the environment is kept. The environment in `env/` is unchanged.
- Verification (2026-11-12): with the variable, the session ran to the end in 58 min: 7 model runs (fleet 2-6,
  headway 12-30, one with headway 20), all converged, no rejected requests; `per_call_results.csv`, the candidate
  parameter files, the hypervolumes and the non-dominated set written; `check_inputs.py` passes. Full seed-0 run with
  the variable set: `compare_reference.py` **32 identical, `REPRODUCED`**. After the change to the script, its
  Ax/BoTorch part ran to the end without the variable set outside (model runs replaced by fixed values). The test
  folder was deleted (results not needed). I-03 stays open for the checks not made (see there).
- Also 2026-11-12: Gurobi license renewed (I-01 closed). `aggregation=census_track` tested with a `--config` copy:
  the run converged (7:17 min); results differ from the reference, as expected (not recorded as a reference).

## Base case's subsidy at the base FRT headway; reference updated (2026-11-12)

- Found through the user's question on the optimizer test results: a larger subsidy objective did not come with a
  larger logsum increase. Cause (I-28): the base case's subsidy used the FRT operating cost of the scenario's headway,
  so that cost cancelled in the subsidy objective, while the logsum increase is measured against the base headway.
- User's decision: the base case uses `base_frt_headway` and `base_frt_fare`, whatever the candidate's values. This
  fix gets its own new reference; the other result-changing changes (I-19, I-21, I-22, I-24, I-25) still wait.
- Change (`mtsm_model/results.py` only): base subsidy from `F_oper_cost_base`; base rows show the base headway and its
  FRT vehicle miles. The fare was already the base fare.
- Comparison with the old reference: 31 of 32 files identical; the evaluation file differs only in 13 columns of the
  two base rows, with the predicted values (base `tot_sub` 4688.83 -> 2320.67); the microtransit row is identical.
  A run with `frt_headway` 30 (`--config` copy) gave the same base row, except two accessibility columns (left, I-28).
- Reference re-established: the evaluation file in `docs/reference_results/lemon_grove_seed0/output/` was replaced by
  the new one (`docs/reference_results/README.md`, "Changes to this reference"); a second, independent full run then
  gave `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py` passes.
- Optimizer: its subsidy objective changes with the evaluation file (reference run: -3092.8 -> -5461.0); earlier
  sessions are not comparable (conversion in I-28). `ref_point` widened from -15000 to -18000 (user's decision).
- Second part, same day (user's decision; two steps, a full run and a comparison after each; details in I-28):
  1. The base case's accessibility is computed on the base headway's frozen network. Against the reference: two
     accessibility columns of the base rows changed, and the file `debug_False_acc_super_network_non_micro_10.csv`
     became `..._non_micro_20.csv`; everything else identical. With `frt_headway` 30 the base row is now exactly the
     reference's: the base case no longer depends on the candidate.
  2. The base row is written once (it was written twice by a duplicated statement). The evaluation file has 3 lines;
     the optimizer reads rows 1 and 2 instead of 2 and 3. Against the reference: the evaluation file without its
     line 3, byte for byte; everything else identical.
  Reference updated after each step; final full run: `compare_reference.py` **32 identical, `REPRODUCED`**;
  `check_inputs.py` passes.
- Noticed: `compare_reference.py` reports `00_config.json` as differing when the run and the comparison are started
  from shells that spell the drive letter differently (`D:\` / `d:\`): FleetPy's root folder is replaced as written.
  Not a difference in results; run both from the same shell. Not changed.

## Evaluation file by metric; optimizer reads by name (2026-11-12)

- User's request: write the evaluation file with one line per metric instead of one row per case, in three columns
  (`metric_name`, `FRT_only`, `FRT_and_micro`); the optimizer reads it by name; remove `test_scen` and `dscrptn`
  (and the text `"Ritun BO (...)"` set in `results.py`); correct `microtrasnit` to `microtransit`. Details: I-29.
- User's decisions: the file holds one scenario, with no check at startup for scenario lists with more elements (an
  architecture for several scenarios may come later); without a base case (`micro_only`, repositioning off) the
  column `FRT_only` stays empty. Both are recorded as I-30 (open).
- Code: `results.EvaluationTable` writes the file; `model.run_model` creates it; the optimizer has
  `read_evaluation_file()` and `evaluation_value()`.
- Comparison with the reference: 31 of 32 files identical. The new evaluation file, turned back into rows, equals the
  reference text for text apart from the two removed columns and the corrected name. The optimizer's `collect_output`
  returns the same objectives and the same 64 metric values as before. No optimizer session was run.
- Optimizer session afterwards (2026-11-12; 5 Sobol samples, 2 optimization iterations, throwaway folder): ran to the
  end in 37 min; `per_call_results.csv` equals the saved evaluation files; the base case is the same for all 7
  candidates; two candidates had rejected requests and ran (Gurobi). Over the 7 candidates the size of the subsidy
  objective now goes with the logsum increase (correlation 0.85; before I-28: 0.51 over 13 runs). Details: I-03.
- Reference re-established (third update of the evaluation file on 2026-11-12): second full run,
  `compare_reference.py` **32 identical, `REPRODUCED`**; `check_inputs.py` passes.
- I-04 (the duplicate base row, open since 2026-10-23) is closed: it was resolved by the second part of I-28.
- I-03 closed (2026-11-13): a session with 3 Sobol samples in which the third candidate's parameter file was made
  invalid. The candidate files of the two good runs differ from the frozen file only in the 7 candidate values, which
  equal `per_call_results.csv`; the failed model run stopped the optimizer (exit code 1, the two good rows kept, no
  further model run; also when the first candidate fails). The checks for missing output files and an incomplete
  evaluation file were tested with a stand-in for the model. No code changed; reference run afterwards
  `REPRODUCED`. Details and two things noticed: I-03.

## Parking in the car's out-of-pocket cost; parking rates (2026-11-19)

- User's request: include the parking charge in the car's out-of-pocket cost, and add a parking rate parameter for
  the peak and the off-peak periods. Until now the charge was only in the car's generalized cost
  (`choice.trip_costs`: `bt_c_gas` x started 30-min intervals of half the parking duration x `parking_factor_*`), so
  it was $1 per interval implicitly; the out-of-pocket cost was the gas cost of the path search alone.
- New parameters in `mtsm_constant_configurations.csv`: `parking_rate_peak` and `parking_rate_offpeak` (1 $ per
  started interval each). The car's parking cost is rate x factor x intervals. It is added to the generalized cost as
  before (the rate multiplies last, so a rate of 1 changes no digit) and now also to the out-of-pocket cost.
- Reporting (user chose the recommendation): the gas lines of the evaluation file (`tt_auto_gas_cost ($)`,
  `auto_gas_cost_per_mile ($/mi)`, `avg_auto_gas_cost`) stay gas only; they now also subtract the parking total. New
  lines `tt_auto_parking_cost ($)` and `avg_auto_parking_cost` (after `avg_auto_gas_cost`); new column
  `parking_cost ($)` in both individual-results files (after `out_of_pock_cost ($)`). `tt_o_pckt_cost ($)` and
  `out_of_pock_cost ($)` now include parking. Code: `choice.py` (`TripCosts.parking_cost_auto`), `state.py`
  (`agent_parking_cost`, `off_micro_agent_parking_cost`), `iteration.py`, `results.py`, `config.py`,
  `mtsm_global_parameters.py`.
- Not changed: the optimizer. Its objectives (subsidy, logsum) do not use the out-of-pocket cost, and the new lines
  are not in its `METRIC_COLS`, so `per_call_results.csv` does not record them. Its candidate files are copies of the
  frozen file and carry the new parameters.
  - 2026-11-23: the two parking lines added to `METRIC_COLS` (section "Optimizer records the two parking lines").
- The demand file has `parking_dur_min` = 0 for all 3,742 travelers, so the parking cost is 0 and no value changed.
  Full run against the reference: 29 of 32 files identical; the evaluation file and the two individual-results
  files differ only by the new lines / column (without them, byte for byte the reference; all new values 0.0). The
  three reference files were replaced (`docs/reference_results/README.md`, "Changes to this reference"). The
  parameter file is a frozen input, so `mtsm_data/MANIFEST.csv` was rewritten (`check_inputs.py --write`; only its
  line for the parameter file changed).
- Reference re-established: a second, independent full run gave `compare_reference.py` **32 identical,
  `REPRODUCED`**; `check_inputs.py` passes.
- Same day, user's decision: the factors `parking_factor_peak` (1) and `parking_factor_offpeak` (0.5) are removed;
  the rates hold the dollars: `parking_rate_peak` 1 and `parking_rate_offpeak` 0.5, $ per started 30 min (the
  interval `parking_charge_interval_min`). The parking cost is rate x started intervals; the charges are the same
  as before ($1 / $0.5 per 30 min), and the generalized cost is the same to the last digit (x 1 and x 0.5 are exact).
  `MANIFEST.csv` rewritten again.

## Optional demand columns (2026-11-19)

- User's request: a demand file may lack the parking duration column (the demand generator in `pre_process/` writes
  none); then the parking duration is 0. `transit_15min_acc` (only copied to the individual results) and
  `transit_pass` (read, not used) stay (user's decision), but may also be missing.
- `network_algorithms.read_request`: `OPTIONAL_DEMAND_COLUMNS` lists the three columns with their defaults:
  `parking_dur_min` 0.0, `transit_15min_acc` and `transit_pass` None (`agent_transit_15min_acc` is then written empty
  in the individual results). A missing column prints one notice; a column that is there must have a number in every
  row, otherwise the run stops with the file line (user agreed: an empty cell is an error, not 0). The other columns
  are still required.
- Checked on copies of the demand file: without each column, and without all three, every traveler gets the default
  and all other attributes equal those from the frozen file; an empty or non-numeric value stops with the line.
- Full run with the frozen inputs: no notice (the frozen demand file has all three columns); `compare_reference.py`
  **32 identical, `REPRODUCED`**.

## Old MTSM files removed from `fleetpy/` (I-11, 2026-11-23)

- Removed with `git rm` (user's choice: delete; they stay in the git history, last in `91c7486`): 69 old demand files
  in `fleetpy/data/demand/lemon_grove_example_demand/matched/lemon_grove_example_network/`, 9 Lemon Grove plots in
  `fleetpy/data/demand/example_demand/matched/example_network/`, and 13 old scenario configs in
  `fleetpy/studies/example_study/scenarios/` (`example_ir_only_{5,...,50}_veh.csv`, `debug_example_ir_only*.csv`).
- Checked first: no tracked file the run, the optimizer or `tools/` uses names any of them (only the 13 configs and
  old scripts in `standalone_scripts/`, left untouched).
- The run writes FleetPy's demand into the first folder but never created it; with no tracked file left there,
  `config.check_run_config` now creates `mtsm.LG_FLEETPY_DEMAND_DIR` at the start of a run.
- `fleetpy/LOCAL_CHANGES.md`: `data/` and `studies/` now match upstream.
- Full run with `fleetpy/data/demand/lemon_grove_example_demand/` moved away (as in a fresh clone): the folder was
  recreated; `compare_reference.py` **32 identical, `REPRODUCED`**. The older git-ignored run files of that folder were
  put back afterwards.

## FleetPy example a): 90 users is the expected value (I-12, 2026-11-23)

- Question: FleetPy's example a) serves 90 users here, its check expects 88; is the model's environment the cause?
- Test (scratchpad only; nothing in the repo changed): upstream `7019960` downloaded from GitHub; an environment with
  FleetPy's original versions (Python 3.8.20, numpy 1.19.5, pandas 1.2.0, networkx 2.3, pyproj 2.6.1.post1); example
  a) run by a driver that calls the tree's own `run_examples` functions.
- Result: ours in the `fleetpy` env, ours in the old env, and upstream unchanged in the old env all serve **90**, with
  identical `standard_eval.csv` values; the hash seed changes nothing. Upstream unchanged does not run in the
  `fleetpy` env (pandas 2 removed `squeeze=`). Upstream kept 88 in later versions (2025).
- So upstream's check value is stale. User's choice: docs only. `fleetpy/LOCAL_CHANGES.md` records 90 as the expected
  value; `run_examples.py` keeps 88 and prints a mismatch. I-12 closed.

## The run imports nothing from `pre_process/` (I-14, 2026-11-23)

- User's request: move `synthesize_requests_with_trend_time` into `mtsm_model/` (downtown San Diego is not taken up
  now; I-14 stays open for it).
- New `mtsm_model/helpers/synthetic_demand.py`: `make_time_sampler` and `synthesize_requests_with_trend_time` (the
  "Ritun added" block of `pre_process/generate_demand_files.py`), moved byte for byte, with the three imports they
  need. `mtsm_model/microtransit.py` imports it from there (still as `syn_rq`; the call stays commented out).
- `pre_process/generate_demand_files.py`: the block replaced by a two-line note; `colorama` and `typing` imports
  removed (only the block used them); the header comment updated. It still imports and compiles.
- Before, the run loaded `pre_process.generate_demand_files` and through it `pre_process.process_network` (and
  `pyproj`); now no `pre_process` module and no `pyproj`.
- Checked: moved lines identical; old (from git `HEAD`) and new function write byte-identical files on the
  reference's FleetPy demand file in four parameter cases.
- User's choice: `standalone_scripts/` untouched; four of its scripts now fail at their old import of the function.
- README code map: `synthetic_demand.py` added.
- Full run: `compare_reference.py` **32 identical, `REPRODUCED`**.

## Aggregate convergence test removed (I-16, 2026-11-23)

- `indiv_converg_test` was `True` in every commit since the baseline `6d311ee`; the aggregate-level test (microtransit
  mode share) was never used and was unfinished. User's decision: remove it.
- Removed: `convergence_test()` (`mtsm_model/helpers/convergence_test.py`); the switch branch in
  `mtsm_model/model.py` (the individual-level test's lines kept as they were, one level less indented; `git diff -w`
  shows only the removed branch and the new comment); the parameter `indiv_converg_test` (constant configuration
  file, `mtsm_global_parameters.py`, `config.py`). `MANIFEST.csv` rewritten (only the parameter file changed).
- A parameter file that still has `indiv_converg_test` now stops with "unknown parameter".
- Full run: `compare_reference.py` **32 identical, `REPRODUCED`**.

## One meters-per-mile value; reference updated (I-21, 2026-11-23)

- User's decisions: do it now with a reference update; keep `meters_per_mile` 1609.34 (not the exact 1609.344, which
  would also change the fares and so the choices); FleetPy's km per mile = `meters_per_mile` / 1000; remove the two
  other keys.
- `output_performance_metrics`: the FRT line lengths (was 1609) and FleetPy's vkm and km/h (was 1.609) use
  `config.MILE_METER`. `meters_per_mile_frt_lines` and `km_per_mile_fleetpy` removed (parameter file,
  `mtsm_global_parameters.py`); `MANIFEST.csv` rewritten.
- First full run: 31 identical; the evaluation file differed in 34 values, all of them the FRT and microtransit VMT
  and speed (x 0.99978873 = 1609 / 1609.34), the operating costs and the subsidies and ratios built on them (largest
  change 0.021 %; `tot_sub` 7781.65 -> 7781.42). Metric names and lines unchanged. Both values fed only the results
  after convergence; paths, choices and FleetPy are unchanged.
- The reference's evaluation file replaced by the run's (`docs/reference_results/README.md`, "Changes to this
  reference"); second full run: **`REPRODUCED`** (32 identical).
- Not fixed here: the FRT link distances may be miles x 1000 (I-31), which would affect the FRT line length anyway.

## Optimizer records the two parking lines (2026-11-23)

- User's decision: add `tt_auto_parking_cost ($)` and `avg_auto_parking_cost` (evaluation file since 2026-11-19) to
  `METRIC_COLS` in `Bayesian_optimization_script.py`, after `avg_auto_gas_cost` as in the evaluation file (66 names).
  `per_call_results.csv` now has these two columns, read from the microtransit column like the other metrics.
- Reporting only: objectives, candidate choice and the model run unchanged. The file is rewritten at the start of
  each optimizer session and never read back, so older sessions' files simply have two columns fewer.
- All 66 names exist in the reference evaluation file (checked with a script); both values are 0.0 there, since
  every parking duration in the demand file is 0.
- Full run: `compare_reference.py` **32 identical, `REPRODUCED`**.
  - Two earlier runs that day were started by mistake with the base Anaconda Python (3.7.6, numpy 1.19, pandas
    1.0.1), which a bare `python` finds in the session's shell. Both gave `NOT REPRODUCED`: 9 files (FleetPy's
    results, the five `iter_*_1_user-stats.csv`, and `fleetpy_wait` in the evaluation file) differed only in the
    last digits of floating-point values (e.g. `fleetpy_wait` 227.79615808611635 -> 227.79615808611547); choices and
    counts were the same. Run with the `fleetpy` env's interpreter, the reference reproduces.

## Accessibility calculation removed (2026-11-24)

- User's decision (2026-11-24, while deciding `docs/study_area_plan.md`): the employment accessibility
  (`wghted_acc_emp_5/10/15_min`) is no longer used; remove it to keep the repository simpler. Also decided: delete the
  inputs only it read, tag the last commit with it, drop its lines from the evaluation file, and do this before
  Phase 0 of the study-area plan (step A there).
- Found the day before (I-37): it read downtown San Diego's node list (`region/pre_nodes.csv`), so its values were
  computed on the wrong node set.
- Last version with it: git tag `last-with-accessibility` on `2295a6b`.
- Code:
  - `output_performance_metrics.py` (1,035 -> 197 lines): removed `create_mgra_pop_income_table`,
    `create_adjacent_MGRA_file` (preprocessing stubs), `get_MGRA_pop`, `get_blank_adjacent_MGRA`,
    `get_fleetpy_demand_nodes`, `create_nodes_emp_dict`, `acc_dijsktra_source_to_all_heap`,
    `accessibility_calculation`, `all_scenario_micro_acc_calculation`, `all_scenario_fixed_acc_calculation`, the
    `__main__` test (accessibility only), the region/ActivitySim paths, and the imports only they used (`heapq`,
    `network_algorithms`). The FRT line, ridership and FleetPy evaluation functions stay.
  - `scenarios.py`: no base-case accessibility in the headway loop; `Scenario` lost `tot_weighted_5/10/15_min_F`.
  - `results.py`: no microtransit accessibility; the three metrics left `EVALUATION_FIELDNAMES` and both columns.
  - `update_initial_network.py`: no copies into `initial_network_0719/` (only the accessibility read them).
  - Parameters `accessibility_thresholds_min`, `fallback_employment_micro`, `fallback_employment_frt` removed
    (parameter file, `mtsm_global_parameters.py`).
  - `mtsm_paths.py`: `REGION_DIR`, `ACTIVITYSIM_DIR`, `LG_INITIAL_NETWORK_0719_DIR`, `LG_MGRA_NODE_MAPPING_DIR` removed.
  - Optimizer: the three names left `METRIC_COLS` (otherwise `evaluation_value` stops on every candidate).
  - `tools/check_inputs.py`, `tools/compare_reference.py`, `.gitignore`: entries for the removed files and folder.
- Inputs: six frozen inputs deleted (21 -> 15; `MANIFEST.csv` rewritten): `region/pre_nodes.csv`,
  `region/final_land_use.csv`, `region/activitysim_output/lemon_grove_MGRA_pop_inc.csv`, `.../lemon_grove_MGRA_adj.csv`,
  `lemon_grove/transit/mgra_node_mapping/Nodes_MGRA_mapping.csv`,
  `lemon_grove/initial_network_0719/initial_super_network_micro_hw_20_virstop_100.csv`. The 32 run-written copies in
  `initial_network_0719/` (git-ignored; identical files are in `initial_network/`) were deleted with the folder.
  Left on disk: the git-ignored `debug_False_acc_super_network_*` files of earlier runs and optimizer sessions in
  `mtsm_data/lemon_grove/output/`.
- First full run (4:02, was about 4:40): 29 compared files identical; the evaluation file was the reference's without
  its three `wghted_acc_emp_*` lines, byte for byte (73 lines); no `acc_super_network` file was written. Reference
  updated (`docs/reference_results/README.md`, 2026-11-24): evaluation file replaced, the four per-zone files and
  `intermediate/initial_network_0719/` removed (32 -> 26 files). Second full run: **`REPRODUCED`** (26 files).
- Docs: `open_issues.md` (I-06 closed, I-37 recorded and closed, notes in I-28, I-33, I-34), `README.md`,
  `docs/study_area_plan.md` (decisions of 2026-11-24, step A).
- Not changed: the demand file's `transit_15min_acc` column (a traveler attribute passed to the individual results);
  `standalone_scripts/` (several of its scripts use the removed functions); `pre_process/`.

## Node file optional with whole_region (2026-11-24)

- Found while writing the input specification (`docs/study_area_inputs.md`): with `aggregation = whole_region` (the
  setting in use), `update_network_files` gives every census tract the same period average waiting time; the
  per-tract counts and rejection rates are only printed. So the node file's `census_tract` values do not matter, and
  `node_in_fleetpy` is just 0 to N - 1.
- User's decision (G, option c): the node file is optional. `get_microtransit_skims.get_node_ct(study_area,
  aggregation)`: with `whole_region` every walk node (0 to `NUM_WALK_NODES` - 1) is in zone 0 and the file is not
  read; with `census_track` it reads `pre_nodes.csv` as before. `update_network_files` passes its `aggregation`.
- Checked: with `whole_region` the function does not open the file (a test that fails on any open of
  `pre_nodes.csv`) and returns the same 1,099 nodes as the file; `census_track` still reads 23 tracts. Console output
  changes (one zone instead of 23 in the printed lines); output files do not. Full run: **`REPRODUCED`** (26 files).
- `pre_nodes.csv` stays a frozen input of Lemon Grove (used with `census_track`).
- Same day, decision E: the planned checker warns about duplicate `(from_node, to_node)` pairs; nothing changed now.

## Phase 1 step 1: per-area paths (2026-11-24)

- `docs/study_area_plan.md`, Phase 1 (user's decisions of 2026-11-24 there). No file moved in this step.
- `mtsm_paths.py`: the Lemon Grove constants `LG_*` are replaced by `area_paths(area)`, which returns a frozen
  `AreaPaths` with the area's folders (same folders as before for `lemon_grove`; the comment of each field names the
  old constant). It rejects a name that is not a plain folder name. `FLEETPY_DIR`, `FLEETPY_RESULTS_DIR` and
  `INPUT_PARAMETER_DIR` stay.
- Users changed:
  - Branches that only chose a folder for `"lemon_grove"` are gone: `folder_directory.determine_folders`,
    `output_performance_metrics.get_transit_line_dist`, `get_transit_link_info`, `write_fixed_transit_link_vmt`
    (its path part), `get_microtransit_skims.get_node_ct`, `update_network_files.update_network_files`
    (`copy_csv` now gets the study area).
  - `update_initial_network.py`: the folder from `area_paths`; its Lemon Grove branch stays (the file names, step 2).
  - `fleetpy_runner`: `LG_STAGED_INPUTS` is now `staged_inputs(study_area)`; `stage_inputs` gets the study area
    (`microtransit.py` passes it).
  - `scenarios.py` (FleetPy scenario folder), `config.check_run_config` (output folders, for each area of the run).
  - `tools/compare_reference.py`: `locations(study_area)`; optional second argument, the study area (default
    `lemon_grove`).
  - Optimizer: `STUDY_AREA` from the frozen parameter file, its folders from `area_paths`; the evaluation file's name
    from the area. Paths only; not run (it is checked with `py_compile`).
- Still Lemon Grove only, for Phase 2: the fares and the type-5 update (`network_algorithms`, `update_network_files`),
  the FRT line duration and the ridership file's `travel_time` (`output_performance_metrics`), the startup check,
  `lemon_grove_vehtype` in `create_config_files`, FleetPy's check of 88 users.
- Full run: **`REPRODUCED`** (26 files).

## Phase 1 step 2: Lemon Grove's inputs in the target layout (2026-11-24)

- `docs/study_area_plan.md`, Phase 1 (decision 2 (a): inputs in `networks/`, `initial_network/` only for what the run
  writes; decision 3: one manifest per area). Names from `docs/study_area_inputs.md`.
- Moved with `git mv` (content unchanged; checked by hash against the old manifest), in `mtsm_data/lemon_grove/`:
  - `demand_data/lemon_grove_trips_nodes_study_area_with_beta.csv` -> `demand/demand.csv`
  - `initial_network/base_super_network_lemon_grove_micro_hw_10_virstop_75.csv` -> `networks/super_network_micro_virstop_75.csv`
  - `initial_network/base_super_network_lemon_grove_non_micro_hw_10.csv` -> `networks/super_network_frt.csv`
  - `initial_network/auto_edges.csv` -> `networks/car_network.csv`
  - `initial_network/initial_super_network_non_micro_hw_20.csv` -> `networks/super_network_frt_base_headway.csv`
  - `transit/super_network_transit_edges.csv` -> `networks/frt_links.csv`
  - `transit/network_folder/pre_nodes.csv` -> `networks/nodes.csv`
  - `fleetpy_inputs/` -> `fleetpy/` (the whole folder, 41 files; 48 files moved in all)
  - The empty `demand_data/` and `transit/` were removed. `initial_network/` keeps the networks earlier runs wrote
    (git-ignored) and gets a `.gitkeep`; `.gitignore` ignores everything else in it.
- Code:
  - `mtsm_paths.AreaPaths`: the new folders plus a path for each input (`demand_file`, `super_network_frt_file`,
    `super_network_frt_base_headway_file`, `car_network_file`, `frt_links_file`, `nodes_file`, `manifest_file`,
    `super_network_micro_file(virstop)`, `fleetpy_staged`); `transit_dir`, `transit_network_dir` gone.
  - `update_initial_network`: reads the templates from `networks/`; writes one microtransit network per share in
    `virtual_stop_scenarios` (was the fixed `virstop_75`); the microtransit network was written twice with the same
    code, now once (same file). `scenarios.py` passes the shares.
  - The base case's network: `testing_scenario_creation.scen_create` gets `base_frt_headway_file` (was
    `initial_network/initial_super_network_non_micro_hw_<base>.csv`). Closes I-05: a run at the base headway no longer
    overwrites an input (checked: building headway 20 writes `initial_network/...hw_20.csv`, byte-identical to the
    input, and every input still matches its manifest).
  - `scenarios.py` (demand file, car network), `output_performance_metrics` (FRT links file),
    `get_microtransit_skims.get_node_ct` (node file), `fleetpy_runner.staged_inputs` (from `AreaPaths`),
    `config.check_run_config` (also creates `initial_network/`; checks the run's area manifests).
  - `tools/check_inputs.py`: `mtsm_data/MANIFEST.csv` holds the model parameter file; `mtsm_data/<area>/MANIFEST.csv`
    the area's inputs, optional (`area_inputs(area)`: the files of `docs/study_area_inputs.md` that exist, plus every
    FleetPy config in the area's scenarios folder; Lemon Grove: 40 files, was 14). `--write AREA`.
- Docs: `study_area_inputs.md` (names now in use; column "until 2026-11-24"), `reference_results/README.md`,
  `README.md`, `fleetpy/LOCAL_CHANGES.md`, `open_issues.md` (I-05 closed). Not changed: `pre_process/` (its
  `build_super_network.py` stays identical to the copy in `TRA_input_data_prep`; its docstring still says
  `auto_edges.csv`), `standalone_scripts/`.
- Full run: **`REPRODUCED`** (26 files, 3:58); `check_inputs.py`: all inputs match.

## Phase 1 step 3: area parameter file (2026-11-24)

- `docs/study_area_plan.md`, Phase 1 (decision 1: the area's name stays in the model file, renamed); content from
  `docs/study_area_inputs.md`, decision A.
- `mtsm_data/lemon_grove/area_parameters.csv` (new, same format as the model file): the 18 lines of the area's
  parameters, moved unchanged (with their descriptions, in the model file's order): `virtual_stop_scenarios`,
  `base_frt_headway`, `base_frt_fare`, `frt_operating_hours`, `frt_speed_mph`, `frt_dwell_time_min`,
  `frt_dead_end_time_min`, the operating costs, the fuel costs, `car_gas_cost_per_meter`, the parking rates and
  interval, and (until Phase 2 derives them) `num_walk_nodes`, `microtransit_node_offset`,
  `micro_only_max_walk_node`. The model file keeps 30 lines; `test_area` is now `study_area` (same value).
- `mtsm_global_parameters.py`: `G_TEST_AREA` -> `G_STUDY_AREA` (`"study_area"`); `AREA_PARAMETERS` (the area file's
  keys) and `MODEL_PARAMETERS` (the rest). `PARAMETER_TYPES` still has every key.
- `config.read_constant_config(path)`: reads the model file `path` (`read_parameter_file` with `MODEL_PARAMETERS`),
  then `area_paths(study_area).area_parameter_file` (with `AREA_PARAMETERS`), and returns one dictionary in the order
  of `PARAMETER_TYPES`. A key in the wrong file stops the run with "... belongs in the area file area_parameters.csv"
  (or "... in the model file"); a missing area file stops it too. `--config` and the optimizer's candidate copies
  replace only the model file (the optimizer sets only model parameters).
- Checked: all 48 parameters have the values and types they had (compared with the old file); a misplaced key and a
  missing area file give their messages.
- `mtsm_paths.AreaPaths.area_parameter_file`; `tools/check_inputs.py` lists it in the area manifest (41 files); both
  manifests rewritten. Optimizer: `gp.G_STUDY_AREA`.
- Docs: `README.md` (parameters), `study_area_inputs.md` (section 1), `reference_results/README.md`.
- Full run: **`REPRODUCED`** (26 files). Phase 1 is complete.

## Phase 2 step 1: no Lemon Grove logic branches (2026-11-24)

- `docs/study_area_plan.md`, Phase 2 (user's decisions of 2026-11-24 there).
- The `if study_area == "lemon_grove"` wrappers are gone; the code inside them already works by node ranges and now
  applies to every study area:
  - `network_algorithms.generalized_cost_dijsktra_OD_heap`: the FRT fare on boarding (type 2) and the microtransit
    start fare (type 5) (I-34, item 2: elsewhere both were $0);
  - `update_network_files`: FleetPy's waiting times on the type-5 links (I-34, item 6);
  - `output_performance_metrics`: the FRT line duration, and the ridership file's `travel_time`.
- `fleetpy_runner.create_config_files`: the vehicle type `<area>_vehtype` (was `lemon_grove_vehtype`).
- Decision 2: FleetPy's example check of 88 users removed (`microtransit.py`; it reported a mismatch in every
  iteration, about 68 users, into the console and `standard_bugfix.log`), with `read_outputs_for_comparison`,
  `check_assertions`, `MOD_STR`, `MM_STR` in `fleetpy_runner`. Their read of `standard_eval.csv` was the source of the
  run's five pandas `FutureWarning`s, which are gone.
- Decision 3: `config.check_run_config` no longer requires `study_area = lemon_grove`.
- `.gitignore`: the run-output and FleetPy-staging patterns hold for any area (`mtsm_data/*/output/*`,
  `fleetpy/data/networks/*_example_network/`, ...). Checked: they ignore the run files of `lemon_grove` and of an
  invented area, not FleetPy's own example files (its two vehicle types are kept by `!` lines) or the `.gitkeep`
  files; no tracked file matches an ignore pattern.
- Full run: **`REPRODUCED`** (26 files, 3:57).

## Phase 2 step 2: node numbering derived from the files (2026-11-24)

- Decision 3 of 2026-11-24 (`docs/study_area_inputs.md`) and Phase 2 decision 1 (I-13).
- `config.derive_node_numbering(study_area, virstops)` gives `NUM_WALK_NODES` (`N`) and `MICROTRANSIT_NODE_OFFSET`
  (`M`), which were the parameters `num_walk_nodes` and `microtransit_node_offset`:
  - `N` = the rows of FleetPy's `nodes.csv` (its `node_index` must be 0..N-1);
  - `M` = the smallest node of the type-4 links of the super-network with microtransit; those nodes must be exactly
    M..M+N-1, the same in the file of every virtual-stop share, and every type-5 link must join walk node i and
    microtransit node M + i.
  - Otherwise the run stops with a message. Checked on copies in the scratchpad: Lemon Grove gives 1099 and 1171; one
    FleetPy node fewer and type-4 nodes shifted without their type-5 links stop the run; type-4 and type-5 shifted
    together give the shifted offset.
- I-13 closed: the `micro_only` branch of `update_network_files` uses `config.LAST_WALK_NODE` (was
  `micro_only_max_walk_node`, 731, downtown San Diego's last walk node).
- The three parameters left `area_parameters.csv` (15 left) and `mtsm_global_parameters.py` (45 keys); the area
  manifest was rewritten.
- `fleetpy_runner.py`: the unused `import pandas as pd` (unused since step 1) removed.
- Full run: **`REPRODUCED`** (26 files). Phase 2 is complete.

## Phase 3 step 1: FRT route table; reference updated (2026-11-24)

- `docs/study_area_plan.md`, Phase 3 decision 1 (user: follow `TRA_input_data_prep`; option (b2)); I-34, item 1.
- New input `networks/frt_routes.csv` (`docs/study_area_inputs.md`, file 10): one row per route and direction, the
  format of `frt_routes.csv` from `TRA_input_data_prep/build_frt_network.py`; the run reads `route`, `direction`,
  `n_stops`, `length_m`.
- Lemon Grove's table (12 rows): its FRT links have the same distance in both directions (checked: every link has its
  reverse with the same distance), so each direction gets half of the route's link distances in `frt_links.csv`
  (`math.fsum`, unrounded) and the route's stop nodes. Compared with the old rule (the sum of a route's distinct link
  distances, one row per route): routes 4, 917, 936, 520 have the same length to the last bit; 856 and 916 had lost a
  link of equal length (3,507.99 -> 3,701.99 m, 1,646.99 -> 1,843.99 m); stop counts are the same.
- Code: `output_performance_metrics.get_transit_line_dist` reads the table (checks: columns, a repeated route and
  direction, `length_m` > 0, `n_stops` >= 2, the same routes as `frt_links.csv`; tested on a broken copy) and returns
  `(route, direction, miles, stops)`; `get_transit_line_duration` is keyed by `(route, direction)`; `results.py` adds
  up the rows (was `2 *` per route). `AreaPaths.frt_routes_file`; the area manifest lists it (42 files).
- First full run: 25 files identical; the evaluation file differed in 26 values, all FRT cost or VMT or built on them
  (`F_VMT` +2.41 %, `F_oper_cost` +0.52 %, `tot_sub` 7781.42 -> 7806.04 / base 2320.56 -> 2332.87, subsidies per trip,
  rider, passenger mile and VMT, `F_PMT/F_VMT`, `tt_VMT`). `F_VMT` and `F_oper_cost` equal an independent calculation
  from the table bit for bit; `tot_sub` changed by exactly the change of `F_oper_cost`. No choice changed. Reference file
  replaced (`docs/reference_results/README.md`); second full run: **`REPRODUCED`** (26 files).
- The optimizer's subsidy objective is built on `tot_sub`, so results of earlier sessions differ slightly (for the
  reference run `tot_sub` +0.32 %; the change depends on the headway).

## Phase 3 step 2: FleetPy scenario file written by the run (2026-11-24)

- `docs/study_area_plan.md`, Phase 3 decisions 2-4.
- `fleetpy_runner.scenario_config_file(study_area, repositioning, fleet_size)` writes FleetPy's scenario file
  (`create_config_files`) straight into `fleetpy/studies/example_study/scenarios/` for every scenario (git-ignored);
  `scenarios.py` uses it. `stage_inputs` copies only the constant config and the staged inputs from the area and checks
  that the scenario file is inside `fleetpy/`. Until now one tracked file per fleet size was kept in the area's folder
  and copied, and a missing one was written there.
- `create_config_files` writes `forecast_f` empty (was a space; FleetPy's `decode_config_str` reads both as `None`, and
  forecasting is off without a zone system). Checked: the generated files equal the tracked ones byte for byte
  (fleet sizes 2, 3, 10, with and without repositioning), except the 7-vehicle file, which had the space.
- A comment above `create_config_files` points to I-41 (its fixed operator settings, kept in the code by decision 3).
- Deleted with `git rm` (in git history): the 26 per-fleet-size scenario files of Lemon Grove (16 `example_ir_*`, 10
  `debug_example_ir_*`; the proposal said 23, a miscount) and the 8 files in its FleetPy network folder that were never
  staged (`base.zip`, `edges_all_infos.geojson`, `nodes_all_infos.geojson`, `edges_old.csv`, `sd_edges.csv`,
  `sd_nodes.csv`, `pre_network/0719_edges.csv`, `pre_network/0719_nodes.csv`). Kept: the two constant configs and
  `nodes.csv`, `edges.csv`, `crs.info`. The area manifest now lists 16 files.
- Docs: `study_area_inputs.md` (section 8), `fleetpy/LOCAL_CHANGES.md`.
- Full run: **`REPRODUCED`** (26 files). Phase 3 is complete.

## Phase 4: input checker (2026-11-24)

- `docs/study_area_plan.md`, Phase 4 decisions (user, 2026-11-24).
- `tools/check_study_area.py`: checks a study area's inputs against the consistency rules of
  `docs/study_area_inputs.md` (files and columns, value types, link types and node ranges per file, FRT boarding and
  alighting times, demand: walk-node trip ends, unique `request_id`, no negative coefficient; FRT links equal in files
  3, 4, 6, 9 within 1 mm; file 9 = file 4 at `base_frt_headway`; route table against the FRT links; FRT stops with a
  boarding link; FleetPy edges = walk links = microtransit links, all in the car network; every trip reachable by walk
  + FRT and by car; FleetPy's vehicle start distribution and constant configs; `aggregation`; the node file with
  `census_track`). Errors stop the run; warnings: duplicate `(from_node, to_node)` pairs (reported once for the road
  network) and departures after FleetPy's `end_time`. No network-wide connectivity rule (decision 4).
- `config.check_run_config` calls it for each area of the run, before any work (after the parameter files are read
  and the node numbering is derived); it also runs on its own: `python tools/check_study_area.py [area]`.
- Lemon Grove: 0 errors, 1 warning (the road network's 8 duplicate pairs), about 1.5 s.
- Tested on copies of Lemon Grove's inputs in the scratchpad, one fault each, all caught with their message: a trip end
  outside the walk nodes, a negative coefficient, a repeated `request_id`, a trip to an isolated island, FRT boarding
  times of 0, a route missing from the route table, a car network missing an edge, a changed FRT link distance, a walk
  link to a non-walk node, start probabilities summing to 0.9, a constant config naming another network, file 9 not at
  the base headway, a missing required demand column, a missing route table; a departure after `end_time` gives the
  warning only.
- Docs: `study_area_inputs.md` (consistency rules), `README.md` (tools), the plan.
- Full run: **`REPRODUCED`** (26 files). Phase 4 is complete.

## Phase 7: README section "Add your own study area" (2026-11-24)

- `docs/study_area_plan.md`, Phase 7 decisions (user, 2026-11-24). Docs only; no code changed, no run.
- `README.md`: new section "Add your own study area" (seven steps: inputs, area parameters, FleetPy settings, input
  check, manifest, run with a copy of the model file, results; how to optimize another area; tested with Lemon Grove
  only) with a subsection on `TRA_input_data_prep` (its outputs mapped to this model's files, what it does not write,
  its streets-only network until I-33). The introduction presents Lemon Grove as the shipped example; output paths
  written as `mtsm_data/<area>/...`; the documentation list names the two study-area documents.
- `docs/study_area_inputs.md`: marked final; the old-name column of "The files", the Lemon Grove values once in the
  code, decisions A-G and the draft status moved unchanged to "History" at the end; manifest count corrected (16
  files, not 40).
- `docs/open_issues.md`: new I-42 (the optimizer works only on the frozen file's study area; fixed folder name); I-33:
  `TRA_input_data_prep`'s networks with freeways do not fit the node-numbering rule yet (found reading its README).

## Period networks and car availability, step 1: freeway nodes in the node numbering (2026-11-24)

- `docs/period_networks_and_car_availability_plan.md` (new): the user's request (period-specific networks for the
  super-network and FleetPy; `auto_available` in the path finding), the decisions and the steps. Built on `main`, then
  the branch `TRA_resubmission` is fast-forwarded.
- `config.derive_node_numbering`: `M` from the microtransit waiting links (type 5; microtransit node minus walk node,
  one value); the type-4 nodes must lie in `M..M+N-1` and be the twins of the walk links' nodes, so a freeway node
  (no walk or microtransit link, I-33) leaves its twin unused. Until now `M` = the smallest type-4 node and every twin
  had to be used, which stopped the run on `TRA_input_data_prep`'s networks with freeways.
- `tools/check_study_area.py`: vehicle start nodes (`imbalanced.csv`) need a road edge in FleetPy's `edges.csv`.
- Tested: TRA's new Lemon Grove network (the user's untracked `new_LG_data/`, MD, 75 %) gives N = 1,067, M = 1,189
  (as its `super_network_info.csv`); four broken copies stop with their message (a street node's twin without
  type-4 links, a type-4 link to a freeway twin, a waiting link with another offset, a type-4 node above M+N-1).
  Lemon Grove: 1,099, 1,171 as before; checker 0 errors, 1 warning.
- Docs: `study_area_inputs.md` (node numbering, rule 11), `README.md` (the `--no-freeways` advice replaced),
  `open_issues.md` (I-33, done note).
- Full run: **`REPRODUCED`** (26 files, 4:01).

## Period networks and car availability, step 2: `auto_available` (2026-11-24)

- `docs/period_networks_and_car_availability_plan.md`, decisions 4-6.
- Demand: optional column `auto_available` (`True`/`False` or `1`/`0`, `network_algorithms.to_bool`); missing = every
  traveler has a car (one notice, as for the other optional columns).
- A traveler without a car: no car path is searched (`iteration.run_iteration`; `fixed_paths` keeps `None`), the trip
  costs have no car values (`choice.trip_costs`), transit has probability 1 with and without microtransit
  (`choice.choice_probabilities`), and the logsum has the transit term only (`choice.mobility_logsum_delta`:
  `(gen_cost_F - gen_cost_T) / bt_t_fr`). The random draw is still made, so the draw sequence does not change.
- The individual results (scenario and base case) get an `auto_available` column only when the demand has it
  (`StudyArea.has_auto_available`), so the files are unchanged without it. The run prints the number of travelers
  without a car, and stops if any exist with the scenario `micro_only` (no mode outside the operating periods).
- `tools/check_study_area.py`: `auto_available` values checked; the car reachability (rule 10) only for travelers with
  a car.
- Tested on a scratch area (Lemon Grove's inputs, every 4th traveler without a car: 984 of 3,742; removed afterwards):
  checker 0 errors (and an invalid value caught); the run finished (5:20); all 984 travel by transit with
  probabilities `[0, 1]` in both individual results; car users 3,444 -> 2,545 (scenario) and 3,493 -> 2,573 (base
  case); the other columns as in Lemon Grove's files. Their logsum changes are finite; negative ones also occur in the
  reference (766 travelers with a higher generalized cost with microtransit), so they are not new.
- Docs: `study_area_inputs.md` (demand column, rule 10), `README.md` (how the model works, step 5).
- Full run: **`REPRODUCED`** (26 files, 4:01).

## Period networks and car availability, step 3: time periods as area parameters (2026-11-24)

- `docs/period_networks_and_car_availability_plan.md`, decision 1. The area file gets `time_periods` (`AM;MD;PM;EV`),
  `period_start_h` (5), `period_end_h` (`10;15;20;24`) and `peak_periods` (`AM;PM`); the model file loses
  `day_start_h`, `am_end_h`, `md_end_h`, `pm_end_h`, `day_end_h`. Both are frozen inputs: changed on purpose, manifests
  rewritten (`tools/check_inputs.py --write lemon_grove`). New parameter types `number` / `number_list`: an int when
  whole (hours appear in file names, `op_hr_15`), so `15.5` = 15:30 is possible.
- `config`: `TIME_PERIODS`, `PEAK_PERIODS`, `PERIOD_ENDS`, `period_of(t)` (the first period whose end is at or after
  `t`; else the last, as before), `PERIOD_HOURS` and `microtransit_operating_hours` from the start and ends (an int
  when whole), `WAIT_TIME_FALLBACK_PERIOD` (the first peak period). The run stops on repeated names, ends that do not
  increase, unknown peak periods, or `operating_periods_scenarios` naming a period the area does not have.
- The four names and the peak periods leave the code: `choice.time_period_of` and the parking rate,
  `network_algorithms` (peak fare factor), `scenarios` (period list), `update_network_files` (FleetPy's per-period
  statistics: three if/elif chains of identical bodies -> one lookup each; the waiting time of a period without
  service: the first peak period, AM as before; the debug tool's columns), `output_performance_metrics` (ridership
  columns `rdrs_<P>`, sum in period order), `iteration` (a printed notice: microtransit user outside the operating
  periods, before `== "EV"`). Left: the `__main__` example of `update_network_files` (a manual debug run).
- Tested: Lemon Grove's values give the old periods, hours `AM 5, MD 5, PM 5, EV 4`, operating hours 15 (int), and the
  same period at the boundaries (36000 s -> AM, 36001 s -> MD). ABM3's periods (`EA;AM;MD;PM;EV`, 3,
  `6;9;15.5;19;27`): hours `3, 3, 6.5, 3.5, 8`, AM;MD;PM = 13; five broken definitions each stop with their message.
  Note: a departure exactly at a period end belongs to the earlier period (as before), e.g. 6:00:00 -> EA with ABM3.
- Docs: `study_area_inputs.md` (area parameters), `README.md` (parameter files; "Add your own study area" step 2).
- Full run: **`REPRODUCED`** (26 files, 4:01).

## Period networks and car availability, step 4: microtransit super-network and car network per period (2026-11-24)

- `docs/period_networks_and_car_availability_plan.md`, decision 2. File 3 (`super_network_micro_virstop_<v>.csv`)
  and file 5 (`car_network.csv`) can each be given per time period (`..._<v>_<P>.csv`, `car_network_<P>.csv`, every
  period of `time_periods`); otherwise one file for the whole day, as before. Files 4 and 9 stay whole-day.
- `mtsm_paths`: `period_network_files` ({period: file}; the whole-day file for every period, or the period files;
  ValueError for a missing period file or both forms), `AreaPaths.micro_network_files`, `car_network_files`.
- The run: `config.derive_node_numbering` checks every file (one M for all); the car files are checked at startup.
  `update_initial_network.initial_micro_files` names the scenario networks (whole day: the old name; per period:
  `initial_super_network_micro_hw_<h>_virstop_<v>_<P>.csv`), and each is written from its period's file.
  `scen_create` and `read_iteration_networks` keep {period: network} (`networks.read_period_networks`: each distinct
  file read once; in iteration 0 the whole-day network was read four times before, with the same result);
  `paths.networks_for_traveler` takes the traveler's period; the car network is {period: network}
  (`StudyArea.auto_network`) and the car path is searched on the traveler's period; `update_network_files` writes each
  period's final network from that period's scenario network.
- `tools/check_study_area.py`: every distinct file 3 and 5 checked as before (link types, node ranges, FRT links of
  file 6, walk and microtransit links = FleetPy's road edges, car network contains them); a trip's car reachability on
  its period's file; the two errors of `period_network_files`. `tools/check_inputs.py` lists the period files.
- Test (equivalence): Lemon Grove's files 3 and 5 replaced by four identical copies each (`_AM`, `_MD`, `_PM`, `_EV`;
  the originals moved to the scratchpad and back afterwards; inputs match their manifests again). Checker 0 errors;
  a missing `car_network_PM.csv` and a whole-day file 3 next to the period files each stop with their message. The
  run's results: 25 of the 26 reference files identical; the 26th, the scenario network
  `initial_super_network_micro_hw_10_virstop_75.csv`, is written per period instead, and each of the four period
  files equals the reference file byte for byte. A test with different period files is the branch's (TRA's data).
- Docs: `study_area_inputs.md` (files 3 and 5, what the run writes, not supported), `README.md` (inputs; the
  `TRA_input_data_prep` table maps its period files).
- Full run (whole day): **`REPRODUCED`** (26 files, 4:00).

## Period networks and car availability, step 5: FleetPy travel times per period (2026-11-24)

- `docs/period_networks_and_car_availability_plan.md`, decision 3. When the area's FleetPy network folder
  (`fleetpy/data/networks/<area>_example_network/`) has `network_dynamics.csv`, the run stages it and the
  `edges_td_att.csv` of every folder it names (`AreaPaths.fleetpy_dynamic_inputs`, `fleetpy_runner.staged_inputs`) and
  writes `nw_dynamic_f,network_dynamics.csv` into FleetPy's scenario file (`create_config_files`; the column only
  then, so the file and FleetPy's `00_config.json` stay as before without it). Without the file: `base/` only.
- Before each staging the run removes `network_dynamics.csv` and integer-named folders from FleetPy's copy of the
  network folder (`clear_staged_dynamics`): FleetPy reads every integer-named folder there when the scenario names no
  dynamics file, so a folder left from an earlier run would change a whole-day run.
- FleetPy: `src/routing/NetworkBasic.py` `load_tt_file`: `.iteritems()` -> `.items()` (pandas 2; old line kept as a
  comment), recorded in `fleetpy/LOCAL_CHANGES.md`.
- `tools/check_study_area.py`: with `network_dynamics.csv`: distinct times >= 0, every folder's `edges_td_att.csv`
  present, its edges FleetPy's road edges, `edge_tt` > 0; warnings for a switch inside the model's day that is not a
  period start, and for time folders without `network_dynamics.csv`. `tools/check_inputs.py` lists the files.
- Tests on Lemon Grove (folders 0, 18000, 36000, 54000, 72000 written into the area's FleetPy network folder and
  removed afterwards; inputs match their manifests again):
  - checker: 0 errors as set up; an edge not in `edges.csv` and an `edge_tt` of 0 are errors; a switch at 40000 s and
    folders without `network_dynamics.csv` give their warnings.
  - A (the base times in every folder): FleetPy's log shows the dynamics file loaded; 25 of the 26 reference files
    identical, the 26th `00_config.json` (one line more: `nw_dynamic_f`).
  - B (MD folder 36000 with twice the times): the results change (17 files), so FleetPy uses the folders. FleetPy
    named its vehicle evaluation `standard_mod-0.0_veh_eval.csv` there: 3 requests had no operator id, so pandas read
    the column as float (FleetPy's behaviour whenever a request gets no operator; MTSM does not read the file). Its
    log warns at each switch that the operator does not implement `inform_network_travel_time_update`: I-43.
  - C (restored): FleetPy's copy holds only `base/` again.
- Docs: `study_area_inputs.md` (section 8, rule 11), `README.md` (TRA table), `fleetpy/LOCAL_CHANGES.md`,
  `open_issues.md` (I-43).
- Full run (C, whole day): **`REPRODUCED`** (26 files, 3:58). B was repeated afterwards to look at FleetPy's files; a
  last whole-day run cleared its staged folders again (FleetPy's copy: `base/` only): **`REPRODUCED`** (3:57).

## Period networks and car availability, step 6: docs (2026-11-24)

- Each step updated the docs it changed (`study_area_inputs.md`, `README.md`, `fleetpy/LOCAL_CHANGES.md`,
  `open_issues.md`); this step read them for statements made out of date by steps 1-5:
  - `study_area_inputs.md`, introduction: the period networks, the area's time periods and `auto_available` (it said
    one network for the whole day, per-period networks with I-35);
  - `study_area_plan.md`, decision 8: a dated note that the period networks were done the same day;
  - `open_issues.md`, I-35: In progress (was Open), with what is done and what is still open (a run on period data
    and its reference, the detour-ratio question, I-43).
- `docs/period_networks_and_car_availability_plan.md`: step 6 done, the plan complete on `main`, and the next steps
  (fast-forward `TRA_resubmission`; the held data decisions there).
- Docs only; no run.

## Scenario travelers outside the operating periods at the scenario's headway; reference updated (I-38, 2026-11-24)

- User's decision (a), on `main` with its own reference update, while revisiting the open items before moving to the
  branch `TRA_resubmission`. In a `micro` scenario, a traveler outside the microtransit operating periods now rides
  the FRT-only network at the scenario's `frt_headway` instead of `base_frt_headway` (so in the original code).
- Code: `update_initial_network.initial_frt_file` (the scenario's FRT-only network, which the run already wrote but did
  not read); `testing_scenario_creation.scen_create` and `networks.read_iteration_networks` keep it under the key
  `frt_scenario` (not `non_micro`, so it never replaces the base case's network when a scenario headway equals the base
  headway); `paths.networks_for_traveler` uses it outside the operating periods. Unchanged: the base case (I-28),
  `micro_only`, the reused FRT path, the operating costs.
- Full run against the reference: 4 files differ (the evaluation file in 34 values of `FRT_and_micro`; the scenario's
  individual results and FRT ridership file; the FRT demand file). Only the 121 EV travelers changed (270 depart after
  20:00); the base case's files and the `FRT_only` column are identical, FleetPy's inputs and results unchanged. Their
  FRT wait is 300 s instead of 600 s; 3 of them now take transit instead of the car (their transit probability rose
  above their unchanged random draw). Car users 3,444 -> 3,441, `F_trips` 22 -> 25, `tot_sub ($)` 7,806.04 ->
  7,795.20 (-0.14 %), `tt_mob_lgsm_inc_with_micro` 903.05 -> 912.09 (+1.00 %).
- Reference: the 4 files replaced by the run's (`docs/reference_results/README.md`); a second full run: **`REPRODUCED`**
  (26 files, 4:01). I-38 closed; `study_area_inputs.md` (file 4).

## The builder with car-only roads from `TRA_input_data_prep` (I-33, 2026-11-24)

- User's request: copy `TRA_input_data_prep`'s `build_super_network.py` into `pre_process/` on `main` (the two copies
  are kept identical; they had drifted by the option `--local-edges`, 64 diff lines). Installed from its commit
  `b68886b` (2026-11-24; the file's last change there), content identical, CRLF line endings as in this repository.
- Check (a scratch script): on a small made-up network (3 x 3 street grid, a freeway node joined to two street nodes,
  4 stops, 2 routes) the new script without `--local-edges` writes `micro` (hw 10, 75 %), `non_micro` (hw 20),
  `micro_only` (100 %) and the car network byte for byte as the old script; with `--local-edges` the freeway edges
  get no walk or microtransit link, the freeway node no link, the car network is unchanged, and the stop nearest the
  freeway node is joined to a street node.
- The model does not import `pre_process/`, so no run is needed. I-33 stays In progress on `main`; it closes on the
  branch `TRA_resubmission` when TRA's networks built with this builder are in use (user's decision). Docs: `README.md`
  (repository layout), `open_issues.md` (I-33).

## Transfer fare rules and the exact transit search; reference updated (I-22, I-24, 2026-11-25)

- User's request: try in a copy how the fare rules and the exact search change the results, I-22 and I-24 apart and
  together: discount for the next FRT boarding only; no free FRT -> FRT re-boarding; against the loophole a floor or
  a factor above 0; then the exact search. Tried in `D:\Ritun\MTSM_fare_test` (outside the repository): seven
  variants, each a full run and a path comparison on fixed networks (`docs/pathfinding_code_update.md`, section
  "2026-11-25"). The lower logsum of the 2026-11-14 trial was traced to FleetPy's feedback.
- User's decisions: the rules with the floor and the exact search, on `main` with a reference update; the rules and
  the free route change at a shared stop to be revisited on the branch (new I-44).
- Code: `mtsm_model/helpers/network_algorithms.py` (`transit_label_search`; the car search keeps only the car
  links), `mtsm_model/paths.py` (trajectories from the search).
- Checks: run identical to the trial run (25 of 26 files; `00_config.json` only paths); 14 reference files replaced
  (no mode change; `tot_sub` 7,795.20 -> 7,796.03, logsum 912.09 -> 913.27); second full run `REPRODUCED` (396 s).
- Docs: `open_issues.md` (I-22 and I-24 closed, I-44 new, I-19 note), `pathfinding_code_update.md`,
  `reference_results/README.md`, `README.md` (fares).

## Kept transit choices resubmit every leg; reference updated (I-17, 2026-11-25)

- User's decision: fix I-17 on `main`, so the branch `TRA_resubmission` gets it with its fast-forward (the branch had no
  commits of its own; `main` was 10 commits ahead).
- Count first (reference of 2026-11-25): nobody changes choice after iteration 0, so every transit user resubmits
  stored legs in iterations 1-5; one traveler (11650) had two FRT legs and lost one in the FRT demand file (24 rows,
  `F_trips` 25); no traveler had two microtransit legs.
- Code: `mtsm_model/iteration.py` (a list of legs per traveler, cleared when transit is chosen; every leg resubmitted;
  microtransit wait summed per leg), `mtsm_model/state.py` (comments).
- Checks: full run against the reference: only the FRT demand file differs (one row more, traveler 11650's first FRT
  leg); the file replaced; second full run: **`REPRODUCED`** (26 files).
- Docs: `open_issues.md` (I-17 closed), `reference_results/README.md`.

## The microtransit start fare gets the transfer discount only after an FRT ride (I-19, 2026-11-25)

- User's decision (option 1, recommended): the start fare gets `fixed2micro_factor` only on the first microtransit
  ride after an FRT ride, like the distance fare since I-24 (before: always). Done on `main` before the branch
  `TRA_resubmission` fast-forwards.
- Code: `mtsm_model/helpers/network_algorithms.py` (`transit_label_search`, the microtransit boarding link; comments).
- Checks: fares of four made-up paths with old and new code (`open_issues.md`, I-19): with the factor 0.5 only the
  first microtransit ride after an FRT ride is discounted; with the factor 1 nothing changes. Full run (factor 1 in
  the frozen file; the optimizer does not vary it): **`REPRODUCED`** (26 files).
- Docs: `open_issues.md` (I-19 closed; I-14: `pre_process/` to be removed on the branch, user's decision),
  `README.md` (fares).

## The exact mile, 1609.344 m; reference updated (I-21 update, 2026-11-25)

- User's decision: on `main`, before the branch `TRA_resubmission` fast-forwards (I-21 had kept 1609.34 on
  2026-11-23).
- Change: `meters_per_mile` 1609.34 -> 1609.344 in `mtsm_data/input_parameter/mtsm_constant_configurations.csv` (one
  byte; CRLF kept), `mtsm_data/MANIFEST.csv` rewritten (`tools/check_inputs.py --write lemon_grove`; the area manifest
  did not change). No code change.
- Checks: full run against the reference: 3 files differ (evaluation file, 55 values; both individual results files);
  no mode change, FleetPy unchanged, values moved by at most about 0.0003 % (`tot_sub` 7,796.0346 -> 7,796.0333, logsum
  913.2664 -> 913.2677). The 3 files replaced; second full run: **`REPRODUCED`** (26 files).
- Docs: `open_issues.md` (I-21, update), `reference_results/README.md`.

## I-34 closed (2026-11-25)

- User's decision: I-34 closed; its code items were done on 2026-11-24 (`docs/study_area_plan.md`). Item 4
  (route changes on TRA's network) goes with I-25 and I-44 on the branch; the downtown San Diego run stays the
  next area in the study-area plan. Record in `open_issues.md`, I-34.

## `standalone_scripts/` removed (2026-11-25)

- User's decision, on `main`: the folder goes, with the paper scripts (`plotting_code.py`, `equity_analysis*.py`,
  `result_process.py`) and the older run and optimizer variants (`New folder/`). 27 tracked files removed (`git rm`;
  they are in the git history); the untracked SacRT notebook (`Supernetwork_construction_SacRT_final.ipynb`, ignored
  because its outputs show request data) deleted from disk, and its `.gitignore` entry removed. The standing rule
  "leave `standalone_scripts/` untouched" ends.
- Nothing the model run, the optimizer or `tools/` imports was there (checked: no import of `standalone_scripts` in
  the tracked code), so no run is needed.
- Docs: `README.md` (layout table), `fleetpy/LOCAL_CHANGES.md`, `open_issues.md` (I-14 note). Dated records that name
  the folder are kept; so is the comment in `pre_process/build_super_network.py` (identical to TRA's copy).

## Running on a sample of the travelers: the switch `demand_upscaling` (I-32, 2026-11-25)

- User's decisions: the commented-out synthetic-request block becomes a switch, off by default, so a run on all
  travelers needs nothing; on, the user gives the sample file and its share, and every evaluated metric reports all
  travelers, so the optimizer applies no factor. No reference update; the user tests the switch on `main`. How the
  synthetic requests are drawn goes to a new item, I-45 (decision needed).
- Code: three model parameters (`demand_upscaling`, `demand_sample_share`, `sample_demand_file`) in
  `mtsm_global_parameters.py` and the model file (`mtsm_data/MANIFEST.csv` rewritten); `config.py` (switch, scale,
  `scale_up`, `PERIOD_BOUNDS`); `mtsm_paths.run_demand_file` (used by `scenarios.py` and
  `tools/check_study_area.py`); `synthetic_demand.py` (`add_synthetic_requests`, `synthetic_id_start`, time windows);
  `microtransit.py` (the block replaced by the switch); `results.py` and `output_performance_metrics.py` (scaling);
  the optimizer's commented-out upscaling block removed. Details in `open_issues.md`, I-32 (update 2026-11-25).
- **Checks (2026-11-25):** the new functions on a copy of the reference's last FleetPy demand file (68 requests):
  204 added, ids 1,000,000-1,000,203, times 5:03-19:56, file sorted, the same file from a second call, and a stop
  when an id reaches the start. A full run with the switch on (a copy of the model file with `demand_upscaling`
  True, `demand_sample_share` 0.25, `sample_demand_file` `demand/demand.csv`; 8 min 54 s, 8 iterations): FleetPy got
  68 + 204 requests in iteration 0, then 49 + 147; the evaluation file against the individual results (script in
  the session scratchpad): `tt_agents` 14,968 = 4 x 3,742 in both columns; car and transit users, out-of-pocket
  cost, logsum increase (2,790.30), microtransit, FRT and car miles = 4 x the sums of the individual rows; `tot_sub`
  = costs - revenues in both columns (scenario 6,029.86, base 2,190.37); `M_PMT/M_VMT`, `F_PMT/F_VMT`, `tt_VMT`,
  `sub_per_M_trip` and `M_avg_wait_time` consistent; ridership files in multiples of 4; last line
  `demand_sample_share` 0.25. A full run with the switch off: `compare_reference.py` printed **`REPRODUCED`**.
- Docs: `README.md` (running on a sample; code map), `study_area_inputs.md` (file 2), `open_issues.md` (I-32, I-45).

## Synthetic requests as copies with a time shift and nearby stops (I-45, 2026-11-25)

- User's decisions (the recommendation for all points): each synthetic request is a copy of a request of the sample,
  shifted in time by up to +-15 min within its time period, from and to random virtual stops within 400 m walking
  distance of the request's; two model parameters (`synthetic_time_shift_min`, `synthetic_stop_radius_m`); a
  comparison run of the methods.
- Code: `synthetic_demand.py` rewritten; `microtransit.py`, `config.py` (check of the two parameters),
  `mtsm_global_parameters.py`, the model file (`mtsm_data/MANIFEST.csv` rewritten).
- Checks and the comparison: `open_issues.md`, I-45 (resolution). A full run with the switch off: `compare_reference.py` printed **`REPRODUCED`** (26 files).
- New item I-46 (found on the way): a microtransit leg's FleetPy request starts one link past the boarding stop.
- Docs: `README.md`, `open_issues.md` (I-32 update, I-45 closed, I-46).

## I-32 closed; I-47 for MTSM's own FleetPy demand file (2026-11-25)

- User's decision: I-32 closed (the switch `demand_upscaling`, the file sorted when it is on). Confirmed for the
  record: with the switch off the evaluation file and every other output are as before (`REPRODUCED` twice). The
  remaining point, sorting MTSM's own FleetPy demand file when the switch is off, is the new I-47, to do with the
  new reference on the branch `TRA_resubmission`. Record in `open_issues.md`.

## Output file names without leftover parts; `fare_scenario` removed (I-40, 2026-11-25)

- User's decision ("do it now"): `zonal_partition_False`, `debug_False` and `scen_10` leave the names of the files a
  run writes; the names are made in `mtsm_paths`, which the optimizer uses too (no more fixed `op_hr_15`,
  `virstop_75`); the parameter `fare_scenario` is removed (a file that still has it stops with a message).
- Code: `mtsm_paths.py`, `scenarios.py`, `results.py`, `output_performance_metrics.py`, `fleetpy_runner.py`,
  `config.py`, `mtsm_global_parameters.py`, the optimizer; the model file (`mtsm_data/MANIFEST.csv` rewritten).
- Reference: 7 files renamed and the `rq_file` line of `00_config.json` (`reference_results/README.md`); a full run:
  **`REPRODUCED`** (26 files). Old-named outputs of earlier runs were left on disk.
- Docs: `README.md`, `open_issues.md` (I-40 closed), `reference_results/README.md`.

## The optimizer adapts to the study area; results in `BO_results_<area>` (I-42, 2026-11-26)

- User's decisions: results in `Bayesian_optimization_output/BO_results_<area>` (placed in `mtsm_data/`); the
  optimizer takes the study area from the file it runs on; an earlier run's results are never overwritten (it stops
  and says to move or rename the folder); on main.
- `Bayesian_optimization_script.py --config <file>`: the candidates' base file (default: the frozen model file); the
  candidates are copies of it; `base_config.csv` in the results folder. `mtsm_paths.optimization_results_dir`;
  `mtsm_data/lemon_grove/optimization_output/` and `AreaPaths.optimization_output_dir` removed; `.gitignore`.
- Checks: full run **`REPRODUCED`** (26 files), `check_inputs.py` passed, the stops for a missing area and a missing
  file, a short optimizer run (details in `open_issues.md` I-42). Reference unchanged.
- Docs: `README.md` (Bayesian optimization, Add your own study area, layout), `open_issues.md` (I-42 closed).

## I-43 closed: FleetPy's travel times per period accepted (2026-11-26)

- Read FleetPy's code for what it does with `network_dynamics.csv`: each period's travel times are loaded at the
  switch and used for offers and insertions (the route store is emptied) and for moving the vehicles; only trips
  planned before a switch keep their old node route, and their plan times are refreshed at their next stop.
  Upstream FleetPy is the same. Details in `open_issues.md` I-43.
- User's decision: accepted as is, closed; no code change. Offered, not taken: a `check_study_area.py` error for a
  switch time that is not a multiple of FleetPy's `time_step` (such a time is never loaded, without a message).
- Docs: `open_issues.md` (I-43 closed; I-35's list of open points). Docs only; no run.

## I-14's status names the branch (2026-11-26)

- User's decision: I-14's status (index and entry) now reads "Open (to close on the branch `TRA_resubmission`:
  `pre_process/` removed)", as decided on 2026-11-25, like I-25, I-44 and I-47. Nothing else changed. Docs only;
  no run.

## I-31's status names the branch; FRT distances of the new data checked (2026-11-26)

- User's decision: I-31's status (index and entry) now reads "Open (to close on the branch `TRA_resubmission`:
  TRA's FRT network)", as agreed on 2026-11-25.
- Read-only check of the entry's side note on FRT link distances: TRA's new data is in metres (matches the
  mileposts); main's old network stays unresolved and unchanged. Dated note in `open_issues.md` I-31. Docs only;
  no run.

## I-33's status names the branch; the new data checked for freeways (2026-11-26)

- User's decision: I-33's status (index and entry) now reads "In progress (to close on the branch
  `TRA_resubmission`: TRA's networks)"; dated note that the condition "the new builder in `pre_process/`" no longer
  applies (`pre_process/` is removed on the branch, I-14).
- Read-only check of TRA's new Lemon Grove networks: no walk or microtransit link on a car-only edge, no virtual stop
  or FRT stop join at a freeway node, in all 115 super-networks; the car network has the car-only edges. Record in
  `open_issues.md` I-33. Docs only; no run.

## I-35's status names the branch; the detour ratio and the factor 1.4 (2026-11-26)

- User's decisions: I-35's status (index and entry) now reads "In progress (to close on the branch
  `TRA_resubmission`: first run on period data)"; record the detour-ratio finding.
- Code read: the detour ratio is FleetPy's drive time over its direct-route time per period, both from the same
  period's FleetPy times, so period times are not counted twice. Read-only check: the microtransit links (type 4)
  are 1.4 x FleetPy's edge time in `main`'s network and in TRA's new period networks, and the final networks
  multiply them by the ratio (car time x 1.4 x ratio from iteration 1 on). Recorded in `open_issues.md` I-35 as a
  decision for the branch's new reference. Docs only; no run.

## I-36 and I-39: statuses name the branch (2026-11-26)

- User's decisions: I-36 (vehicle start file) and I-39 (`crs.info`) close on the branch `TRA_resubmission`; their
  statuses (index and entry) say so. `TRA_input_data_prep` will be checked for how its `imbalanced.csv` is made,
  and that is documented (I-36). `crs.info` is updated on the branch; `main` keeps `EPSG:32632` (I-39).
- Read-only checks of TRA's new Lemon Grove data: its `imbalanced.csv` has five street nodes at 0.2 each; its
  FleetPy `crs.info` already says `EPSG:2230`. Dated notes in `open_issues.md` (also: the two files' paths since
  `fleetpy_inputs/` became `fleetpy/`). Docs only; no run.

## I-46 to be fixed on the branch (2026-11-26)

- User's decision: I-46 stays open, to revisit and fix on the branch `TRA_resubmission` (status was Decision
  needed). Dated note in `open_issues.md` I-46: where the code takes the origin and time
  (`trip_legs.split_time_path`), that a single-link leg would be declined by FleetPy, the possible link to I-44's
  very short rides, and the options for the branch. Docs only; no run.

## Branch `TRA_resubmission` fast-forwarded to `main`; baseline `REPRODUCED` (2026-11-26)

- The walk-through of the open items on `main` is finished (2026-11-26): I-30 and I-41 stay open on `main`; every
  other open item is to be done on the branch `TRA_resubmission` (its status says so).
- `git switch TRA_resubmission`, `git merge --ff-only main`: `8367cc9` -> `8c6b34f` (27 commits, a fast-forward; the
  branch had no commits of its own). Pushed by the user. From here on the work is on the branch; `main` keeps the
  old Lemon Grove inputs and their reference.
- Baseline on the branch, before any branch change: `tools/check_inputs.py` (all frozen inputs match their
  manifests), a full run (6:31) and `tools/compare_reference.py`: **`REPRODUCED`** (26 identical,
  `lemon_grove_seed0`). It also replaced the leftover outputs of the stopped optimizer test (I-42) in
  `mtsm_data/lemon_grove/output/`.

## Transfer penalty on, on the branch (I-25, 2026-11-26)

- User's request: `enable_num_transfer_penalty` = `True` on the branch `TRA_resubmission`
  (`mtsm_constant_configurations.csv`; description updated; `mtsm_data/MANIFEST.csv` rewritten with
  `check_inputs.py --write lemon_grove`, which then passed). `main` keeps `False`.
- Full run on the old Lemon Grove inputs (7:44): `NOT REPRODUCED` (7 identical, 19 differing), as expected; the
  numbers are in `open_issues.md` I-25 (e.g. scenario F_trips 25 -> 12, M+F users 6 -> 0, tot_sub 7796.03 ->
  7768.25, logsum 913.27 -> 936.27). From here on `main`'s reference does not reproduce on the branch; the branch's
  own reference comes with the new data.
- Also checked (read-only): `new_LG_data/lemon_grove/` against `docs/study_area_inputs.md`. It has files 2, 3 (per
  period), 4, 5 (per period), 8 (FleetPy network, period times, start file), 9 and 10, some under other names;
  not in it: file 1 (`area_parameters.csv`, keep `main`'s with the ABM3 periods), file 6 (`frt_links.csv`, to be
  made from the type-1 links of file 3), FleetPy's vehicle type and constant configs (keep `main`'s; their
  `end_time` 86400 is before the last departures, 97,043 s). The mapping is for the held data decisions.
- Docs: `open_issues.md` (I-25: In progress, closes with the branch's new reference).

## TRA's new Lemon Grove inputs moved into `mtsm_data/lemon_grove/` (branch, 2026-11-26)

- User's decisions: replace the old inputs in place (held decision 1 thereby (a)); the lists of files to copy,
  write, delete and keep as proposed; empty the four run-output folders; move the files only (the ABM3 periods and
  the other held decisions later). Record: `docs/new_lemon_grove_data_move.md` (every source and destination, the
  names before and after, how `frt_links.csv` was written).
- 25 files copied byte for byte from `new_LG_data/lemon_grove/` (all compared identical afterwards): demand, file 3
  per period (`..._virstop_75_<P>.csv`, from TRA's `hw_10`), files 4 and 9 (TRA's `non_micro` `hw_10` and `hw_20`),
  file 5 per period (`car_network_<P>.csv`, from `auto_edges_<P>.csv`), the route table, FleetPy's network,
  `crs.info` (`EPSG:2230`), `network_dynamics.csv` and its six period folders, and the vehicle start file.
- `networks/frt_links.csv` written from file 3's type-1 lines (110 links, as bytes; `distance` renamed
  `distance (meters)`); TRA does not write it.
- Deleted: the whole-day `super_network_micro_virstop_75.csv` and `car_network.csv`, and `networks/nodes.csv`
  (only for `census_track`; TRA's nodes have no census tract). Kept: `area_parameters.csv`, the vehicle type, the
  two FleetPy constant configs (their `end_time` 86400 is before the last departures).
- Run outputs of the old data removed: 318 files in `final_network/`, `initial_network/`, `indiv_output/`,
  `output/` (the `.gitkeep` files kept).
- `mtsm_data/lemon_grove/MANIFEST.csv` rewritten (30 inputs, 16 before); `check_inputs.py` passed. Not run:
  `check_study_area.py` and the model (they need the ABM3 periods).

## Leftovers of the old data removed; `new_LG_data/` ignored locally; README fix (2026-11-26)

- User's decisions. FleetPy's staged copies of the old Lemon Grove inputs and results in `fleetpy/` (ignored by
  git) deleted: 66 files (`data/demand/lemon_grove_example_demand/`, `data/networks/lemon_grove_example_network/`,
  `data/fleetctrl/initial_vehicle_distribution/lemon_grove_example_network/`, `data/vehicles/lemon_grove_vehtype.csv`,
  `studies/example_study/results/`, the 12 `studies/example_study/scenarios/lemon_grove_*.csv`); FleetPy's own
  example files kept. The run recreates what it needs (staging, the demand folder at startup, the scenario file,
  FleetPy's results folder). Left from `main` on purpose: `area_parameters.csv`, the vehicle type and the two
  FleetPy constant configs (held decisions 4 and 6), and `main`'s reference in `docs/reference_results/`.
- `new_LG_data/` (never tracked) added to `.git/info/exclude` (this clone only; nothing committed); part of held
  decision 7.
- The FleetPy settings files a new area copies from Lemon Grove: kept as they are, taken up with I-41 (note there).
- `README.md`, "Add your own study area": the last paragraph no longer lists networks per time period as not
  supported (supported since 2026-11-24; `docs/study_area_inputs.md` already said so). Docs only; no run.

## ABM3 periods; trips outside the model's day; `pre_process/` removed; items closed (branch, 2026-11-26)

- User's decisions (the held decisions, 2026-11-26): demand: all trips for now, `demand_upscaling` later, a full run
  first to time it (held for the user's go-ahead); modes: all kept for now, new I-48; periods: ABM3's boundaries,
  the model starting at 5:00 and ending at 24:00; microtransit `AM;MD;PM`; virtual stops 75 only; area values
  unchanged (one FRT headway for all routes, base headway 20, base fare 2.5, `frt_operating_hours` 19 = 5:00-24:00);
  `new_LG_data/` kept, ignored locally; `pre_process/` removed; close what can be closed.
- `area_parameters.csv`: `time_periods` `EA;AM;MD;PM;EV`, `period_start_h` 5, `period_end_h` `6;9;15.5;19;24`,
  `peak_periods` `AM;PM` (unchanged); descriptions updated. Manifest rewritten.
- Trips outside the model's day (`period_start_h` to the last `period_end_h`, both included) are not modelled:
  `config.MODEL_DAY_START`, `MODEL_DAY_END`, `in_model_day`; `scenarios.py` leaves them out when it reads the demand
  file (the file is not changed) and prints how many; the synthetic request ids still start after every id of the
  file. `tools/check_study_area.py`: a note (new level) with the count; the reachability rule and the `end_time`
  warning skip them. On the new data: 318 of 42,698 trips (118 before 5:00, 200 after 24:00); the checker: 0
  errors, 0 warnings, 1 note. (`main`'s old demand lies within 5:00-24:00, so the rule would not change it.)
- `pre_process/` removed (4 files); `README.md` says the data is prepared in `TRA_input_data_prep` ("Data" paragraph,
  the TRA section) and lost the folder's layout row; the other mentions got "(removed on the branch 2026-11-26)"
  (code comments in `network_algorithms.py`, `synthetic_demand.py`, `update_initial_network.py`;
  `study_area_plan.md`, `entry_script_refactor_plan.md`); `study_area_inputs.md` names `TRA_input_data_prep` for the
  demand and describes the model's day (section 1, rule 4).
- Closed: I-14 (`pre_process/` removed), I-31 (no stop node of TRA's FRT network has two routes), I-33 (TRA's
  networks in use), I-39 (`crs.info` `EPSG:2230`). New: I-48 (modes). I-35: dated note.
- FleetPy's simulation window, set by the run for each FleetPy run (user's decisions: start at the first
  microtransit operating period, 6:00; end (a): one time step after the time step of the latest request in that
  run's demand file, at least the end of the last operating period, 19:00; the constant configs keep FleetPy's
  format and values, the scenario file overrides them). `fleetpy_runner.simulation_window`,
  `constant_config_value`; `create_config_files` / `scenario_config_file` take the window (columns `start_time`,
  `end_time`); `microtransit.run_fleetpy_and_update_networks` writes the scenario file again before each FleetPy
  run, prints the window and warns of requests before the start. FleetPy reads only `start_time <= rq_time <
  end_time` and finishes the assigned rides after `end_time` (`record_remaining_assignments`, always on). The
  checker's `end_time` warning removed (it checks `time_step` is a number instead). Tested without a run: main's
  reference demand (latest 70,228 s) gives (21600, 70260); an empty file (21600, 68400); a request at exactly
  68400 s gives 68460; FleetPy's merged config takes the scenario values. Docs: README step 3,
  `study_area_inputs.md` (section 8, rule 4), I-35 note.
- No run (the full run waits for the user's go-ahead).

## First full run on the new data, fleet size 7 (branch, 2026-11-26)

- `fleet_size` 7 on the branch (user's decision 2026-11-26; `main` keeps 2; commit `98a6c6b`). Full run with the new
  data, all trips of the model's day (42,380 of 42,698), transfer penalty on, seed 0: exit 0, 17:37:55-18:38:50
  (1:00:48), converged at iteration 7 (iterations 0-7, then the base case). About 7.5 min per iteration, of which
  FleetPy 0.5-1.2 min; `main`'s old data (3,742 trips, fleet 2) took 6.5-7.7 min in all. Not a reference (the
  branch's result-changing fixes come first).
- Results (base case FRT only | scenario FRT + microtransit): car users 35,596 | 35,223; transit users 6,784 |
  7,157 (walk only 6,396 | 6,203); microtransit trips - | 502; FRT trips 406 | 477; microtransit + FRT users - | 9;
  microtransit wait - | 386 s; microtransit VMT - | 763 (vehicle use 51.8 %, empty 45.9 %); mode switches - | 625;
  subsidy 1,337.02 | 9,924.85; logsum - | 7,142.75. FleetPy: iteration 0 824 requests, 90 % offered; then about
  500, all served. FleetPy's window: start 21600 s; end 68580 s (iteration 0), 68640 s (iterations 1-7).
- "MICRO USER OUTSIDE THE OPERATING PERIODS DETECTED" 24 times (iterations 5-7, 3-4 per iteration): microtransit
  legs of PM travelers whose request time is after 19:00 (last FleetPy file: 4 requests, 68,465-68,586 s).
  FleetPy simulates them (the window); MTSM's kept-leg wait (`iteration.py`, `M_wait_kept`) takes EV's average
  wait (269 s, the average of those 4 requests in the last iteration) instead of PM's (365 s). User's decision
  2026-11-26: leave it until I-46 (dated note there).
- Copy kept for the `demand_upscaling` comparison (user's request 2026-11-26): the run's outputs in the reference
  layout, with the run log, in `mtsm_data/lemon_grove/output/full_demand_fsize7_2026-11-26/` (36 files, ignored by
  `mtsm_data/*/output/*`, so local only). To compare with a 25 % sample run with `demand_upscaling`, then delete.

## `demand_upscaling` on 10 % and 25 % samples against the full run (branch, 2026-11-27)

- Sample files (the user's, 2026-11-27): `demand/demand_10pct.csv` (4,270 rows) and `demand/demand_25pct.csv`
  (10,674 rows): every row byte-identical to a row of `demand/demand.csv`, unique ids, the 10 % inside the 25 %;
  in the model's day 4,240 and 10,603 (x 10 = 42,400, x 4 = 42,412; full 42,380); period, mode, car-availability
  and purpose shares within about 0.5 points of the full file. `check_study_area.py` with each: 0 errors, 0
  warnings, 1 note. Not in the area manifest (`check_inputs.py` lists only `demand/demand.csv` as file 2).
- Runs: copies of the model file with `demand_upscaling` True, `demand_sample_share` 0.1 / 0.25,
  `sample_demand_file` the sample (`--config`; the frozen file unchanged), otherwise as the full run of
  2026-11-26 (fleet 7, seed 0). Run times: full 1:00:48 (iterations 0-7), 25 % 17:30 (0-7), 10 % 8:25 (0-6); about
  7.6, 2.2 and 1.2 min per iteration. FleetPy's last iteration: full 502 requests; 25 % 115 + 345 synthetic = 460;
  10 % 50 + 450 = 500 (9 rejected in MD). Outputs copied to `mtsm_data/lemon_grove/output/sample_10pct_2026-11-27/`
  and `sample_25pct_2026-11-27/` (local only, like the full run's copy).
- Scenario against the full run (10 % | 25 %): car users +0.2 | +0.2 %; transit users -0.9 | -0.6 %; microtransit
  trips -0.4 | -8.4 %; FRT trips +19.5 | -2.7 %; `tot_sub` -5.5 | -0.3 %; logsum increase -7.5 | +8.0 %; mode
  switches -15.2 | -15.5 %; microtransit wait +15.8 | -5.4 %; M_PMT -0.9 | -1.9 %; **M_VMT -29.7 | -20.4 %**,
  utilisation 38.6 | 43.8 % (full 51.8), occupancy 0.83 | 0.73 (full 0.57); car VMT -0.5 | -0.0 %. Base case: car
  and transit users within 0.5 %, FRT trips +10.8 | +8.4 % (about 400 riders, so sampling noise).
- Found: (1) a traveler's random draw differs between a sample run and the full run (one random stream drawn in
  the order of the travelers; 0 of 4,240 and 0 of 10,603 draws equal), so individual choices are not comparable
  (81 % same car/transit choice), only totals. (2) The fleet's miles are underestimated and its occupancy
  overestimated: a synthetic request is a copy of a sample request within +-15 min and 400 m (I-45), so each
  sample request becomes a cluster of 1/share near-identical requests that FleetPy pools; more so for 10 %. (3)
  Mode switches are 15 % low in both, more than the sampling-only estimate (the full run's rows of the sample's
  travelers x 1/share: -8.8 | -3.4 %); not explained yet.
- Script and tables: session scratchpad (`compare_upscaling.py`, `upscaling_comparison.md`). No decision yet.
- Full report (2026-11-27, user's request): `docs/LG_demand_upscaling_test.md` (sample files, settings, run
  times, FleetPy's requests, every evaluation value of both columns, sampling alone, findings, options).
- 2026-11-27 (user's decision): the 25 % run's copy is kept as a backup (`output/sample_25pct_2026-11-27/`, checked
  identical to the run's outputs; its model file `mtsm_config_sample_25pct.csv` added, 37 files).

## I-46 and I-47 fixed; tested on the 10 % sample without upscaling (branch, 2026-11-27)

- User's decisions (2026-11-27, the recommendations): a leg's FleetPy request starts at the boarding stop at the
  rider's arrival there; a kept leg's wait is that of the traveler's departure period; FRT legs the same; MTSM's
  FleetPy demand file sorted by `rq_time` also when `demand_upscaling` is off.
- Code: `trip_legs.split_time_path` (origin and request time; a ride without a boarding link before it stops the
  run), `iteration.py` (kept-leg wait period), `fleetpy_runner.sort_demand_file`, `microtransit.py` (sorts when
  upscaling is off). Unit check of `split_time_path` on three made-up paths (walk + microtransit; origin at the
  stop; FRT then microtransit): origins the boarding stops, times the arrivals there.
- Test runs (user's request: the 10 % sample as the whole demand, upscaling off): `demand/demand.csv` replaced by
  `demand/demand_10pct.csv` for the two runs (the run then warns that `demand.csv` differs from its manifest) and
  restored with `git checkout`; `check_inputs.py` afterwards: all inputs match. Before (code of `8d00449`) 4:52,
  after 4:51; outputs copied to `mtsm_data/lemon_grove/output/i46_before_10pct_2026-11-27/` and
  `i46_after_10pct_2026-11-27/` (local only).
- Results: MTSM's choices identical; the 82 requests of FleetPy's last file all start at a boarding stop (57
  before), 206 s earlier on average (181-330 s), file in time order (2 rows stepped back before), no direct ride
  under 30 s (2 before); microtransit VMT +6.3 % (128.9 -> 137.1 mi), wait 211.9 -> 217.3 s, `tot_sub` +4.4 $,
  logsum increase -3.7. Details in I-46 and I-47 (`docs/open_issues.md`). The sort itself was tested on the
  before run's file (4 rows moved). Not a reference: the branch's reference comes after the other items.

## I-35: the 1.4 and the detour ratio examined; kept open (branch, 2026-11-27)

- User: the 1.4 of the microtransit links means microtransit is slower than a car, beyond the detour; keep I-35
  open with notes. Found: the detour ratio is FleetPy's offered drive time over the direct-route time per period
  (the 30-s boarding stop and planned sharing detours); on the 10 % sample (I-46's after run) FleetPy's rides are
  1.20 x direct, MTSM's recorded in-vehicle times 1.42 x, the choice model's from iteration 1 about 1.65 x;
  FleetPy's vehicles drive at car speed, so the fleet is simulated 1.4 x faster than the travelers ride. Options
  (a) keep and document, (b) FleetPy's vehicles 1.4 x slower too; to decide. Notes in `open_issues.md`, I-35. No
  code change, no run.

## I-44: fare rules kept on the branch (2026-11-27)

- User's decisions: every FRT boarding pays the full fare except the first FRT boarding after a microtransit ride
  (transfer discount), i.e. the rules as they are; the free route change at a shared stop node does not arise on
  TRA's network (point 2 not applicable on the branch); short microtransit rides accepted. No code change, no run.
  Counts (full run of 2026-11-26 and the 10 % sample after the I-46 fix) in `open_issues.md`, I-44; FleetPy's
  direct rides under 30 s went from 28 of 500 (full run, before I-46) to 0 (10 % sample, after). I-44 closes when
  the branch's reference run confirms the short rides.

## I-36 closed: TRA's initial vehicle positions kept (branch, 2026-11-27)

- Checked in a read-only clone of `TRA_input_data_prep` (latest commit `b68886b`, 2026-11-23): `imbalanced.csv` is
  written by `build_period_travel_times.initial_vehicle_nodes`, 5 start nodes, the pickup node nearest each of 5
  k-means centres (unweighted, seed 42) of the pickup nodes inside the zones; the user's choice of 2026-11-23 (its
  `CLAUDE.md`). The file in `new_LG_data/` was written a minute before `b68886b`. FleetPy draws each vehicle's
  start node from it (seeded with `random_seed`); 7 vehicles on the 10 % sample started at 3 of the 5 nodes.
- User's decision: keep TRA's rule; I-36 closed (`open_issues.md`). No code or data change, no run.

## Items from the upscaling test opened: I-49, I-50, I-51 (2026-11-27)

- User's request: the findings of `docs/LG_demand_upscaling_test.md` as open items. I-49 (Medium, decision
  needed): the synthetic requests cluster, fleet miles too low and occupancy too high in sample runs; with it the
  open choice of the optimizer's demand (25 % sample or full). I-50 (Low, to look into): mode switches 15 % low in
  sample runs. I-51 (Medium, decision needed): one random stream, so a traveler's draw depends on the other
  travelers; option: a draw fixed by traveler id (result-changing, with the branch's reference). The report
  points to them. No code change, no run.

## I-49: synthetic requests no longer cluster; FleetPy repositioning fix I-52 (branch, 2026-11-27)

- User's decision (b): a copy takes the time of a sample request of the same period (+-15 min) and stops within
  800 m (`synthetic_stop_radius_m` 400 -> 800). Only runs with `demand_upscaling` on change. Measured before:
  88.7 % of the 25 % run's FleetPy requests had a near twin against 6.8 % with all travelers; offline 5.9 % with
  the new rule.
- 25 % re-run (0:17:55): near twins 7.5 %; against the full run fleet VMT +2.8 % (was -20.4 %), utilisation
  +4.0 % (was -15.4 %), occupancy +7.6 % (was +29.5 %), wait +12.6 % (was -5.4 %), `tot_sub` +1.5 %. The I-46
  fix is in this run but not in the full run, so a full run of the same code is needed to close I-49.
- The first try stopped in FleetPy's repositioning: Gurobi's old `addConstr` form (I-52, closed): four calls
  rewritten in `AlonsoMoraRepositioning.py`. Report: `docs/LG_demand_upscaling_test.md`, section 8a.
- `mtsm_data/MANIFEST.csv` rewritten (`check_inputs.py --write lemon_grove`; the area manifest unchanged), then
  `check_inputs.py` passed.

## I-51 closed: one random stream kept (branch, 2026-11-27)

- User's decision (a): the mode choice keeps one random stream (`random.random()` per traveler and iteration,
  seeded once with `random_seed`). Consequences in `open_issues.md`, I-51. No code change, no run. Next: a full
  run with the current code, to compare with I-49's 25 % run of the same code.

## Full run with the current code: I-49's 25 % run checked (branch, 2026-11-27)

- Full demand, `demand_upscaling` off, current code (1:00:04; copy `output/full_demand_current_2026-11-27/`).
  The 25 % run of I-49 against it: microtransit VMT -3.1 %, utilisation -2.6 %, occupancy +4.1 %, wait +8.6 %,
  rejection rate 1.3 against 1.4 %, `tot_sub` +0.8 %, mode switches -15.5 % (I-50). Against the full run of
  2026-11-26 (the I-46/I-47 fix alone): VMT +6.2 %, wait +3.7 %, rejection 0 -> 1.4 %, `tot_sub` +0.7 %.
  Details in `docs/LG_demand_upscaling_test.md`, section 8b, and `open_issues.md`, I-49.

## I-49 closed (branch, 2026-11-27)

- User's decision: close I-49 (the new copy rule kept; checked against the full run of the same code). Still open:
  I-50 (mode switches low in sample runs) and the optimizer's demand (25 % sample or full; the user decides later).

## I-35: the 1.4 becomes `initial_detour_factor`; networks at car time (branch, 2026-12-04)

- User's decision: the 1.4 is the detour ratio's starting value. Iteration 0: car time x `initial_detour_factor`
  (1.4, model file); from iteration 1: car time x FleetPy's detour ratio of the period (or the factor when the
  period has no served request). FleetPy's edges stay at car time.
- One-off data fix: the five period networks' microtransit links (car time x 1.4 built in) set to the car time
  of `car_network_<P>.csv`; manifests rewritten. `check_study_area.py` now stops on a network whose type-4
  times are not the car time.
- 10 % check run (`output/i35_10pct_2026-12-04/`): final networks car time x 1.15-1.20 (was x 1.61-1.69);
  choices, fleet values and subsidy unchanged (7 probabilities moved beyond the 0.05 threshold, the draws kept
  the modes); logsum increase +24.9 %. Details in `open_issues.md`, I-35.

## I-53: the `micro_only` branch runs (branch, 2026-12-05)

- User's request: make `micro_only` usable (not to be used now). Its network is derived by the run from file 3
  without the FRT links, per period (TRA's `micro_only` files are exactly that, with the old x 1.4; not moved
  in). The `micro_only` code reads the traveler's period; two result-writing faults fixed (division by the FRT
  vehicle miles; FRT ridership files written under the `micro` names).
- Tests: a `micro_only` run on the 10 % sample without its travelers without a car runs through (copy
  `output/micro_only_test_2026-12-05/`); the normal 10 % run is unchanged (31 files identical to
  `i35_10pct_2026-12-04`). Open: travelers without a car still stop a `micro_only` run (decision needed, I-53).

## I-53 closed: `micro_only` with walking outside the operating periods (branch, 2026-12-05)

- User's decision (a2): in `micro_only` the non-car option outside the operating periods and in the base case is
  walking (a walk-only network from file 4's walk links); the `micro_only` cases of the cost and choice code are
  gone, and travelers without a car no longer stop the run.
- 10 % sample with all travelers (`output/micro_only_a2_2026-12-05/`): 3,531 car, 93 microtransit, 616 walk; the
  travelers without a car walk outside the operating periods. The normal `micro` run is unchanged
  (`output/i53_a2_micro_10pct_2026-12-05/` = `i35_10pct_2026-12-04`).

## Startup check of `microtransit_running_scenarios` (branch, 2026-12-05)

- User's request: the run stops at startup unless `microtransit_running_scenarios` is `micro`, `micro_only` or
  both, each once (`config.py`); for `non_micro` the message says it is the base case, which a `micro` run computes
  itself. Until then another value stopped the run in the path search without a clear message. Tested with
  config copies: `non_micro`, `bogus`, `micro;micro` stop; `micro;micro_only` and `micro` are accepted.

## I-54: `frt_only`, FRT alone as a scenario (branch, 2026-12-05)

- User's request, my recommendations taken: `microtransit_running_scenarios` `frt_only` (on its own) runs car
  against walk + FRT at `frt_headway` and `transit_fare`, without microtransit and FleetPy, one iteration, with
  the base case beside it; the optimizer unchanged.
- Tests on the 10 % sample: at the base design the scenario column equals the base column (69 of 72 lines; the
  others: label, `cnvrg`, and an old difference in `F_mode_share`'s definition); at headway 10 and fare 3.62 FRT
  trips 45 -> 76, subsidy 2,240 -> 4,429 $; the `micro` run unchanged. Details in `open_issues.md`, I-54.

## I-55: the base column's FRT mode share counts travelers (branch, 2026-12-05)

- User's decision: fix now on the branch. The base column's `F_mode_share` was FRT rides / travelers, the
  scenario column's FRT users / travelers; now both the latter. 10 % `micro` run: only that value changes
  (1.061 % -> 1.014 %); `frt_only` at the base design now equals the base column except the label and `cnvrg`.

## `frt_only` on the full demand (branch, 2026-12-05)

- At the base design (headway 20, fare 2.5): 0:06:28; 42,380 travelers: 35,596 car, 388 FRT, 6,396 walk;
  `tot_sub` 1,337.02 $. Scenario = base column (except the label and `cnvrg`); the base column = the full `micro`
  run's of 2026-11-27 except `F_mode_share` (I-55). Copy `output/frt_only_base_full_2026-12-05/`; I-54.

## `frt_only` at the base design reuses the base case's path (branch, 2026-12-05)

- User's request: no second, identical search per traveler when the `frt_only` scenario has the base case's
  network and fare (`paths.same_search`, `paths.micro_from_frt`). Full demand 0:06:28 -> 0:03:48, results
  identical; 10 % identical; `micro` unchanged. I-54.

## Path reuse outside the operating periods (branch, 2026-12-06)

- Measured first (user's question: reuse the car and base FRT paths across optimizer candidates): on a 25 % candidate
  (`demand_upscaling` on, model file's design, 10,603 travelers, 8 iterations, 19:37) the car searches take 15.0 s and
  the base walk + FRT searches 40.4 s (4.7 %); the microtransit searches 761 s (65 %), FleetPy and the rest ~360 s.
  Reuse across candidates not built (small gain; the user decides later).
- Built (user's request): a `micro` or `micro_only` traveler outside the operating periods is searched on a network
  that does not change between iterations (`paths.off_period_micro_network`: the FRT-only network at the scenario's
  headway, or the walk-only network), so the path of the scenario's first iteration is kept
  (`fixed_off_period_paths`, `model.run_scenario`) and reused (`iteration.run_iteration`); the network is checked for
  microtransit waiting links as the base FRT network. `frt_only` unchanged. Not done: reusing the base FRT path for
  these travelers in iteration 0 at the base design (user: leave it out).
- Tests: 10 % `micro`, `micro_only` and `frt_only` (base design) identical to `reuse_micro_10pct_2026-12-05`,
  `micro_only_a2_2026-12-05` and `reuse_frt_only_base_10pct_2026-12-05`; the 25 % candidate identical to the run
  before (`output/timing_25pct_before_2026-12-06/` vs `timing_25pct_after_2026-12-06/`). There the searches of
  iterations 1-7 fall from 10,603 to 9,665 per iteration, 675 s -> 612 s (-63 s); the run 19:37 -> 18:12.

## Compiled transit search with Numba (branch, 2026-12-07)

- Prototypes first (2026-12-06, user's request), outside the repo: (1) the transit search compiled with Numba, run
  beside the current one in a whole 25 % candidate: 0 differences in 88,861 searches (values, float bits, types,
  trajectories), 723.6 s -> 54.0 s (13.4x); (2) the current search in worker processes, one iteration's 9,665
  searches: 75.8 s -> 20.9 / 14.7 / 13.2 s with 4 / 8 / 11 workers, 0 differences. Numba chosen (larger gain, no
  process management); workers on top of it would save under a minute per candidate.
- Found on the way: from iteration 1 the rejection penalty is an np.float64, so the current search returns np.float64
  costs from the first microtransit waiting link of a path on (values the same); the compiled version reproduces it.
- User's decisions: a switch `numba_path_search` in the model file (True), so that a fare-rule change can be made in
  the Python reference alone with the switch False; a run with the switch True stops while either version differs
  from the fingerprint recorded by the check tool, or without Numba.
- Environment: `numba==0.61.2` and `llvmlite==0.44.0` installed with `pip install --no-deps` into `fleetpy` (before:
  the optimizer's 31 imports, NumPy/SciPy/torch linear algebra and the model checked with them, both import orders;
  `pip check` clean; the only package mentioning Numba is pandas, an optional extra); `env/` rewritten by
  `tools/export_env.py --write` (+2 lines in the pip lock and the yml).
- Code: `mtsm_model/helpers/transit_search_nb.py` (network arrays kept on the graph, the compiled search, a wrapper
  with the reference's arguments, return types and errors, the fingerprint gate); `network_algorithms.transit_search()`
  chooses the search once (called at the start of `model.run_model`, printed); `numba_path_search` in
  `mtsm_global_parameters.py`, `config.py` and the model file (manifest rewritten); `tools/check_transit_search.py`
  (36 networks incl. the last runs' FleetPy-updated ones, 62 travelers each incl. destination = origin and an
  unreachable one, fare settings in turn incl. the optimizer's ranges, both penalty types, iterations 0 and 1,
  transfer penalty on and off: 4,464 searches, no differences; fingerprint in
  `mtsm_model/helpers/transit_search_nb_checked.csv`); README "Transit path search".
- Gate tests (files restored byte for byte): an edited reference, a missing record and a missing Numba each stop a run
  with True; with False an edited reference runs (the reference); a wrong compiled version makes the tool fail and
  record nothing, and stops a run with True.
- Runs, each identical to the run before (every compared file): 10 % `micro` with True (1:23, before 4:50) and with
  False (4:50) vs `offp_micro_10pct_2026-12-06`; 10 % `micro_only` (1:13) and `frt_only` at the base design (0:16)
  vs their `offp_` runs; the 25 % candidate vs `timing_25pct_after_2026-12-06`: **18:12 -> 6:38**, transit searches
  738 s -> 50 s (copies `output/nb_*_2026-12-07/`, `nbfalse_micro_10pct_2026-12-07/`).

## Mode choice calibration (branch `modechoice-model-calibration`, 2026-12-14/15)

- Branch `modechoice-model-calibration` made from `TRA_resubmission` at `a53c1e6` (2026-12-14, pushed).
- `mode_choice_calibrator.py` (new, at the root): the beta draws of TRA_input_data_prep's `build_abm3_demand_files.py`
  (commit `2d55aea`: `BETAS`, `INCOME_FLOOR`, the draws of `build_area`) as `draw_betas`; Lemon Grove's mean income
  hard-coded (64,785.74778834293, the mean income per worker of the 42,698 trips of `demand.csv`). Check: replaying
  the build's draws (seed 42; 43,225 trips before the node draws; trip_id order from the trace file) gives all 11 beta
  columns of `demand.csv` bit for bit.
- Observed mode shares hard-coded from `demand_25pct.csv`'s `trip_mode` (user's grouping): car = DRIVEALONE + SHARED2
  + SHARED3 (7,465), FRT = WALK_LOC + WALK_PRM (35), walk only = WALK (3,032), other modes left out: car 0.7088, FRT
  0.0033, walk only 0.2879 of 10,532. The full `demand.csv` gives 0.7057 / 0.0031 / 0.2913 of 42,126 (also KNR_PRM 6
  and PNR_PRM 2 left out); kept the 25 % values (user: close enough; the same travelers as simulated).
- `demand_25pct.csv`: the 142 trips of the other modes removed (TAXI 59, BIKE 58, TNC_SINGLE 18, EBIKE 6, SCH_BUS 1);
  10,532 rows left, each byte-identical to its row of `demand.csv`. 52 rows of `demand_10pct.csv` are no longer in
  the 25 % file (10 % file unchanged). The earlier 25 % sample runs (`docs/LG_demand_upscaling_test.md`) used the
  10,674-row file.
- User's decisions for the calibration: (1) each candidate runs `frt_only` at the base design (20 min, $2.50);
  (2) calibrated: the means of `bt_t_0`, `bt_c_ivt`, `bt_t_wk`, `bt_f_wt`, `bt_f_ivt`, `bt_f_trfer`; not: `bt_c_0`
  (stays 0; only `bt_t_0 - bt_c_0` matters), `bt_c_gas` (its 0.5 multiplier; `bt_t_fr = bt_c_gas`), `bt_m_wt`,
  `bt_m_ivt` (no effect without microtransit); SDs and floors unchanged; (3) bounds `bt_t_0` 0-5, `bt_c_ivt`,
  `bt_f_ivt`, `bt_f_wt` 0.05-0.3, `bt_t_wk` 0.05-0.5, `bt_f_trfer` 0.1-3 ("fine for now"); (4) simulated shares from
  the evaluation file (`car_mode_share (%)`, `F_mode_share (%)`, `W_mode_share (%)`, column `FRT_and_micro`; the
  realized choices); (5) objective sum |sim - obs| / obs; (6) the hard-coded shares; (7) 20 Sobol + 80 GP candidates
  for now; the trace file stays untracked in `new_LG_data/` (a tracked order file was offered, not taken).
- How a candidate runs: its betas drawn with the same random numbers (normal(mean, sd) = mean + sd x z), written into
  a copy of `demand_25pct.csv` (`mtsm_data/lemon_grove/output/mode_choice_calibration_demand.csv`), run through
  `demand_upscaling` / `sample_demand_file` (share 0.25: the counts x 4 exactly, shares unchanged) with a copy of the
  model file; no change to the model's code or inputs. GP: Ax 0.4.3 `BOTORCH_MODULAR` with
  `qLogNoisyExpectedImprovement`, noise inferred. `.gitignore`: `mtsm_data/mode_choice_calibration_output/`.
- Tests: (a) at the current means the candidate's demand file is byte-identical to `demand_25pct.csv`; (b) one run at
  the current means, 31 s: car 0.8463, FRT 0.0090, walk only 0.1447 (10,462 of 10,532 travelers in the model's day),
  objective 2.414; (c) 3 Sobol + 3 GP candidates on provisional bounds (0.2x-5x the current means), 30 s each, best
  0.180 (car 0.7133, FRT 0.0028, walk 0.2839) with `bt_c_ivt` at its bound 1.0 (about $120/h), which led to the
  bounds in (3). Suggested afterwards: run the best means once on the full demand and compare with the full file's
  shares.
- First calibration (2026-12-15, 20 Sobol + 80 GP candidates, 48.5 min, 29-30 s each; results in
  `mtsm_data/mode_choice_calibration_output/calibration_lemon_grove/`, not tracked): best Sobol 0.948, best GP **0.022**
  (trial 93): `bt_t_0` 0.0, `bt_c_ivt` 0.135, `bt_t_wk` 0.165, `bt_f_wt` 0.190, `bt_f_ivt` 0.198, `bt_f_trfer` 0.1;
  car 0.7105, FRT 0.00335, walk only 0.2862 (observed 0.7088 / 0.0033 / 0.2879). The 17 candidates under 0.1 all have
  `bt_t_0` = 0 (its lower bound) and `bt_f_trfer` at 0.1 or 3.0 (either bound); `bt_t_wk` 0.151-0.176, `bt_f_wt`
  0.175-0.195, `bt_c_ivt` 0.093-0.178, `bt_f_ivt` 0.149-0.300.
- User's decisions for a second calibration (2026-12-15; the first one's results kept): allow a negative `bt_t_0`;
  keep calibrating `bt_f_trfer`; the full-demand check held for now; 100 Sobol + 300 GP candidates. Done: `bt_t_0`
  bounds -5 to 5 (my choice, the upper bound mirrored); the candidates' `bt_t_0` draws without the floor 0
  (`CANDIDATE_FLOORS`; at the current means no draw is below 0, so test (a) still holds); `tools/check_study_area.py`
  no longer stops on a negative `bt_c_0` or `bt_t_0` (the start cost of every path of its search; the searches need
  link costs >= 0, which is still checked). Results in
  `mtsm_data/mode_choice_calibration_output/calibration_lemon_grove_run2/`.
- Second calibration (2026-12-15, 06:08-12:05, 400 candidates, about 29 s per run plus the GP fit): best Sobol
  0.285, best GP **0.016** (trial 164, no better one in the last 236): `bt_t_0` -0.754, `bt_c_ivt` 0.141, `bt_t_wk`
  0.249, `bt_f_wt` 0.281, `bt_f_ivt` 0.177, `bt_f_trfer` 0.1; car 0.7087, FRT 0.00325, walk only 0.2881 (observed
  0.7088 / 0.0033 / 0.2879). 91 candidates under 0.1, 32 under 0.05, in two groups: 24 with `bt_t_0` -1.10 to -0.10,
  `bt_t_wk` 0.18-0.29, `bt_f_wt` 0.27-0.29; 8 with `bt_t_0` 0.83-0.97, `bt_t_wk` at its lower bound 0.05, `bt_f_wt`
  0.10-0.13 (best 0.026). Across both, `bt_c_ivt` 0.12-0.20; `bt_f_ivt` and `bt_f_trfer` span their bounds. Three
  shares (two free) do not pin down six means: the constant trades off against walking and FRT waiting.
- Sensitivity at run 2's best (2026-12-16, one mean at a time, the other five at trial 164; results in
  `mtsm_data/mode_choice_calibration_output/sensitivity_run2_trial164/`, not tracked): trial 164 again gives the same
  shares (objective 0.016). `bt_f_ivt` 0.05 / 0.10 / 0.15 / 0.177 / 0.20 / 0.25 / 0.30: FRT trips (of 10,462) 47 / 44 /
  37 / 34 / 33 / 30 / 28, car 7,405-7,418, walk only 3,010-3,016; objective 0.363 / 0.276 / 0.072 / 0.016 / 0.045 /
  0.132 / 0.191 (one FRT trip is about 0.03 of the objective). `bt_f_trfer` 0.1 to 3.0 (0.5 steps): no change at all
  (shares identical to the last digit; `enable_num_transfer_penalty` is True), so no traveler's choice depends on it.
- `demand_25pct.csv` revised (2026-12-16, user's decision: trial 164's means, `bt_f_trfer` 0.5 since it has no effect
  there): its betas drawn again at `bt_t_0` -0.754, `bt_c_ivt` 0.141, `bt_t_wk` 0.249, `bt_f_wt` 0.281, `bt_f_ivt`
  0.177, `bt_f_trfer` 0.5 (the other means, the SDs and the cost beta unchanged; `bt_t_0` without the floor, so it is
  negative for every trip: -0.91 to -0.60), with the same random numbers; every other field unchanged. Its shares are
  the sensitivity run with `bt_f_trfer` 0.5: car 7,414, FRT 34, walk only 3,014 of 10,462 (objective 0.016). The
  calibrator's `SAMPLE_FILE_MEANS` holds these means; `--check-betas` compares at them (byte-identical). Not revised:
  `demand.csv` and `demand_10pct.csv` (still the old means).
- `demand.csv` and `demand_10pct.csv` revised the same way (2026-12-16, user's request): betas at `SAMPLE_FILE_MEANS`,
  every other field unchanged; every row of the 10 % and 25 % files is identical to its row of the new `demand.csv`.
  `tools/check_inputs.py --write lemon_grove`: only `demand.csv`'s entry changed. `tools/check_study_area.py`: 0 errors.
  Every full run from now on uses the calibrated betas (the reference results are of the old ones).
- Car availability in the calibration (checked 2026-12-16): 263 of the 10,462 travelers modelled have
  `auto_available` False (model log); they get no car path (`iteration.py`) and transit with probability 1
  (`choice.choice_probabilities`). In the last sensitivity run all 263 have mode T and probability [0, 1] in
  `individual_results_frt_only_...` and `individual_results_non_micro_...`.
- Check run on the revised `demand_25pct.csv` itself (2026-12-16; `frt_only` at the base design, `demand_upscaling`
  0.25; model file, log and a copy of the evaluation file in
  `mtsm_data/mode_choice_calibration_output/check_25pct_calibrated/`): car 0.70866, FRT 0.00325, walk only 0.28809
  (7,414 / 34 / 3,014 of 10,462), objective 0.016, the same to the last digit as the sensitivity run with these means.

## Calibrated demand files from `modechoice-model-calibration` (2026-12-16)

- The mode choice was calibrated on the branch `modechoice-model-calibration` (its `docs/progress.md`, section "Mode
  choice calibration"; `mode_choice_calibrator.py` there). On the user's request its three Lemon Grove demand files
  were brought here unchanged: `demand.csv`, `demand_25pct.csv`, `demand_10pct.csv`, with the betas drawn again at
  the calibrated means (trial 164 of the second calibration, `bt_f_trfer` 0.5): `bt_t_0` -0.754, `bt_c_ivt` 0.141,
  `bt_t_wk` 0.249, `bt_f_wt` 0.281, `bt_f_ivt` 0.177, `bt_f_trfer` 0.5 (other means, SDs, the cost beta and every
  other field as before; `bt_t_0` without its floor 0, so negative for every trip). `demand_25pct.csv` also lost the
  142 trips outside car, FRT and walk only (10,532 rows; 10,674 before).
- Also brought over: `tools/check_study_area.py` and the rule in `docs/study_area_inputs.md` (the constants `bt_c_0`
  and `bt_t_0` may be negative; without this the run stops at startup). `tools/check_inputs.py --write lemon_grove`:
  only `demand.csv`'s entry changed (the manifest equals the calibration branch's).
- Check run here (`frt_only` at the base design, `demand_upscaling` 0.25 on `demand_25pct.csv`): car 0.70866, FRT
  0.00325, walk only 0.28809 (observed 0.7088 / 0.0033 / 0.2879; 263 travelers without a car); the evaluation file is
  byte-identical to the calibration branch's check run. Every full run here now uses the calibrated betas; the
  reference results are of the old ones.
- Merged (2026-12-17, user's request): `modechoice-model-calibration` into `TRA_resubmission`, which brings
  `mode_choice_calibrator.py`, its README section and the section above, "Mode choice calibration". The files
  brought over on 2026-12-16 were already equal on both branches. The calibrator is still Lemon Grove only (its
  constants: observed shares, mean income, trips before the node draws, the trace file); to be made per area
  for Downtown San Diego. The branch stays on origin as a record; no more work there.

## Optimizer on the HPC: results backed up from `$TMPDIR` (2026-12-16)

- User's request: run `Bayesian_optimization_script.py` on UCI's HPC with the `$TMPDIR` mechanism of another project
  (its `calibration_script_final_sc_3_with_CV_no_tt_obj_tmpdir.py` and `calibration_HPC_sc_3_no_tt_obj_tmpdir.sub`,
  placed at the root for reference only, to be deleted afterwards). There the job script copies the project into
  the node's `$TMPDIR`, runs there, restores earlier checkpoints first and copies the results back on exit; the
  script rsyncs its output folder to a permanent folder (`FLEETPY_CALIBRATION_PERSIST_DIR`) after every trial.
- Done in the optimizer: `MTSM_BO_PERSIST_DIR` (absolute path); when set, `sync_results_to_persistent_storage()`
  rsyncs `BO_results_<area>/` there at the start (fails at once if it cannot be written), after every candidate
  (after its row in `per_call_results.csv`) and at the end; the run stops at startup if the folder already has files
  (as for the results folder), if the path is not absolute or if `rsync` is missing. Unset (a PC): nothing copied.
  No path changes: `mtsm_paths` takes every path from the code's folder, so the copy in `$TMPDIR` runs as it is.
  Model runs: `sys.executable`, so the env the job activates (the env on the HPC: later).
- Tested here: a relative path and the missing `rsync` (this PC has none) stop the run before anything is written.
  The rsync itself is not tested yet (first on the HPC). Not done: resuming after a killed job (the reference
  restores Ax checkpoints; this optimizer has none and refuses a results folder with files); the `.sub` file.
- User's decision (2026-12-16): the optimization runs on the 25 % demand. So no resume: 170 Sobol + 390 BO candidates at
  about 10 min each (9 min 40 s for the frozen design here) take about 4 days, within the job's 12 days; a killed job's
  finished candidates are on the permanent folder. Base file for it: `mtsm_data/input_parameter/
  bo_base_config_lemon_grove_25pct.csv`, the frozen model file with `demand_upscaling` True, `demand_sample_share`
  0.25, `sample_demand_file` `demand/demand_25pct.csv` (byte-identical to the model file of the 25 % `micro` run
  of 2026-12-16); run as `python Bayesian_optimization_script.py --config mtsm_data/input_parameter/
  bo_base_config_lemon_grove_25pct.csv`. The frozen file is unchanged.
- The env for the HPC (2026-12-16, user's request: a .yml in the repository, env name `TRA_fare_paper`):
  `env/TRA_fare_paper.yml`, written from the `fleetpy` lock files (same versions; conda-forge; no Windows-only
  packages; torch `2.9.0+cpu`). The first try with any MKL `libblas` build did not solve (the newest needs MKL 2026);
  pinned to build 35 as on the PC. Checked: conda solves it for linux-64, pip resolves the 103 pip packages to the
  locked versions. Steps, Gurobi and the test run: `env/README.md`, "On the HPC".
- Worst case of the subsidy objective (2026-12-16, 25 % demand, `micro`): fleet 7, headway 10, transit fare $1, $0.50/mile,
  start fare 0, peak factor 1, `micro2fixed_factor` 0: subsidy objective -13,587 (frozen design: -7,021), logsum
  +12,181; microtransit revenue $1,045, 1,808 microtransit trips, rejection rate 50 %; 37.6 min (frozen design: 9 min
  40 s; Gurobi repositioning with the rejections). Recommended `ref_point` [-15000, 0] (not yet changed). Candidates
  take 10 to 38 min, so 560 may not fit into one 12-day job: hence resume.
- Resume and the hypervolume file (2026-12-16, user's request). `--resume`: continues the run in the results folder (a
  new run if it is empty; without the flag a folder with files still stops the run). The Sobol points are now seeded
  (`SOBOL_SEED` 42; until then unseeded); the resumed run makes them again and takes the results of those run so far
  from `per_call_results.csv` through `objective_cache` (matched on the float32 values: `send_instruction` turns a
  candidate into a float32 tensor, so the model ran with and the file holds float32 values). The exact BO candidates
  are written per iteration to `bo_candidates.csv` and added back as trials (a candidate run after the last line
  there: from its float32 values). Labels (`training_itr_N`, `optimization_itr_N`) and `config_call_NNNN` continue;
  the log is appended. `run_settings.json`: `n_samples`, batch size, seed, `ref_point`, search space must be the same
  (`N_BATCH` may change); the base file must equal `base_config.csv`; `BATCH_SIZE` 1 only. `hypervolume.csv`: per BO
  iteration the iteration, the candidates evaluated, the hypervolume and the time (until then printed only); synced
  after every line. Tested with a copy of the script with a synthetic model (4 Sobol, 3-4 BO iterations): killed in
  the Sobol stage, killed in the BO stage, killed between a candidate's row and its hypervolume line, extended
  `N_BATCH`: every candidate run once, the resumed hypervolumes equal the earlier ones, the final files hold all
  candidates; a changed `n_samples` and a folder without `--resume` stop the run. Not tested with the real model.
- HPC set up (2026-12-16/17, by the user, steps from here): clone of `TRA_resubmission` in
  `/dfs6b/pub/rituns/TRA_fare_paper/MTSM_project` (public repository; a local clone checked first: input checks pass,
  a 10 % `micro` run from it converged), env `/data/homezvol2/rituns/.conda/envs/TRA_fare_paper` from
  `env/TRA_fare_paper.yml`; `tools/check_transit_search.py --no-record` there: no differences (1,116 searches; 9
  networks in a fresh clone). Gurobi: the old WLS license in `~/gurobi.lic` had expired; replaced by a new academic WLS
  license (works on the compute nodes; HPC3 also has a module `gurobi/12.0.3`, not used). Test run of
  `bo_base_config_lemon_grove_25pct.csv` on a compute node: 10:05 (PC 9:40), and the four mode-share rows equal the
  PC's to the last digit in both columns (also `FRT_and_micro`, with FleetPy and Gurobi).
- User's decisions (2026-12-17): `ref_point` stays [-18000, 0]; **50 Sobol + 150 BO candidates** (`n_samples`,
  `N_BATCH`; were 170 + 390; suggested 32 + 128); results backup `/dfs6b/pub/rituns/TRA_fare_paper/
  BO_results_lemon_grove_run1`. About 200 candidates at 10-38 min: ~1.5 to ~5 days.
- `Bayesian_optimization_HPC.sub` (2026-12-17; from the reference job file, which is not part of the project): copies
  the clone into `$TMPDIR` (not `.git`, earlier results or model outputs), copies an earlier job's results in when the
  backup folder holds a run, activates the env, sets `MTSM_BO_PERSIST_DIR`, runs the optimizer with `--resume
  --config <25 % base file>`, and copies the results to the backup folder on exit (also on SIGTERM at the time
  limit or `scancel`). 2 CPUs, 16 GB (to check with `seff`), 12 days. LF line endings (`* -text` keeps them).
  Not run yet.

## Later option: faster optimizer runs (held, 2026-12-16)

**Option 2 was built on 2026-12-23 and withdrawn on 2026-12-24 (user's decision; "Parallel Sobol candidates" below)**;
the rest of this section is kept as written.

Nothing built yet. The user's choice, to be taken up if the HPC run takes too long: **run the Sobol candidates in
parallel (option 2 below), Sobol stage only; the BO stage keeps `BATCH_SIZE` 1.**

- Why (user's question: spread the path searches over cores, since some runs are still slow after Numba): the path
  searches are not where the time goes. From the run logs (FleetPy's progress bars), 25 % `micro`: frozen design 580 s,
  FleetPy 365 s (63 %); worst-case subsidy design (2026-12-16, low fares) 2,257 s, FleetPy ~2,122 s (94 %: 620 s in
  iteration 0 with 7,097 microtransit requests, then ~190 s per iteration). The transit searches take ~50 s per run
  since Numba; workers on top would save under a minute (prototype of 2026-12-07), under 3 % of a slow candidate.
- Options considered:
  1. Skip FleetPy when its input is the same as in the previous iteration (reuse its results). In the worst case
     iterations 4-9 gave FleetPy the same requests per period (1,808; the same number served), the convergence value
     reached 0.0 at iteration 8 and still a 9th FleetPy run followed (two passing iterations are needed; the averaged
     rejection penalty keeps moving the probabilities). Would save ~4-5 of 9 FleetPy runs there (~15 min), ~3-4 in
     the frozen design (~3.5 min), with the same results if the input files are identical and FleetPy is
     deterministic: to be checked first (a run saving FleetPy's input per iteration). A change in MTSM's loop.
  2. **Chosen (held):** several candidates at once on the HPC (the job has 6 cores; a candidate uses about one). The
     170 Sobol candidates (50 since 2026-12-17) are independent: up to ~6x faster for that stage. Each parallel model run needs its own
     copy of the project (the model and FleetPy write to fixed folders). BO stage: stays one candidate at a time
     (`BATCH_SIZE` 1; parallel BO would change how candidates are proposed, and `--resume` supports batch 1 only).
  3. FleetPy's own `n_cpu_per_sim` > 1: third-party behavior, may parallelize only part and may change results; would
     need testing.
  4. (added 2026-12-19) FleetPy's C++ router (`NetworkBasicWithStoreCpp`): builds and gives identical travel costs,
     12-65x faster per search; the gain for a whole run is not known yet ("Downtown's optimizer settings" below).
- Run time to watch: candidates take 10 to 38 min, so 170 + 390 = 560 candidates take ~4 to ~15 days (job limit
  12 days; `--resume` continues a killed job). Since 2026-12-17 50 + 150 candidates; Downtown's candidates take 12
  min to ~3 h (2026-12-19, "Downtown's optimizer settings" below).

## Downtown San Diego: the second study area (2026-12-17)

- User's request: repeat the Lemon Grove pipeline for Downtown San Diego. No new branch (the code takes the area from
  the model file; `mtsm_data/<area>/` per area); `modechoice-model-calibration` merged here first (section above).
- TRA's files (`new_DT_data/downtown_sd/`, in `.git/info/exclude`) moved into `mtsm_data/downtown_sd/` as Lemon
  Grove's were, with the I-35 fix at the move (TRA's microtransit links held car time x 1.4); Lemon Grove's
  `area_parameters.csv` (base headway 20, base fare $2.50: user's decision, the same as Lemon Grove) and FleetPy
  settings files with the area name changed. Record: `docs/new_downtown_data_move.md` (source TRA commit 2d55aea, the
  seed replay, every file, checks, the first run). `check_study_area.py downtown_sd`: 0 errors.
- `mtsm_data/input_parameter/bo_base_config_downtown_sd_25pct.csv`: Lemon Grove's 25 % base file with `study_area`
  `downtown_sd`. The model files' `study_area` description no longer says "only lemon_grove is supported".
- First run (25 %, `micro`, frozen design, fleet 7): 14:16; base case car 0.510, FRT 0.015, walk only 0.475 against
  the observed 0.298 / 0.006 / 0.696 (TRA's uncalibrated betas); microtransit rejection rate 0.43.
- Next (user's go-ahead 2026-12-17): the mode choice calibration for Downtown (observed shares of the 25 % file, the
  2,178 trips of other modes removed from it); then the HPC job file for several runs at once (user: both areas,
  several times, possibly simultaneously) and Downtown's optimizer settings.
- Fix of 1b73d8e: its new `study_area` description "(e.g. lemon_grove, downtown_sd)" put a comma into the 3-column
  model file, so the model stopped at startup ("line 2: 4 columns instead of 3"; `check_study_area.py` reads only
  the first two columns and passed). Now "(e.g. lemon_grove or downtown_sd)" in the frozen file and Downtown's base
  file; manifest rewritten. No run used the broken files (Downtown's first run was before the change).
- `demand_25pct.csv` of Downtown: the 2,178 trips of other modes removed (user's decision 2026-12-17; BIKE 1,368,
  TNC_SINGLE 290, TAXI 272, TNC_SHARED 130, EBIKE 73, KNR_PRM 21, SCH_BUS 16, ESCOOTER 5, PNR_PRM 2, WALK_MIX 1);
  44,010 rows left, each byte-identical to its row of `demand.csv`. Observed shares (user's decision): car 0.2980
  (13,116), FRT 0.0062 (271), walk only 0.6958 (30,623).
- `mode_choice_calibrator.py` per study area (`--area`, required): the Lemon Grove constants moved into the table
  `AREAS` with the same values; Downtown's entry (mean income, trips written and before the node draws, trace file in
  `new_DT_data/`, observed shares, TRA's means as the file's means). The default base model file per area: Lemon
  Grove the frozen file, Downtown `bo_base_config_downtown_sd_25pct.csv`; results in `calibration_<area>/`.
  Downtown's mean income: 81,410.0485025276, the mean in `demand.csv`'s row order; in trip_id order it rounds to
  81,410.04850252757, which misses TRA's `bt_c_gas` in the last digits (found by test (a)).
- Tests: (a) both areas byte-identical (Lemon Grove at its calibrated means, Downtown at TRA's); (b) Downtown at
  TRA's means (`mode_choice_calibration_output/test_current_downtown_sd/`): car 0.5115, FRT 0.0132, walk only 0.4753
  (43,561 of 44,010 trips in the model's day; 7,276 without a car), objective 2.159, **59 s** per candidate (Lemon
  Grove 30 s). Calibration started with 100 Sobol + 300 GP candidates, as Lemon Grove's second.

## Downtown's mode choice calibration and calibrated demand files (2026-12-17/18)

- Calibration (`python mode_choice_calibrator.py --area downtown_sd --sobol 100 --trials 400`, 04:47-13:19; results
  in `mtsm_data/mode_choice_calibration_output/calibration_downtown_sd/`, not tracked): best trial 390, objective
  0.0080 (car 0.2996, FRT 0.0062, walk only 0.6942 against 0.2980 / 0.0062 / 0.6958); `bt_t_0` -1.750, `bt_c_ivt`
  0.153, `bt_t_wk` 0.322, `bt_f_wt` 0.278, `bt_f_ivt` 0.300 (its upper bound), `bt_f_trfer` 1.748. One FRT trip of
  the 25 % file is about 0.004 of the objective: the ten best (0.008-0.022) differ by 2-4 FRT trips, and 25
  candidates are below 0.03, with `bt_t_0` -0.54 to -1.75, `bt_f_ivt` 0.20-0.30 and `bt_f_trfer` 0.1-3.0.
- Sensitivity (2026-12-17/18, `sensitivity_downtown_sd/` and `check_downtown_sd_339_trfer05/`, not tracked; the
  `micro` runs with Downtown's base model file as it is: fleet 7, headway 10, its fares; 25 % file with upscaling):
  | candidate | `bt_t_wk` | micro trips | logsum increase | `tot_sub` micro ($) | rejection |
  |---|---|---|---|---|---|
  | 390 | 0.322 | 3,044 | 33,506 | -5,570 | 0.66 |
  | 386 | 0.307 | 2,736 | 31,183 | -3,576 | 0.62 |
  | 345 | 0.295 | 2,524 | 28,705 | -1,811 | 0.60 |
  | 212 | 0.275 | 2,168 | 24,053 | 1,172 | 0.56 |
  | 339 (`bt_f_trfer` 0.5) | 0.265 | 1,976 | 24,111 | 2,290 | 0.53 |
  The base case is the same for all (car 0.299-0.301). The microtransit demand follows `bt_t_wk` (microtransit
  replaces walking, 69 % of the trips); the base shares fix only the combination of `bt_t_wk` and `bt_t_0`.
  `bt_f_trfer` 0.1-3.0 at trial 390's other means: at the base design no change to the last digit (as in Lemon
  Grove: no chosen FRT path has a transfer); in `micro` microtransit + FRT users 44 / 4 / 0 at 0.1 / 0.5 / >= 1.0,
  totals within 1 %. Trial 390 with `bt_f_ivt` of trial 339 (0.244) and `bt_f_trfer` 0.5: objective 0.129 (FRT
  0.0070), so not taken. Trial 339 with `bt_f_trfer` 0.5: objective 0.0134, the same shares as with its 3.0.
- User's decision (2026-12-18): **trial 390 with `bt_f_trfer` 0.5**: `bt_t_0` -1.7503085316135545, `bt_c_ivt`
  0.15277831798783048, `bt_t_wk` 0.3222723743702649, `bt_f_wt` 0.2776187875763002, `bt_f_ivt` 0.3, `bt_f_trfer`
  0.5. With microtransit (fleet 7, headway 10): 3,040 micro trips, logsum increase 33,041, rejection 0.67.
- Downtown's `demand.csv`, `demand_25pct.csv`, `demand_10pct.csv` revised: the betas drawn again at these means with
  the build's random numbers (the calibrator's draws, `bt_t_0` without its floor, so negative for every trip: -1.91
  to -1.58 in the 25 % file); every other field unchanged (checked row by row); every row of the 10 % and 25 % files
  identical to its row of the new `demand.csv`. Before writing, the same method at TRA's means gave all three files
  byte for byte. The calibrator's `AREAS["downtown_sd"]["sample_file_means"]` holds the new means; test (a) both
  areas byte-identical. `tools/check_inputs.py --write downtown_sd`: only `demand.csv`'s entry changed;
  `check_study_area.py downtown_sd`: 0 errors.
- Check run on the revised `demand_25pct.csv` itself (`frt_only` at the base design, upscaling 0.25;
  `check_25pct_calibrated_downtown_sd/`, not tracked): car 0.2996028557654783, FRT 0.006198204816234705, walk only
  0.694198939418287 (objective 0.0080), the same to the last digit as the sensitivity run; 7,276 without a car.
- Next: Downtown's optimizer settings (fleet-size range: 53-67 % of the requests rejected at fleet 7 with the
  calibrated means; the reference point) and the HPC job file for several runs at once.

## Downtown's optimizer settings: fleet range and reference point (2026-12-18/19; user's decisions pending)

- Check (user's request 2026-12-18; `BO_analysis/settings_check_downtown_sd/`, not tracked: `run_settings_check.py`,
  `results.csv`, the model file, log and evaluation file per case): Downtown's 25 % base model file
  (`bo_base_config_downtown_sd_25pct.csv`, calibrated `demand_25pct.csv`, upscaling 0.25) with the case's values set
  by name, as the optimizer's `write_candidate_config`; objectives as its `collect_output` (subsidy objective =
  -(`tot_sub` micro - `tot_sub` base), base `tot_sub` 3,836.71 at headway 20 for every case). Base design: headway 10,
  fare 3.615388, $5/mile, start fare 2.3811314, peak factor 2.3703918, micro2fixed 0. Worst subsidy: Lemon Grove's
  worst design of 2026-12-16 (headway 10, fare $1, $0.50/mile, start fare 0, peak factor 1, micro2fixed 0). Worst
  logsum: headway 30, fare $5, $5/mile, start fare $3, peak factor 4, micro2fixed 1, fleet 2. Requests = FleetPy's
  microtransit requests after upscaling (`M_trips`), not trips served.
  | case | fleet | requests | rejection | wait (s) | vehicle use | subsidy objective | logsum increase | run |
  |---|---|---|---|---|---|---|---|---|
  | base design | 7 | 3,040 | 0.67 | | | ~ +9,377 | 33,041 | |
  | base design | 10 | 3,088 | 0.53 | 759 | 97 % | +4,597 | 35,160 | 32 min |
  | base design | 15 | 3,384 | 0.36 | 735 | 94 % | -1,007 | 37,854 | 42 min |
  | base design | 20 | 3,624 | 0.25 | 712 | 91 % | -7,907 | 41,164 | 54 min |
  | base design | 30 | 4,128 | 0.11 | 645 | 81 % | -21,663 | 48,977 | 74 min |
  | worst subsidy | 20 | 13,376 | 0.74 | 789 | 99 % | -31,292 | 60,110 | 124 min |
  | worst subsidy | 30 | 13,736 | 0.62 | 785 | 99 % | -48,739 | 62,615 | 169 min |
  | worst logsum | 2 | 2,516 | 0.90 | 792 | 98 % | +18,879 | 11,214 | 12 min |
  (fleet 7: the sensitivity run of trial 390 with `bt_f_trfer` 0.5.) At the base design no levelling off up to fleet
  30: each added vehicle gives ~540-780 logsum and costs ~$1,100-1,400 of subsidy (operating cost ~$1,750 per
  vehicle and day). With the lowest fares demand rises to ~13,700 requests and even fleet 30 rejects 62 %.
- Proposal (awaiting the user's decision):
  - Fleet size 2-30. The upper bound is a choice, not a saturation point: Downtown has 4.4 times Lemon Grove's trips
    (184,751 against ~41,800), so Lemon Grove's 7 x 4.4 ~ 31, the same vehicles per trip. Lower bound 2 kept: still
    a positive logsum gain (+11,214 at the worst design).
  - Reference point [-65,000, 0]: the worst subsidy objective in the range -48,739 (fleet 30) with about Lemon
    Grove's margin (-18,000 against -13,587, ~1.3x). Logsum 0 holds (worst design +11,214).
  - The optimizer has Lemon Grove's fleet 2-7 and [-18,000, 0] hard-coded: to be made per area after the decision.
- Run time: candidates 12 min to ~3 h (large fleets with low fares, where BO is likely to search, are the slowest);
  200 candidates one at a time ~10 days, near the HPC job limit. Nearly all of it is FleetPy (fleet 10: ~30 of 32
  min; worst subsidy fleet 20: ~120 of 124 min), 7-8 iterations per case. FleetPy minutes per iteration (iteration 0
  / later): fleet 10 7.5 / 3.5, fleet 20 10.8 / 5.8, fleet 30 13.0 / 7.2; worst subsidy fleet 20 30.1 / 14.8, fleet
  30 37.3 / 18.1. The number of requests drives it (low fares: ~4x the requests, ~2.5x the time per iteration); the
  fleet adds ~20-25 % from 20 to 30 at the same demand. Iteration 0 starts from a high microtransit demand (9,328
  requests at the base design, 46,088 at the worst subsidy design). As in Lemon Grove the loop goes on after the
  requests settle (fleet 10: iterations 2-6 the same 3,088 requests and 1,462 served): option 1 of "Later option:
  faster optimizer runs" applies here too.
- Parallel Sobol runs (option 2 of "Later option: faster optimizer runs", the user's choice of 2026-12-16; built
  2026-12-23, withdrawn 2026-12-24, "Parallel Sobol candidates" below):
  for Downtown likely needed, not only if the run is too slow. With 50 Sobol + 150 BO candidates (since 2026-12-17)
  it speeds up the 50 Sobol candidates only: at a rough ~1 h per candidate (fleets spread over 2-30, fares over
  their range; not measured) ~50 h one at a time, ~9 h with 6 at once (the job's 6 cores), so ~1.7 days saved of
  ~10. The 150 BO candidates (~6-9 days) stay one at a time (`BATCH_SIZE` 1), so the per-candidate speed-ups (option
  1, the C++ router) matter more for the total. Each parallel model run needs its own copy of the project (fixed
  output folders), as in option 2.
- FleetPy's C++ router (user's question 2026-12-19; scratchpad only, nothing in the repo changed): not in use. Both
  areas' FleetPy scenario files have `network_type` `NetworkBasicWithStore` (pure Python); the C++ version
  (`NetworkBasicWithStoreCpp`, `src/routing/cpp_router/`) was never compiled (no `PyNetwork*.pyd`). A copy built with
  Visual Studio 2015's compiler (on this PC) and the fleetpy env's Cython 3.0.11 (`python setup.py build_ext
  --inplace`, warnings only). `PyNetwork.pyx` needs `np.float` -> `np.float64` (4 places; numpy 2.2 has no
  `np.float`), else the 1-to-X and X-to-1 searches crash. Against the Python router on Downtown's network at 21600,
  32400 and 55800 s:
  | search | compared | differences | Python | C++ |
  |---|---|---|---|---|
  | 1-to-1 travel cost | 9,000 pairs | 0 | 7.2 s per 3,000 | 0.11 s |
  | 1-to-X (900 s limit) | 150 origins x 200 targets | 0 | 0.37 s per 50 | 0.03 s |
  | X-to-1 (900 s limit) | 150 x 200 | 0 | 0.35 s per 50 | 0.02 s |
  | best route | 900 pairs | unreachable pairs only | 0.7 s per 300 | 0.02 s |
  For unreachable pairs Python returns the route `[origin, destination]`, C++ an empty route. The unreachable nodes
  are nodes without any edge: 70 of Downtown's 800 (724-793), 20 of Lemon Grove's 1,067 (1045-1064); the rest of
  each network is strongly connected. No request of the current FleetPy run (2,092) starts or ends at one.
  Not known yet: the share of FleetPy's time spent routing (rather than in the insertion heuristic and
  repositioning). Proposed test (awaiting the user's go-ahead): the `np.float64` fix and the build in
  `fleetpy/src/routing/cpp_router/`, rerun `fleet10_base_design` with `NetworkBasicWithStoreCpp` (a temporary copy
  of the scenario file, the frozen inputs untouched), compare the evaluation file with the 32-minute run and the run
  time. If identical and faster: also to be built on HPC3 (Linux, g++).
- Decisions pending: the fleet range and the reference point. (The C++ router test: done, next section.)

## FleetPy's C++ router (2026-12-22/23)

- User's request: test FleetPy's C++ router in full runs (the proposal of the section above), then adopt it. FleetPy's
  `NetworkBasicWithStoreCpp` instead of `NetworkBasicWithStore` (Python) for all route searches.
- Test (temporary copies of commit 55b6d43; the Python and C++ runs of both areas at the same time, seed 0; 25 % files
  with upscaling): Lemon Grove's 25 % base file (fleet 7) and Downtown's `fleet10_base_design` (fleet 10).
  | run | Python | C++, `np.float64` fix only | C++, both fixes | from the repository |
  |---|---|---|---|---|
  | Lemon Grove | 10:45 | 3:45 | 3:25 | 3:09 |
  | Downtown | 33:14 | 9:15 | 8:38 | 8:29 |
  Four runs at once in columns 2 and 3; two in column 4; one or two in the last. The Python rerun of Downtown gave the
  evaluation file of 2026-12-18 byte for byte.
- **Two fixes in `fleetpy/`** (`fleetpy/LOCAL_CHANGES.md`): (1) `PyNetwork.pyx`, `np.float` -> `np.float64` (4
  places), without which the router stops at its first many-to-one search; (2) `Network.cpp`, the start costs of the
  two-way search 0.00000001 and 0.0000001 -> 0.0. They ended up in every 1-to-1 travel time (0.00000011 s too
  short). With fix (1) only, 7 (Lemon Grove) and 8 (Downtown) of the 73 evaluation rows differed from the Python
  router's (Downtown: average wait 758.82 / 758.88 s, logsum increase 35,159.5 / 35,160.3; subsidy, shares, trips
  and rejection rate the same).
- **With both fixes:** every row of the evaluation file equals the Python router's except the convergence record
  `cnvrg (iter, sm_sq_per_diff)` (last digits); FleetPy's vehicle file `2-0_op-stats.csv` is byte-identical; the
  customer times in `1_user-stats.csv` differ by at most 7.3e-12 s in every iteration (the order of the additions).
  So the runs are not byte-identical to the Python router's: a reference made from now on is one of the C++ router.
- Adopted (user's decision 2026-12-23): both fixes; `network_type` `NetworkBasicWithStoreCpp` in both areas'
  `<area>_constant_config_ir.csv` and `..._ir_repo.csv`; manifests rewritten (only these entries changed); build steps
  in `env/README.md` ("FleetPy's C++ router"), a pointer in `README.md`. The compiled file is git-ignored: **every
  clone has to build it once**, also the one on HPC3 (Linux, `g++`; not built or tested there yet).
- Check from the repository: both areas give the files of the test with both fixes byte for byte (33 and 32 files;
  `00_config.json` differs by its folder and config paths only).
- Slowest design (`worst_subsidy_fleet30`, 169 min with Python): **63 min with C++** (2.7x; iteration 0 18 instead of 37
  min, the later ones ~6 instead of ~18), again the same evaluation file except the convergence record's last digits
  (temporary copy, both fixes).
- Downtown's 200 candidates one at a time, from the ~10 days of the section above: roughly 2.5-4 days at 2.7-3.9x
  (an estimate on this PC's times; HPC3 not measured).
- Found while reading the code, in both routers: I-56 (`docs/open_issues.md`).
- Next: Downtown's fleet range and reference point (section above; decision pending), I-56 (closed 2026-12-23,
  not fixed), I-57 (decision needed), the build on HPC3, the job file for both areas (parallel Sobol runs: built
  2026-12-23, withdrawn 2026-12-24, below).

## Later option: compile the path search with Numba (held, 2026-11-10)

Done on 2026-12-07 (the section above); this note is kept as written.

The user may consider this later; nothing has been done. After rows 2i and 2j the microtransit path searches take
about half of the 5-minute run (152 of 310 s); FleetPy, the mode choice and writing the results would not get faster.

- Idea: compile `network_algorithms.generalized_cost_dijsktra_OD_heap` with Numba (machine code at the first call;
  no C compiler needed). Cython was ruled out: it needs a C compiler (Microsoft Visual C++ Build Tools, not on this
  machine) and a build step on every machine. Numba is not installed in the `fleetpy` env (it would also bring
  `llvmlite`; `env/` and the env rebuild test would need updating).
- Needed for byte-identical results: the networks as flat arrays (the compiled form of `out_links`); a copy of
  Python's `heapq` algorithm comparing on cost only, as `Heap_Node` does (Numba's own `heapq` and tuples break ties
  differently); every expression in the same order, without fast math; the returned dicts rebuilt in today's key
  order by a small Python step; the `WAITING LINK` print, the `study_area` check and the negative-cost guard in a
  Python wrapper.
- Estimate (not measured): the function 4-8x faster with the dict rebuilding, the run from about 5 to about 3 min.
- Cost: a second, compiled copy of the fare rules (every fare change must be made there too; harder to read and
  debug), a new dependency, 5-10 s of compile time per run (unless cached), and several steps, each with an
  equivalence test against the current function and a full run (`REPRODUCED`).
- Most worth it if the model is run many times, for example inside the Bayesian optimizer.

---

## Downtown's worst case at fleet 20 (2026-12-23; user's decisions pending)

- User's request: the worst case at fleet 20, run time and reference point. Temporary copies, C++ router, 25 % file,
  seed 0; headway 10, peak factor 1. Beside Lemon Grove's worst design (a) other corners of the search space were run.
  | run | fleet | micro fare | FRT fare | `micro2fixed` | subsidy objective | logsum increase | rejection | run |
  |---|---|---|---|---|---|---|---|---|
  | a | 20 | $0.50/mile | $1 | 0 | -31,292 | 60,110 | 0.74 | 44 min |
  | b | 20 | $0.50 flat | $1 | 0 | -29,369 | 60,573 | 0.72 | 39 min |
  | c | 20 | $0.50 flat | $5 | 0 | -32,444 | 44,846 | 0.72 | 45 min |
  | d | 20 | $0.50 flat | $5 | 1 | -32,444 | 44,846 | 0.72 | 44 min |
  | e | 20 | $0.50/mile | $5 | 0 | **-34,385** | 44,300 | 0.74 | 47 min |
  | e30 | 30 | $0.50/mile | $5 | 0 | **-51,993** | 47,413 | 0.63 | 66 min |
  a-d at the same time, then e and e30. a repeats 2026-12-19's 124-minute Python run: the same evaluation file except
  `tt_gen_cost` (69,597.91 / 69,597.88) and the convergence record.
- Downtown's worst design is e, not Lemon Grove's: the $5 FRT fare loses more FRT riders than it earns, and
  Downtown's microtransit trips are short, so $0.50/mile earns less than $0.50 flat. The -48,739 of the section above
  is therefore not the worst at fleet 30.
- All values count the fares of rejected requests (I-57). With the served requests' fares only (estimate: revenue x (1 -
  rejection rate)): e ~ -37,400, e30 ~ -54,700.
- Proposed reference point (replaces [-65,000, 0]): **[-50,000, 0] for fleet 2-20, [-70,000, 0] for fleet 2-30**: 1.45x
  and 1.35x of the worst value now, 1.34x and 1.28x with the served fares only (Lemon Grove ~1.3x). Logsum 0 kept.
- Decisions pending: I-57, the maximum fleet (20 or 30), the reference point.

## Parallel Sobol candidates (built 2026-12-23, withdrawn 2026-12-24)

- Withdrawn on the user's decision: the optimizer runs all candidates one at a time, as before.
  `Bayesian_optimization_script.py`, `Bayesian_optimization_HPC.sub` and `README.md` are again those of `09b7f61`.
  No results change: without the new options the Sobol results were the same as the old script's.
- The code stays in commit `028e1ba` (`--sobol-workers N`, `--sobol-only`; its `progress.md` has the description and all
  tests). To bring it back, if the three files have not changed since:
  `git checkout 028e1ba -- Bayesian_optimization_script.py Bayesian_optimization_HPC.sub README.md`.
- Tested there: Lemon Grove, 4 Sobol candidates, 10 % file: byte-identical to one at a time, 500 s against 164 s with 4
  workers. Estimated for Downtown's 50 + 150 candidates: Sobol stage ~4-5x faster with 6 workers, the whole run ~1.2x
  (BO stays one at a time). Never tested on HPC3.
- I-57 and Downtown's maximum fleet still wait for the user's decisions; the optimizer's fleet range and `ref_point`
  are unchanged (Lemon Grove's).

## Rejection penalty once per ride (2026-12-28; I-58)

- User's decision: the rejection penalty is added once per microtransit ride, at the boarding, not again at the
  alighting. **Changes results** in both areas. Code: both versions of the transit search; the fingerprint in
  `transit_search_nb_checked.csv` is recorded again. Checks: `docs/open_issues.md`, I-58.
- Base design, 25 % file, upscaling, seed 0 (temporary copies, C++ router; the "twice" run of Downtown gives the +4,597 of
  I-57 again). The base cases (`FRT_only`) are unchanged:
  | | Lemon Grove, fleet 7: twice | once | Downtown, fleet 10: twice | once |
  |---|---|---|---|---|
  | microtransit trips | 624 | 664 | 3,088 | 3,384 |
  | rejection rate | 0.037 | 0.057 | 0.527 | 0.573 |
  | subsidy objective | -7,021 | -6,686 | +4,597 | +6,227 |
  | logsum increase | 10,469 | 9,488 | 35,160 | 36,917 |
  More trips and more fares; the fleet is the same, so more requests are rejected. Lemon Grove's logsum falls: waits
  (491 -> 530 s) and rejections rise. One run each; differences this small can also come from the draws.
- Older results are with the penalty twice: Lemon Grove's optimizer run 1 and Downtown's settings checks, so also the worst
  cases behind the proposed reference points. Check Downtown's worst case again once I-57 is decided.

## Rejection penalty by peak and off-peak rate (2026-12-28; I-59)

- User's decision: the penalty uses the rejection rate of the traveler's own periods, peak or off-peak, not one rate for the
  whole day. **Changes results** in both areas. How, and the checks: `docs/open_issues.md`, I-59. Code: `config.py`,
  `microtransit.py`, `model.py`, `iteration.py`, `results.py`, and the optimizer's metric columns.
- Both with the penalty once per ride (I-58); temporary copies, one run each:
  | | Lemon Grove, fleet 7: daily rate | peak / off-peak | Downtown, fleet 10: daily rate | peak / off-peak |
  |---|---|---|---|---|
  | microtransit trips | 664 | 632 | 3,384 | 3,392 |
  | rejection rate, all day | 0.057 | 0.035 | 0.573 | 0.566 |
  | rejection rate, peak / off-peak | - | 0.043 / 0.029 | - | 0.323 / 0.660 |
  | penalty in the last iteration, peak / off-peak | $0.17 / $0.17 | $0.13 / $0.09 | $1.72 / $1.72 | $0.97 / $1.98 |
  | subsidy objective | -6,686 | -6,945 | +6,227 | +6,420 |
  | logsum increase | 9,488 | 10,306 | 36,917 | 37,312 |
- Still open (user, 2026-12-28): the fares of rejected requests (I-57), then Downtown's maximum fleet and reference point.
- The optimizer's result tables have two new columns: a run started with older code cannot be resumed with this one. Do not
  update a clone whose optimizer run may still need `--resume`.

## Optimizer settings per study area; one HPC job file (2026-12-28)

- User's request. The optimizer's bounds and reference point were written into the script, Lemon Grove's for any area.
- **`mtsm_data/<area>/optimizer_settings.csv`** (new): lower and upper bound of all seven design variables (user's
  suggestion; first planned for the fleet only) and `ref_point`. Lemon Grove: the values of before. Downtown: the same
  bounds, but `fleet_size_max` and `ref_point_subsidy` **empty = not decided**: the optimizer stops at once with a message.
  Read by `mtsm_model/optimizer_settings.py`, which checks the file; copied into the results folder. Not in the
  manifests (no model input).
- `Bayesian_optimization_script.py`: `--sobol N` and `--iterations N` for short tests (default 50 and 150); a resumed run
  keeps its own numbers. The results are also backed up once `run_settings.json` is written.
- `Bayesian_optimization_HPC.sub <area> <run name> [options]`: one folder per run (`BO_runs/<area>_<run name>/`) with
  `results/`, the run's own copy of the code (`code/`, used when the run is continued, so the clone can be updated
  meanwhile) and a lock against two jobs on one run. HPC3's `$TMPDIR` is one folder per job (user's check:
  `/tmp/rituns/60682444`), so several jobs can run at once. The old run's folder `BO_results_lemon_grove_run1` is not touched.
- Tests here (temporary copies; model results unchanged):
  - Real model, 10 % file, 2 Sobol + 1 BO, Lemon Grove: the Sobol candidates' rows, model files and results are identical to
    the script of before; the new columns `rejection_rate_peak` / `_offpeak` (I-59) are written. Downtown with trial
    settings (fleet 2-20, reference point -50,000): 3 candidates ran to the end (31 min).
  - Job file with stand-ins for SLURM, `rsync` and the model: two areas at the same time; wrong arguments; empty settings,
    then filled in and submitted again; a second job on a running run is refused; a stopped run with a lock left behind is
    continued with its own code although the clone had changed, with the same Sobol rows as an uninterrupted run; a
    finished run extended by one iteration.
- **Not tested: HPC3 itself** (SLURM, real `rsync`, the C++ router's build, two Gurobi sessions): steps in `env/README.md`, "On
  the HPC".

## Why the optimizer favors very small fleets (2026-12-28)

- Logged in `docs/open_issues.md`, I-57, at the user's request. Rejected requests keep their fares and logsum gain, so a
  smaller fleet saves operating cost and loses little revenue. Downtown's optimizer test: fleet 2 rejects 95 % of the
  requests and is best on both objectives of 3 candidates. Lemon Grove's run 1: 74 of 116 BO candidates have fleet 2.
- Counting only served fares would shrink the advantage, not remove it (estimate): the logsum gain of rejected
  travelers is a separate part. No code changed; the fare correction stays held (user).

## HPC3: C++ router fixed for Linux (2026-12-29; I-60)

- HPC3 steps of the user: `git pull` to `d2aa5b8`, router built (GCC 11.5; `PyNetwork.cpython-310-x86_64-linux-gnu.so`,
  `router ok`). The test run did not match: `M_trips` 220 against 632, `detour_ratio inf`.
- Cause: the router's CSV readers kept the `\r` of CRLF lines on Linux, so the time-dependent travel times
  (`edges_td_att.csv`, column `edge_tt`) were not read: all 0. Fix in `fleetpy/src/routing/cpp_router/Network.cpp`
  (`fleetpy/LOCAL_CHANGES.md`); checks and numbers in `docs/open_issues.md`, I-60. No results change on Windows.
- `Bayesian_optimization_HPC.sub`: a new run stops when a router source file is newer than the built router (tested
  with stand-in files: built after the sources passes, a later `Network.cpp` stops, after the build passes).
- HPC3 after the fix (user, 2026-12-29; `ec704f4`): the router built again in `TRA_fare_paper` (a first try in the
  `base` environment on the login node, Python 3.9 and an older numpy, did not compile; nothing changed). Test run: the
  evaluation file the same as here to the last digit (`M_trips` 632, `tot_sub` 8956.985649390566, logsum
  10306.38833820514; `FRT_only` the same too).
- Optimizer test on HPC3: `lemon_grove test1` and `test2`, `--sobol 2 --iterations 1`, at the same time (17:51-18:03 and
  17:53-18:04, so the two Gurobi sessions ran at once without a license error). Both `Job ending with status 0`, 3
  candidates each, the two Sobol rows the same in both runs to the last digit, the BO candidates different (not
  seeded); `code_version.txt` `ec704f4`. 11-12 min per job (about 3 min per model run), memory 1.0-1.4 GB of 16 GB
  (`seff`; Downtown not measured yet, so 16 GB kept). Logs: `~/slurm-TRA-BO-<jobid>.out` and `.err` (only Ax's
  "Column reason missing" warning).
- Continuing a finished run on HPC3: `test1 --time=02:00:00 --iterations 2` (job 61031762): "Continuing with the run's
  own code" (`ec704f4`), "Continuing the results", status 0, one more candidate (4 in all), 3.5 min. All HPC3 tests of
  `env/README.md` are done; the full runs wait for the user's decisions (I-57, then Downtown's maximum fleet and reference
  points).

## New FleetPy limits and rejection penalty (2026-12-29; I-61, closed 2026-12-30)

- User's decisions: Downtown's maximum fleet **20** (`mtsm_data/downtown_sd/optimizer_settings.csv`; its reference point is
  still empty, so the optimizer does not start there yet); FleetPy's `op_max_wait_time` **1800 s** (900 before; 3600 tried
  first) and `op_max_detour_time_factor` **50** (40 before; 100 tried first) in both areas' `*_constant_config_ir.csv` and
  `*_constant_config_ir_repo.csv`; `micro_rejection_penalty` **$10** ($3 before) in `mtsm_constant_configurations.csv` and
  both `bo_base_config_*_25pct.csv`. Manifests rewritten. **Changes results** in both areas.
- Base designs (fleet 7, 25 % file, upscaling, seed 0), `FRT_and_micro` (`FRT_only` unchanged):
  | | Lemon Grove: before | 3600 s | 1800 s | Downtown: 3600 s | 1800 s |
  |---|---|---|---|---|---|
  | iterations | 4, converged | 15, not converged | 15, not converged | 4 | 7 |
  | microtransit trips | 632 | 204 | 272 | 1,944 | 1,964 |
  | rejection rate | 0.035 | 0.016 | 0.095 | 0.439 | 0.447 |
  | average microtransit wait (s) | | 1,342 | 874 | 2,965 | 1,534 |
  | `tot_sub ($)` | 8,956.99 | 13,360.08 | 12,310.28 | 2,376.71 | 2,112.16 |
  | logsum increase | 10,306 | 3,315 | 4,578 | 20,642 | 21,278 |
  Lemon Grove's demand swings between iterations (I-61); its numbers are those of iteration 15. Run time 6 min (Lemon
  Grove, 15 iterations) and 10 min (Downtown). The columns 3600 s and 1800 s are with the detour limit 100 %.
- Detour limit 50 % (user, 2026-12-29), wait 1800 s, $10: Lemon Grove still swings (15 iterations, not converged; 276
  trips, rejection 0.074, wait 808 s, `tot_sub` 12,086.64, logsum 5,034); Downtown converges at iteration 7 (1,968
  trips, rejection 0.477, wait 1,558 s, `tot_sub` 2,102.91, logsum 21,240). One change at a time (I-61): the wait limit
  causes the swing, not the penalty or the detour limit.

## Wait limit 1500 s and 20 iterations (2026-12-30; I-61 closed)

- Tried first (I-61): damping the waits fed back to mode choice, in a copy (Lemon Grove converges at iteration 14;
  Downtown the same; not adopted), and the wait limit 1500 s without damping on four Lemon Grove designs (base 11
  iterations, fleet 10: 7, fleet 3: 10, low fare: 14; all converge).
- User's decision: FleetPy's `op_max_wait_time` **1500 s** (1800 s since 2026-12-29) in both areas'
  `*_constant_config_ir.csv` and `*_constant_config_ir_repo.csv`, and `maximum_iteration` **20** (15 before) in
  `mtsm_constant_configurations.csv` and both `bo_base_config_*_25pct.csv` (room for designs that settle slowly, such
  as the low-fare one). Detour limit 50 % and penalty $10 kept. Manifests rewritten; `check_inputs.py`: all frozen
  inputs match. **Changes results** in both areas.
- Base designs (fleet 7, 25 % file, upscaling, seed 0), `FRT_and_micro` (`FRT_only` unchanged):
  | | Lemon Grove | Downtown |
  |---|---|---|
  | iterations | 11, converged | 7, converged |
  | microtransit trips | 448 | 1,992 |
  | rejection rate (peak / off-peak) | 0.0 | 0.484 (0.237 / 0.586) |
  | FleetPy wait (s) | 706 | 1,267 |
  | `tot_sub ($)` | 10,608.68 | 1,922.07 |
  | logsum increase | 7,856 | 22,443 |
  Run time 4 min (Lemon Grove) and 8.5 min (Downtown). The run with the committed files gives the same evaluation
  files as the 1500 s test.
- Lemon Grove's maximum fleet **12** for the rerun of its optimizer run (user, 2026-12-30; 7 before;
  `mtsm_data/lemon_grove/optimizer_settings.csv`). Its reference point (-18,000) predates it and the new settings: fleet
  10 at the base fares already gives `tot_sub` 15,454.78, so the worst case has to be run again (fleet 12).

## Worst cases under the new settings (2026-12-30; before I-57; reference points not decided)

- Settings of `641a49c` (wait 1500 s, detour 50 %, penalty $10, 20 iterations; fares of rejected requests still
  counted, I-57). 25 % file, seed 0, C++ router; headway 10, start fare 0, peak factor 1, `micro2fixed` 0. Lemon
  Grove in the repository one after another, Downtown at the same time in a clone. Subsidy objective =
  -(`tot_sub` - base `tot_sub`) (base: Lemon Grove 2,012.02, Downtown 3,836.71).
  | run | fleet | micro fare | FRT fare | iterations | subsidy objective | logsum increase | rejection (peak / off-peak) | run |
  |---|---|---|---|---|---|---|---|---|
  | Lemon Grove a | 12 | $0.50/mile | $1 | 19, converged | -22,479 | 9,179 | 0.114 (0.137 / 0.095) | 17 min |
  | Lemon Grove e | 12 | $0.50/mile | $5 | 17, converged | -22,575 | 7,883 | 0.109 (0.149 / 0.073) | 16 min |
  | Lemon Grove b | 12 | $0.50 flat | $1 | 20, **not converged** | **-22,715** | 9,605 | 0.087 (0.151 / 0.024) | 18 min |
  | Downtown e | 20 | $0.50/mile | $5 | 7, converged | **-33,425** | 20,121 | 0.553 (0.546 / 0.557) | 53 min |
  Lemon Grove's demand swings longest at these low fares (requests 600-5,700 in the first iterations); b passed the
  test once, at iteration 20. Downtown e: 7,636 requests from iteration 2 on (2026-12-23, old settings: -34,385).
- Not run here: the worst-logsum corner (fleet 2, high fares, headway 30); run after I-57, next section.

## Rejected travelers take their base-case choice (2026-12-30; I-57 closed)

- User's decision (I-57): after the loop has converged (or stopped at `maximum_iteration`), FleetPy runs **once more**
  on the last iteration's demand; every traveler with a request it rejects (or does not simulate) takes the
  **base-case choice** stored in iteration 0: car, or walk + FRT at the base headway and the base fare
  (`BASE_FRT_HEADWAY`, `BASE_FRT_FARE`). Logsum gain 0, no microtransit fare, wait or VMT; carless travelers fall back
  to transit. Only the results are changed, not the loop (the penalty stays as it is).
- Switch `rejected_to_base_choice` (True in `mtsm_constant_configurations.csv` and both `bo_base_config_*_25pct.csv`;
  False = as before); code in `mtsm_model/rejected.py`, called from `model.py`; the base case now also stores each
  traveler's FRT trips, VMT, fare, travel time and walk-only flag (`state.py`, `iteration.py`). New lines
  `rejected_travelers` and `rejected_M_trips` in the evaluation file (scaled up) and a `rejected` column in the
  individual results; the optimizer reads them as optional metrics. Manifests rewritten; `check_inputs.py`: all
  frozen inputs match.
- Checks: switch off gives the same evaluation, individual results and ridership files as `641a49c`, byte for byte
  (Lemon Grove base). Switch on, Lemon Grove base: 0 rejected, only the two new lines. Downtown base: 226 of 498
  sample travelers rejected (211 back to transit, 15 to car); every rejected row equals its base row; served +
  rejected requests = FleetPy's sample requests; car users, revenue, logsum and `tot_sub` add up from the individual
  results. Downtown base: microtransit trips 1,992 -> 1,088, `tot_sub` 1,922.07 -> 7,060.08, logsum 22,443 -> 20,167.
- I-62 logged: the FRT link ridership files add up the iterations (not changed here).
- Worst cases again with the switch on (same designs and settings as the section above; the rejection rates and
  iteration paths are the same as there, as the last FleetPy run had the same demand as the one before it).
  Worst-logsum corner `logsum2`: fleet 2, headway 30, FRT fare $5, $5/mile, start fare $3, peak factor 4,
  `micro2fixed` 1.
  | run | iterations | rejected travelers (sample) | microtransit trips | subsidy objective | logsum increase | run |
  |---|---|---|---|---|---|---|
  | Lemon Grove a12 | 19, converged | 51 of 380 | 1,520 -> 1,316 | -22,479 -> -22,585 | 9,179 -> 9,030 | 18 min |
  | Lemon Grove e12 | 17, converged | 48 of 389 | 1,556 -> 1,364 | -22,575 -> -22,629 | 7,883 -> 7,544 | 17 min |
  | Lemon Grove b12 | 20, not converged | 34 of 360 | 1,440 -> 1,304 | -22,715 -> **-22,743** | 9,605 -> 9,430 | 19 min |
  | Lemon Grove logsum2 | 9, converged | 9 of 54 | 180 | -168 | **1,631** | 3 min |
  | Downtown e20 | 7, converged | 1,061 of 1,909 | 7,636 -> 3,392 | -33,425 -> **-34,117** | 20,121 -> 17,308 | 58 min |
  | Downtown logsum2 | 7, converged | 339 of 417 | 312 | +663 | **-2,193** | 5 min |
  Downtown logsum2's logsum increase is **below 0**: the headway 30 and the $5 FRT fare cost the FRT riders more than
  the few served microtransit riders gain (rejected travelers count 0, at the base FRT service). With the logsum
  reference point 0 such designs add nothing to the hypervolume (accepted: they leave travelers worse off than the base
  case).
- Reference points (user, 2026-12-30), in both `optimizer_settings.csv`: subsidy **Lemon Grove -30,000** (-18,000
  before) and **Downtown -45,000** (empty before), the worst subsidy objective x 1.3, rounded; logsum **0** in both.
  Both optimizer runs can start now (Lemon Grove's to be run again from the start).

## Damping of the waits tested again (2026-12-30; not adopted; I-63 logged)

- The waits fed back to the networks averaged over the last 3 FleetPy runs (a switch in two clones of `884bf1b`;
  switch off gives the same files). On the current settings (1500 s, $10, 20 iterations, I-57 on): no fewer
  iterations (Lemon Grove base 11 -> 11, a12 19 -> 18, e12 17 -> 20, b12 20 -> 20; Downtown 7 -> 7) and Lemon Grove's
  results change (logsum up to 20 %). User: not adopted; the repository never had it.
- The slow Lemon Grove designs come from the rejection penalty's 3-iteration window: a large rejection rate drops out
  of the average at once 5 iterations after its run, and the demand jumps (iterations 7 and 12). Logged as **I-63**
  (options: include the latest run, smooth the rate, or accept it).

## Rejection penalty $5 (2026-12-31; I-63 closed)

- Tested in clones of `884bf1b` (I-63): the latest FleetPy run in the window (k-1 to k-3) at $10 and at $5, a
  fixed-weight smoothing at $10, and $5 with today's window. User: $5 with today's window (k-2 to k-4), no damping.
- At $5: Lemon Grove a12 13 iterations, e12 13, b12 15 (19, 17 and 20 at $10); Downtown base 7, e20 7. Lemon Grove's
  fleet-7 designs (base, low fare) swing every other iteration (the waits, as in I-61) and stop at iteration 20.
  Base design: `M_trips` 648, `tot_sub` 9,320.32, logsum 11,200.43, rejection 0.091 (HPC3 test values in
  `env/README.md`). Changes results in both areas; manifest rewritten.

## UTC / UCSD: the third study area (2027-01-02)

- User's request: the same full pipeline as Lemon Grove and Downtown for UTC / UCSD (TRA_input_data_prep `dd1941b`,
  chosen for high FRT use). TRA's files (`new_utc_ucsd_data/utc_ucsd/`, in `.git/info/exclude`) moved into
  `mtsm_data/utc_ucsd/` with the I-35 fix (microtransit links at car time); the 917 trips of other modes (WALK_MIX
  too) out of `demand_25pct.csv`; income 0 (UCSD dorm students, kept by TRA) set to 5,000 in the `income` column
  (user; output only); Downtown's `area_parameters.csv` (parking rates; base headway 20, base fare $2.50) and FleetPy
  settings files with the area name changed; `bo_base_config_utc_ucsd_25pct.csv`; `optimizer_settings.csv` with the
  fleet maximum and subsidy reference point empty. Record: `docs/new_utc_ucsd_data_move.md`.
  `check_study_area.py utc_ucsd`: 0 errors. Observed shares (25 %): car 0.5251, FRT 0.0293, walk only 0.4456.
- First run (fleet 7, 25 %; `docs/new_utc_ucsd_data_move.md`): 4:57, converged at iteration 7; base design car 0.5600,
  FRT 0.0199, walk only 0.4200 against the observed 0.5251 / 0.0291 / 0.4458 (in the model's day); rejection 0.163.
- Calibrator: `utc_ucsd` in `AREAS` (TRA's mean income 70,053.52274508963 with the zeros, 141,610 trips written,
  152,307 before the node draws, the trace file in `new_utc_ucsd_data/utc_ucsd/demand/`, observed shares 0.5251 /
  0.0293 / 0.4456, `sample_file_means` TRA's means). Test (a) `--check-betas`: IDENTICAL byte for byte (the income
  column's 5000 in place of 0 gives the same draws, as max(income, 5000) is used); Lemon Grove and Downtown still
  IDENTICAL.
- Next: the calibration (400 candidates, as Downtown), then the optimizer settings and the HPC run.

## Continuing work in a fresh clone

1. Clone: `git clone https://github.com/ritunuci/Multimodal_Transportation_System_Model` (for example in `D:\Ritun`).
2. Set the author **in the clone**:
   `git config user.name "Ritun Saha"` and `git config user.email "ritunsaha95@gmail.com"`.
3. Python: the `fleetpy` conda env (`C:\Users\Autonomicity\.conda\envs\fleetpy\python.exe`; in VS Code:
   *Python: Select Interpreter*). Gurobi with a valid license must be installed (used by repositioning).
4. Check that everything is in place: `python tools/check_inputs.py` must report that all frozen inputs match.
5. Optional full check (about 5–7 min): `python run_examples_new_parking.py`, then `python tools/compare_reference.py`, which must print
   `REPRODUCED`. To also log every file the run opens or changes (the I/O tracer):
   `python tools/trace_run.py run_examples_new_parking.py <log.tsv>`. The order matters: script first, then the log;
   the other order overwrites the script.
6. Working rules:
   - After **any** code change, do a full run with the reference inputs and seed; `compare_reference.py` must print `REPRODUCED`
     (unless the change is meant to change results, in which case make and document a new reference).
   - Keep source files in CRLF.
   - Do not edit the frozen inputs in `mtsm_data/` without recording it here and regenerating `mtsm_data/MANIFEST.csv`
     (`python tools/check_inputs.py --write`).
   - Change parameters in a copy of `mtsm_data/input_parameter/mtsm_constant_configurations.csv` and run with
     `--config <copy>`; the frozen file holds the reference values.
   - `fleetpy/` is upstream FleetPy: do not change it without recording the change in `fleetpy/LOCAL_CHANGES.md`. Inputs
     the model gives FleetPy belong in `mtsm_data/lemon_grove/fleetpy_inputs/` (copied in by `fleetpy_runner.py`).
     Files restored from upstream keep upstream's LF line endings.
7. The old folder `D:\Ritun\Siwei_Micro_Transit\FleetPy_SanDiego` is an archive; the old data folders
   (`Bayesian_Optimization`, `Data\0719_input`, `Ritun\Lemon Grove`) are no longer needed by the code.
8. A new Claude Code session does not know the earlier conversation. Start it with: *"Read docs/progress.md and
   docs/reference_results/README.md."*

---

## Open questions / to check (Phase 4)
- ~~`M_trips = 0`, `M_VMT = 0`, `cnvrg = 0`, `tt_mob_lgsm_inc_with_micro = 0`~~: not a bug. Those values were read from
  row 1 (the fixed-route-only baseline). Row 3 has normal values (corrected 2026-10-23).
- Rows 1 and 2 of the evaluation CSV are identical `FRT_only_scen` rows. Is the duplicate intended?
- `FRT_headway = 20` would overwrite a frozen input. `update_initial_net_with_bayesian_headway()` writes
  `initial_super_network_non_micro_hw_{headway}.csv` into `mtsm_data/lemon_grove/initial_network/`, and for headway 20 that is the frozen
  `initial_super_network_non_micro_hw_20.csv` (the fixed-route network at the base headway). This predates our changes.
  The startup check would report the file as changed afterwards. To decide: is the overwrite intended, or should
  the rebuilt file get its own name?
- **`hw_20_virstop_100` network: checked 2026-10-23, no effect on current results.**
  - `output_performance_metrics.create_nodes_emp_dict()` hard-codes `headway = 20`, `virstop = 100` and the
    `Data\0719_input\lemon_grove\initial_network` folder (lines 241, 247–251). It reads the network file only to collect
    the **set of node IDs**. Nodes with no assigned employment then get 0 employment (line 329). The function is called from
    the accessibility calculations (lines 614, 645, 1113), which feed the `wghted_acc_emp_{5,10,15}_min` columns.
  - This file dates from 2023-12-24. It has the **same 2269 nodes** as the network the scenario actually uses
    (`initial_super_network_micro_hw_10_virstop_75.csv`). It has 568 extra virtual-stop links, but their travel times and
    links are never used. So the employment values are the same either way.
  - Remaining risk: if a future scenario has a different node set, the accessibility numbers would be silently wrong.
    (Since Phase 1b the file is a frozen, checksummed input in `mtsm_data/lemon_grove/initial_network_0719/`, so it can no
    longer change unnoticed.) Fix later: take the node list from the network the scenario actually uses.
- ~~`output_performance_metrics.py` reads `pre_nodes.csv`, `final_land_use.csv`, the ActivitySim MGRA files and the
  node→MGRA mapping from outside the codebase~~: done in Phase 1b. They are frozen inputs in `mtsm_data/`.

## Backups and working files
- Copy of every folder the run modifies, taken before the first traced run (2026-10-22):
  `C:\Users\Autonomicity\AppData\Local\Temp\claude\d--Ritun-Siwei-Micro-Transit-FleetPy-SanDiego\4996e5fe-e9cb-4dfa-bfda-0aa05bccaa66\scratchpad\backup_pre_run`.
  This is a temp folder; copy it somewhere permanent if it is needed long term.
- The same scratchpad folder holds the I/O traces (`io_trace.tsv`, `io_trace_callers.tsv` with calling lines,
  `io_trace_mtsm.tsv` from the restructured run), the output sets of each test run (`out_*`) and the helper scripts:
  `trace_run.py` (copied to `tools/trace_run.py` on 2026-11-11) / `trace_run_callers.py` (I/O tracing), `snapshot_outputs.py`, `compare_runs.py`.
  The byte-for-byte comparison now lives in the repo as `tools/compare_reference.py`.
- `Bayesian_Optimization\Input_parameter\input_parameter.csv.bak_before_seed`: the parameter file before the
  `random_seed` column was added (Phase 1).
