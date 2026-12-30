"""The results of a scenario after convergence (restructuring step 7, docs/entry_script_refactor_plan.md).

Operating costs, revenues and subsidies; fixed-route link VMT files; the individual-results files
(with microtransit, and for the fixed-route-only base case); and the two columns of the evaluation file (the
fixed-route-only base case and the scenario; EvaluationTable). Moved from run_examples_new_parking.py; the arguments
are the values the code read from the surrounding loops.
"""
import csv
import dataclasses
import os

import numpy as np

import mtsm_paths as mtsm
from mtsm_model.helpers import output_performance_metrics as output_metrics
from mtsm_model import config
from mtsm_model import mtsm_global_parameters as gp

# the metrics of the evaluation file, one line each (until 2026-11-12 they were its columns, after "test_scen" and
# "dscrptn"; "microtransit" was spelled "microtrasnit"; docs/open_issues.md I-29)
EVALUATION_FIELDNAMES = ["study_area","repositioning","microtransit",'hdwy (min)', 'vir_stop (%)', 'flt_sz', 'op_periods',"tt_agents", "car_users", "car_mode_share (%)",
                         "trsit_mode_users (W_M_F)","transit_mode_share (%)","pure_M_users","M_mode_share (%)","M_trips","pure_F_users","F_mode_share (%)","F_trips","pure_walk_users",
                         "W_mode_share (%)","walk_users","M_pls_F_users","M_pls_F_mode_share (%)","F_oper_cost ($)", "M_oper_cost ($)", "F_revenue ($)","M_revenue ($)","Total_T_revenue ($)","tot_sub ($)",
                         "sub_per_F_trip ($)","sub_per_F_rider ($)","sub_per_M_trip ($)","sub_per_M_rider ($)","sub_per_T_trip ($)","sub_per_T_rider ($)","sub_per_M_pax_mile ($/mi)","sub_per_F_pax_mile ($/mi)","sub_per_T_pax_mile ($/mi)",
                         "sub_per_M_VMT ($/mi)","sub_per_F_VMT ($/mi)","sub_per_T_VMT ($/mi)",
                         "tt_auto_gas_cost ($)","auto_gas_cost_per_mile ($/mi)",
                         "avg_M_fare", "avg_F_fare", "avg_T_fare", "avg_auto_gas_cost",
                         "tt_auto_parking_cost ($)", "avg_auto_parking_cost",  # new 2026-11-19
                         "tt_o_pckt_cost ($)","tt_mob_lgsm_inc_with_micro", "tt_gen_cost",
                         "tt_mode_switch", "M_avg_wait_time (s)", "F_avg_wait_time (s)","avg_walk_time (s)","tt_walk_time (h)",
                         "car_VMT (mi)","M_VMT (mi)","M_PMT (mi)","M_PMT/M_VMT","F_VMT (mi)","F_PMT (mi)","F_PMT/F_VMT","tt_VMT (mi)",
                         "tt_walk_dist (mi)",  # until 2026-11-24 followed by wghted_acc_emp_5/10/15_min (accessibility, removed)
                         "M_util_rate (%)","M_veh_occ","M_avg_speed (mph)","cnvrg (iter, sm_sq_per_diff)", "fleetpy_wait", "rejection_rate",
                         "rejection_rate_peak", "rejection_rate_offpeak"]  # the two since 2026-12-28 (I-59)

# only with demand_upscaling (since 2026-11-25, I-32): the share of the travelers the run simulated; the other values
# of the file are then scaled to all travelers
DEMAND_SAMPLE_METRIC = "demand_sample_share"


# only with rejected_to_base_choice (since 2026-12-30, I-57): the travelers whose request FleetPy rejected in the final
# run (they take their base-case choice, mtsm_model/rejected.py) and their microtransit trips, scaled as the trips
REJECTED_METRICS = ["rejected_travelers", "rejected_M_trips"]


def evaluation_fieldnames():
    """The metrics of the evaluation file: EVALUATION_FIELDNAMES, with rejected_to_base_choice on REJECTED_METRICS,
    and with demand_upscaling on DEMAND_SAMPLE_METRIC (the last line)."""
    return (EVALUATION_FIELDNAMES + (REJECTED_METRICS if config.REJECTED_TO_BASE_CHOICE else [])
            + ([DEMAND_SAMPLE_METRIC] if config.DEMAND_UPSCALING else []))


# the totals of the base case that are sums over the sample's travelers (scaled with demand_upscaling)
BASE_CASE_TOTALS = ("off_micro_T_trips", "off_micro_W_trips", "off_micro_F_trips", "off_micro_auto_trips",
                    "off_micro_VMT_F", "off_micro_VMT_W", "off_micro_VMT_auto")


EVALUATION_METRIC_HEADER = "metric_name"
EVALUATION_BASE_COLUMN = "FRT_only"  # the base case: FRT only, at the base headway and base fare
EVALUATION_SCENARIO_COLUMN = "FRT_and_micro"  # the scenario of the run
EVALUATION_COLUMNS = [EVALUATION_BASE_COLUMN, EVALUATION_SCENARIO_COLUMN]


