# Moving TRA's UTC / UCSD inputs into `mtsm_data/utc_ucsd/` (2027-01-02)

Branch `TRA_resubmission`. The third study area of the paper, moved as Downtown's were
(`docs/new_downtown_data_move.md`, 2026-12-17), with the I-35 fix applied at the move. This file records which file
of the new data went where, what was changed, and the checks.

## Source

- **Source:** `new_utc_ucsd_data/utc_ucsd/` (untracked, in `.git/info/exclude`; put there by the user on 2027-01-02),
  written by `TRA_input_data_prep` (https://github.com/ritunuci/TRA_input_data_prep).
- **TRA commit:** `dd1941b` ("Add the UTC / UCSD study area to the pipeline", 2026-12-22; head of `main` on
  2027-01-02). Lemon Grove's and Downtown's outputs are unchanged by it (TRA checked them byte for byte). TRA's
  choices for this area (its `CLAUDE.md`): area chosen for high FRT use (158 MGRA15 zones, 5.10 sq mi, all six Blue
  Line stations inside); 8 campus road links kept as streets; zones without a pickup node use the nearest pickup node
  along the streets; the peak-only FRT routes 60 and 985 dropped (13 routes left: 30, 31, 41, 101, 105, 201, 202,
  204, 237, 478, 479, 510, 921); `parking_dur_min` as in Downtown; **income-0 trips from group quarters (UCSD dorm
  students) kept** (`keep_gq_income0`; 13,439 rows), the other income-0 trips dropped (1,912). TRA's cost beta uses
  max(income, 5,000); its `mean_income` (over the trips written, zeros included) is 70,053.5.
- **Build facts** (`super_network/super_network_info.csv`): 725 walk nodes (713 street, 12 freeway), 192 FRT stops
  (725-916), microtransit offset 917, 1,699 car edges, 1,680 local edges, `micro_time_factor` 1.4, virtual stops 75 %:
  536. Demand: 141,610 trips written (154,219 inside; 1,912 dropped for income 0, 10,697 for no distinct end node);
  samples 10 / 20 / 25 %: 14,161 / 28,322 / 35,402 (nested; checked).
- **User's decisions (2027-01-02):** folder `utc_ucsd` (TRA's name); the microtransit speed fix (I-35); the trip
  modes filtered as in Lemon Grove and Downtown (WALK_MIX removed too); `area_parameters.csv` from Downtown (parking
  rates $1 per started 30 min in AM / PM, $0.50 off-peak; base FRT headway 20 min, base fare $2.50); **income 0 set
  to 5,000 in the `income` column** (consistent with the $5,000 floor of the betas' draw; the column is read only
  into the per-traveler output, so no result changes).
  The mean income of the cost beta stays TRA's 70,053.5 (zeros included; user, 2027-01-02): the calibrator replays
  TRA's betas with it, as for the other areas. It is therefore not the mean of the `income` column as it now is
  (70,528.0 with 5,000 for the zeros; every cost beta would be 0.68 % higher).
- **How:** a script in the session scratchpad (not in the repository). Copies are byte for byte (`shutil.copyfile`,
  compared afterwards with `filecmp.cmp(..., shallow=False)`); the edited files keep TRA's bytes except the edited
  fields (checked line by line); line endings as TRA wrote them (CRLF).

## Copied files (22)

Source paths relative to `new_utc_ucsd_data/utc_ucsd/`, destinations to `mtsm_data/utc_ucsd/`; `<P>` is each of
`EA`, `AM`, `MD`, `PM`, `EV`. File numbers as in `docs/study_area_inputs.md`.

| # | Source | Destination | Rows |
|---|---|---|---|
| 4 | `super_network/initial_super_network_non_micro_hw_10_AM.csv` | `networks/super_network_frt.csv` | 2,241 |
| 9 | `super_network/initial_super_network_non_micro_hw_20_AM.csv` | `networks/super_network_frt_base_headway.csv` | 2,241 |
| 5 | `super_network/auto_edges_<P>.csv` | `networks/car_network_<P>.csv` | 1,699 each |
| 10 | `frt/frt_routes.csv` | `networks/frt_routes.csv` | 21 (13 routes) |
| 8 | `fleetpy_network/base/nodes.csv`, `edges.csv`, `crs.info` | `fleetpy/data/networks/utc_ucsd_example_network/base/` | 725, 1,680 |
| 8 | `fleetpy_network/network_dynamics.csv` | `fleetpy/data/networks/utc_ucsd_example_network/network_dynamics.csv` | switches at 0, 10800, 21600, 32400, 55800, 68400 s |
| 8 | `fleetpy_network/<t>/edges_td_att.csv` (6) | `fleetpy/data/networks/utc_ucsd_example_network/<t>/edges_td_att.csv` | 1,680 each |
| 8 | `fleetpy_initial_vehicle_distribution/imbalanced.csv` | `fleetpy/data/fleetctrl/initial_vehicle_distribution/utc_ucsd_example_network/imbalanced.csv` | nodes 350, 248, 483, 153, 71, 0.2 each |

The five period files of each FRT-only headway are byte-identical (checked), so the AM one stands for all.

## Written from the new data

