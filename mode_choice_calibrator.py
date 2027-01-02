"""Mode choice model calibration (branch modechoice-model-calibration, started 2026-12-14; per study area since
2026-12-17).

Calibrates the means of six betas so that MTSM's simulated mode shares of a study area match the observed ones
(AREAS[area]["mode_shares"]), with a single-objective Bayesian optimization (Ax / BoTorch, as the design optimizer).

    python mode_choice_calibrator.py --area AREA --check-betas         test (a): the betas at the area's
                                                                       sample_file_means = its demand_25pct.csv's
    python mode_choice_calibrator.py --area AREA --evaluate-current    test (b): one model run at the current means
    python mode_choice_calibrator.py --area AREA [--sobol N] [--trials N] [--config FILE] [--out DIR]   the calibration

AREA is a study area of AREAS (lemon_grove, downtown_sd, utc_ucsd). The user's decisions (2026-12-14/15; for Downtown
the same, 2026-12-17; for UTC / UCSD the same, 2027-01-02):
  - calibrated: the means of CALIBRATED (bt_t_0, bt_c_ivt, bt_t_wk, bt_f_wt, bt_f_ivt, bt_f_trfer). Not calibrated:
    bt_c_0 (stays 0; only bt_t_0 - bt_c_0 matters to the choice), the cost beta bt_c_gas (its 0.5 multiplier; bt_t_fr
    = bt_c_gas), and bt_m_wt / bt_m_ivt (microtransit only: no effect in the frt_only run). SDs and floors unchanged,
    except that the candidates' bt_t_0 has no floor (CANDIDATE_FLOORS; second calibration, 2026-12-15: a negative
    transit constant allowed);
  - each candidate: MTSM's frt_only scenario at the base design (base_frt_headway, base_frt_fare of the area file) on
    the area's demand_25pct.csv with the candidate's betas;
  - simulated shares: the evaluation file's rows car_mode_share (%), F_mode_share (%), W_mode_share (%), scenario
    column FRT_and_micro (the realized choices of the seed's draws);
  - objective (minimized): sum over car, FRT, walk only of |simulated - observed| / observed;
  - observed shares: hard-coded per area (AREAS).

How a candidate's betas are drawn. The betas are those of TRA_input_data_prep's build_abm3_demand_files.py
(github.com/ritunuci/TRA_input_data_prep, commit 2d55aea: BETAS, INCOME_FLOOR, and the draws in build_area), with the
same random numbers for every candidate:
  - one rng, np.random.default_rng(42), for all of the area's draws (build_area makes a new one for each area, so
    the draws do not depend on which areas a build run made). Before the betas it draws rq_time
    (integers(0, 1800, n)) and two uniforms for the start and end nodes (random(n), random(n)), where n is the number of
    trips left after the income-0 trips were dropped (the area's trips_before_node_draws). The trips are in trip_id
    order. The betas come next, after the trips without a distinct end node have been dropped;
  - for each column of BETAS in turn, n draws: max(normal(mean, sd), floor). bt_c_0 (sd 0) also uses up n draws;
  - the cost beta bt_c_gas has a mean per trip: 0.5 * mean_income / max(income, INCOME_FLOOR). Here income is the
    household income per worker and mean_income is the mean (unfloored) income of the trips written. It is
    hard-coded per area (AREAS), so it does not depend on which trips are drawn for;
  - bt_t_fr = bt_c_gas.
normal(mean, sd) is mean + sd * z, so every candidate gets the same z per trip and beta; only the means differ. The
draws are made for all trips of demand.csv in trip_id order (the build's trace file), then the rows of
demand_25pct.csv are taken. At the area's sample_file_means they equal the betas in its demand_25pct.csv (test (a)).
"""
import os

# numpy/scipy's linear algebra crashes in the fleetpy env with MKL's default threading (docs/open_issues.md I-27), as
# in Bayesian_optimization_script.py. Must be set before numpy is imported.
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")

import argparse
import csv
import json
import subprocess
import sys
import time

import numpy as np
import pandas as pd

import mtsm_paths as mtsm

