# Moving TRA's Downtown San Diego inputs into `mtsm_data/downtown_sd/` (2026-12-17)

Branch `TRA_resubmission`. The second study area of the paper, moved the same way as Lemon Grove's new data
(`docs/new_lemon_grove_data_move.md`, 2026-11-26), with the I-35 fix applied at the move. This file records which
file of the new data went where, what was changed, and the checks.

## Source

- **Source:** `new_DT_data/downtown_sd/` (untracked, in `.git/info/exclude`; put there by the user on 2026-12-17;
  `super_network/` copied again the same day, because the first copy stopped after
  `initial_super_network_micro_only_virstop_100_EA.csv`), written by `TRA_input_data_prep`
  (https://github.com/ritunuci/TRA_input_data_prep).
- **TRA commit:** `2d55aea` (head of `main` on 2026-12-17). Downtown was built in the same TRA runs as Lemon Grove
  (file times equal to the minute: demand 2026-11-20 21:21, super-networks 2026-11-23 16:10, FleetPy network 16:25),
  and the scripts that built them have not changed since (`build_abm3_demand_files.py` 9e03c26,
  `build_period_super_networks.py` b68886b, `build_abm3_demand_samples.py` 92bb02a, all in 2d55aea). The 10 % and
  25 % samples (2026-11-27) are the committed sample script's (`--fractions 0.1 0.25`).
- **Not from a TRA commit:** `downtown_sd_20pct_trips_nodes_study_area_with_beta.csv` (2026-12-17 02:07): drawn by
  an uncommitted change of the sample script (the same `default_rng(42)` stream, continued after the 10 % and 25 %
  draws, drawn from the 25 % file keeping the 10 %). Not moved.
- **Seed:** `build_area` makes a new `np.random.default_rng(42)` for each area, so Downtown's draws do not depend on
  which areas a run built. Replayed and equal to the files: `rq_time`, the start and end nodes, the 10 betas (to the
  CSV's precision), `parking_dur_min` (drawn after the betas) and the 1 % debug sample. For the calibrator: 184,751
  trips written, 6,911 dropped for income 0 and 16,665 for no distinct end node (201,416 trips before the node
  draws), mean income per worker 81,410.0485025276 (the mean of `demand.csv`'s `income` in its row order, read
  exactly: the value that gives TRA's `bt_c_gas` bit for bit; summed in trip_id order it is 81,410.04850252757).
- **User's decisions (2026-12-17):** folder `downtown_sd` (TRA's name); the same periods and model day as Lemon
  Grove; `area_parameters.csv` and the FleetPy settings files start from Lemon Grove's; the first run on the 25 %
  file with `demand_upscaling`.
- **How:** a script in the session scratchpad (not in the repository). Copies are byte for byte (`shutil.copyfile`,
  compared afterwards with `filecmp.cmp(..., shallow=False)`); line endings as TRA wrote them (CRLF).

## Copied files (22)

Source paths relative to `new_DT_data/downtown_sd/`, destinations to `mtsm_data/downtown_sd/`; `<P>` is each of
`EA`, `AM`, `MD`, `PM`, `EV`. File numbers as in `docs/study_area_inputs.md`.

| # | Source | Destination | Rows |
|---|---|---|---|
| 2 | `demand/downtown_sd_trips_nodes_study_area_with_beta.csv` | `demand/demand.csv` | 184,751 |
| 2 | `demand/downtown_sd_25pct_trips_nodes_study_area_with_beta.csv` | `demand/demand_25pct.csv` | 46,188 |
| 2 | `demand/downtown_sd_10pct_trips_nodes_study_area_with_beta.csv` | `demand/demand_10pct.csv` | 18,475 |
| 4 | `super_network/initial_super_network_non_micro_hw_10_AM.csv` | `networks/super_network_frt.csv` | 3,188 |
| 9 | `super_network/initial_super_network_non_micro_hw_20_AM.csv` | `networks/super_network_frt_base_headway.csv` | 3,188 |
| 5 | `super_network/auto_edges_<P>.csv` | `networks/car_network_<P>.csv` | 2,255 each |
| 10 | `frt/frt_routes.csv` | `networks/frt_routes.csv` | 41 (21 routes) |
| 8 | `fleetpy_network/base/nodes.csv`, `edges.csv`, `crs.info` | `fleetpy/data/networks/downtown_sd_example_network/base/` | 800, 2,154 |
| 8 | `fleetpy_network/network_dynamics.csv` | `fleetpy/data/networks/downtown_sd_example_network/network_dynamics.csv` | switches at 0, 10800, 21600, 32400, 55800, 68400 s |
| 8 | `fleetpy_network/<t>/edges_td_att.csv` (6) | `fleetpy/data/networks/downtown_sd_example_network/<t>/edges_td_att.csv` | 2,154 each |
| 8 | `fleetpy_initial_vehicle_distribution/imbalanced.csv` | `fleetpy/data/fleetctrl/initial_vehicle_distribution/downtown_sd_example_network/imbalanced.csv` | nodes 480, 206, 591, 292, 52, 0.2 each |

The five period files of each FRT-only headway are byte-identical (checked), so the AM one stands for all, as for
Lemon Grove. The demand has `parking_dur_min` (TRA's `parking=True` for Downtown; Lemon Grove's file has none), which
the model reads (`choice.trip_costs`): Downtown's car trips pay parking.

## Written from the new data

- **File 3, `networks/super_network_micro_virstop_75_<P>.csv`** (6,438 rows each) from
  `super_network/initial_super_network_micro_hw_10_virstop_75_<P>.csv`, **with the I-35 fix:** TRA's microtransit
  links (type 4; 2,154 per period) held car time x 1.4 (`super_network_info.csv`: `micro_time_factor` 1.4; checked:
  every one exactly 1.4 x the car time of the same edge, the same distance). Each one's `travel_time` was set to the
  car time copied as text from `auto_edges_<P>.csv` (= `car_network_<P>.csv`; the edge of micro nodes `a`, `b` is
  walk nodes `a - 1154`, `b - 1154`, the offset from `super_network_info.csv`); every other line copied as bytes.
- **File 6, `networks/frt_links.csv`:** the type-1 lines of file 3 (AM) in file order, as bytes, under the header
  `from_node,to_node,distance (meters),travel_time,link_type,route` (CRLF): 326 links. The type-1 lines are the same
  in all five period files of file 3 and in files 4 and 9 (checked). SHA-256
  `85703d6b412a24eb24f0301bc60c136efdbf1708dfb31df2e19ef4593ff1f988`.

## From Lemon Grove (user's decision 3)

- `area_parameters.csv`: a byte copy of Lemon Grove's (ABM3 periods, model day 5:00-24:00, base headway 20, base
  fare $2.50, costs and parking rates as there).
- `fleetpy/data/vehicles/downtown_sd_vehtype.csv` (`vtype_name_full` `downtown_sd_vehtype`; capacity 8) and
  `fleetpy/studies/example_study/scenarios/downtown_sd_constant_config_ir.csv`, `..._ir_repo.csv`
  (`network_name` `downtown_sd_example_network`, `demand_name` `downtown_sd_example_demand`): Lemon Grove's with
  only these names changed.
- `final_network/`, `indiv_output/`, `initial_network/`, `output/`: empty, with a `.gitkeep` each.
- `mtsm_data/input_parameter/bo_base_config_downtown_sd_25pct.csv`: `bo_base_config_lemon_grove_25pct.csv` with
  `study_area` `downtown_sd` (the only difference: the frozen design, fleet 7, `micro`, `demand_upscaling` True on
  `demand/demand_25pct.csv`, share 0.25).
- The `study_area` description said "(only lemon_grove is supported)", stale since 2026-11-24; revised (user's request,
  2026-12-17) to "(e.g. lemon_grove or downtown_sd)" in this file and in the frozen model file
  (`mtsm_data/MANIFEST.csv` rewritten). Not yet in `bo_base_config_lemon_grove_25pct.csv`: the HPC job running with
  it (60682444) compares it byte for byte with its `base_config.csv` on `--resume`.

## Checks

- `tools/check_inputs.py --write downtown_sd`: `MANIFEST.csv`, 30 inputs (as Lemon Grove); `check_inputs.py`: all
  frozen inputs match.
- `tools/check_study_area.py downtown_sd` (with `MTSM_CONFIG_FILE` = the Downtown base file): 0 errors, 0 warnings;
  note: 478 trips depart outside the model's day (123 before 5:00, 355 after 24:00) and are not modelled.
  `lemon_grove` still 0 errors.

## First run (2026-12-17)

`run_examples_new_parking.py --config mtsm_data/input_parameter/bo_base_config_downtown_sd_25pct.csv` (frozen design,
fleet 7, `micro`, 25 % with `demand_upscaling`): 14:16 (Lemon Grove's 25 % run: about 9:40), converged at iteration 6.
45,710 of the 46,188 trips in the model's day; 7,863 travelers without a car.

| | FRT only (base design) | FRT and microtransit |
|---|---|---|
| car share | 0.5103 | 0.5066 |
| FRT share | 0.0149 | 0.0174 |
| walk only share | 0.4748 | 0.4673 |
| microtransit share | 0 | 0.0086 (1,592 trips) |
| `tot_sub` ($) | -323.29 | 2,502.24 |
| microtransit rejection rate | | 0.426 (AM 0.07, MD 0.52, PM 0.27) |

Observed shares (25 % file, Lemon Grove's grouping, the 2,178 trips of other modes left out): car 0.2980, FRT 0.0062,
walk only 0.6958 (full file: 0.2964 / 0.0061 / 0.6975 of 176,000). The betas are TRA's uncalibrated ones, so the mode
choice is to be calibrated for Downtown (next). Done 2026-12-18: the three demand files' betas drawn again at the
calibrated means (docs/progress.md, "Downtown's mode choice calibration and calibrated demand files"). With 7 vehicles, 43 % of the microtransit requests are rejected: the
optimizer's fleet-size range (2-7, set for Lemon Grove) is to be set for Downtown.

## Not moved (stay in `new_DT_data/downtown_sd/`)

TRA's build records and inputs, which the model does not read: the debug, 20 % sample, trace and dropped-trips
files (the trace and dropped files are for the calibrator); in `super_network/` the other headways, virtual-stop
shares 50 and 100, the `micro_only` files, the other periods of the FRT-only files, `super_network_info.csv`
(800 walk nodes incl. 70 freeway nodes, 354 FRT stops, microtransit offset 1154) and `inputs/`; `frt/` besides
`frt_routes.csv`; `network/` and `mapping/`.
