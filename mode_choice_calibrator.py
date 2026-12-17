"""Mode choice model calibration (branch modechoice-model-calibration, started 2026-12-14).

Calibrates the means of six betas so that MTSM's simulated mode shares match the observed ones
(LEMON_GROVE_MODE_SHARES), with a single-objective Bayesian optimization (Ax / BoTorch, as the design optimizer).

    python mode_choice_calibrator.py --check-betas         test (a): the betas at SAMPLE_FILE_MEANS = demand_25pct.csv's
    python mode_choice_calibrator.py --evaluate-current    test (b): one model run at the current means
    python mode_choice_calibrator.py [--sobol N] [--trials N] [--config FILE] [--out DIR]   the calibration

The user's decisions (2026-12-14/15):
  - calibrated: the means of CALIBRATED (bt_t_0, bt_c_ivt, bt_t_wk, bt_f_wt, bt_f_ivt, bt_f_trfer). Not calibrated:
    bt_c_0 (stays 0; only bt_t_0 - bt_c_0 matters to the choice), the cost beta bt_c_gas (its 0.5 multiplier; bt_t_fr
    = bt_c_gas), and bt_m_wt / bt_m_ivt (microtransit only: no effect in the frt_only run). SDs and floors unchanged,
    except that the candidates' bt_t_0 has no floor (CANDIDATE_FLOORS; second calibration, 2026-12-15: a negative
    transit constant allowed);
  - each candidate: MTSM's frt_only scenario at the base design (base_frt_headway, base_frt_fare of the area file) on
    demand_25pct.csv with the candidate's betas;
  - simulated shares: the evaluation file's rows car_mode_share (%), F_mode_share (%), W_mode_share (%), scenario
    column FRT_and_micro (the realized choices of the seed's draws);
  - objective (minimized): sum over car, FRT, walk only of |simulated - observed| / observed;
  - observed shares: the hard-coded LEMON_GROVE_MODE_SHARES.

How a candidate's betas are drawn. The betas are those of TRA_input_data_prep's build_abm3_demand_files.py
(github.com/ritunuci/TRA_input_data_prep, commit 2d55aea: BETAS, INCOME_FLOOR, and the draws in build_area), with the
same random numbers for every candidate:
  - one rng, np.random.default_rng(42), for all of the area's draws. Before the betas it draws rq_time
    (integers(0, 1800, n)) and two uniforms for the start and end nodes (random(n), random(n)), where n is the number of
    trips left after the income-0 trips were dropped (LEMON_GROVE_TRIPS_BEFORE_NODE_DRAWS). The trips are in trip_id
    order. The betas come next, after the trips without a distinct end node have been dropped;
  - for each column of BETAS in turn, n draws: max(normal(mean, sd), floor). bt_c_0 (sd 0) also uses up n draws;
  - the cost beta bt_c_gas has a mean per trip: 0.5 * mean_income / max(income, INCOME_FLOOR). Here income is the
    household income per worker and mean_income is the mean (unfloored) income of the trips written. Here it is
    hard-coded for Lemon Grove (LEMON_GROVE_MEAN_INCOME), so it no longer depends on which trips are drawn for;
  - bt_t_fr = bt_c_gas.
normal(mean, sd) is mean + sd * z, so every candidate gets the same z per trip and beta; only the means differ. The
draws are made for all trips of demand.csv in trip_id order (the build's trace file), then the rows of
demand_25pct.csv are taken. At SAMPLE_FILE_MEANS they equal the betas in demand_25pct.csv (test (a)); until
2026-12-16 those were the current means (BETAS).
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

# mean_income of build_abm3_demand_files.py for Lemon Grove: the mean (unfloored) income per worker of the 42,698 trips
# written (mtsm_data/lemon_grove/demand/demand.csv); hard-coded 2026-12-14 on the user's request
LEMON_GROVE_MEAN_INCOME = 64785.74778834293

# Lemon Grove mode shares (hard-coded 2026-12-14 on the user's request), from the trip_mode column of
# mtsm_data/lemon_grove/demand/demand_25pct.csv (10,674 trips):
#   car       = DRIVEALONE + SHARED2 + SHARED3   7,465 trips
#   frt       = WALK_LOC + WALK_PRM                 35 trips
#   walk_only = WALK                             3,032 trips
# the 142 trips of the other modes (TAXI, BIKE, TNC_SINGLE, EBIKE, SCH_BUS) are left out, so the shares are of 10,532
# trips; rounded to 4 decimals. Those 142 trips were then removed from demand_25pct.csv (2026-12-14), which now has
# the 10,532 trips
LEMON_GROVE_MODE_SHARES = {"car": 0.7088, "frt": 0.0033, "walk_only": 0.2879}

# TRPartA_demand_files (commit 768dca4): (column, mean, sd, floor); the cost mean is per row (None here)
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
STUDY_AREA = "lemon_grove"
# the means calibrated (user's decision 2026-12-15), in this order
CALIBRATED = ["bt_t_0", "bt_c_ivt", "bt_t_wk", "bt_f_wt", "bt_f_ivt", "bt_f_trfer"]
CURRENT_MEANS = {c: m for c, m, _, _ in BETAS if c in CALIBRATED}
# bounds of the means (user's decision 2026-12-15, "fine for now"; test (c) used 0.2x to 5x the current means).
# bt_t_0: 0-5 in the first calibration (2026-12-15; its best candidates all at 0); -5 to 5 since the second (user's
# decision 2026-12-15: allow a negative bt_t_0)
BOUNDS = {"bt_t_0": (-5.0, 5.0),
          "bt_c_ivt": (0.05, 0.3),
          "bt_t_wk": (0.05, 0.5),
          "bt_f_wt": (0.05, 0.3),
          "bt_f_ivt": (0.05, 0.3),
          "bt_f_trfer": (0.1, 3.0)}
# floors of the candidates' draws that differ from BETAS' (None: no floor). bt_t_0's floor 0 would cut a negative
# mean's draws to 0 (second calibration, 2026-12-15). At the current means no bt_t_0 draw is below 0, so test (a)
# still holds
CANDIDATE_FLOORS = {"bt_t_0": None}

# the means of demand_25pct.csv's betas: since 2026-12-16 the second calibration's best (trial 164) with bt_f_trfer
# 0.5 (user's decision 2026-12-16: it has no effect on the shares there; 0.5 as before), drawn as the candidates'
# (CANDIDATE_FLOORS). Until then the current means (BETAS)
SAMPLE_FILE_MEANS = {"bt_t_0": -0.7541360826507066, "bt_c_ivt": 0.1407016726770594, "bt_t_wk": 0.24874800167282618,
                     "bt_f_wt": 0.2807871732489861, "bt_f_ivt": 0.17742059167784285, "bt_f_trfer": 0.5}

# the demand file the candidates are drawn for (its rows, with the candidate's betas)
SAMPLE_FILE = os.path.join(mtsm.MTSM_DIR, STUDY_AREA, "demand", "demand_25pct.csv")
SAMPLE_SHARE = 0.25  # demand_sample_share of the candidate's run (x 4 is exact, so the shares do not change)
FULL_FILE = os.path.join(mtsm.MTSM_DIR, STUDY_AREA, "demand", "demand.csv")
# the build's trace file (request_id -> trip_id), for the trip_id order of the draws. NOT TRACKED: new_LG_data/ is in
# .git/info/exclude, so the calibrator works only where that folder exists (user's decision 2026-12-15: kept so; a
# tracked file of the order was offered, not taken)
TRACE_FILE = os.path.join(mtsm.CODE_ROOT, "new_LG_data", "lemon_grove", "demand", "lemon_grove_trips_trace.csv")
# trips before the node draws: the 42,698 written + the 527 dropped for no_distinct_end_node
# (new_LG_data/lemon_grove/demand/lemon_grove_dropped_trips.csv)
LEMON_GROVE_TRIPS_BEFORE_NODE_DRAWS = 43225

# the candidate's demand file, rewritten for every candidate: under mtsm_data/<area>/ (sample_demand_file must be
# there), in output/ (ignored by git)
CANDIDATE_DEMAND_REL = "output/mode_choice_calibration_demand.csv"
CANDIDATE_DEMAND_FILE = os.path.join(mtsm.MTSM_DIR, STUDY_AREA, *CANDIDATE_DEMAND_REL.split("/"))
FROZEN_CONFIG = os.path.join(mtsm.INPUT_PARAMETER_DIR, "mtsm_constant_configurations.csv")
DEFAULT_OUT = os.path.join(mtsm.MTSM_DIR, "mode_choice_calibration_output", "calibration_%s" % STUDY_AREA)

# the evaluation file's rows of the simulated shares, in the scenario column
EVAL_COLUMN = "FRT_and_micro"
SHARE_ROWS = {"car": "car_mode_share (%)", "frt": "F_mode_share (%)", "walk_only": "W_mode_share (%)"}

RESULT_FIELDS = (["trial", "generator"] + CALIBRATED + ["sim_" + m for m in SHARE_ROWS]
                 + ["objective", "run_s", "finished"])


def draw_betas(income, rng, mean_income=LEMON_GROVE_MEAN_INCOME, means=None, floors=None):
    """The betas of n trips, as build_abm3_demand_files.build_area draws them.

    income: pandas Series of the trips' income per worker, in the order of the draws (trip_id order there).
    rng: a np.random.Generator in the state it has when the betas are drawn.
    mean_income: the area's mean income in the cost-beta mean (default: Lemon Grove's).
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