SEED = 42  # build_abm3_demand_files.SEED

# cost beta mean uses max(income, INCOME_FLOOR) (user decision 2026-11-19); the income column keeps the real value
INCOME_FLOOR = 5000

# TRPartA_demand_files (commit 768dca4): (column, mean, sd, floor); the cost mean is per row (None here). The same
# for every area (TRA's BETAS)
BETAS = [("bt_c_0", 0.0, 0.0, 0.0),
         ("bt_c_ivt", 0.2, 0.047, 0.01),
         ("bt_c_gas", None, 0.377, 0.05),
         ("bt_t_0", 0.242, 0.04, 0.0),
         ("bt_t_wk", 0.3, 0.140, 0.01),
         ("bt_m_wt", 0.15, 0.022, 0.01),
         ("bt_f_wt", 0.15, 0.022, 0.01),
         ("bt_m_ivt", 0.15, 0.022, 0.01),
         ("bt_f_ivt", 0.15, 0.029, 0.01),
         ("bt_f_trfer", 0.5, 0.022, 0.01)]

# the demand file's beta columns, in its order
BETA_COLS = [c for c, *_ in BETAS] + ["bt_t_fr"]

# ---- the calibration ----
# the means calibrated (user's decision 2026-12-15), in this order
CALIBRATED = ["bt_t_0", "bt_c_ivt", "bt_t_wk", "bt_f_wt", "bt_f_ivt", "bt_f_trfer"]
CURRENT_MEANS = {c: m for c, m, _, _ in BETAS if c in CALIBRATED}
# bounds of the means (user's decision 2026-12-15, "fine for now"; test (c) used 0.2x to 5x the current means).
# bt_t_0: 0-5 in the first calibration (2026-12-15; its best candidates all at 0); -5 to 5 since the second (user's
# decision 2026-12-15: allow a negative bt_t_0). The same for every area
BOUNDS = {"bt_t_0": (-5.0, 5.0),
          "bt_c_ivt": (0.05, 0.3),
          "bt_t_wk": (0.05, 0.5),
          "bt_f_wt": (0.05, 0.3),
          "bt_f_ivt": (0.05, 0.3),
          "bt_f_trfer": (0.1, 3.0)}
# floors of the candidates' draws that differ from BETAS' (None: no floor). bt_t_0's floor 0 would cut a negative
# mean's draws to 0 (second calibration, 2026-12-15). At TRA's means no bt_t_0 draw is below 0 (Lemon Grove and
# Downtown), so test (a) holds there too
CANDIDATE_FLOORS = {"bt_t_0": None}

