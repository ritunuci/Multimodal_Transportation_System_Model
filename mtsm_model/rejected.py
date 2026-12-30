"""Travelers whose microtransit request FleetPy rejected take their base-case choice (docs/open_issues.md I-57; since
2026-12-30, user's decisions; model file switch rejected_to_base_choice).

A traveler pays the fares and keeps the logsum gain of the path chosen in the mode choice, before FleetPy runs; FleetPy
answers only with averages (waiting times, detour ratios, rejection rates). With the switch on, model.py runs FleetPy
once more after the last iteration, on its demand (so FleetPy's results describe the final choices), and then:
- rejected_travelers: a traveler is rejected if one of the FleetPy requests of the path (one per microtransit leg)
  got no offer, or was not simulated (not in FleetPy's user stats). The synthetic requests of demand_upscaling are not
  travelers and are not looked at.
- apply_base_choice: a rejected traveler takes the base case's choice instead (car, or walk + FRT at the base headway
  and the base fare, as stored in iteration 0; a traveler without a car has transit there): its trips, fares,
  times, miles and generalized cost, a logsum gain of 0, no mode switch. Their FleetPy requests stay in FleetPy's
  results, which they did not change (a rejected request uses no vehicle).
The rejection penalty in the mode choice is unchanged; nothing changes inside the iterations.
"""
import csv

from mtsm_model import config


def rejected_request_ids(user_stats_file):
    """The ids of FleetPy's requests without an offer (as microtransit.rejection_rates_peak_offpeak), and the ids
    of all requests in the file."""
    rejected, simulated = set(), set()
    with open(user_stats_file, newline="") as f:
        for row in csv.DictReader(f):
            rq = int(row["request_id"])
            simulated.add(rq)
            if len(row["offers"]) <= 2:  # no offer
                rejected.add(rq)
    return rejected, simulated


def rejected_travelers(user_stats_file, request_owner):
    """{traveler rq_id: number of its FleetPy requests} of the rejected travelers. request_owner: {FleetPy request id:
    traveler rq_id} of the last iteration's demand file (TravelerState.fleetpy_request_owner)."""
    rejected_ids, simulated = rejected_request_ids(user_stats_file)
    requests_of = {}
    for rq_fleetpy, rq_id in request_owner.items():
        requests_of.setdefault(rq_id, []).append(rq_fleetpy)
    rejected = {}
    for rq_id, ids in requests_of.items():
        if any(i in rejected_ids or i not in simulated for i in ids):
            rejected[rq_id] = len(ids)
    not_simulated = sum(1 for i in request_owner if i not in simulated)
    print(f"Rejected travelers (I-57): {len(rejected)} of {len(requests_of)} microtransit travelers of the sample "
          f"({sum(rejected.values())} of {len(request_owner)} requests"
          + (f"; {not_simulated} requests not simulated by FleetPy" if not_simulated else "") + ")")
    return rejected