def beta_rng():
    """np.random.default_rng(SEED) in the state it has when build_abm3_demand_files.py draws Lemon Grove's betas."""
    rng = np.random.default_rng(SEED)
    n = LEMON_GROVE_TRIPS_BEFORE_NODE_DRAWS
    rng.integers(0, 1800, n)  # rq_time
    rng.random(n), rng.random(n)  # start and end nodes
    return rng


class SampleBetas:
    """The sample file's rows with any means: the draws for all trips in trip_id order, the sample's rows taken."""

    def __init__(self):
        full = pd.read_csv(FULL_FILE, usecols=["request_id", "income"], float_precision="round_trip")
        trace = pd.read_csv(TRACE_FILE, usecols=["request_id", "trip_id"])
        if len(full) + 527 != LEMON_GROVE_TRIPS_BEFORE_NODE_DRAWS or len(trace) != len(full):
            sys.exit("ERROR: %s and %s do not match the build (42,698 trips)" % (FULL_FILE, TRACE_FILE))
        t = full.merge(trace, on="request_id", validate="one_to_one").sort_values("trip_id")
        self.income = t.income.reset_index(drop=True)
        self.request_ids = t.request_id.values
        with open(SAMPLE_FILE, "rb") as f:
            b = f.read()
        if not b.endswith(b"\r\n") or b.count(b"\r\n") != b.count(b"\n"):
            sys.exit("ERROR: %s: expected CRLF line endings" % SAMPLE_FILE)
        self.lines = b[:-2].decode("utf-8").split("\r\n")
        self.header = self.lines[0].split(",")
        if '"' in b.decode("utf-8"):
            sys.exit("ERROR: %s has quoted fields" % SAMPLE_FILE)
        self.beta_idx = [self.header.index(c) for c in BETA_COLS]
        self.rid_idx = self.header.index("request_id")

    def text(self, means=None):
        """The sample file's text (CRLF) with the betas drawn at these means (and CANDIDATE_FLOORS)."""
        b = draw_betas(self.income, beta_rng(), means=means, floors=CANDIDATE_FLOORS)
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