# The study areas (until 2026-12-17 the Lemon Grove constants LEMON_GROVE_MEAN_INCOME, LEMON_GROVE_MODE_SHARES,
# LEMON_GROVE_TRIPS_BEFORE_NODE_DRAWS, TRACE_FILE, SAMPLE_FILE_MEANS, with the same values):
#   mean_income: build_abm3_demand_files.py's mean (unfloored) income per worker of the trips written (demand.csv);
#   trips_written: demand.csv's rows; trips_before_node_draws: those + the trips dropped for no_distinct_end_node
#     (<area>_dropped_trips.csv);
#   trace_file: the build's trace file (request_id -> trip_id), for the trip_id order of the draws. NOT TRACKED:
#     new_LG_data/ and new_DT_data/ are in .git/info/exclude, so the calibrator works only where that folder exists
#     (user's decision 2026-12-15: kept so; a tracked file of the order was offered, not taken);
#   mode_shares: the observed shares, from the trip_mode column of demand_25pct.csv: car = DRIVEALONE + SHARED2 +
#     SHARED3, frt = WALK_LOC + WALK_PRM, walk_only = WALK; the trips of other modes left out (and then removed from
#     demand_25pct.csv); rounded to 4 decimals;
#   sample_file_means: the means of demand_25pct.csv's betas (as the candidates' are drawn, CANDIDATE_FLOORS).
AREAS = {
    "lemon_grove": {
        # hard-coded 2026-12-14 on the user's request; 42,698 trips
        "mean_income": 64785.74778834293,
        "trips_written": 42698,
        "trips_before_node_draws": 43225,  # + 527
        "trace_file": os.path.join(mtsm.CODE_ROOT, "new_LG_data", "lemon_grove", "demand",
                                   "lemon_grove_trips_trace.csv"),
        # 2026-12-14, of 10,532 trips: car 7,465, frt 35, walk only 3,032; the 142 trips of the other modes (TAXI,
        # BIKE, TNC_SINGLE, EBIKE, SCH_BUS) were then removed from demand_25pct.csv (10,674 trips before)
        "mode_shares": {"car": 0.7088, "frt": 0.0033, "walk_only": 0.2879},
        # since 2026-12-16 the second calibration's best (trial 164) with bt_f_trfer 0.5 (user's decision 2026-12-16:
        # it has no effect on the shares there; 0.5 as before). Until then TRA's means (BETAS)
        "sample_file_means": {"bt_t_0": -0.7541360826507066, "bt_c_ivt": 0.1407016726770594,
                              "bt_t_wk": 0.24874800167282618, "bt_f_wt": 0.2807871732489861,
                              "bt_f_ivt": 0.17742059167784285, "bt_f_trfer": 0.5},
    },
    "downtown_sd": {
        # 2026-12-17 (docs/new_downtown_data_move.md): replayed from TRA's files; 184,751 trips. mean_income: the mean
        # of demand.csv's income in the file's row order (read exactly), the value that gives TRA's bt_c_gas bit for
        # bit (test (a)); in trip_id order the sum rounds to 81410.04850252757, which differs in the last digits
        "mean_income": 81410.0485025276,
        "trips_written": 184751,
        "trips_before_node_draws": 201416,  # + 16,665
        "trace_file": os.path.join(mtsm.CODE_ROOT, "new_DT_data", "downtown_sd", "demand",
                                   "downtown_sd_trips_trace.csv"),
        # user's decision 2026-12-17, of 44,010 trips: car 13,116, frt 271, walk only 30,623; the 2,178 trips of the
        # other modes (BIKE 1,368, TAXI 272, TNC_SINGLE 290, TNC_SHARED 130, EBIKE 73, KNR_PRM 21, SCH_BUS 16,
        # ESCOOTER 5, PNR_PRM 2, WALK_MIX 1) then removed from demand_25pct.csv (46,188 trips before). The full
        # demand.csv gives 0.2964 / 0.0061 / 0.6975 of 176,000
        "mode_shares": {"car": 0.2980, "frt": 0.0062, "walk_only": 0.6958},
        # since 2026-12-18 the calibration's trial 390 with bt_f_trfer 0.5 (user's decision 2026-12-18; trial 390:
        # 1.7484155004673687; no effect on the shares at the base design). Until then TRA's means (BETAS)
        "sample_file_means": {"bt_t_0": -1.7503085316135545, "bt_c_ivt": 0.15277831798783048,
                              "bt_t_wk": 0.3222723743702649, "bt_f_wt": 0.2776187875763002,
                              "bt_f_ivt": 0.3, "bt_f_trfer": 0.5},
    },
    "utc_ucsd": {
        # 2027-01-02 (docs/new_utc_ucsd_data_move.md): TRA_input_data_prep dd1941b (its draws unchanged since 2d55aea);
        # 141,610 trips. mean_income: TRA's, the mean of the build's income column with the 13,439 zeros of the kept
        # group-quarters trips (UCSD dorms; the same in file and in trip_id order). Since the move demand.csv has 5000
        # for those zeros (user's decision 2027-01-02; the draws use max(income, INCOME_FLOOR), so the same betas); the
        # mean stays TRA's (user, 2027-01-02; 70,528.0 with 5000 for the zeros)
        "mean_income": 70053.52274508963,
        "trips_written": 141610,
        "trips_before_node_draws": 152307,  # + 10,697
        "trace_file": os.path.join(mtsm.CODE_ROOT, "new_utc_ucsd_data", "utc_ucsd", "demand",
                                   "utc_ucsd_trips_trace.csv"),
        # 2027-01-02, of 34,485 trips: car 18,109, frt 1,009, walk only 15,367; the 917 trips of the other modes (BIKE
        # 560, TAXI 158, TNC_SINGLE 88, EBIKE 52, KNR_PRM 17, WALK_MIX 12, SCH_BUS 11, KNR_LOC 10, ESCOOTER 4, PNR_PRM 3,
        # PNR_LOC 1, KNR_MIX 1) removed from demand_25pct.csv at the move (35,402 trips before; WALK_MIX: user's
        # decision). The full demand.csv gives 0.5219 / 0.0292 / 0.4489 of 137,720
        "mode_shares": {"car": 0.5251, "frt": 0.0293, "walk_only": 0.4456},
        # TRA's means (BETAS): not calibrated yet
        "sample_file_means": dict(CURRENT_MEANS),
    },
}

