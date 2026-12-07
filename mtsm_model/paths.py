"""A traveler's networks and least generalized cost paths (restructuring step 5, docs/entry_script_refactor_plan.md).

Three paths per traveler and iteration: by car (auto network), by walk + fixed-route transit (FRT-only network, the
"without microtransit" base case) and by walk + microtransit + FRT (the super-network with microtransit). Moved from
run_examples_new_parking.py; the calls of network_algorithms are unchanged. The car and FRT paths do not change
between iterations; iteration.run_iteration searches them in a scenario's first iteration and then reuses them
(dest_only, check_frt_network_reusable).

"""
from dataclasses import dataclass, replace
from typing import Any

from mtsm_model.helpers import network_algorithms as n_a
from mtsm_model import config


@dataclass
class AutoPath:
    visited_temp: Any  # generalized cost to each node
    time_visited_temp: Any
    dist_visited_temp: Any
    fare_visited_temp: Any
    path: Any
    time_path: Any
    time_path_all_: Any  # (node, time, link_type, route) from origin to destination


@dataclass
class FrtPath:
    visited_temp: Any
    time_visited_temp: Any
    dist_visited_temp: Any
    fare_visited_temp: Any
    path: Any
    time_path: Any
    time_path_all_: Any  # (node, time, link_type, route) from origin to destination
    dist_path_all_: Any  # (node, dist, link_type, route) from origin to destination
    # the FRT and microtransit fares, kept since 2026-12-05 so that an "frt_only" scenario at the base design can
    # reuse this path as its own (micro_from_frt)
    F_fare_visited_temp: Any = None
    M_fare_visited_temp: Any = None


@dataclass
class MicroPath:
    visited_temp: Any
    time_visited_temp: Any
    dist_visited_temp: Any
    fare_visited_temp: Any
    F_fare_visited_temp: Any
    M_fare_visited_temp: Any
    time_path_all_: Any
    dist_path_all_: Any


def off_period_micro_network(microtransit_run, initial_super_network, headway):
    """The network of the "microtransit" search outside the operating periods, the same in every iteration: "micro"
    the FRT-only network at the scenario's headway (I-38), "micro_only" the walk-only network (I-53 (a2)). Since
    2026-12-06 the path found there in a scenario's first iteration is reused in its later iterations
    (iteration.run_iteration, fixed_off_period_paths)."""
    if microtransit_run == "micro":
        return initial_super_network["frt_scenario"][headway]
    if microtransit_run == "micro_only":
        return initial_super_network["walk_only"]
    raise ValueError("no microtransit operating periods in %r" % microtransit_run)


