"""Check that the compiled transit search (mtsm_model/helpers/transit_search_nb.py) gives exactly the results of the
reference (network_algorithms.transit_label_search), and record their fingerprint if it does (since 2026-12-07).

    python tools/check_transit_search.py [--travelers N] [--seed S] [--no-record]

A run with numba_path_search True stops while either version differs from the recorded fingerprint, so after any
change to either version (the fare rules, the search, even a comment) this check must pass before such a run
(README.md, "Transit path search"). Exit code 1 on a difference; then nothing is recorded.

What it compares, for every search: all nine return values (values with their exact float bits, Python types,
trajectories), the lines printed, or the same error (type and message). The searches:
  - networks: the study area's super-networks (networks/: the microtransit networks x initial_detour_factor as in
    iteration 0, the FRT-only networks, their walk-only network, the AM car network) and every network the last runs
    wrote (initial_network/, final_network/: FleetPy's times);
  - travelers: N per network (default 60), drawn from the area's demand file (seed S, default 0), plus one whose
    destination is its origin and one whose destination is in no network (an error in both);
  - settings, one per search in turn: the model file's fares, the base FRT fare, other discount factors (fixed2micro
    and micro2fixed 0.5 or 1), the peak or off-peak factor, random fares within the optimizer's ranges; a rejection
    penalty of 0 (int), a float or an np.float64 (as from iteration 1); iteration 0 or 1; and each search with the
    transfer penalty on and off.
The model file is the frozen one, or MTSM_CONFIG_FILE as for a run.
"""
import argparse
import contextlib
import copy
import glob
import io
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np

import mtsm_paths as mtsm
from mtsm_model import config
from mtsm_model import mtsm_global_parameters as gp
from mtsm_model.helpers import network_algorithms as n_a
from mtsm_model.helpers import transit_search_nb as nb


def same(x, y):
    """Equal values of the same type; floats bit for bit."""
    if type(x) is not type(y):
        return False
    if isinstance(x, float):  # also np.float64
        return float(x).hex() == float(y).hex()
    if isinstance(x, (list, tuple)):
        return len(x) == len(y) and all(same(a, b) for a, b in zip(x, y))
    if isinstance(x, dict):
        return list(x) == list(y) and all(same(x[k], y[k]) for k in x)
    return x == y


def call(search, args):
    """(result or None, error (type name, message) or None, printed text, seconds)"""
    out = io.StringIO()
    t = time.perf_counter()
    try:
        with contextlib.redirect_stdout(out):
            result = search(*args)
        error = None
    except (ValueError, KeyError, TypeError) as e:
        result, error = None, (type(e).__name__, str(e))
    return result, error, out.getvalue(), time.perf_counter() - t


def networks(area):
    """[(name, graph)]: the area's networks and those the last runs wrote."""
    paths = mtsm.area_paths(area)
    found = []
    for f in sorted(glob.glob(os.path.join(paths.networks_dir, "super_network_micro_virstop_*.csv"))):
        found.append((os.path.basename(f) + " x initial_detour_factor",
                      n_a.read_super_network(f, config.INITIAL_DETOUR_FACTOR)))
    for f in (paths.super_network_frt_file, paths.super_network_frt_base_headway_file):
        if os.path.isfile(f):
            g = n_a.read_super_network(f)
            found.append((os.path.basename(f), g))
            if f == paths.super_network_frt_file:
                found.append((os.path.basename(f) + " walk only", n_a.walk_only_network(g)))
    car = sorted(glob.glob(os.path.join(paths.networks_dir, "car_network_AM.csv"))) or \
        sorted(glob.glob(os.path.join(paths.networks_dir, "car_network*.csv")))[:1]
    for f in car:
        found.append((os.path.basename(f), n_a.read_super_network(f)))
    for d in (paths.initial_network_dir, paths.final_network_dir):
        for f in sorted(glob.glob(os.path.join(d, "*.csv"))):
            found.append((os.path.relpath(f, paths.dir), n_a.read_super_network(f)))
    return found


