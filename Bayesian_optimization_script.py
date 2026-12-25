from colorama import Fore, Style
import time
import csv
import os
import subprocess
import sys
import logging
import json
import concurrent.futures
import queue
import threading

# numpy/scipy's linear algebra crashes in the fleetpy env with MKL's default threading (exit code 127, no traceback;
# docs/open_issues.md I-27), so MKL runs sequentially. Must be set before numpy is imported. The model runs started
# below inherit it; their results do not change. A value already set in the environment is kept.
os.environ.setdefault("MKL_THREADING_LAYER", "SEQUENTIAL")

# The base parameter file (since 2026-11-26, docs/open_issues.md I-42): --config <file>, else the frozen model file.
# config.py reads the parameter file when it is imported (below), so the file goes into MTSM_CONFIG_FILE first, as in
# run_examples_new_parking.py. The study area, its area file, the operating periods and the virtual-stop share are
# the base file's; each candidate's parameter file is a copy of it with the candidate's seven values.
import argparse
import shutil
_parser = argparse.ArgumentParser(description="Bayesian optimization of the MTSM design parameters.")
_parser.add_argument("--config", help="base parameter file of the candidates, a copy of the model file "
                                      "(default: the frozen mtsm_constant_configurations.csv)")
_parser.add_argument("--resume", action="store_true",
                     help="continue the run in the results folder (e.g. after an HPC job was killed); a new run if "
                          "the folder is empty")
_parser.add_argument("--sobol-workers", type=int, default=1, metavar="N",
                     help="run N Sobol candidates at the same time, each in its own copy of the project (default 1: one "
                          "after the other, as the BO candidates always are)")
_parser.add_argument("--sobol-only", action="store_true",
                     help="stop after the Sobol candidates; continue with the BO candidates later with --resume")
_args = _parser.parse_args()
if _args.sobol_workers < 1:
    sys.exit("ERROR: --sobol-workers must be 1 or more")
if _args.config:
    if not os.path.isfile(_args.config):
        sys.exit(f"ERROR: --config: no such file: {_args.config}")
    os.environ["MTSM_CONFIG_FILE"] = os.path.abspath(_args.config)
else:
    os.environ.pop("MTSM_CONFIG_FILE", None)

import numpy
import pandas as pd
import torch
from ax.core.data import Data
from ax.core.experiment import Experiment
from ax.core.arm import Arm
from ax.core.objective import MultiObjective, Objective
from ax.core.optimization_config import (
    MultiObjectiveOptimizationConfig,
    ObjectiveThreshold,
)
from ax.core import ChoiceParameter
from ax.core.parameter import ParameterType, RangeParameter
from ax.core.search_space import SearchSpace
from ax.metrics.noisy_function import GenericNoisyFunctionMetric

# Model registry for creating multi-objective optimization models.
from ax.modelbridge.registry import Models
from ax.runners.synthetic import SyntheticRunner
from ax.service.utils.report_utils import exp_to_df

# Plotting imports and initialization
from botorch.utils.multi_objective.box_decompositions.dominated import (
    DominatedPartitioning,
)
from matplotlib import pyplot as plt
from matplotlib.cm import ScalarMappable
from botorch.utils.multi_objective.pareto import is_non_dominated
from ax.core.parameter_constraint import ParameterConstraint
import mtsm_paths as mtsm
from mtsm_model import config
from mtsm_model import mtsm_global_parameters as gp

# the base parameter file and its study area (until 2026-11-26 always the frozen file's; until 2026-11-24 the Lemon
# Grove constants LG_*). Results: mtsm_data/Bayesian_optimization_output/BO_results_<area>/ (until 2026-11-26
# mtsm_data/<area>/optimization_output/LG_submission_results_R2, a fixed name).
BASE_CONFIG_FILE = config.CONSTANT_CONFIG_FILE
STUDY_AREA = config.PARAMETERS[gp.G_STUDY_AREA]
optimization_folder_path = mtsm.optimization_results_dir(STUDY_AREA)
# An earlier run's results are never overwritten (user's decision 2026-11-26): the run stops if the folder has any file,
# unless --resume (since 2026-12-16) continues that run: its candidates are not run again (see "Resume" below).
RESUME_FILES = ("run_settings.json", "per_call_results.csv")
RESUMING = False
if any(files for _, _, files in os.walk(optimization_folder_path)):
    _folder = os.path.basename(optimization_folder_path)
    if not _args.resume:
        sys.exit(f"ERROR: {optimization_folder_path} already has the results of an earlier run. Move or rename it "
                 f"first, e.g. {_folder} -> {_folder}_{time.strftime('%Y-%m-%d')}; this run then writes a new "
                 f"{_folder}. Or continue that run with --resume.")
    _missing = [f for f in RESUME_FILES if not os.path.isfile(os.path.join(optimization_folder_path, f))]
    if _missing:
        sys.exit(f"ERROR: --resume: {optimization_folder_path} has no {', '.join(_missing)} (a run from before "
                 f"2026-12-16, which cannot be resumed, or not a results folder of this optimizer)")
    RESUMING = True

# ---- HPC: the run in the compute node's $TMPDIR, the results backed up to permanent storage (since 2026-12-16) ----
# On the HPC the job script (.sub) copies the project into the node's $TMPDIR and runs this script there, so every path
# here (mtsm_paths: relative to the code) points into $TMPDIR, which is deleted when the job ends. With
# MTSM_BO_PERSIST_DIR set (an absolute path to a folder on permanent storage, e.g. on /pub), the results folder is
# copied there with rsync at the start, after every candidate and at the end, so a finished candidate is kept even if
# the job is killed. Without it (a run on a PC) nothing is copied. Adapted from the $TMPDIR mechanism of the FleetPy
# calibration script (FLEETPY_CALIBRATION_PERSIST_DIR there).
PERSIST_DIR = os.environ.get("MTSM_BO_PERSIST_DIR") or None
if PERSIST_DIR:
    if not os.path.isabs(PERSIST_DIR):
        sys.exit(f"ERROR: MTSM_BO_PERSIST_DIR must be an absolute path, not {PERSIST_DIR}")
    if shutil.which("rsync") is None:
        sys.exit("ERROR: MTSM_BO_PERSIST_DIR is set, but rsync is not available")
    # as for the results folder: an earlier run's results are never overwritten. When resuming it holds that run (the
    # job script copies it into the results folder first)
    if not RESUMING and any(files for _, _, files in os.walk(PERSIST_DIR)):
        sys.exit(f"ERROR: MTSM_BO_PERSIST_DIR {PERSIST_DIR} already has files (an earlier run?). Give an empty or new "
                 f"folder, or to continue that run copy it into {optimization_folder_path} and use --resume.")