SAMPLE_REL = "demand/demand_25pct.csv"  # the demand file the candidates are drawn for (its rows, the candidate's betas)
SAMPLE_SHARE = 0.25  # demand_sample_share of the candidate's run (x 4 is exact, so the shares do not change)
# the candidate's demand file, rewritten for every candidate: under mtsm_data/<area>/ (sample_demand_file must be
# there), in output/ (ignored by git)
CANDIDATE_DEMAND_REL = "output/mode_choice_calibration_demand.csv"
FROZEN_CONFIG = os.path.join(mtsm.INPUT_PARAMETER_DIR, "mtsm_constant_configurations.csv")
# the base model file per area when --config is not given (the candidates' model file is a copy with the frt_only run;
# candidate_config): Lemon Grove the frozen file (as in its calibrations), Downtown and UTC / UCSD their 25 % base files
DEFAULT_CONFIG = {"lemon_grove": FROZEN_CONFIG,
                  "downtown_sd": os.path.join(mtsm.INPUT_PARAMETER_DIR, "bo_base_config_downtown_sd_25pct.csv"),
                  "utc_ucsd": os.path.join(mtsm.INPUT_PARAMETER_DIR, "bo_base_config_utc_ucsd_25pct.csv")}

# the evaluation file's rows of the simulated shares, in the scenario column
EVAL_COLUMN = "FRT_and_micro"
SHARE_ROWS = {"car": "car_mode_share (%)", "frt": "F_mode_share (%)", "walk_only": "W_mode_share (%)"}

RESULT_FIELDS = (["trial", "generator"] + CALIBRATED + ["sim_" + m for m in SHARE_ROWS]
                 + ["objective", "run_s", "finished"])


def area_file(area, rel):
    """mtsm_data/<area>/<rel>"""
    return os.path.join(mtsm.MTSM_DIR, area, *rel.split("/"))


def default_out(area):
    return os.path.join(mtsm.MTSM_DIR, "mode_choice_calibration_output", "calibration_%s" % area)


def draw_betas(income, rng, mean_income, means=None, floors=None):
    """The betas of n trips, as build_abm3_demand_files.build_area draws them.

    income: pandas Series of the trips' income per worker, in the order of the draws (trip_id order there).
    rng: a np.random.Generator in the state it has when the betas are drawn.
    mean_income: the area's mean income in the cost-beta mean (AREAS).
    means: {column: mean} replacing BETAS' means (not bt_c_gas, whose mean is per trip); default none.
    floors: {column: floor} replacing BETAS' floors (None: no floor); default none.
    Returns a DataFrame with the columns BETA_COLS and income's index.
    """
    means = dict(means or {})
    floors = dict(floors or {})
    if "bt_c_gas" in means or set(means) - {c for c, *_ in BETAS}:
        raise ValueError("means: not a beta with one mean: %s" % sorted(means))
    if set(floors) - {c for c, *_ in BETAS}:
        raise ValueError("floors: not a beta: %s" % sorted(floors))
    n = len(income)
    t = pd.DataFrame(index=income.index)
    beta_income = np.maximum(income.values, INCOME_FLOOR)
    for col, mean, sd, floor in BETAS:
        mean = means.get(col, mean)
        floor = floors.get(col, floor)
        m = 0.5 * mean_income / beta_income if mean is None else mean
        draws = rng.normal(m, sd, n)
        t[col] = draws if floor is None else np.maximum(draws, floor)
    t["bt_t_fr"] = t.bt_c_gas
    return t