class EvaluationTable:
    """The evaluation file of a study area: one line per metric (evaluation_fieldnames()), one column for the base case
    and one for the scenario. The file is written when the table is created (metric names only) and again each time a
    column is set. A column that was never set stays empty: the base case is computed only for a "micro" scenario
    with repositioning. The table holds one scenario; a later scenario replaces the column of an earlier one
    (docs/open_issues.md I-30)."""

    def __init__(self, path):
        self.path = path
        self.fieldnames = evaluation_fieldnames()
        self.columns = {name: {} for name in EVALUATION_COLUMNS}
        self.write()

    def set_column(self, name, values):
        """values: {metric: value} with exactly the metrics of self.fieldnames."""
        if name not in self.columns:
            raise ValueError("unknown column of the evaluation file: %s" % name)
        if set(values) != set(self.fieldnames):
            raise ValueError("evaluation column %s: missing or unknown metrics: %s" % (
                name, sorted(set(values) ^ set(self.fieldnames))))
        self.columns[name] = values
        self.write()

    def write(self):
        with open(self.path, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([EVALUATION_METRIC_HEADER] + EVALUATION_COLUMNS)
            for metric in self.fieldnames:
                writer.writerow([metric] + [self.columns[name].get(metric, "") for name in EVALUATION_COLUMNS])


def write_converged_results(cfg, area, scen, evaluation, *, state, base, totals, iter_sum_sq_per_diff,
                            last_fleetpy_wait_time, last_rejection_rate, last_rejection_rates, rejected=None):
    """Compute and write the results of the converged scenario (area: scenarios.StudyArea, scen:
    scenarios.Scenario). evaluation: the EvaluationTable of the study area. rejected: {rq_id: FleetPy requests} of
    the travelers who took their base-case choice (rejected.rejected_travelers; already applied to state and totals),
    or None (rejected_to_base_choice off).
    headway and microtransit_run are changed only inside this function (for the base case and "micro_only").
    (Until 2026-11-25 also test_scenario, the fare scenario number 10, for the file names; I-40.)"""
    repositioning, microtransit_run, headway = scen.repositioning, scen.microtransit_run, scen.headway
    virstop, fleet_size, M_operating_hrs, F_operating_hrs = scen.virstop, scen.fleet_size, scen.M_operating_hrs, scen.F_operating_hrs
    operating_periods = scen.operating_periods
    num_virstop_scen, num_fleet_size_scen, num_operating_periods_scen = scen.num_virstop_scen, scen.num_fleet_size_scen, scen.num_operating_periods_scen
    study_area, tt_num_agents, output_folder = area.study_area, area.tt_num_agents, area.output_folder
    transit_line_dist_list, transit_line_duration = area.transit_line_dist_list, area.transit_line_duration
    transit_link_vmt, transit_link_pax = area.transit_link_vmt, area.transit_link_pax
    off_micro_transit_link_vmt, off_micro_transit_link_pax = area.off_micro_transit_link_vmt, area.off_micro_transit_link_pax

    transit_tt_VMT = 0
    transit_tt_VMT_base = 0
    F_oper_cost = 0
    F_oper_cost_base = 0
    frt_cost_per_veh_hour = config.PARAMETERS[gp.G_FRT_OPERATING_COST_PER_VEH_HOUR]  # $170/veh-hour
    if microtransit_run == "micro_only":
        transit_tt_VMT=0
        transit_tt_VMT_base = 0
    else:
        # one term per route and direction (the FRT route table, since 2026-11-24); until then one term per route,
        # doubled for the two directions ("2 * ...")
        for (route_id,direction,dist,num_stops) in transit_line_dist_list:
            F_oper_cost += (
                    F_operating_hrs * 60 / headway) * \
                           transit_line_duration[
                               (route_id, direction)] / 60 * frt_cost_per_veh_hour  # $fixed route transit operating cost 170/veh-hour
            F_oper_cost_base += (
                    F_operating_hrs * 60 / config.BASE_FRT_HEADWAY) * \
                                transit_line_duration[
                                    (route_id, direction)] / 60 * frt_cost_per_veh_hour  # Ritun Jan 7, 2024: add base F operating cost calculation
            transit_tt_VMT += (
                    F_operating_hrs * 60 / headway) * dist
            transit_tt_VMT_base += (
                    F_operating_hrs * 60 / config.BASE_FRT_HEADWAY) * dist

    F_gas_cost = transit_tt_VMT * config.F_GAS_PER_MILE
    F_gas_cost_base = transit_tt_VMT_base * config.F_GAS_PER_MILE  # Ritun Jan 7, 2024: add base F gas cost calculation
    F_oper_cost += F_gas_cost
    F_oper_cost_base += F_gas_cost_base  # Ritun Jan 7, 2024: add base F gas cost calculation

    M_mode_operating_cost = M_operating_hrs * fleet_size * config.PARAMETERS[gp.G_MICRO_OPERATING_COST_PER_VEH_HOUR]  # microtransit operating cost $130/veh-hour
    no_micro = microtransit_run == "frt_only"  # no microtransit, no FleetPy (I-54, 2026-12-05)
    if no_micro:
        M_mode_operating_cost = 0
    # the FRT link ridership of the scenario and of the base case; not for "micro_only", which has no FRT (since
    # 2026-12-05, I-53: until then it wrote both files, all zeros, under the names of the "micro" run, replacing them);
    # "frt_only" under its own name (I-54)
    if microtransit_run in ("micro", "frt_only"):
        output_metrics.write_fixed_transit_link_vmt(study_area,fleet_size,M_operating_hrs,headway,virstop,transit_link_vmt,transit_link_pax,microtransit=microtransit_run)
        output_metrics.write_fixed_transit_link_vmt(study_area,fleet_size,M_operating_hrs,headway,virstop,off_micro_transit_link_vmt,off_micro_transit_link_pax,microtransit="non_micro")


    print("The program is converged.")


    # (until 2026-11-25 with "_scen_10" at the end, I-40)
    individual_result_dir = mtsm.individual_results_file(study_area, microtransit_run, fleet_size, M_operating_hrs, headway, virstop)



    with open(individual_result_dir, 'w+', newline='', encoding='utf-8') as csvfile_indiv:
        fieldnames = ["rq_id", "origin", "dest","dp_time", "mode","switch_mode", "tt (s)","dist (mi)", "tt_C (s)",
                      "dist_C (mi)", "tt_M (s)","dist_M (mi)", "tt_F (s)","dist_F (mi)", "tt_W (s)",
                      "dist_W (mi)","agent_M_tot_wait_time (s)","agent_F_tot_wait_time (s)","out_of_pock_cost ($)","parking_cost ($)","tt_saved_with_micro (s)",
                      "gen_cost_saved_with_micro","mob_logsum_increased_with_micro",
                      "agent_prob (auto,transit)","agent_ran_num","income (USD)","agent_transit_15min_acc"]
        # auto_available (2026-11-24): only when the demand file has the column, so the files stay as before without it
        no_car_column = {"auto_available"} if area.has_auto_available else set()
        fieldnames += sorted(no_car_column)
        # rejected_to_base_choice (since 2026-12-30, I-57): 1 for a traveler whose request FleetPy rejected (the row
        # shows the base-case choice)
        rejected_column = ["rejected"] if config.REJECTED_TO_BASE_CHOICE else []
        fieldnames += rejected_column

        writer_indiv = csv.DictWriter(csvfile_indiv, fieldnames=fieldnames)
        writer_indiv.writeheader()

        total_op_cost=0
        total_parking_cost = 0  # car parking, part of total_op_cost (2026-11-19)
        total_T_revenue = 0
        total_F_revenue = 0
        total_M_revenue = 0
        F_sub_per_ridership=0
        M_sub_per_ridership=0
        tt_sub_per_ridership=0
        M_revenue = 0
        F_revenue =0
        total_mob_increase=0
        total_switch_mode=0
        total_M_wait_time=0
        total_F_wait_time = 0
        total_walk_time = 0
        tt_gen_cost = 0 #total generalized cost for the selected mode
        num_M=0
        num_F=0
        num_W=0
        T_walking_time=0
        for rq_id in state.travel_time_delta:
            T_walking_time = 0 #03/22/26 - Siwei
            tt_saved_with_micro = 0
            gen_cost_saved_with_micro = 0
            c_tt_travel_time = 0
            c_tt_travel_dist = 0
            if state.pre_iter_mode[rq_id]=="T": #031726: Siwei add this line
                mode="T"
                m_waiting_time = state.agent_M_tot_wait_time[rq_id]
                if m_waiting_time>0:
                    num_M+=1
                f_waiting_time = state.agent_F_tot_wait_time[rq_id]
                if f_waiting_time > 0:
                    num_F += 1
                T_walking_time=state.agent_tot_walk_time[rq_id]
                if T_walking_time > 0:
                    num_W += 1

                total_T_revenue += state.agent_op_cost[rq_id]
                total_F_revenue += state.agent_op_cost_Fix[rq_id]
                total_M_revenue += state.agent_op_cost_Micro[rq_id]
                if m_waiting_time >0:
                    tt_saved_with_micro = state.travel_time_delta[rq_id]
                    gen_cost_saved_with_micro = state.gen_cost_delta[rq_id]
            else:
                mode="C"
                m_waiting_time = 0
                f_waiting_time = 0
                T_walking_time = 0
                c_tt_travel_time = state.agent_travel_time[rq_id]
                c_tt_travel_dist = state.agent_travel_dist[rq_id]/config.MILE_METER

            origin=state.agent_O[rq_id]
            dest=state.agent_D[rq_id]
            dp_time=state.agent_rq_time[rq_id]

            total_op_cost+=state.agent_op_cost[rq_id]
            total_parking_cost += state.agent_parking_cost[rq_id]
            total_mob_increase+=state.mob_logsum_delta[rq_id]
            total_switch_mode+=state.agent_switch_mode[rq_id]
            total_M_wait_time += m_waiting_time
            total_F_wait_time += f_waiting_time
            total_walk_time += T_walking_time
            tt_gen_cost += state.agent_gen_cost[rq_id]

            # 03/02/2026 Siwei: previously "agent_M_tot_wait_time (s)": m_waiting_time
            # 03/02/2026 Siwei: now
            #03/09/2026 Siwei add the following lines of code
            if (state.agent_M_tot_travel_time[rq_id]==0) and (state.ag_VMT_M[rq_id]!=0):
                aaa=0
                print("microtransit distance (%s) not equal to microtransit travel time (%s):",state.ag_VMT_M[rq_id],state.agent_M_tot_travel_time[rq_id])
            writer_indiv.writerow({"rq_id": rq_id,"origin": origin, "dest": dest,
                 "dp_time": dp_time,"mode": mode, "switch_mode":state.agent_switch_mode[rq_id],
                 "tt (s)": state.agent_travel_time[rq_id],"dist (mi)": state.agent_travel_dist[rq_id] / config.MILE_METER,
                 "tt_C (s)": c_tt_travel_time,"dist_C (mi)": c_tt_travel_dist,"tt_M (s)":state.agent_M_tot_travel_time[rq_id],
                 "dist_M (mi)": state.ag_VMT_M[rq_id],"tt_F (s)":state.agent_F_tot_travel_time[rq_id],"dist_F (mi)": state.ag_VMT_F[rq_id],
                  "agent_M_tot_wait_time (s)": m_waiting_time,"agent_F_tot_wait_time (s)": f_waiting_time,
                 "out_of_pock_cost ($)":state.agent_op_cost[rq_id],"parking_cost ($)": state.agent_parking_cost[rq_id],"tt_saved_with_micro (s)": tt_saved_with_micro,"gen_cost_saved_with_micro": state.gen_cost_delta[rq_id],
                 "mob_logsum_increased_with_micro":state.mob_logsum_delta[rq_id],"agent_prob (auto,transit)":state.agent_choice_prob[rq_id],
                 "agent_ran_num": state.agent_ran_num[rq_id],
                 "tt_W (s)": T_walking_time,"dist_W (mi)": state.ag_VMT_W[rq_id],"income (USD)":state.agent_income[rq_id],"agent_transit_15min_acc":state.agent_transit_15min_acc[rq_id],
                 **{c: state.agent_auto_available[rq_id] for c in no_car_column},
                 **{c: state.agent_rejected.get(rq_id, 0) for c in rejected_column}})



    csvfile_indiv.close()

    # demand_upscaling (since 2026-11-25, docs/open_issues.md I-32): the demand file is a sample of the travelers, so
    # the sums over its travelers are scaled to all travelers (x config.DEMAND_SCALE): counts, revenues, out-of-pocket
    # and generalized costs, the logsum increase, passenger and car miles, walk and waiting times. Every value below that
    # is built from them then describes all travelers, also the subsidies and the ratios to the fleet's miles. Not
    # scaled: the individual results above (one row per traveler of the sample); the FRT schedule's cost and miles and
    # FleetPy's values (fleet miles, utilization, occupancy, speed, waiting time, rejection rate), which already
    # describe all travelers, FleetPy having served the synthetic requests too. Nothing changes when the switch is off.
    sample_line = {DEMAND_SAMPLE_METRIC: config.DEMAND_SAMPLE_SHARE} if config.DEMAND_UPSCALING else {}
    # I-57 (since 2026-12-30): the rejected travelers and their FleetPy requests (microtransit trips), all travelers
    rejected_lines, base_rejected_lines = {}, {}
    if config.REJECTED_TO_BASE_CHOICE:
        rejected = rejected or {}
        rejected_lines = {"rejected_travelers": config.scale_up(len(rejected)),
                          "rejected_M_trips": config.scale_up(sum(rejected.values()))}
        base_rejected_lines = {name: 0 for name in REJECTED_METRICS}
    if config.DEMAND_UPSCALING:
        (total_op_cost, total_parking_cost, total_T_revenue, total_F_revenue, total_M_revenue, total_mob_increase,
         total_switch_mode, total_M_wait_time, total_F_wait_time, total_walk_time, tt_gen_cost, num_M, num_F,
         num_W) = [config.scale_up(x) for x in (
            total_op_cost, total_parking_cost, total_T_revenue, total_F_revenue, total_M_revenue, total_mob_increase,
            total_switch_mode, total_M_wait_time, total_F_wait_time, total_walk_time, tt_gen_cost, num_M, num_F, num_W)]
        tt_num_agents = config.scale_up(tt_num_agents)
        totals = dataclasses.replace(totals, **{f.name: config.scale_up(getattr(totals, f.name))
                                                for f in dataclasses.fields(totals)})
        base = dataclasses.replace(base, **{name: config.scale_up(getattr(base, name)) for name in BASE_CASE_TOTALS})

    if num_M!=0:
        avg_M_wait_time = total_M_wait_time /totals.num_M_trips #total microtransit waiting time/microtransit trips
    else:
        avg_M_wait_time=0
    if num_F!=0:
        avg_F_wait_time = total_F_wait_time/totals.num_F_trips #total waiting time/ total number of F trips
    else:
        avg_F_wait_time=0
    if num_W!=0:
        avg_walk_time = total_walk_time/num_W
    else:
        avg_walk_time=0
    F_revenue=total_F_revenue
    M_revenue=total_M_revenue
    if totals.num_F_trips==0:
        if microtransit_run == "micro_only":
            F_sub_per_ridership = 0
        else:
            F_sub_per_ridership=-999
    else:
        F_sub_per_ridership=(F_oper_cost-F_revenue)/totals.num_F_trips # fixed transit subsidy per fixed transit trip


    #calculate the turn-off micro transit scenario
    # I-28 (2026-11-12): the base case is FRT only at config.BASE_FRT_HEADWAY and config.BASE_FRT_FARE, whatever the
    # scenario's headway and fare. Its rows use the base headway's cost, vehicle miles and headway label. Not yet:
    # the file names (hw_<scenario headway>). (The wghted_acc_emp_* columns were removed on 2026-11-24.)
    #under every different fixed route transit headway, we need to calculate the cost again
    # the base case also for "frt_only" (I-54, 2026-12-05), whose scenario runs once
    if (num_virstop_scen==1) and (num_fleet_size_scen==1) and (num_operating_periods_scen==1) and (
            (microtransit_run=="micro" and repositioning==True) or microtransit_run == "frt_only"):
        #calculate off_micro metrics
        off_micro_F_revenue=base.off_micro_F_trips*config.BASE_FRT_FARE
        if base.off_micro_F_trips==0:
            off_micro_F_sub_per_ridership=-999
            off_micro_tt_sub = -999
        else:
            # the base case runs at the base FRT headway, so its subsidy uses that headway's cost (I-28);
            # until 2026-11-12: F_oper_cost, the cost at the scenario's headway
            off_micro_tt_sub =(F_oper_cost_base - off_micro_F_revenue)
            off_micro_F_sub_per_ridership = off_micro_tt_sub / base.off_micro_F_trips

        off_micro_w_trip_legs=0
        off_micro_tot_walk_time=0
        off_micro_avg_walk_time=0
        off_micro_F_trip_legs=0
        off_micro_tot_F_wait_time=0
        off_micro_avg_F_wait_time=0
        off_micro_total_op_cost=0
        off_micro_total_parking_cost = 0  # car parking, part of off_micro_total_op_cost (2026-11-19)
        off_micro_tt_gen_cost = 0

        for rq_id in state.travel_time_delta:
            off_micro_total_op_cost += base.off_micro_agent_op_cost[rq_id]
            off_micro_total_parking_cost += base.off_micro_agent_parking_cost[rq_id]
            off_micro_tt_gen_cost += base.off_micro_agent_gen_cost[rq_id]

        for rq_id in base.off_micro_agent_tot_walk_time:
            if base.off_micro_agent_tot_walk_time[rq_id]>0:
                off_micro_w_trip_legs+=1
                off_micro_tot_walk_time+=base.off_micro_agent_tot_walk_time[rq_id]
            if base.off_micro_agent_F_tot_wait_time[rq_id]>0:
                off_micro_F_trip_legs+=1
                off_micro_tot_F_wait_time+=base.off_micro_agent_F_tot_wait_time[rq_id]

        if config.DEMAND_UPSCALING:  # the sample's sums -> all travelers (I-32), as above
            (off_micro_total_op_cost, off_micro_total_parking_cost, off_micro_tt_gen_cost, off_micro_w_trip_legs,
             off_micro_tot_walk_time, off_micro_F_trip_legs, off_micro_tot_F_wait_time) = [config.scale_up(x) for x in (
                off_micro_total_op_cost, off_micro_total_parking_cost, off_micro_tt_gen_cost, off_micro_w_trip_legs,
                off_micro_tot_walk_time, off_micro_F_trip_legs, off_micro_tot_F_wait_time)]


        if microtransit_run =="micro_only":
            off_micro_avg_walk_time = 0
        else:
            off_micro_avg_walk_time = off_micro_tot_walk_time/off_micro_w_trip_legs

        if microtransit_run == "micro_only":
            off_micro_avg_F_wait_time = 0
        else:
            if off_micro_F_trip_legs==0:
                off_micro_avg_F_wait_time = config.BASE_FRT_HEADWAY*60/2  # I-28: was headway
            else:
                off_micro_avg_F_wait_time=off_micro_tot_F_wait_time/base.off_micro_F_trips # total waiting time/fixed transit trips
        off_micro_tt_VMT = base.off_micro_VMT_auto + 0+ transit_tt_VMT_base  # I-28: was transit_tt_VMT

        microtransit_run_pre=microtransit_run
        microtransit_run="non_micro"
        individual_result_dir = mtsm.individual_results_file(study_area, microtransit_run, fleet_size, M_operating_hrs, headway, virstop)

        aaa=1
        with open(individual_result_dir,'w+',newline='', encoding='utf-8') as csvfile_indiv_fixed_only:
            fieldnames = ["rq_id", "origin","dest", "dp_time","mode","switch_mode","tt (s)","dist (mi)",
                          "tt_C (s)","dist_C (mi)","tt_M (s)","dist_M (mi)",
                          "tt_F (s)","dist_F (mi)","tt_W (s)","dist_W (mi)","agent_M_tot_wait_time (s)",
                          "agent_F_tot_wait_time (s)","out_of_pock_cost ($)","parking_cost ($)",
                          "tt_saved_with_micro (s)","gen_cost_saved_with_micro","mob_logsum_increased_with_micro",
                          "agent_prob (auto,transit)","agent_ran_num"]
            no_car_column = {"auto_available"} if area.has_auto_available else set()  # 2026-11-24, as above
            fieldnames += sorted(no_car_column)
            writer_indiv_fixed_only = csv.DictWriter(
                csvfile_indiv_fixed_only,
                fieldnames=fieldnames)
            writer_indiv_fixed_only.writeheader()
            for rq_id in state.travel_time_delta:

                mode = base.off_micro_ag_mode[
                    rq_id]

                origin = state.agent_O[rq_id]
                dest = state.agent_D[rq_id]
                dp_time = state.agent_rq_time[
                    rq_id]

                tt_M = 0
                dist_M = 0
                tt_F = 0
                dist_F = 0
                tt_C = 0
                dist_C = 0
                if mode == "T":
                    tt_C = 0
                    dist_C = 0
                    if base.off_micro_agent_F_tot_wait_time[rq_id] > 0:
                        tt_F = base.off_micro_ag_tot_tt[rq_id]
                        dist_F = base.off_micro_ag_tot_dist[rq_id]
                    else:
                        tt_F = 0
                        dist_F = 0
                else:
                    tt_C =base.off_micro_ag_tot_tt[rq_id]
                    dist_C = base.off_micro_ag_tot_dist[rq_id]
                    tt_F = 0
                    dist_F = 0

                writer_indiv_fixed_only.writerow(
                    {"rq_id": rq_id,
                     "origin": origin,
                     "dest": dest,
                     "dp_time": dp_time,
                     "mode": mode,
                     "switch_mode": 0,
                     "tt (s)":
                         base.off_micro_ag_tot_tt[
                             rq_id],
                     "dist (mi)":
                         base.off_micro_ag_tot_dist[
                             rq_id],
                     "tt_C (s)": tt_C,
                     "dist_C (mi)": dist_C,
                     "tt_M (s)": tt_M,
                     "dist_M (mi)": dist_M,
                     "tt_F (s)": tt_F,
                     "dist_F (mi)": dist_F,
                     "out_of_pock_cost ($)":
                         base.off_micro_agent_op_cost[
                             rq_id],
                     "parking_cost ($)": base.off_micro_agent_parking_cost[rq_id],
                     "tt_saved_with_micro (s)": 0,
                     "gen_cost_saved_with_micro": 0,
                     "mob_logsum_increased_with_micro": 0,
                     "agent_prob (auto,transit)":
                         base.off_micro_agent_choice_prob[
                             rq_id],
                     "agent_ran_num":
                         base.off_micro_agent_ran_num[
                             rq_id],
                     "agent_M_tot_wait_time (s)": 0,
                     "agent_F_tot_wait_time (s)":
                         base.off_micro_agent_F_tot_wait_time[
                             rq_id],
                     "tt_W (s)":
                         base.off_micro_agent_tot_walk_time[
                             rq_id],
                     "dist_W (mi)":
                         base.off_micro_ag_VMT_W[
                             rq_id],
                     **{c: state.agent_auto_available[rq_id] for c in no_car_column}})

        microtransit_run = microtransit_run_pre

        pure_F_users = (
                    base.off_micro_T_trips - base.off_micro_W_trips)

        # Write the fixed only scenario (one row; until 2026-11-12 this row was written twice, by a second copy of this statement, I-28)
        evaluation.set_column(EVALUATION_BASE_COLUMN, {"study_area": study_area,"repositioning": str(False),
                         "microtransit": "non_micro","hdwy (min)": config.BASE_FRT_HEADWAY,
                         "vir_stop (%)": 0,"flt_sz": 0, "op_periods": 0,"tt_agents": tt_num_agents,
                         "car_users": base.off_micro_auto_trips,"car_mode_share (%)": base.off_micro_auto_trips / tt_num_agents,
                         "trsit_mode_users (W_M_F)": base.off_micro_T_trips,"transit_mode_share (%)": base.off_micro_T_trips / tt_num_agents,
                         "pure_M_users": 0,"M_trips": 0,"M_mode_share (%)": 0 / tt_num_agents,"pure_F_users": pure_F_users,
                         # the share of travelers using FRT, as in the scenario column (I-55, 2026-12-05; until then
                         # base.off_micro_F_trips / tt_num_agents, FRT rides per traveler)
                         "F_trips": base.off_micro_F_trips,"F_mode_share (%)": pure_F_users / tt_num_agents,
                         "pure_walk_users": base.off_micro_W_trips,"W_mode_share (%)": base.off_micro_W_trips / tt_num_agents,
                         "walk_users": off_micro_w_trip_legs,"M_pls_F_users": 0,
                         "M_pls_F_mode_share (%)": 0,"F_oper_cost ($)": F_oper_cost_base,
                         "M_oper_cost ($)": 0,"F_revenue ($)": off_micro_F_revenue,
                         "M_revenue ($)": 0,"Total_T_revenue ($)": off_micro_F_revenue,
                         "tot_sub ($)": off_micro_tt_sub,"sub_per_F_trip ($)": off_micro_F_sub_per_ridership,
                         "sub_per_F_rider ($)": np.nan if pure_F_users==0 else off_micro_tt_sub / (pure_F_users),
                         "sub_per_M_trip ($)": 0,"sub_per_M_rider ($)": 0,"sub_per_T_trip ($)": off_micro_F_sub_per_ridership,
                         "sub_per_T_rider ($)": np.nan if pure_F_users==0 else off_micro_tt_sub / (pure_F_users),
                         "sub_per_M_pax_mile ($/mi)": 0,"sub_per_F_pax_mile ($/mi)": off_micro_tt_sub / base.off_micro_VMT_F,
                         "sub_per_T_pax_mile ($/mi)": off_micro_tt_sub / base.off_micro_VMT_F,"sub_per_M_VMT ($/mi)": 0,
                         "sub_per_F_VMT ($/mi)": (off_micro_tt_sub) / (transit_tt_VMT_base),
                         "sub_per_T_VMT ($/mi)": (off_micro_tt_sub) / (transit_tt_VMT_base),
                         # gas only: the out-of-pocket total without the FRT fares and (since 2026-11-19) parking
                         "tt_auto_gas_cost ($)": off_micro_total_op_cost - off_micro_F_revenue - off_micro_total_parking_cost,
                         "auto_gas_cost_per_mile ($/mi)": (off_micro_total_op_cost - off_micro_F_revenue - off_micro_total_parking_cost) / base.off_micro_VMT_auto,
                         "avg_M_fare": 0,"avg_F_fare": np.nan if pure_F_users==0 else off_micro_F_revenue / (pure_F_users),
                         "avg_T_fare": np.nan if pure_F_users==0 else off_micro_F_revenue / (pure_F_users),
                         "avg_auto_gas_cost": (off_micro_total_op_cost - off_micro_F_revenue - off_micro_total_parking_cost) / base.off_micro_auto_trips,
                         "tt_auto_parking_cost ($)": off_micro_total_parking_cost,
                         "avg_auto_parking_cost": off_micro_total_parking_cost / base.off_micro_auto_trips,
                         "tt_o_pckt_cost ($)": off_micro_total_op_cost,"tt_mob_lgsm_inc_with_micro": 0,
                         "tt_gen_cost": off_micro_tt_gen_cost,"tt_mode_switch": 0,
                         "M_avg_wait_time (s)": 0,"F_avg_wait_time (s)": off_micro_avg_F_wait_time,
                         "avg_walk_time (s)": off_micro_avg_walk_time,"tt_walk_time (h)": off_micro_tot_walk_time / 3600,
                         "car_VMT (mi)": base.off_micro_VMT_auto,"M_VMT (mi)": 0,
                         "M_PMT (mi)": 0,"M_PMT/M_VMT": 0,"F_VMT (mi)": transit_tt_VMT_base,"F_PMT (mi)": base.off_micro_VMT_F,"F_PMT/F_VMT": base.off_micro_VMT_F / transit_tt_VMT_base,
                         "tt_VMT (mi)": off_micro_tt_VMT,"tt_walk_dist (mi)": base.off_micro_VMT_W,
                         "M_util_rate (%)": 0,
                         "M_veh_occ": 0,"M_avg_speed (mph)": 0,"cnvrg (iter, sm_sq_per_diff)": 0, "fleetpy_wait": 0, "rejection_rate": 0,
                         "rejection_rate_peak": 0, "rejection_rate_offpeak": 0,
                         **base_rejected_lines, **sample_line})

    #calculate the turn-on micro transit scenario

    if no_micro:  # FleetPy did not run; its result files are from an earlier run (I-54)
        util_rate, veh_occ, total_vmt, empty_vkm, avg_speed_mph = 0, 0, 0, 0, 0
    else:
        util_rate, veh_occ, total_vmt, empty_vkm, avg_speed_mph = output_metrics.get_fleetpy_eval_output_metrics(repositioning)
    tt_VMT = totals.VMT_auto + total_vmt + transit_tt_VMT

    M_gas_cost = total_vmt * config.M_GAS_PER_MILE
    M_mode_operating_cost += M_gas_cost

    if no_micro:  # no microtransit trips, miles or cost (I-54): its ratios are 0
        M_sub_per_ridership = sub_per_M_pax_mile = sub_per_M_VMT = PMT_VMT_ratio_M = 0
    else:
        M_sub_per_ridership = (M_mode_operating_cost - M_revenue) / totals.num_M_trips # microtransit subsidy per microtransit trips
        sub_per_M_pax_mile = (M_mode_operating_cost-M_revenue)/(totals.VMT_M)
        sub_per_M_VMT = (M_mode_operating_cost - M_revenue) / (total_vmt)
        PMT_VMT_ratio_M = totals.VMT_M/total_vmt
    tt_sub = (F_oper_cost + M_mode_operating_cost - F_revenue - M_revenue)
    tt_sub_per_ridership = tt_sub / (totals.num_F_trips + totals.num_M_trips)

    if microtransit_run=="micro_only":
        PMT_VMT_ratio_F = 0
        headway_pre=headway
        headway = 0
        off_micro_tot_walk_time = 0
    else:
        PMT_VMT_ratio_F = totals.VMT_F / transit_tt_VMT


    if (totals.pure_F_user + totals.M_F_user)!=0:
        sub_per_F_rider = (F_oper_cost-F_revenue)/(totals.pure_F_user+totals.M_F_user)
    else:
        sub_per_F_rider = 999

    if (totals.pure_M_user+totals.M_F_user) != 0:
        sub_per_M_rider=(M_mode_operating_cost-M_revenue)/(totals.pure_M_user+totals.M_F_user)
    else:
        sub_per_M_rider = 999
    if no_micro:  # no microtransit (I-54): 0 like the other microtransit ratios and the base column
        sub_per_M_rider = 0

    if (totals.pure_M_user+totals.M_F_user) != 0:
        avg_M_fare = M_revenue/(totals.pure_M_user+totals.M_F_user)
    else:
        avg_M_fare = 0

    if (totals.pure_F_user+totals.M_F_user) != 0:
        avg_F_fare = F_revenue/(totals.pure_F_user+totals.M_F_user)
    else:
        avg_F_fare = 0

    if (totals.pure_M_user + totals.pure_F_user + totals.M_F_user) != 0:
        avg_T_fare = (M_revenue + F_revenue) / (totals.pure_M_user + totals.pure_F_user + totals.M_F_user)
    else:
        avg_T_fare = 0

    if (totals.VMT_F)!=0:
        sub_per_F_pax_mile =(F_oper_cost-F_revenue)/(totals.VMT_F)
    else:
        sub_per_F_pax_mile = 999
    if microtransit_run == "micro_only":  # no FRT, so no FRT vehicle miles (since 2026-12-05, I-53: was a division
        sub_per_F_VMT = 0                  # by 0); 0 as F_sub_per_ridership and PMT_VMT_ratio_F above
    else:
        sub_per_F_VMT = (F_oper_cost - F_revenue)/(transit_tt_VMT)


    if no_micro:  # labels as in the base column (I-54)
        repositioning, virstop, fleet_size, operating_periods = str(False), 0, 0, 0
    evaluation.set_column(EVALUATION_SCENARIO_COLUMN, {"study_area":study_area,"repositioning":repositioning,"microtransit":microtransit_run,"hdwy (min)": headway, "vir_stop (%)": virstop, "flt_sz": fleet_size, "op_periods": operating_periods,
         "tt_agents": tt_num_agents,"car_users": totals.num_car_trips,  "car_mode_share (%)": totals.num_car_trips/tt_num_agents,
         "trsit_mode_users (W_M_F)": totals.num_transit_users ,"transit_mode_share (%)":totals.num_transit_users/tt_num_agents,"pure_M_users":totals.pure_M_user,"M_trips":totals.num_M_trips,"M_mode_share (%)":totals.pure_M_user/tt_num_agents,
          "pure_F_users":totals.pure_F_user,"F_trips":totals.num_F_trips,"F_mode_share (%)":totals.pure_F_user/tt_num_agents,"pure_walk_users":totals.num_W_trips,"W_mode_share (%)":totals.num_W_trips/tt_num_agents,
          "walk_users":num_W,"M_pls_F_users":totals.M_F_user,"M_pls_F_mode_share (%)":totals.M_F_user/tt_num_agents, "F_oper_cost ($)": F_oper_cost,
         "M_oper_cost ($)": M_mode_operating_cost,"F_revenue ($)":F_revenue,"M_revenue ($)":M_revenue,"Total_T_revenue ($)":F_revenue+M_revenue,"tot_sub ($)":tt_sub,
          "sub_per_F_trip ($)":F_sub_per_ridership,"sub_per_F_rider ($)":sub_per_F_rider, "sub_per_M_trip ($)":M_sub_per_ridership,"sub_per_M_rider ($)":sub_per_M_rider,"sub_per_T_trip ($)":tt_sub_per_ridership,
          "sub_per_T_rider ($)":tt_sub/(totals.pure_F_user+totals.pure_M_user+totals.M_F_user),"sub_per_M_pax_mile ($/mi)":sub_per_M_pax_mile,"sub_per_F_pax_mile ($/mi)":sub_per_F_pax_mile,"sub_per_T_pax_mile ($/mi)":(tt_sub)/(totals.VMT_M+totals.VMT_F),
          "sub_per_M_VMT ($/mi)": sub_per_M_VMT,"sub_per_F_VMT ($/mi)": sub_per_F_VMT,"sub_per_T_VMT ($/mi)": (tt_sub) / (total_vmt + transit_tt_VMT),
          # gas only: the out-of-pocket total without the transit fares and (since 2026-11-19) parking
          "tt_auto_gas_cost ($)":total_op_cost-(F_revenue+M_revenue)-total_parking_cost,"auto_gas_cost_per_mile ($/mi)":(total_op_cost-(F_revenue+M_revenue)-total_parking_cost)/totals.VMT_auto,
           "avg_M_fare": avg_M_fare, "avg_F_fare":avg_F_fare,"avg_T_fare":avg_T_fare, "avg_auto_gas_cost":(total_op_cost-(F_revenue+M_revenue)-total_parking_cost)/totals.num_car_trips,
          "tt_auto_parking_cost ($)": total_parking_cost, "avg_auto_parking_cost": total_parking_cost / totals.num_car_trips,
          "tt_o_pckt_cost ($)": total_op_cost,"tt_mob_lgsm_inc_with_micro": total_mob_increase,"tt_gen_cost":tt_gen_cost,
          "tt_mode_switch": total_switch_mode, "M_avg_wait_time (s)": avg_M_wait_time,
          "F_avg_wait_time (s)": avg_F_wait_time, "avg_walk_time (s)":avg_walk_time,"tt_walk_time (h)":total_walk_time/3600,
          "car_VMT (mi)":totals.VMT_auto,"M_VMT (mi)":total_vmt,"M_PMT (mi)":totals.VMT_M,"M_PMT/M_VMT":PMT_VMT_ratio_M,"F_VMT (mi)":transit_tt_VMT,"F_PMT (mi)":totals.VMT_F,"F_PMT/F_VMT":PMT_VMT_ratio_F,"tt_VMT (mi)":tt_VMT,"tt_walk_dist (mi)":totals.VMT_W,
            "M_util_rate (%)":util_rate,"M_veh_occ":veh_occ,"M_avg_speed (mph)":avg_speed_mph,"cnvrg (iter, sm_sq_per_diff)":iter_sum_sq_per_diff, "fleetpy_wait": last_fleetpy_wait_time, "rejection_rate": last_rejection_rate,
            "rejection_rate_peak": last_rejection_rates[config.PEAK], "rejection_rate_offpeak": last_rejection_rates[config.OFFPEAK],
            **rejected_lines, **sample_line})


    if microtransit_run == "micro_only":
        headway = headway_pre