- **File 2, the demand files** (income 0 -> 5,000: the field `0.0` written `5000.0`, nothing else changed):

  | Source (`demand/`) | Destination | Rows | income 0 -> 5,000 | other modes removed |
  |---|---|---|---|---|
  | `utc_ucsd_trips_nodes_study_area_with_beta.csv` | `demand/demand.csv` | 141,610 | 13,439 | none |
  | `utc_ucsd_25pct_trips_nodes_study_area_with_beta.csv` | `demand/demand_25pct.csv` | 34,485 (35,402 before) | 3,169 | 917 |
  | `utc_ucsd_10pct_trips_nodes_study_area_with_beta.csv` | `demand/demand_10pct.csv` | 14,161 | 1,302 | none |

  Modes kept in `demand_25pct.csv` (as in Lemon Grove and Downtown): car = DRIVEALONE 12,755 + SHARED2 3,404 +
  SHARED3 1,950; FRT = WALK_PRM 525 + WALK_LOC 484; walk only = WALK 15,367. Removed (917): BIKE 560, TAXI 158,
  TNC_SINGLE 88, EBIKE 52, KNR_PRM 17, WALK_MIX 12 (user: removed), SCH_BUS 11, KNR_LOC 10, ESCOOTER 4, PNR_PRM 3,
  PNR_LOC 1, KNR_MIX 1. Observed shares of the kept trips: car 0.5251, FRT 0.0293, walk only 0.4456. `demand.csv`
  and `demand_10pct.csv` keep all modes, as in the other two areas.
  The betas are TRA's (uncalibrated); they are redrawn after the calibration.
- **File 3, `networks/super_network_micro_virstop_75_<P>.csv`** (4,993 rows each) from
  `super_network/initial_super_network_micro_hw_10_virstop_75_<P>.csv`, **with the I-35 fix:** TRA's microtransit
  links (type 4; 1,680 per period) held car time x 1.4 (checked: every one 1.4 x the car time of the same edge, the
  same distance text). Each one's `travel_time` was set to the car time copied as text from `auto_edges_<P>.csv`
  (the edge of micro nodes `a`, `b` is walk nodes `a - 917`, `b - 917`); every other line unchanged (checked).
- **File 6, `networks/frt_links.csv`:** the type-1 lines of file 3 (AM) in file order, as bytes, under the header
  `from_node,to_node,distance (meters),travel_time,link_type,route` (CRLF): 177 links. The type-1 lines are the same
  in all five period files of file 3 and in files 4 and 9 (checked). SHA-256
  `71a4ed039d8748841465701b3e9e4d7d18a31d05403f858313162659c3b258e0`.

## From Downtown

- `area_parameters.csv`: a byte copy of Downtown's (which is a byte copy of Lemon Grove's: ABM3 periods, model day
  5:00-24:00, base headway 20, base fare $2.50, costs and parking rates; Lemon Grove's demand has no parking durations,
  so only Downtown and UTC / UCSD pay parking).
- `fleetpy/data/vehicles/utc_ucsd_vehtype.csv` and
  `fleetpy/studies/example_study/scenarios/utc_ucsd_constant_config_ir.csv`, `..._ir_repo.csv`: Downtown's with
  `downtown_sd` replaced by `utc_ucsd` (1, 2 and 2 times).
- `final_network/`, `indiv_output/`, `initial_network/`, `output/`: empty, with a `.gitkeep` each.
- `optimizer_settings.csv`: Downtown's bounds, with `fleet_size_max` and `ref_point_subsidy` empty (not decided yet:
  the optimizer does not start), `ref_point_logsum` 0.
- `mtsm_data/input_parameter/bo_base_config_utc_ucsd_25pct.csv`: `bo_base_config_downtown_sd_25pct.csv` with
  `study_area` `utc_ucsd` (description "(e.g. lemon_grove or downtown_sd or utc_ucsd)"): the frozen design, fleet
  7, `micro`, `demand_upscaling` True on `demand/demand_25pct.csv`, share 0.25, and the current settings (wait limit
  1500 s, detour 50 %, rejection penalty $5, 20 iterations, I-57 on).

## Checks

- `tools/check_inputs.py --write utc_ucsd`: `MANIFEST.csv`, 30 inputs (as the other two areas); the shared manifest
  unchanged; `check_inputs.py`: all frozen inputs match.
- `tools/check_study_area.py utc_ucsd` (with `MTSM_CONFIG_FILE` = the UTC / UCSD base file): 0 errors, 0 warnings;
  note: 384 trips of `demand_25pct.csv` depart outside the model's day (96 before 5:00, 288 after 24:00) and are not
  modelled.

## First run (2027-01-02)

`run_examples_new_parking.py --config mtsm_data/input_parameter/bo_base_config_utc_ucsd_25pct.csv` (frozen design,
fleet 7, `micro`, 25 % with `demand_upscaling`; code `90945e8`, C++ router): 4:57, converged at iteration 7 (two
passes in a row). 34,101 of the 34,485 trips in the model's day; 8,504 travelers without a car.

| | FRT only (base design) | FRT and microtransit |
|---|---|---|
| car share | 0.5600 | 0.5543 |
| FRT share | 0.0199 | 0.0223 |
| walk only share | 0.4200 | 0.4183 |
| microtransit share | 0 | 0.0047 (700 trips) |
| `tot_sub` ($) | -2,817.50 | 2,622.26 |
| microtransit rejection rate | | 0.163 (peak 0.02, off-peak 0.22); 120 rejected travelers |

Observed shares (25 % file, in the model's day): car 0.5251, FRT 0.0291, walk only 0.4458. The betas are TRA's
uncalibrated ones: the model has too many car trips and too few FRT trips, so the mode choice is to be calibrated
for UTC / UCSD (next). At fleet 7 the rejection rate (0.16) is far below Downtown's (0.43) at the same fleet.

## Not moved (stay in `new_utc_ucsd_data/utc_ucsd/`)

TRA's build records and inputs, which the model does not read: the debug, 20 % sample, trace and dropped-trips
files (the trace and dropped files are for the calibrator); in `super_network/` the other headways, virtual-stop
shares 50 and 100, the `micro_only` files, the other periods of the FRT-only files, `super_network_info.csv` and
`inputs/`; `frt/` besides `frt_routes.csv`; `network/` and `mapping/`.