indv_res_folder_path = os.path.join(optimization_folder_path, "indv_res")
agg_sim_output_folder_path = os.path.join(optimization_folder_path, "per_itr_agg_sim_output")
os.makedirs(optimization_folder_path, exist_ok=True)
os.makedirs(indv_res_folder_path, exist_ok=True)
os.makedirs(agg_sim_output_folder_path, exist_ok=True)
RESULTS_CSV_PATH = os.path.join(optimization_folder_path, "per_call_results.csv")
# each candidate's parameter file (config_call_0001.csv, ...): a copy of the base file with the candidate's values
CANDIDATE_CONFIG_DIR = os.path.join(optimization_folder_path, "candidate_configs")
os.makedirs(CANDIDATE_CONFIG_DIR, exist_ok=True)
candidate_count = 0
# the base file as it was at the start, next to the results (since 2026-11-26); a resumed run must have the same one
if RESUMING:
    with open(BASE_CONFIG_FILE, "rb") as _f1, open(os.path.join(optimization_folder_path, "base_config.csv"), "rb") as _f2:
        if _f1.read() != _f2.read():
            sys.exit(f"ERROR: --resume: {BASE_CONFIG_FILE} differs from the run's base_config.csv; resume with the "
                     f"same base file")
else:
    shutil.copyfile(BASE_CONFIG_FILE, os.path.join(optimization_folder_path, "base_config.csv"))

log_file_path = os.path.join(optimization_folder_path, "run_log.txt")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_file_path, mode="a" if RESUMING else "w"),  # continued when resuming
        logging.StreamHandler()  # keep console output too
    ]
)

logger = logging.getLogger(__name__)
logger.info(f"Base parameter file: {BASE_CONFIG_FILE} (copy: base_config.csv); study area: {STUDY_AREA}; "
            f"results: {optimization_folder_path}")
logger.info(f"Results backed up to: {PERSIST_DIR}" if PERSIST_DIR else "Results not backed up (MTSM_BO_PERSIST_DIR not set)")
if RESUMING:
    logger.info(f"--resume: continuing the run in {optimization_folder_path}")
elif _args.resume:
    logger.info("--resume: no earlier run in the results folder; a new run")


def sync_results_to_persistent_storage():
    """Copy the results folder to MTSM_BO_PERSIST_DIR (rsync copies only what changed); nothing without it. An rsync
    error stops the run rather than letting it go on with results that are not backed up."""
    if not PERSIST_DIR:
        return
    os.makedirs(PERSIST_DIR, exist_ok=True)
    subprocess.run(["rsync", "-a", optimization_folder_path.rstrip("/") + "/", PERSIST_DIR.rstrip("/") + "/"],
                   check=True)
    logger.info(f"Results synced to {PERSIST_DIR}")

PARAM_COLS = [
    "Transit Fare ($)",
    "Micro distance based fare ($/mile)",
    "Micro start fare ($)",
    "Fleet size",
    "Peak fare factor",
    "Micro to fixed factor",
    "FRT Headway (min)"
]

OBJECTIVE_COLS = [
    "Total subsidy ($)",
    "Total mob. Logsum increase with micro"
]
# lines of the evaluation file kept per candidate (any study area; the comment said "For Lemon Grove" until 2026-11-26)
METRIC_COLS = ['car_users',
               'car_mode_share (%)',
               'trsit_mode_users (W_M_F)',
               'transit_mode_share (%)',
               'pure_M_users',
               'M_mode_share (%)',
               'M_trips',
               'pure_F_users',
               'F_mode_share (%)',
               'F_trips',
               'pure_walk_users',
               'W_mode_share (%)',
               'walk_users',
               'M_pls_F_users',
               'M_pls_F_mode_share (%)',
               'F_oper_cost ($)',
               'M_oper_cost ($)',
               'F_revenue ($)',
               'M_revenue ($)',
               'Total_T_revenue ($)',
               'tot_sub ($)',
               'sub_per_F_trip ($)',
               'sub_per_F_rider ($)',
               'sub_per_M_trip ($)',
               'sub_per_M_rider ($)',
               'sub_per_T_trip ($)',
               'sub_per_T_rider ($)',
               'sub_per_M_pax_mile ($/mi)',
               'sub_per_F_pax_mile ($/mi)',
               'sub_per_T_pax_mile ($/mi)',
               'sub_per_M_VMT ($/mi)',
               'sub_per_F_VMT ($/mi)',
               'sub_per_T_VMT ($/mi)',
               'tt_auto_gas_cost ($)',
               'auto_gas_cost_per_mile ($/mi)',
               'avg_M_fare',
               'avg_F_fare',
               'avg_T_fare',
               'avg_auto_gas_cost',
               'tt_auto_parking_cost ($)',  # the two parking lines since 2026-11-23 (in the evaluation file since 2026-11-19)
               'avg_auto_parking_cost',
               'tt_o_pckt_cost ($)',
               'tt_mob_lgsm_inc_with_micro',
               'tt_gen_cost',
               'tt_mode_switch',
               'M_avg_wait_time (s)',
               'F_avg_wait_time (s)',
               'avg_walk_time (s)',
               'tt_walk_time (h)',
               'car_VMT (mi)',
               'M_VMT (mi)',
               'M_PMT (mi)',
               'M_PMT/M_VMT',
               'F_VMT (mi)',
               'F_PMT (mi)',
               'F_PMT/F_VMT',
               'tt_VMT (mi)',
               'tt_walk_dist (mi)',  # until 2026-11-24 followed by wghted_acc_emp_5/10/15_min (accessibility, removed)
               'M_util_rate (%)',
               'M_veh_occ',
               'M_avg_speed (mph)',
               'fleetpy_wait',
               'rejection_rate'
               ]

HEADERS = PARAM_COLS + OBJECTIVE_COLS + METRIC_COLS + ['iteration_type']


def init_per_call_results_csv():
    # Overwrite at the start of the run with a fresh header row
    with open(RESULTS_CSV_PATH, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)