def apply_base_choice(state, base, totals, rejected, tt_num_agents):
    """Give each rejected traveler (rejected_travelers) the base case's choice: change the traveler's values in
    state (TravelerState) and the totals (IterationTotals) of the last iteration, as if the iteration had given that
    choice. base: the BaseCase with the per-traveler values of iteration 0. Sets state.agent_rejected."""
    for rq_id in rejected:
        if state.pre_iter_mode.get(rq_id) != "T" or state.ag_num_M_trips.get(rq_id, 0) == 0:
            raise ValueError(f"traveler {rq_id} has FleetPy requests but no microtransit trip in the last iteration")
        if rq_id not in base.off_micro_ag_mode:
            raise ValueError(f"traveler {rq_id}: no base-case choice (the base case is computed only in the first "
                             f"scenario's iteration 0; rejected_to_base_choice needs it)")
        # take out the traveler's trip of the last iteration
        n_M, n_F, n_W = state.ag_num_M_trips[rq_id], state.ag_num_F_trips[rq_id], state.ag_num_W_trips[rq_id]
        totals.num_M_trips -= n_M
        totals.num_F_trips -= n_F
        totals.num_W_trips -= n_W
        if n_M != 0 and n_F == 0:
            totals.pure_M_user -= 1
        elif n_M != 0 and n_F != 0:
            totals.M_F_user -= 1
        totals.VMT_M -= state.ag_VMT_M[rq_id]
        totals.VMT_F -= state.ag_VMT_F[rq_id]
        totals.VMT_W -= state.ag_VMT_W[rq_id]

        # the base case's trip (iteration.run_iteration, "calculate the output metrics of turn-off microtransit")
        mode = base.off_micro_ag_mode[rq_id]
        state.pre_iter_mode[rq_id] = mode
        state.agent_travel_time[rq_id] = base.off_micro_ag_tot_tt[rq_id]
        state.agent_travel_dist[rq_id] = base.off_micro_ag_tot_dist[rq_id] * config.MILE_METER  # in meters
        state.agent_op_cost[rq_id] = base.off_micro_agent_op_cost[rq_id]
        state.agent_parking_cost[rq_id] = base.off_micro_agent_parking_cost[rq_id]
        state.agent_gen_cost[rq_id] = base.off_micro_agent_gen_cost[rq_id]
        state.agent_op_cost_Micro[rq_id] = 0
        state.agent_M_tot_wait_time[rq_id] = 0
        state.agent_M_tot_travel_time[rq_id] = 0
        state.ag_VMT_M[rq_id] = 0
        state.ag_num_M_trips[rq_id] = 0
        if mode == "C":
            totals.num_car_trips += 1
            totals.VMT_auto += base.off_micro_ag_tot_dist[rq_id]
            state.agent_op_cost_Fix[rq_id] = 0
            state.agent_F_tot_wait_time[rq_id] = 0
            state.agent_F_tot_travel_time[rq_id] = 0
            state.agent_tot_walk_time[rq_id] = 0
            state.ag_VMT_F[rq_id] = 0
            state.ag_VMT_W[rq_id] = 0
            state.ag_num_F_trips[rq_id] = 0
            state.ag_num_W_trips[rq_id] = 0
        else:
            n_F_base = base.off_micro_ag_num_F_trips[rq_id]
            walk_only = base.off_micro_ag_walk_only[rq_id]
            totals.num_F_trips += n_F_base
            totals.num_W_trips += 1 if walk_only else 0
            if n_F_base != 0:
                totals.pure_F_user += 1
            totals.VMT_F += base.off_micro_ag_VMT_F[rq_id]
            totals.VMT_W += base.off_micro_ag_VMT_W[rq_id]
            state.agent_op_cost_Fix[rq_id] = base.off_micro_agent_F_fare[rq_id]
            state.agent_F_tot_wait_time[rq_id] = base.off_micro_agent_F_tot_wait_time[rq_id]
            state.agent_F_tot_travel_time[rq_id] = base.off_micro_ag_F_travel_time[rq_id]
            state.agent_tot_walk_time[rq_id] = base.off_micro_agent_tot_walk_time[rq_id]
            state.ag_VMT_F[rq_id] = base.off_micro_ag_VMT_F[rq_id]
            state.ag_VMT_W[rq_id] = base.off_micro_ag_VMT_W[rq_id]
            state.ag_num_F_trips[rq_id] = n_F_base
            state.ag_num_W_trips[rq_id] = 1 if walk_only else 0
        # no gain from microtransit, and the choice of the base case
        state.mob_logsum_delta[rq_id] = 0
        state.agent_switch_mode[rq_id] = 0
        state.travel_time_delta[rq_id] = 0
        state.gen_cost_delta[rq_id] = 0
        state.agent_choice_prob[rq_id] = base.off_micro_agent_choice_prob[rq_id]
        state.agent_ran_num[rq_id] = base.off_micro_agent_ran_num[rq_id]
        state.agent_rejected[rq_id] = 1
    totals.num_transit_users = tt_num_agents - totals.num_car_trips