def settings(cfg, rng, n):
    """n settings: (transit fare, start fare, $/m rate, peak factor, fixed2micro, micro2fixed, rejection penalty,
    iteration)"""
    base = (cfg.transit_fare, cfg.microtransit_start_fare, cfg.microtransit_dist_based_rate, cfg.PkFareFactor,
            cfg.Fixed2MicroFactor, cfg.Micro2FixedFactor)
    fixed = [
        base,
        (config.BASE_FRT_FARE,) + base[1:],
        base[:3] + (cfg.OffPkFareFactor,) + base[4:],
        base[:4] + (0.5, 0.5),
        base[:4] + (1.0, 1.0),
        base[:4] + (0.5, 0.0),
    ]
    penalties = [0, 0.35, np.float64(0.7), np.float64(1.25)]
    out = []
    for i in range(n):
        if i % 2 == 0 or not fixed:
            fares = fixed[(i // 2) % len(fixed)]
        else:  # the optimizer's ranges (Bayesian_optimization_script.py) and discount factors in [0, 1]
            fares = (rng.uniform(1.0, 5.0), rng.uniform(0.0, 3.0), rng.uniform(0.0, 5.0) / config.MILE_METER,
                     rng.uniform(1.0, 4.0), rng.choice([1.0, rng.uniform(0.0, 1.0)]), rng.uniform(0.0, 1.0))
        out.append(tuple(float(v) for v in fares) + (penalties[i % len(penalties)], i % 3 % 2))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--travelers", type=int, default=60, help="travelers per network (default 60)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--no-record", action="store_true", help="compare only; do not record the fingerprint")
    args = parser.parse_args()

    cfg = config.read_run_config()
    area = config.PARAMETERS[gp.G_STUDY_AREA]
    rng = random.Random(args.seed)
    agents = n_a.read_request(mtsm.area_paths(area).demand_file)
    nets = networks(area)
    print("%d networks, %d travelers per network (+2: destination = origin, unreachable), model file %s"
          % (len(nets), args.travelers, config.CONSTANT_CONFIG_FILE))

    penalty_key = gp.G_ENABLE_NUM_TRANSFER_PENALTY
    penalty_before = config.PARAMETERS[penalty_key]
    n = n_err = 0
    t_ref = t_nb = 0.0
    differences = []
    try:
        for name, graph in nets:
            picked = rng.sample(agents, min(args.travelers, len(agents)))
            looped = copy.copy(picked[0])
            looped.rq_D = looped.rq_O
            lost = copy.copy(picked[-1])
            lost.rq_D = 10 ** 6  # not in any network: both must raise the same error
            for agent, s in zip(picked + [looped, lost], settings(cfg, rng, len(picked) + 2)):
                *fares, penalty, iteration = s
                for transfer_penalty in (False, True):
                    config.PARAMETERS[penalty_key] = transfer_penalty
                    call_args = (graph, agent, *fares, penalty, iteration)
                    r1, e1, p1, s1 = call(n_a.transit_label_search, call_args)
                    r2, e2, p2, s2 = call(nb.transit_label_search, call_args)
                    n += 1
                    n_err += e1 is not None
                    t_ref += s1
                    t_nb += s2
                    if not (same(r1, r2) and e1 == e2 and p1 == p2):
                        differences.append((name, agent.rq_id, s, transfer_penalty, e1, e2,
                                            [i for i in range(9) if r1 and r2 and not same(r1[i], r2[i])],
                                            p1 == p2))
    finally:
        config.PARAMETERS[penalty_key] = penalty_before

    print("%d searches (%d of them errors in both, e.g. an unreachable destination): reference %.1f s, compiled %.1f s"
          % (n, n_err, t_ref, t_nb))
    if differences:
        print("DIFFERENCES: %d" % len(differences))
        for d in differences[:10]:
            print("  network %s, traveler %s, setting %s, transfer penalty %s: errors %s / %s, differing values %s, "
                  "same printed lines %s" % d)
        print("nothing recorded; a run with numba_path_search True stops until this check passes")
        sys.exit(1)
    print("no differences")
    if args.no_record:
        print("fingerprint not recorded (--no-record)")
        return
    fp = nb.write_fingerprints("%d searches on %d networks, no differences" % (n, len(nets)))
    print("recorded in %s: reference %s..., compiled %s..." % (os.path.relpath(nb.FINGERPRINT_FILE),
                                                               fp["reference"][:12], fp["compiled"][:12]))


if __name__ == "__main__":
    main()