def networks_for_traveler(microtransit_run, iteration, time_period, operating_periods, initial_super_network,
                          final_super_network, auto_network, headway, virstop, M_operating_hrs, fleet_size):
    """The FRT-only network (T_F_network) and the network with microtransit (T_micro_network) for a traveler who
    departs in time_period. T_F_network is the base case's: FRT at base_frt_headway (I-28). Iteration 0 uses the
    initial super-network, later iterations the one updated with FleetPy's results. Outside the microtransit
    operating periods: the FRT-only network at the scenario's headway ("micro"; since 2026-11-24, I-38, before at
    base_frt_headway, the base case's network). "micro_only" (no FRT; since 2026-12-05, I-53 (a2)): the walk-only
    network as T_F_network, and as T_micro_network outside the operating periods (until then the auto network
    there, whose path was not used: no transit, car with probability 1). "frt_only" (since 2026-12-05, I-54): the
    FRT-only network at the scenario's headway in every period."""
    # 1108 Siwei: read the initial super-network according to "microtransit", "fixed route trasnit headway","virstop", and "time_period"
    T_F_network = \
        initial_super_network["non_micro"][
            config.BASE_FRT_HEADWAY]
    if microtransit_run == "micro_only":
        T_F_network = initial_super_network["walk_only"]  # I-53 (a2), 2026-12-05
    if microtransit_run == "frt_only":
        # no microtransit (I-54, 2026-12-05): the FRT-only network at the scenario's headway in every period and
        # iteration, like a "micro" traveler outside the operating periods
        return T_F_network, initial_super_network["frt_scenario"][headway]
    if iteration == 0:
        if microtransit_run == "micro":
            if time_period in operating_periods:
                # the traveler's period (per-period initial networks since 2026-11-24)
                T_micro_network = initial_super_network["micro"][headway][virstop][M_operating_hrs][time_period]
            else:
                # I-38: was T_F_network
                T_micro_network = off_period_micro_network(microtransit_run, initial_super_network, headway)
        if microtransit_run == "micro_only":
            if time_period in operating_periods:
                # the traveler's period (per-period micro_only networks since 2026-12-05, I-53)
                T_micro_network = initial_super_network["micro_only"][virstop][M_operating_hrs][time_period]
            else:
                # I-53 (a2): was auto_network
                T_micro_network = off_period_micro_network(microtransit_run, initial_super_network, headway)

    else:
        if microtransit_run == "micro":
            if time_period in operating_periods:
                T_micro_network = final_super_network["micro"][headway][virstop][M_operating_hrs][time_period][fleet_size]
            else:
                # I-38: was T_F_network
                T_micro_network = off_period_micro_network(microtransit_run, initial_super_network, headway)
        if microtransit_run == "micro_only":
            if time_period in operating_periods:
                T_micro_network = final_super_network["micro_only"][virstop][M_operating_hrs][time_period][fleet_size]
            else:
                # I-53 (a2): was auto_network
                T_micro_network = off_period_micro_network(microtransit_run, initial_super_network, headway)
    return T_F_network, T_micro_network


def auto_path(study_area, auto_network, agent, cfg, iteration):
    """Compute the car path. Returns parking_dur, bt_c_gas and the AutoPath."""
    parking_dur, bt_c_gas, auto_visited_temp, auto_time_visited_temp, auto_dist_visited_temp, auto_fare_visited_temp,F_fare_visited_temp,M_fare_visited_temp, auto_path, auto_time_path,auto_dist_path = n_a.generalized_cost_dijsktra_OD_heap(study_area,auto_network, agent,cfg.transit_fare,cfg.microtransit_start_fare,cfg.microtransit_dist_based_rate,cfg.PkFareFactor,cfg.OffPkFareFactor,cfg.Fixed2MicroFactor,cfg.Micro2FixedFactor,mode="C", verbose=False, iteration=iteration)
    auto_time_path_all_ = n_a.getTrajectory_O_to_D(agent.rq_O, agent.rq_D, auto_time_path, auto_visited_temp)
    auto = AutoPath(auto_visited_temp, auto_time_visited_temp, auto_dist_visited_temp, auto_fare_visited_temp,
                    auto_path, auto_time_path, auto_time_path_all_)
    return parking_dur, bt_c_gas, auto


def frt_path(study_area, T_F_network, agent, cfg, total_rejection_penalty, iteration):
    """Compute the walk + FRT path of the base case, with the base FRT fare."""
    visited_temp_F, time_visited_temp_F, dist_visited_temp_F, fare_visited_temp_F,F_fare_visited_temp_F,M_fare_visited_temp_F, path_F, time_path_F,dist_path_F = n_a.generalized_cost_dijsktra_OD_heap(study_area,T_F_network, agent,config.BASE_FRT_FARE, cfg.microtransit_start_fare,cfg.microtransit_dist_based_rate,cfg.PkFareFactor,cfg.OffPkFareFactor,cfg.Fixed2MicroFactor,cfg.Micro2FixedFactor,mode="T",verbose=False, total_rejection_penalty=total_rejection_penalty, iteration=iteration)
    # the transit search returns the finished trajectories (since 2026-11-25, I-22; the FRT VMT is computed from the
    # distance trajectory)
    transit_time_path_all_F = time_path_F
    transit_dist_path_all_F = dist_path_F
    frt = FrtPath(visited_temp_F, time_visited_temp_F, dist_visited_temp_F, fare_visited_temp_F, path_F, time_path_F,
                  transit_time_path_all_F, transit_dist_path_all_F, F_fare_visited_temp_F, M_fare_visited_temp_F)
    return frt