def beta_rng(trips_before_node_draws):
    """np.random.default_rng(SEED) in the state it has when build_abm3_demand_files.py draws an area's betas."""
    rng = np.random.default_rng(SEED)
    n = trips_before_node_draws
    rng.integers(0, 1800, n)  # rq_time
    rng.random(n), rng.random(n)  # start and end nodes
    return rng


class SampleBetas:
    """The area's sample file's rows with any means: the draws for all trips in trip_id order, the sample's rows
    taken."""

    def __init__(self, area):
        a = AREAS[area]
        self.mean_income = a["mean_income"]
        self.trips_before_node_draws = a["trips_before_node_draws"]
        full_file = area_file(area, "demand/demand.csv")
        self.sample_file = area_file(area, SAMPLE_REL)
        full = pd.read_csv(full_file, usecols=["request_id", "income"], float_precision="round_trip")
        trace = pd.read_csv(a["trace_file"], usecols=["request_id", "trip_id"])
        if len(full) != a["trips_written"] or len(trace) != len(full):
            sys.exit("ERROR: %s and %s do not match the build (%d trips)"
                     % (full_file, a["trace_file"], a["trips_written"]))
        t = full.merge(trace, on="request_id", validate="one_to_one").sort_values("trip_id")
        self.income = t.income.reset_index(drop=True)
        self.request_ids = t.request_id.values
        with open(self.sample_file, "rb") as f:
            b = f.read()
        if not b.endswith(b"\r\n") or b.count(b"\r\n") != b.count(b"\n"):
            sys.exit("ERROR: %s: expected CRLF line endings" % self.sample_file)
        self.lines = b[:-2].decode("utf-8").split("\r\n")
        self.header = self.lines[0].split(",")
        if '"' in b.decode("utf-8"):
            sys.exit("ERROR: %s has quoted fields" % self.sample_file)
        self.beta_idx = [self.header.index(c) for c in BETA_COLS]
        self.rid_idx = self.header.index("request_id")

    def text(self, means=None):
        """The sample file's text (CRLF) with the betas drawn at these means (and CANDIDATE_FLOORS)."""
        b = draw_betas(self.income, beta_rng(self.trips_before_node_draws), self.mean_income, means=means,
                       floors=CANDIDATE_FLOORS)
        values = {c: dict(zip(self.request_ids, b[c].values)) for c in BETA_COLS}
        out = [self.lines[0]]
        for line in self.lines[1:]:
            f = line.split(",")
            rid = int(f[self.rid_idx])
            for c, i in zip(BETA_COLS, self.beta_idx):
                f[i] = repr(float(values[c][rid]))
            out.append(",".join(f))
        return "\r\n".join(out) + "\r\n"


def read_params(path):
    """{parameter_name: parameter_value} of a parameter file (model file or area file)."""
    with open(path, newline="") as f:
        return {row[0]: row[1] for row in list(csv.reader(f))[1:]}


def candidate_config(area, base_config, path):
    """Write the candidates' model file: a copy of base_config with the frt_only run at the base design on the
    candidate's demand file. The same file serves every candidate (only the demand file changes)."""
    area_params = read_params(area_file(area, "area_parameters.csv"))
    values = {"microtransit_running_scenarios": "frt_only",
              "frt_headway": area_params["base_frt_headway"],
              "transit_fare": area_params["base_frt_fare"],
              "demand_upscaling": "True",
              "demand_sample_share": str(SAMPLE_SHARE),
              "sample_demand_file": CANDIDATE_DEMAND_REL}
    with open(base_config, newline="") as f:
        rows = list(csv.reader(f))
    if read_params(base_config).get("study_area") != area:
        sys.exit("ERROR: %s: study_area must be %s" % (base_config, area))
    for row in rows[1:]:
        if row[0] in values:
            row[1] = values.pop(row[0])
    if values:
        sys.exit("ERROR: not in %s: %s" % (base_config, sorted(values)))
    with open(path, "w", newline="") as f:
        csv.writer(f, lineterminator="\r\n").writerows(rows)
    return path