def candidate_config(base_config, path):
    """Write the candidates' model file: a copy of base_config with the frt_only run at the base design on the
    candidate's demand file. The same file serves every candidate (only the demand file changes)."""
    area = read_params(os.path.join(mtsm.MTSM_DIR, STUDY_AREA, "area_parameters.csv"))
    values = {"microtransit_running_scenarios": "frt_only",
              "frt_headway": area["base_frt_headway"],
              "transit_fare": area["base_frt_fare"],
              "demand_upscaling": "True",
              "demand_sample_share": str(SAMPLE_SHARE),
              "sample_demand_file": CANDIDATE_DEMAND_REL}
    with open(base_config, newline="") as f:
        rows = list(csv.reader(f))
    if read_params(base_config).get("study_area") != STUDY_AREA:
        sys.exit("ERROR: %s: study_area must be %s" % (base_config, STUDY_AREA))
    for row in rows[1:]:
        if row[0] in values:
            row[1] = values.pop(row[0])
    if values:
        sys.exit("ERROR: not in %s: %s" % (base_config, sorted(values)))
    with open(path, "w", newline="") as f:
        csv.writer(f, lineterminator="\r\n").writerows(rows)
    return path


def run_model(config_file, log_file):
    """Run MTSM with config_file; its output goes to log_file. Returns the simulated shares {car, frt, walk_only}."""
    evaluation_file = mtsm.evaluation_file(STUDY_AREA)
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