def micro_path(study_area, T_micro_network, agent, cfg, total_rejection_penalty, iteration):
    """Compute the walk + microtransit + FRT path, with the scenario's fares."""
    visited_temp, time_visited_temp,dist_visited_temp,fare_visited_temp,F_fare_visited_temp,M_fare_visited_temp, path, time_path,dist_path = n_a.generalized_cost_dijsktra_OD_heap(study_area,T_micro_network,agent,cfg.transit_fare,cfg.microtransit_start_fare,cfg.microtransit_dist_based_rate,cfg.PkFareFactor,cfg.OffPkFareFactor,cfg.Fixed2MicroFactor,cfg.Micro2FixedFactor,mode="T",verbose=False, total_rejection_penalty=total_rejection_penalty, iteration=iteration)
    # the finished trajectories, from the search (since 2026-11-25, I-22; microtransit and FRT VMT from the distance one)
    transit_time_path_all_ = time_path
    transit_dist_path_all_ = dist_path
    return MicroPath(visited_temp, time_visited_temp, dist_visited_temp, fare_visited_temp, F_fare_visited_temp,
                     M_fare_visited_temp, transit_time_path_all_, transit_dist_path_all_)


def same_search(network_a, fare_a, network_b, fare_b):
    """True if a transit search gives the same result on network_a at fare_a as on network_b at fare_b: the same fare
    and, at every node, the same outgoing links in the same order (the order decides between paths of equal cost).
    Since 2026-12-05: an "frt_only" scenario at the base design then reuses the base case's path (micro_from_frt)."""
    return fare_a == fare_b and n_a.out_links(network_a) == n_a.out_links(network_b)


def micro_from_frt(frt):
    """The base case's walk + FRT path (a dest_only FrtPath) as the scenario's path, without a second search: for
    an "frt_only" scenario whose network and fare are the base case's (same_search; since 2026-12-05). The values are
    those of that search, so they equal what micro_path would return."""
    return MicroPath(frt.visited_temp, frt.time_visited_temp, frt.dist_visited_temp, frt.fare_visited_temp,
                     frt.F_fare_visited_temp, frt.M_fare_visited_temp, frt.time_path_all_, frt.dist_path_all_)


def dest_only(p, dest):
    """A copy of an AutoPath or FrtPath with only what is read after the search: the values at the destination (as
    one-entry dicts) and the trajectories. path and time_path are dropped. The full result takes about 0.25 MB per
    traveler; the copy is kept for all iterations of a scenario."""
    # an FrtPath's FRT and microtransit fares too (kept since 2026-12-05)
    fares = {f: {dest: getattr(p, f)[dest]} for f in ("F_fare_visited_temp", "M_fare_visited_temp")
             if getattr(p, f, None) is not None}
    return replace(p, visited_temp={dest: p.visited_temp[dest]}, time_visited_temp={dest: p.time_visited_temp[dest]},
                   dist_visited_temp={dest: p.dist_visited_temp[dest]}, fare_visited_temp={dest: p.fare_visited_temp[dest]},
                   path=None, time_path=None, **fares)


def check_frt_network_reusable(T_F_network, what="the FRT-only network"):
    """The FRT path is reused across iterations, but the rejection penalty changes between iterations. It applies only
    to microtransit waiting links (link type 5), so the FRT-only network must have none. Since 2026-12-06 also for the
    network outside the operating periods (off_period_micro_network), whose paths are reused too (what: its name in
    the message)."""
    for from_node, to_node, d in T_F_network.edges(data=True):
        if d["object"].link_type == 5:
            raise ValueError("%s has a microtransit waiting link (%s -> %s); its paths cannot be reused across "
                             "iterations" % (what, from_node, to_node))