def run_model(area, config_file, log_file):
    """Run MTSM with config_file; its output goes to log_file. Returns the simulated shares {car, frt, walk_only}."""
    evaluation_file = mtsm.evaluation_file(area)
    if os.path.exists(evaluation_file):
        os.remove(evaluation_file)  # a failed run must never hand over an earlier run's shares
    env = dict(os.environ)
    env.pop("MTSM_CONFIG_FILE", None)
    env.pop("PYTHONPATH", None)
    with open(log_file, "w") as log:
        r = subprocess.run([sys.executable, os.path.join(mtsm.CODE_ROOT, "run_examples_new_parking.py"),
                            "--config", config_file], cwd=mtsm.CODE_ROOT, env=env, stdout=log,
                           stderr=subprocess.STDOUT)
    if r.returncode != 0 or not os.path.isfile(evaluation_file):
        raise RuntimeError("the model run failed (exit code %d); see %s" % (r.returncode, log_file))
    with open(evaluation_file, newline="") as f:
        rows = {row["metric_name"]: row[EVAL_COLUMN] for row in csv.DictReader(f)}
    if rows.get("microtransit") != "frt_only":
        raise RuntimeError("the evaluation file is not of a frt_only run: %s" % evaluation_file)
    shares = {m: float(rows[r]) for m, r in SHARE_ROWS.items()}
    if abs(sum(shares.values()) - 1) > 1e-9:
        raise RuntimeError("the shares do not add up to 1: %s" % shares)
    return shares


def objective(shares, observed):
    """sum over the modes of |simulated - observed| / observed (user's decision 2026-12-14)."""
    return sum(abs(shares[m] - observed[m]) / observed[m] for m in observed)


class Evaluator:
    """Runs candidates: writes the demand file, runs the model, logs one row per candidate in evaluations.csv."""

    def __init__(self, area, out_dir, base_config):
        if os.path.isdir(out_dir) and any(files for _, _, files in os.walk(out_dir)):
            sys.exit("ERROR: %s already has files (an earlier run?). Move or rename it first." % out_dir)
        self.area = area
        self.observed = AREAS[area]["mode_shares"]
        self.out_dir = out_dir
        self.log_dir = os.path.join(out_dir, "model_logs")
        os.makedirs(self.log_dir, exist_ok=True)
        self.config_file = candidate_config(area, base_config, os.path.join(out_dir, "candidate_config.csv"))
        self.sample = SampleBetas(area)
        self.candidate_demand_file = area_file(area, CANDIDATE_DEMAND_REL)
        self.results_file = os.path.join(out_dir, "evaluations.csv")
        with open(self.results_file, "w", newline="") as f:
            csv.writer(f, lineterminator="\r\n").writerow(RESULT_FIELDS)
        self.best = None

    def __call__(self, trial, generator, means):
        t0 = time.time()
        with open(self.candidate_demand_file, "w", newline="") as f:
            f.write(self.sample.text(means))
        shares = run_model(self.area, self.config_file, os.path.join(self.log_dir, "trial_%04d.txt" % trial))
        value = objective(shares, self.observed)
        run_s = time.time() - t0
        row = [trial, generator] + [repr(means[c]) for c in CALIBRATED] + [repr(shares[m]) for m in SHARE_ROWS] \
            + [repr(value), "%.1f" % run_s, time.strftime("%Y-%m-%d %H:%M:%S")]
        with open(self.results_file, "a", newline="") as f:
            csv.writer(f, lineterminator="\r\n").writerow(row)
        if self.best is None or value < self.best["objective"]:
            self.best = {"trial": trial, "means": dict(means), "shares": shares, "objective": value}
            with open(os.path.join(self.out_dir, "best.json"), "w", newline="") as f:
                f.write(json.dumps(self.best, indent=1).replace("\n", "\r\n") + "\r\n")
        print("trial %d (%s): objective %.4f; car %.4f, frt %.4f, walk %.4f; %.0f s"
              % (trial, generator, value, shares["car"], shares["frt"], shares["walk_only"], run_s), flush=True)
        return value