def objective(shares, observed=LEMON_GROVE_MODE_SHARES):
    """sum over the modes of |simulated - observed| / observed (user's decision 2026-12-14)."""
    return sum(abs(shares[m] - observed[m]) / observed[m] for m in observed)


class Evaluator:
    """Runs candidates: writes the demand file, runs the model, logs one row per candidate in evaluations.csv."""

    def __init__(self, out_dir, base_config):
        if os.path.isdir(out_dir) and any(files for _, _, files in os.walk(out_dir)):
            sys.exit("ERROR: %s already has files (an earlier run?). Move or rename it first." % out_dir)
        self.out_dir = out_dir
        self.log_dir = os.path.join(out_dir, "model_logs")
        os.makedirs(self.log_dir, exist_ok=True)
        self.config_file = candidate_config(base_config, os.path.join(out_dir, "candidate_config.csv"))
        self.sample = SampleBetas()
        self.results_file = os.path.join(out_dir, "evaluations.csv")
        with open(self.results_file, "w", newline="") as f:
            csv.writer(f, lineterminator="\r\n").writerow(RESULT_FIELDS)
        self.best = None

    def __call__(self, trial, generator, means):
        t0 = time.time()
        with open(CANDIDATE_DEMAND_FILE, "w", newline="") as f:
            f.write(self.sample.text(means))
        shares = run_model(self.config_file, os.path.join(self.log_dir, "trial_%04d.txt" % trial))
        value = objective(shares)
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


def check_betas():
    """Test (a): at SAMPLE_FILE_MEANS the candidate's betas equal demand_25pct.csv byte for byte."""
    text = SampleBetas().text(SAMPLE_FILE_MEANS)
    with open(SAMPLE_FILE, "rb") as f:
        same = f.read() == text.encode("utf-8")
    print("betas at SAMPLE_FILE_MEANS vs %s: %s" % (SAMPLE_FILE, "IDENTICAL (byte for byte)" if same else "DIFFERENT"))
    return same


def calibrate(evaluate, n_sobol, n_trials):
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
        name="mode_choice_calibration_%s" % STUDY_AREA,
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
    ap.add_argument("--check-betas", action="store_true", help="test (a): the betas at SAMPLE_FILE_MEANS")
    ap.add_argument("--evaluate-current", action="store_true", help="test (b): one run at the current means")
    ap.add_argument("--sobol", type=int, default=20, help="Sobol candidates before the GP (default 20)")
    ap.add_argument("--trials", type=int, default=100, help="candidates in all (default 100)")
    ap.add_argument("--config", default=FROZEN_CONFIG, help="base model file (default: the frozen one)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="results folder (default %(default)s); must be empty")
    args = ap.parse_args()

    if args.check_betas:
        sys.exit(0 if check_betas() else 1)
    evaluate = Evaluator(args.out, args.config)
    print("results in %s; observed shares %s" % (args.out, LEMON_GROVE_MODE_SHARES))
    if args.evaluate_current:
        evaluate(0, "current", dict(CURRENT_MEANS))
        return
    print("bounds: %s" % {c: tuple(round(v, 4) for v in b) for c, b in BOUNDS.items()})
    calibrate(evaluate, args.sobol, args.trials)
    print("best: %s" % evaluate.best)


if __name__ == "__main__":
    main()