def append_per_call_row(param_values, objective_values, metric_values, iteration_type):
    """
    param_values: list/tuple in the same order as PARAM_COLS (your param_names order)
    objective_values: [Total subsidy ($), Total mob. Logsum increase with micro]
    metric_values: list matching METRIC_COLS length (will be padded/truncated as needed)
    iteration_type: str
    """
    # Safety: coerce lengths to match columns
    m_needed = len(METRIC_COLS)
    mv = list(metric_values)
    if len(mv) < m_needed:
        mv = mv + [None] * (m_needed - len(mv))
    elif len(mv) > m_needed:
        mv = mv[:m_needed]

    row = list(param_values) + list(objective_values) + mv + [iteration_type]
    with open(RESULTS_CSV_PATH, mode="a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(row)


def read_per_call_results():
    """The candidates of the run so far (--resume), from per_call_results.csv, in the order they were run: per row the
    seven values as float32 (the model ran with them: send_instruction gets them as a float32 tensor), the two
    objectives, the metrics and the iteration type."""
    with open(RESULTS_CSV_PATH, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != HEADERS:
        sys.exit(f"ERROR: --resume: {RESULTS_CSV_PATH} does not have the columns of this optimizer")
    n_p, n_o = len(PARAM_COLS), len(OBJECTIVE_COLS)
    as_float = lambda v: float(v) if v != "" else float("nan")
    return [{"f32": tuple(numpy.float32(float(v)) for v in row[:n_p]),
             "objectives": [float(v) for v in row[n_p:n_p + n_o]],
             "metrics": [as_float(v) for v in row[n_p + n_o:-1]],
             "iteration_type": row[-1]} for row in rows[1:]]


# Initialize the CSV immediately at startup (a resumed run keeps it and reads its rows)
if RESUMING:
    PREVIOUS_ROWS = read_per_call_results()
    candidate_count = len(PREVIOUS_ROWS)  # config_call_NNNN.csv continues after the candidates run so far
    logger.info(f"--resume: {len(PREVIOUS_ROWS)} candidates in per_call_results.csv")
else:
    PREVIOUS_ROWS = []
    init_per_call_results_csv()
sync_results_to_persistent_storage()  # HPC: fails at once if the backup folder cannot be written


# The model's evaluation file: one line per metric (first column), then one column per case.
EVAL_METRIC_COL = "metric_name"
EVAL_BASE_COL = "FRT_only"  # base case: FRT only, at the base headway and base fare
EVAL_MICRO_COL = "FRT_and_micro"  # the candidate
SUBSIDY_METRIC = "tot_sub ($)"
LOGSUM_METRIC = "tt_mob_lgsm_inc_with_micro"


def read_evaluation_file(path):
    """The evaluation file as {column: {metric name: text}} for the columns EVAL_BASE_COL and EVAL_MICRO_COL."""
    with open(path, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        missing = [col for col in (EVAL_METRIC_COL, EVAL_BASE_COL, EVAL_MICRO_COL) if col not in (reader.fieldnames or [])]
        if missing:
            raise RuntimeError(f"the evaluation file has no column {missing}: {path}")
        rows = list(reader)
    return {col: {row[EVAL_METRIC_COL]: row[col] for row in rows} for col in (EVAL_BASE_COL, EVAL_MICRO_COL)}


def evaluation_value(evaluation, column, metric):
    """The number of a metric in a column of the evaluation file; an error if it is missing or empty."""
    text = evaluation[column].get(metric)
    if text is None or text == "":
        raise RuntimeError(f"the evaluation file has no value for '{metric}' in column '{column}'")
    return float(text)


def model_output_files(values, root=mtsm.CODE_ROOT):
    """the two model output files collect_output() reads for this candidate: (evaluation csv, individual results csv).
    root: the copy of the project the model runs in (a Sobol worker's; since 2026-12-23), by default this one.
    The names come from mtsm_paths, as in the model (since 2026-11-25, I-40; until then written here, with
    zonal_partition_False and scen_10, and with op_hr_15 and virstop_75 fixed). The candidate's copy of the model file
    has the base file's operating periods and the area file's virtual-stop share, one value each."""
    a, b, c, d, e, h, f = values
    if len(config.OPERATING_PERIODS_SCENARIOS) != 1 or len(config.VIRTUAL_STOP_SCENARIOS) != 1:
        raise RuntimeError("the optimizer reads one scenario: operating_periods_scenarios and virtual_stop_scenarios "
                           "must have one value each")
    operating_hours = config.microtransit_operating_hours(config.OPERATING_PERIODS_SCENARIOS[0])
    output_csv_path = mtsm.evaluation_file(STUDY_AREA)
    indv_res_csv_path = mtsm.individual_results_file(STUDY_AREA, "micro", int(d), operating_hours, int(f),
                                                     config.VIRTUAL_STOP_SCENARIOS[0])
    if root != mtsm.CODE_ROOT:
        output_csv_path, indv_res_csv_path = (os.path.join(root, os.path.relpath(path, mtsm.CODE_ROOT))
                                              for path in (output_csv_path, indv_res_csv_path))
    return output_csv_path, indv_res_csv_path


def model_command(config_file, root=mtsm.CODE_ROOT):
    # the model runs with the optimizer's own interpreter (the fleetpy env, the only one with ax/torch/gurobipy);
    # was "C:/Users/Autonomicity/.conda/envs/fleetpy/python"
    return [sys.executable, os.path.join(root, "run_examples_new_parking.py"), "--config", config_file]


def run_script(values, config_file):
    # Old output files are deleted first, so that a failed run can never hand the previous candidate's results to this
    # candidate (the model rewrites both files on every successful run). A failed run stops the optimizer;
    # the candidates evaluated so far are in per_call_results.csv.
    output_files = model_output_files(values)
    for path in output_files:
        if os.path.exists(path):
            os.remove(path)
    result = subprocess.run(model_command(config_file), cwd=mtsm.CODE_ROOT)
    time.sleep(1)
    check_model_run(values, result.returncode, output_files, "the model's output above")


def check_model_run(values, returncode, output_files, see):
    """RuntimeError if the model run failed or its evaluation file is missing or incomplete; see: where its output is"""
    problem = None
    if returncode != 0:
        problem = f"the model run failed (exit code {returncode})"
    elif not all(os.path.isfile(path) for path in output_files):
        problem = "the model run did not write " + ", ".join(p for p in output_files if not os.path.isfile(p))
    else:
        try:  # collect_output() needs both objectives of both columns
            evaluation = read_evaluation_file(output_files[0])
            for column in (EVAL_BASE_COL, EVAL_MICRO_COL):
                for metric in (SUBSIDY_METRIC, LOGSUM_METRIC):
                    evaluation_value(evaluation, column, metric)
        except (RuntimeError, ValueError) as error:
            problem = f"the evaluation file is incomplete ({error}): {output_files[0]}"
    if problem:
        raise RuntimeError(f"{problem}, for candidate {list(values)}. See {see}. "
                           f"Results of the earlier candidates: {RESULTS_CSV_PATH}")


def write_candidate_config(values, number=None):
    """Write the candidate's parameter file and return its path: a copy of the base parameter file (--config, else the
    frozen mtsm_constant_configurations.csv; until 2026-11-26 always the frozen file, I-42) with the candidate's
    values, set by parameter name, in CANDIDATE_CONFIG_DIR. Neither file is changed (until 2026-11-10 the values went
    into input_parameter.csv by column position, docs/open_issues.md I-02 and I-15). number: that of the file
    (config_call_NNNN.csv) for a Sobol worker, by default the next one."""
    global candidate_count
    if number is None:
        candidate_count += 1
        number = candidate_count
    a, b, c, d, e, h, f = values
    candidate_values = {
        gp.G_TRANSIT_FARE: float(a),  # transit fare ($)
        gp.G_MICROTRANSIT_DIST_BASED_RATE: float(b),  # Micro distance based fare ($/mile)
        gp.G_MICROTRANSIT_START_FARE: float(c),  # Micro start fare ($)
        gp.G_FLEET_SIZE: int(d),  # Fleet size
        gp.G_PK_FARE_FACTOR: float(e),  # Peak fare factor
        gp.G_MICRO2FIXED_FACTOR: float(h),  # Micro to fixed factor
        gp.G_FRT_HEADWAY: int(f),  # FRT headway
    }
    with open(BASE_CONFIG_FILE, mode='r', newline='') as csvfile:
        rows = list(csv.reader(csvfile))
    for row in rows[1:]:  # row: parameter_name, parameter_value, description
        if row[0] in candidate_values:
            row[1] = str(candidate_values.pop(row[0]))
    if candidate_values:
        raise RuntimeError(f"not in {BASE_CONFIG_FILE}: {sorted(candidate_values)}")

    config_file = os.path.join(CANDIDATE_CONFIG_DIR, f"config_call_{number:04d}.csv")
    with open(config_file, mode='w', newline='') as csvfile:
        writer = csv.writer(csvfile, lineterminator="\r\n")
        writer.writerows(rows)
    return config_file


def collect_output(iteration_type: str, values, root=mtsm.CODE_ROOT):
    output_csv_path, indv_res_csv_path = model_output_files(values, root)

    output_csv_df = pd.read_csv(output_csv_path)
    output_csv_df.to_csv(os.path.join(agg_sim_output_folder_path, f"agg_sim_output_{iteration_type}.csv"), index=False)

    indv_res_df = pd.read_csv(indv_res_csv_path)
    indv_res_df.to_csv(os.path.join(indv_res_folder_path, f"indiv_res_{iteration_type}.csv"), index=False)

    # The evaluation file is read by name: one line per metric, the columns EVAL_BASE_COL (FRT only) and EVAL_MICRO_COL
    # (the candidate). Until 2026-11-12 it had one row per case and was read by position (docs/open_issues.md I-29).
    evaluation = read_evaluation_file(output_csv_path)

    # For Micro + FRT
    x1 = evaluation_value(evaluation, EVAL_MICRO_COL, SUBSIDY_METRIC)
    y1 = evaluation_value(evaluation, EVAL_MICRO_COL, LOGSUM_METRIC)
    # For FRT only
    x2 = evaluation_value(evaluation, EVAL_BASE_COL, SUBSIDY_METRIC)
    y2 = evaluation_value(evaluation, EVAL_BASE_COL, LOGSUM_METRIC)
    a1 = [evaluation_value(evaluation, EVAL_MICRO_COL, metric) for metric in METRIC_COLS]

    # The evaluation file reports all travelers also when the demand file is a sample (demand_upscaling, since
    # 2026-11-25, docs/open_issues.md I-32): results.py scales the sample's totals, so no factor is applied here. Until
    # then a commented-out block here, "USE THIS PART WHEN THERE IS MICRO UPSCALING HAPPENING", computed the subsidies
    # with 4 x the FRT and microtransit revenues and the logsum delta as 4 x (y1 - y2), for a 25 % sample; with the
    # switch on, the values below are the same.
    value_11 = -(x1 - x2)        # Subsidy delta
    value_21 = (y1 - y2)      # mobility logsum delta

    return [value_11, value_21], a1


# Function for Exchanging Input and Output with the Simulation (Fleetpy)
def send_instruction(train_x, iteration_type):
    train_x_array = train_x.numpy()
    all_outputs = []
    other_metrics = []
    for values in train_x_array:
        config_file = write_candidate_config(values)
        run_script(values, config_file)
        output, other_metric = collect_output(iteration_type, values)
        all_outputs.append(output)
        other_metrics.append(other_metric)
    all_outputs_array = numpy.array(all_outputs)
    other_metrics_array = numpy.array(other_metrics)

    received_output_list = all_outputs_array.tolist()[0]
    received_other_metrics_list = other_metrics_array.tolist()[0]

    # Write into the per_call_results.csv file
    append_per_call_row(
        param_values=values,  # 7 params in order
        objective_values=output,  # [subsidy, logsum inc]
        metric_values=other_metric,  # long vector
        iteration_type=iteration_type
    )
    sync_results_to_persistent_storage()  # HPC: this candidate's files and row are kept even if the job is killed

    return received_output_list, received_other_metrics_list


# Parameters for Ax experiment
N_BATCH = 150  # Number of iterations in optimization loop   # 150 since 2026-12-17 (user's decision; 390 before, 150
#                earlier); may be raised for a run continued with --resume
BATCH_SIZE = 1  # Number of candidate points to be generated   # used 1 before
n_samples = 50  # Initial sobol samples for training              # 50 since 2026-12-17 (user's decision; 170 before, 40
#                earlier); fixed for a run (--resume checks it)
# dimension = 3   # Number of input parameters
# -18000 since 2026-11-12 (was -15000): since I-28 the subsidy objective includes the FRT cost difference to the base
# headway, so fleet 7 with headway 10 is near -15,200.
ref_point = [-18000, 0]  # TODO: If -50000 is used then in 'metric_a': 'lower_is_better=False' to be used
# the Sobol candidates' seed (since 2026-12-16; until then none, other points in every run): a resumed run makes the
# same Sobol points again and takes the results of those already run from per_call_results.csv
SOBOL_SEED = 42
tkwargs = {
    "dtype": torch.double,
    "device": torch.device("cuda" if torch.cuda.is_available() else "cpu"),
}

num_samples = 256
warmup_steps = 512
# ----------------------------------------------------------------------------------------------------------------------
# TODO: Search Space Definition for Discrete variables (i.e., the variables can take only certain values) Ax also
#  supports categorical variables

param_transit_fare = RangeParameter(name="Transit Fare ($)", lower=1.0, upper=5.0, parameter_type=ParameterType.FLOAT)
param_micro_dist_fare = RangeParameter(name="Micro distance based fare ($/mile)", lower=0.0, upper=5.0,
                                       parameter_type=ParameterType.FLOAT)
param_micro_start_fare = RangeParameter(name="Micro start fare ($)", lower=0.0, upper=3.0,
                                        parameter_type=ParameterType.FLOAT)
param_fleet_size = RangeParameter(name="Fleet size", lower=2.0, upper=7.0, parameter_type=ParameterType.INT)
param_peak_fare_factor = RangeParameter(name="Peak fare factor", lower=1.0, upper=4.0,
                                        parameter_type=ParameterType.FLOAT)
param_micro_fixed_factor = RangeParameter(name="Micro to fixed factor", lower=0.0, upper=1.0,
                                          parameter_type=ParameterType.FLOAT)
frt_headway = RangeParameter(name="FRT Headway (min)", lower=10.0, upper=30.0,
                             parameter_type=ParameterType.INT)

# Define the constraint
constraint = ParameterConstraint(
    constraint_dict={
        "Micro distance based fare ($/mile)": -1.0,
        "Micro start fare ($)": -1.0
    },
    bound=-0.5
)

search_space = SearchSpace(
    parameters=[param_transit_fare, param_micro_dist_fare, param_micro_start_fare, param_fleet_size,
                param_peak_fare_factor, param_micro_fixed_factor, frt_headway], parameter_constraints=[constraint]

)

# ---- Resume (--resume, since 2026-12-16) ----
# A resumed run builds the experiment of the run so far again without running the model: the Sobol points (seeded) and
# the BO candidates (bo_candidates.csv, their exact values) are added as before, and their objectives come from
# per_call_results.csv through objective_cache (matched on the float32 values the model ran with). Then the run goes on
# with the next candidate. run_settings.json holds the settings that must not change (N_BATCH may: a run can be
# extended or shortened). Only for BATCH_SIZE 1.
RUN_SETTINGS_PATH = os.path.join(optimization_folder_path, "run_settings.json")
# one line per BO iteration: the hypervolume of all candidates so far (until 2026-12-16 printed only)
HV_CSV_PATH = os.path.join(optimization_folder_path, "hypervolume.csv")
HV_HEADERS = ["iteration", "candidates_evaluated", "hypervolume", "finished"]
# the candidate(s) of every BO iteration with their exact values, for --resume
BO_CANDIDATES_CSV_PATH = os.path.join(optimization_folder_path, "bo_candidates.csv")
run_settings = {"n_samples": n_samples, "batch_size": BATCH_SIZE, "sobol_seed": SOBOL_SEED, "ref_point": ref_point,
                "search_space": str(search_space), "n_batch": N_BATCH}
if RESUMING:
    if BATCH_SIZE != 1:
        sys.exit("ERROR: --resume works with BATCH_SIZE 1 only")
    with open(RUN_SETTINGS_PATH) as f:
        _saved = json.load(f)
    _changed = [k for k in run_settings if k != "n_batch" and _saved.get(k) != run_settings[k]]
    if _changed:
        sys.exit(f"ERROR: --resume: the run was made with other settings: "
                 + "; ".join(f"{k}: run {_saved.get(k)!r}, now {run_settings[k]!r}" for k in _changed))
    if _saved.get("n_batch") != N_BATCH:
        logger.info(f"--resume: N_BATCH {N_BATCH} (the run started with {_saved.get('n_batch')})")
else:
    with open(RUN_SETTINGS_PATH, "w") as f:
        json.dump(run_settings, f, indent=1)
for _path, _header in ((HV_CSV_PATH, HV_HEADERS), (BO_CANDIDATES_CSV_PATH, ["iteration"] + PARAM_COLS)):
    if not os.path.isfile(_path):
        with open(_path, "w", newline="") as f:
            csv.writer(f).writerow(_header)

# ----------------------------------------------------------------------------------------------------------------------
# Initialize lists to collect results
all_inputs = []
all_objectives = []
all_other_metrics = []

all_inputs_opt_itr = []
all_objectives_opt_itr = []
all_other_metrics_opt_itr = []

final_non_dominated_inputs = []
final_non_dominated_objectives = []
final_non_dominated_metrics = []

num_sobol_samples = n_samples
sobol_counter_f1 = 1
sobol_counter_f2 = 1
optimization_itr_counter = 1
iteration_type = None
objective_cache = {}


def evaluate_objectives(x_sorted, iteration_type):
    start_time = time.time()
    input_data = torch.tensor(x_sorted).unsqueeze(0)
    print(f"{Fore.RED}send_instruction is being called for input {input_data} {Style.RESET_ALL}")
    logger.info(f"Send_instruction is being called for input {input_data}")
    _last_output, _last_other_metrics = send_instruction(input_data, iteration_type)
    end_time = time.time()
    append_call_timing(end_time - start_time)

    return _last_output, _last_other_metrics


def append_call_timing(duration):
    log_path = os.path.join(optimization_folder_path, "indiv_call_timings_eval.csv")
    file_exists = os.path.isfile(log_path)
    with open(log_path, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["evaluation_time_(sec)"])
        writer.writerow([duration])


param_names = ["Transit Fare ($)", "Micro distance based fare ($/mile)", "Micro start fare ($)", "Fleet size",
               "Peak fare factor", "Micro to fixed factor", "FRT Headway (min)"]


def f1(x) -> float:
    x_sorted = [x[p_name] for p_name in param_names]
    input_tuple = tuple(x_sorted)
    global sobol_counter_f1
    global iteration_type
    global optimization_itr_counter
    global candidate_count
    if input_tuple not in objective_cache:
        if sobol_counter_f1 <= num_sobol_samples:
            iteration_type = f"training_itr_{sobol_counter_f1}"
            candidate_count = sobol_counter_f1 - 1  # config_call_NNNN.csv: Sobol candidate N, also after a resume with gaps
            print(f"{Fore.GREEN}f1 evaluating for sobol input: {input_tuple}{Style.RESET_ALL}")
            logger.info(f"f1 evaluating for sobol input: {input_tuple}")
        else:
            iteration_type = f"optimization_itr_{optimization_itr_counter}"
            print(f"{Fore.GREEN}f1 evaluating for candidate input: {input_tuple}{Style.RESET_ALL}")
            logger.info(f"f1 evaluating for candidate input: {input_tuple}")
            optimization_itr_counter += 1

        output, other_metrics = evaluate_objectives(x_sorted, iteration_type)
        objective_cache[input_tuple] = (output, other_metrics)

        all_inputs.append(x_sorted)
        all_objectives.append(output)
        all_other_metrics.append(other_metrics)

        if sobol_counter_f1 > num_sobol_samples:
            all_inputs_opt_itr.append(x_sorted)
            all_objectives_opt_itr.append(output)
            all_other_metrics_opt_itr.append(other_metrics)

        print(f"{Fore.GREEN}f1 objective output:{objective_cache[input_tuple][0][0]}{Style.RESET_ALL}\n")
        logger.info(f"f1 objective output:{objective_cache[input_tuple][0][0]}")
    else:
        print(f"{Fore.GREEN}f1 obj. retrieving for input: {input_tuple}{Style.RESET_ALL}")
        logger.info(f"f1 obj. retrieving for input: {input_tuple}")
        print(f"{Fore.GREEN}f1 objective output from cache:{objective_cache[input_tuple][0][0]}{Style.RESET_ALL}\n")
        logger.info(f"f1 objective output from cache:{objective_cache[input_tuple][0][0]}")

        all_inputs.append(x_sorted)
        all_objectives.append(objective_cache[input_tuple][0])
        all_other_metrics.append(objective_cache[input_tuple][1])

        if sobol_counter_f1 > num_sobol_samples:
            all_inputs_opt_itr.append(x_sorted)
            all_objectives_opt_itr.append(objective_cache[input_tuple][0])
            all_other_metrics_opt_itr.append(objective_cache[input_tuple][1])

    sobol_counter_f1 += 1
    return float(objective_cache[input_tuple][0][0])


def f2(x) -> float:
    x_sorted = [x[p_name] for p_name in param_names]
    input_tuple = tuple(x_sorted)
    global sobol_counter_f2
    if sobol_counter_f2 <= num_sobol_samples:
        print(f"{Fore.BLUE}f2 evaluating for sobol input: {input_tuple}{Style.RESET_ALL}")
        logger.info(f"f2 evaluating for sobol input: {input_tuple}")
    else:
        print(f"{Fore.BLUE}f2 evaluating for candidate input: {input_tuple}{Style.RESET_ALL}")
        logger.info(f"f2 evaluating for candidate input: {input_tuple}")
    sobol_counter_f2 += 1
    print(f"{Fore.BLUE}f2 objective output: {objective_cache[input_tuple][0][1]}{Style.RESET_ALL}\n")
    logger.info(f"f2 objective output: {objective_cache[input_tuple][0][1]}")
    return float(objective_cache[input_tuple][0][1])


# metric_a = GenericNoisyFunctionMetric(name="Total subsidy ($)", f=f1, noise_sd=0.0, lower_is_better=False)
# metric_b = GenericNoisyFunctionMetric(name="Total mob. Logsum increase with micro", f=f2, noise_sd=0.0,
#                                       lower_is_better=False)

metric_a = GenericNoisyFunctionMetric(name="Total subsidy ($)", f=f1, lower_is_better=False)
metric_b = GenericNoisyFunctionMetric(name="Total mob. Logsum increase with micro", f=f2, lower_is_better=False)

# MultiObjective setup
mo = MultiObjective(
    objectives=[Objective(metric=metric_a), Objective(metric=metric_b)],
)

objective_thresholds = [
    ObjectiveThreshold(metric=metric_a, bound=ref_point[0], relative=False),
    ObjectiveThreshold(metric=metric_b, bound=ref_point[1], relative=False),
]

optimization_config = MultiObjectiveOptimizationConfig(
    objective=mo,
    objective_thresholds=objective_thresholds,
)


# Build and initialize experiment
def build_experiment():
    experiment = Experiment(
        name="multi_obj_exp",
        search_space=search_space,
        optimization_config=optimization_config,
        runner=SyntheticRunner(),
    )
    return experiment


training_start_time = time.time()
experiment = build_experiment()


def arm_key(parameters):
    """objective_cache's key of a candidate (f1's input_tuple)"""
    return tuple(parameters[p] for p in param_names)


def arm_f32(parameters):
    """a candidate's values as the model ran with them (float32), to find it in per_call_results.csv"""
    return tuple(numpy.float32(parameters[p]) for p in param_names)


# ---- Sobol candidates in parallel (--sobol-workers N, since 2026-12-23) ----
# The Sobol candidates do not depend on each other, so N of them can run at the same time (one model run uses about one
# core). The model and FleetPy write to fixed folders inside the project, so each worker runs in its own copy of it
# (SOBOL_WORKERS_DIR/w1, w2, ...; removed at the end of the stage). Every finished candidate is written to the results
# folder at once (and backed up), so a run that is stopped can be continued with --resume, with any number of workers.
# The results go into objective_cache, from which f1 and f2 take them: the experiment is built as without workers.
# The BO candidates always run one after the other in this project (BATCH_SIZE 1).
SOBOL_WORKERS_DIR = os.path.join(mtsm.OPTIMIZATION_OUTPUT_DIR, "sobol_workers")
SOBOL_WORKERS_MARKER = "made_by_the_optimizer.txt"  # only a folder with this file is ever deleted
SOBOL_LOG_DIR = os.path.join(optimization_folder_path, "sobol_logs")  # the model's output per candidate


def remove_sobol_workers():
    if not os.path.exists(SOBOL_WORKERS_DIR):
        return
    if not os.path.isfile(os.path.join(SOBOL_WORKERS_DIR, SOBOL_WORKERS_MARKER)):
        sys.exit(f"ERROR: {SOBOL_WORKERS_DIR} was not made by the optimizer (no {SOBOL_WORKERS_MARKER}); move it first")
    for name in os.listdir(SOBOL_WORKERS_DIR):  # the marker last, so that a deletion that fails can be repeated
        if name != SOBOL_WORKERS_MARKER:
            try:
                shutil.rmtree(os.path.join(SOBOL_WORKERS_DIR, name))
            except OSError as error:
                sys.exit(f"ERROR: cannot delete the Sobol worker's folder ({error}). Is a model run of a stopped "
                         f"optimizer still going there? End it first, then use --resume.")
    shutil.rmtree(SOBOL_WORKERS_DIR)


def make_sobol_workers(n):
    """n copies of what a model run needs: the code, FleetPy, the shared inputs and the study area's folder, without the
    files earlier runs wrote. Returns their folders."""
    area = mtsm.area_paths(STUDY_AREA)
    if os.name == "nt":  # Windows' limit for a path; the longest one a model run writes
        longest = os.path.join(SOBOL_WORKERS_DIR, f"w{n}", os.path.relpath(
            mtsm.frt_demand_file(STUDY_AREA, 100, 100, 100, 100), mtsm.CODE_ROOT))
        if len(longest) > 259:
            sys.exit(f"ERROR: --sobol-workers: the project's folder has a path {len(longest) - 259} characters too long "
                     f"for its copies on Windows ({longest}); move the project to a shorter one")
    remove_sobol_workers()  # those of a run that was killed
    os.makedirs(SOBOL_WORKERS_DIR)
    with open(os.path.join(SOBOL_WORKERS_DIR, SOBOL_WORKERS_MARKER), "w") as f:
        f.write("Temporary copies of the project for the optimizer's Sobol candidates (--sobol-workers).\n")
    emptied = {os.path.normcase(d) for d in (area.initial_network_dir, area.final_network_dir, area.indiv_output_dir,
                                             area.output_dir, mtsm.FLEETPY_RESULTS_DIR)}

    def ignore(folder, names):  # the output folders themselves are kept, empty
        return names if os.path.normcase(folder) in emptied else []

    roots = []
    for k in range(1, n + 1):
        root = os.path.join(SOBOL_WORKERS_DIR, f"w{k}")
        for source in ("mtsm_model", "tools", mtsm.FLEETPY_DIR, mtsm.INPUT_PARAMETER_DIR, area.dir):
            source = os.path.join(mtsm.CODE_ROOT, source)
            shutil.copytree(source, os.path.join(root, os.path.relpath(source, mtsm.CODE_ROOT)), ignore=ignore)
        for source in ("mtsm_paths.py", "run_examples_new_parking.py", os.path.join("mtsm_data", "MANIFEST.csv")):
            shutil.copy2(os.path.join(mtsm.CODE_ROOT, source), os.path.join(root, source))
        # the area file of the frozen model file, which config.check_run_config compares the run's parameters with
        for name in os.listdir(mtsm.MTSM_DIR):
            source = os.path.join(mtsm.MTSM_DIR, name, "area_parameters.csv")
            if name != STUDY_AREA and os.path.isfile(source):
                os.makedirs(os.path.join(root, "mtsm_data", name))
                shutil.copy2(source, os.path.join(root, "mtsm_data", name))
        roots.append(root)
    return roots


def order_sobol_rows():
    """per_call_results.csv (and the timings, one line per row of it) in the order of the Sobol candidates, as a run
    without workers writes them; until now they are in the order in which the candidates finished. Nothing if they are
    in that order already, or once there are BO candidates."""
    with open(RESULTS_CSV_PATH, newline="", encoding="utf-8-sig") as f:
        header, *rows = list(csv.reader(f))
    if any(not row[-1].startswith("training_itr_") for row in rows):
        return
    order = sorted(range(len(rows)), key=lambda i: int(rows[i][-1].rsplit("_", 1)[1]))
    if order == list(range(len(rows))):
        return
    timings_path = os.path.join(optimization_folder_path, "indiv_call_timings_eval.csv")
    with open(timings_path, newline="") as f:
        timings_header, *timings = list(csv.reader(f))
    files = [(RESULTS_CSV_PATH, "utf-8-sig", header, rows)]
    if len(timings) == len(rows):
        files.append((timings_path, None, timings_header, timings))
    for path, encoding, first, lines in files:
        with open(path + ".tmp", "w", newline="", encoding=encoding) as f:
            csv.writer(f).writerows([first] + [lines[i] for i in order])
        os.replace(path + ".tmp", path)  # never a half-written file


def run_sobol_in_parallel(arms, n_workers):
    """Run the Sobol candidates not in objective_cache yet, n_workers at a time, and put their results there. If one
    fails, no further one is started, those running are finished and kept, and the optimizer stops."""
    todo = [(k, arm) for k, arm in enumerate(arms, start=1) if arm_key(arm.parameters) not in objective_cache]
    if not todo:
        return
    n_workers = min(n_workers, len(todo))
    logger.info(f"Sobol: {len(todo)} candidates to run, {n_workers} at the same time, in copies of the project in "
                f"{SOBOL_WORKERS_DIR}; the model's output: {SOBOL_LOG_DIR}")
    os.makedirs(SOBOL_LOG_DIR, exist_ok=True)
    free_roots = queue.Queue()
    for root in make_sobol_workers(n_workers):
        free_roots.put(root)
    # as run_examples_new_parking.py sets them when it starts itself again; set here, a model run is one process
    model_env = dict(os.environ, PYTHONHASHSEED="0")
    model_env.pop("PYTHONPATH", None)
    stop = threading.Event()
    processes = set()
    lock = threading.Lock()

    def run_candidate(k, arm):
        """in a worker thread; None if the stage was stopped before this candidate started"""
        if stop.is_set():
            return None
        root = free_roots.get()
        try:
            label = f"training_itr_{k}"
            start = time.time()
            # float32, as send_instruction
            values = torch.tensor([arm.parameters[p] for p in param_names]).numpy()
            config_file = write_candidate_config(values, number=k)
            output_files = model_output_files(values, root)
            for path in output_files:  # as run_script
                if os.path.exists(path):
                    os.remove(path)
            log_path = os.path.join(SOBOL_LOG_DIR, f"{label}.log")
            with open(log_path, "w") as log:
                with lock:
                    if stop.is_set():
                        return None
                    process = subprocess.Popen(model_command(config_file, root), cwd=root, env=model_env, stdout=log,
                                               stderr=subprocess.STDOUT)
                    processes.add(process)
                logger.info(f"Sobol candidate {k} started in {os.path.basename(root)}: {values.tolist()}")
                returncode = process.wait()
            with lock:
                processes.discard(process)
            check_model_run(values, returncode, output_files, log_path)
            output, metrics = collect_output(label, values, root)
            return label, values, output, metrics, time.time() - start
        except BaseException:
            stop.set()  # at once, before the next candidate can start
            raise
        finally:
            free_roots.put(root)

    failures = []
    n_done = len(arms) - len(todo)
    executor = concurrent.futures.ThreadPoolExecutor(n_workers)
    try:
        futures = {executor.submit(run_candidate, k, arm): (k, arm) for k, arm in todo}
        for future in concurrent.futures.as_completed(futures):  # the files below are written by this thread only
            k, arm = futures[future]
            try:
                result = future.result()
            except Exception as error:
                failures.append(f"Sobol candidate {k}: {error}")
                logger.error(f"{failures[-1]} No further candidate is started; those running are finished first.")
                continue
            if result is None:
                continue
            label, values, output, metrics, duration = result
            append_per_call_row(param_values=values, objective_values=output, metric_values=metrics,
                                iteration_type=label)
            append_call_timing(duration)
            objective_cache[arm_key(arm.parameters)] = (output, metrics)
            sync_results_to_persistent_storage()
            n_done += 1
            logger.info(f"Sobol candidate {k} finished after {duration / 60:.1f} min: subsidy {output[0]}, logsum "
                        f"{output[1]} ({n_done} of {len(arms)} done)")
    except BaseException:  # e.g. Ctrl+C or a failed backup: end the model runs, too
        with lock:
            stop.set()
            for process in processes:
                process.kill()
        raise
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
    if failures:
        raise RuntimeError("; ".join(failures) + " The finished candidates are kept: --resume continues the run.")


def initialize_experiment(experiment):
    global candidate_count
    sobol_run = Models.SOBOL(search_space=experiment.search_space, seed=SOBOL_SEED).gen(n_samples)  # seeded since 2026-12-16
    if RESUMING:  # the Sobol candidates run so far: their results into objective_cache, so they are not run again
        # by their number in the label: with --sobol-workers they are written in the order in which they finished
        done = {int(r["iteration_type"].rsplit("_", 1)[1]): r for r in PREVIOUS_ROWS
                if r["iteration_type"].startswith("training_itr_")}
        for k, arm in enumerate(sobol_run.arms, start=1):
            row = done.get(k)
            if row is None:
                continue
            if arm_f32(arm.parameters) != row["f32"]:
                sys.exit(f"ERROR: --resume: Sobol candidate {k} is not the one in per_call_results.csv")
            objective_cache[arm_key(arm.parameters)] = (row["objectives"], row["metrics"])
        logger.info(f"--resume: {len(done)} of {n_samples} Sobol candidates from per_call_results.csv")
    if _args.sobol_workers > 1:
        run_sobol_in_parallel(sobol_run.arms, _args.sobol_workers)
    experiment.new_batch_trial(sobol_run).run()
    sobol_data = experiment.fetch_data()
    # also for a run with workers that was stopped and is continued without them
    order_sobol_rows()
    sync_results_to_persistent_storage()
    if os.path.isfile(os.path.join(SOBOL_WORKERS_DIR, SOBOL_WORKERS_MARKER)):
        remove_sobol_workers()
    candidate_count = max(candidate_count, n_samples)  # config_call_NNNN.csv: the BO candidates come after the Sobol ones
    return sobol_data


data = initialize_experiment(experiment)

training_end_time = time.time()
training_duration = training_end_time - training_start_time
print(f"\n{Fore.GREEN}Training duration is {training_duration:.2f} seconds")
if _args.sobol_only:
    logger.info(f"--sobol-only: the {n_samples} Sobol candidates are done; continue with --resume")
    sync_results_to_persistent_storage()
    sys.exit(0)

optimization_start_time = time.time()
# Run optimization using qNEHVI acquisition function
hv_list = []


def record_bo_iteration(i, arms, new):
    """The hypervolume after BO iteration i (all candidates so far); for a new iteration also a line in hypervolume.csv
    and its candidate(s) in bo_candidates.csv (since 2026-12-16), then the backup."""
    exp_df = exp_to_df(experiment)
    outcomes = torch.tensor(exp_df[["Total subsidy ($)", "Total mob. Logsum increase with micro"]].values, **tkwargs)
    # Compute hypervolume
    partitioning = DominatedPartitioning(ref_point=torch.tensor(ref_point, **tkwargs), Y=outcomes)
    try:
        hv = partitioning.compute_hypervolume().item()
    except:
        hv = 0
        print("Failed to compute hypervolume")
    hv_list.append(hv)
    print(f"{Fore.MAGENTA}Iteration {i}, Hypervolume: {hv}{Style.RESET_ALL}")
    logger.info(f"Iteration {i}, Hypervolume: {hv}" + ("" if new else " (resumed)"))
    if new:
        with open(HV_CSV_PATH, "a", newline="") as f:
            csv.writer(f).writerow([i, len(exp_df), repr(hv), time.strftime("%Y-%m-%d %H:%M:%S")])
        with open(BO_CANDIDATES_CSV_PATH, "a", newline="") as f:
            for arm in arms:
                csv.writer(f).writerow([i] + [repr(arm.parameters[p]) for p in param_names])
        sync_results_to_persistent_storage()


n_resumed = 0
if RESUMING:
    # the BO iterations of the run so far, in their order: the candidates of bo_candidates.csv, then any candidate run
    # after the last line there (the job ended between its model run and that line), with its float32 values
    _int_params = {p.name for p in search_space.parameters.values() if p.parameter_type == ParameterType.INT}
    _cast = lambda p, v: int(v) if p in _int_params else float(v)
    with open(BO_CANDIDATES_CSV_PATH, newline="") as f:
        _recorded = [[_cast(p, v) for p, v in zip(param_names, row[1:])] for row in list(csv.reader(f))[1:]]
    _resume_arms = [dict(zip(param_names, values)) for values in _recorded]
    _recorded_f32 = {arm_f32(a) for a in _resume_arms}
    _results = {row["f32"]: row for row in PREVIOUS_ROWS}
    for row in PREVIOUS_ROWS:
        if row["iteration_type"].startswith("optimization_itr_") and row["f32"] not in _recorded_f32:
            _resume_arms.append({p: _cast(p, v) for p, v in zip(param_names, row["f32"])})
    for k, parameters in enumerate(_resume_arms, start=1):
        row = _results.get(arm_f32(parameters))
        if row is None:
            sys.exit(f"ERROR: --resume: BO iteration {k} of bo_candidates.csv has no result in per_call_results.csv")
        objective_cache[arm_key(parameters)] = (row["objectives"], row["metrics"])
        trial = experiment.new_batch_trial()
        trial.add_arm(Arm(parameters=parameters))
        trial.run()
        data = Data.from_multiple_data([data, trial.fetch_data()])
        record_bo_iteration(k, trial.arms, new=k > len(_recorded))
        n_resumed = k
    # the labels of the next model runs (optimization_itr_N) continue after those of the run so far
    optimization_itr_counter = 1 + sum(1 for r in PREVIOUS_ROWS if r["iteration_type"].startswith("optimization_itr_"))
    logger.info(f"--resume: {n_resumed} BO iterations from the run so far; continuing with iteration {n_resumed + 1}")

for i in range(n_resumed + 1, N_BATCH + 1):
    if i == 0:
        print(f"\n\n{Fore.RED}Sobol Samples End Here{Style.RESET_ALL}")
        logger.info(f"Sobol Samples End Here")
        print(f"{Fore.RED}Optimization Loop Starts Here{Style.RESET_ALL}\n\n")
        logger.info(f"Optimization Loop Starts Here")

    model = Models.BOTORCH_MODULAR(
        experiment=experiment,
        data=data,
    )

    # Generate new candidates
    generator_run = model.gen(BATCH_SIZE)

    # Create and run the batch trial
    trial = experiment.new_batch_trial(generator_run=generator_run)
    trial.run()

    # Fetch data and update
    data = Data.from_multiple_data([data, trial.fetch_data()])

    # the hypervolume, hypervolume.csv and bo_candidates.csv
    record_bo_iteration(i, generator_run.arms, new=True)

optimization_end_time = time.time()
optimization_duration = optimization_end_time - optimization_start_time
print(f"\n{Fore.GREEN}Optimization duration is {optimization_duration:.2f} seconds")
# ----------------------------------------------------------------------------------------------------------------------
# Save inputs and objectives as per new method
df = exp_to_df(experiment).sort_values(by=["trial_index"])
df.to_csv(os.path.join(optimization_folder_path, "optimization_result_new_method.csv"), index=False)
# ----------------------------------------------------------------------------------------------------------------------
# Non Dominant Data Collection (Work on this part)
all_objectives_tensor = torch.tensor(all_objectives_opt_itr)  # This does not include sobol iterations
all_inputs_tensor = torch.tensor(all_inputs_opt_itr)  # This does not include sobol iterations
all_other_metrics_tensor = torch.tensor(all_other_metrics_opt_itr)  # This does not include sobol iterations

sorted_indices = all_objectives_tensor[:, 0].sort()[1]

all_objectives_tensor_sorted = all_objectives_tensor[sorted_indices]
all_inputs_sorted = all_inputs_tensor[sorted_indices]
all_other_metrics_sorted = all_other_metrics_tensor[sorted_indices]

non_dominated_mask = is_non_dominated(all_objectives_tensor_sorted)

final_non_dominated_input_tensor = all_inputs_sorted[non_dominated_mask]
final_non_dominated_objective_tensor = all_objectives_tensor_sorted[non_dominated_mask]
final_non_dominated_other_metrics_tensor = all_other_metrics_sorted[non_dominated_mask]

df_non_dom_inputs = pd.DataFrame(final_non_dominated_input_tensor.numpy(),
                                 columns=PARAM_COLS)
df_non_dom_objectives = pd.DataFrame(final_non_dominated_objective_tensor.numpy(),
                                     columns=OBJECTIVE_COLS)
df_non_dom_metrics = pd.DataFrame(final_non_dominated_other_metrics_tensor.numpy(),
                                  columns=METRIC_COLS)

df_total_non_dom = pd.concat([df_non_dom_inputs, df_non_dom_objectives, df_non_dom_metrics], axis=1)
df_total_non_dom.to_csv(os.path.join(optimization_folder_path, "non_dominated_data_old_method.csv"), index=False)
# ----------------------------------------------------------------------------------------------------------------------
# Work on this part
# Save the results to a CSV file
final_all_inputs = numpy.array(all_inputs)
final_all_objectives = numpy.array(all_objectives)
final_all_other_metrics = numpy.array(all_other_metrics)

df_inputs = pd.DataFrame(all_inputs,
                         columns=PARAM_COLS)
df_objectives = pd.DataFrame(all_objectives, columns=OBJECTIVE_COLS)
df_other_metrics = pd.DataFrame(all_other_metrics, columns=METRIC_COLS)

# Concatenate all data and save to output file
df_total = pd.concat([df_inputs, df_objectives, df_other_metrics], axis=1)
df_total.to_csv(os.path.join(optimization_folder_path, "result_old_method.csv"), index=False)
# ----------------------------------------------------------------------------------------------------------------------
opt_iter_labels = numpy.repeat(numpy.arange(1, N_BATCH + 1), BATCH_SIZE)[:len(all_objectives_opt_itr)]
sorted_idx = all_objectives_tensor[:, 0].sort()[1].cpu().numpy()
non_dom_mask_np = non_dominated_mask.cpu().numpy()
non_dominated_batch_numbers = opt_iter_labels[sorted_idx][non_dom_mask_np]
df_total_non_dom["non_dom_batch_num"] = non_dominated_batch_numbers
df_total_non_dom.to_csv(os.path.join(optimization_folder_path, "non_dominated_data_old_method_with_batch_num.csv"),
                        index=False)
# ----------------------------------------------------------------------------------------------------------------------
print(f"Hypervolumes: {hv_list}")
print(f"Non-dom batch numbers: {non_dominated_batch_numbers}")
sync_results_to_persistent_storage()  # HPC: the result files written after the loop
# ----------------------------------------------------------------------------------------------------------------------