def check_betas(area):
    """Test (a): at the area's sample_file_means the candidate's betas equal its demand_25pct.csv byte for byte."""
    sample = SampleBetas(area)
    text = sample.text(AREAS[area]["sample_file_means"])
    with open(sample.sample_file, "rb") as f:
        same = f.read() == text.encode("utf-8")
    print("%s: betas at sample_file_means vs %s: %s"
          % (area, sample.sample_file, "IDENTICAL (byte for byte)" if same else "DIFFERENT"))
    return same


def calibrate(area, evaluate, n_sobol, n_trials):
    """The Bayesian optimization: n_sobol Sobol candidates, then a GP with log noisy expected improvement."""
    from ax.modelbridge.generation_strategy import GenerationStep, GenerationStrategy
    from ax.modelbridge.registry import Models
    from ax.service.ax_client import AxClient, ObjectiveProperties
    from botorch.acquisition.logei import qLogNoisyExpectedImprovement

    gs = GenerationStrategy(steps=[
        GenerationStep(model=Models.SOBOL, num_trials=n_sobol, min_trials_observed=n_sobol,
                       model_kwargs={"seed": SEED}),
        GenerationStep(model=Models.BOTORCH_MODULAR, num_trials=-1,
                       model_kwargs={"botorch_acqf_class": qLogNoisyExpectedImprovement})])
    ax = AxClient(generation_strategy=gs, random_seed=SEED, verbose_logging=False)
    ax.create_experiment(
        name="mode_choice_calibration_%s" % area,
        parameters=[{"name": c, "type": "range", "bounds": list(BOUNDS[c]), "value_type": "float"}
                    for c in CALIBRATED],
        objectives={"objective": ObjectiveProperties(minimize=True)})
    for _ in range(n_trials):
        means, trial = ax.get_next_trial()
        generator = "sobol" if trial < n_sobol else "botorch"
        try:
            value = evaluate(trial, generator, means)
        except RuntimeError as e:
            ax.log_trial_failure(trial)
            sys.exit("ERROR in trial %d: %s" % (trial, e))
        ax.complete_trial(trial_index=trial, raw_data={"objective": (value, None)})
    ax.save_to_json_file(os.path.join(evaluate.out_dir, "ax_client.json"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--area", required=True, choices=sorted(AREAS), help="the study area")
    ap.add_argument("--check-betas", action="store_true", help="test (a): the betas at the area's sample_file_means")
    ap.add_argument("--evaluate-current", action="store_true", help="test (b): one run at the current means")
    ap.add_argument("--sobol", type=int, default=20, help="Sobol candidates before the GP (default 20)")
    ap.add_argument("--trials", type=int, default=100, help="candidates in all (default 100)")
    ap.add_argument("--config", help="base model file (default: Lemon Grove the frozen one, the other areas "
                                     "bo_base_config_<area>_25pct.csv); its study_area must be --area")
    ap.add_argument("--out", help="results folder (default mode_choice_calibration_output/calibration_<area>); "
                                  "must be empty")
    args = ap.parse_args()

    if args.check_betas:
        sys.exit(0 if check_betas(args.area) else 1)
    out = args.out or default_out(args.area)
    evaluate = Evaluator(args.area, out, args.config or DEFAULT_CONFIG[args.area])
    print("%s: results in %s; observed shares %s" % (args.area, out, AREAS[args.area]["mode_shares"]))
    if args.evaluate_current:
        evaluate(0, "current", dict(CURRENT_MEANS))
        return
    print("bounds: %s" % {c: tuple(round(v, 4) for v in b) for c, b in BOUNDS.items()})
    calibrate(args.area, evaluate, args.sobol, args.trials)
    print("best: %s" % evaluate.best)


if __name__ == "__main__":
    main()
