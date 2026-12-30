"""Run the model: all study areas and scenarios (restructuring step 8, docs/entry_script_refactor_plan.md).

run_model() follows the framework diagram (docs/mtsm_framework.png): for each scenario, iterate the choice model
(iteration.run_iteration) and FleetPy (microtransit.run_fleetpy_and_update_networks) until the travelers' choices
converge, then write the results (results.write_converged_results). Moved from run_examples_new_parking.py.
"""
import datetime
import os
from collections import OrderedDict

from mtsm_model.helpers import convergence_test as conv_test
from mtsm_model import config
from mtsm_model.helpers import network_algorithms as n_a
from mtsm_model import mtsm_global_parameters as gp
from mtsm_model.state import BaseCase, TravelerState
from mtsm_model.scenarios import load_study_area, scenarios
from mtsm_model.networks import read_iteration_networks
from mtsm_model.iteration import run_iteration
from mtsm_model.microtransit import run_fleetpy_and_update_networks, fleetpy_user_stats_file
from mtsm_model import rejected as rejected_travelers
from mtsm_model.results import EvaluationTable, write_converged_results


def run_model(cfg, start_time, log_f):
    """Run every scenario of every study area; write one evaluation file per study area. start_time: for the
    run-time messages; log_f: FleetPy's log file."""
    pre_timeatfinished = start_time
    # choose the transit search (numba_path_search) now, so that a missing Numba or an unchecked change of either
    # version stops the run before anything is computed (since 2026-12-07)
    n_a.transit_search()
    for study_area in cfg.test_area:
        area = load_study_area(cfg, study_area)
        scenario_count = 0

        # the evaluation file: written now with the metric names only, completed when the scenario has converged
        evaluation = EvaluationTable(area.evaluation_file)

        for scen in scenarios(cfg, area, log_f):
            virstop, headway, fleet_size = scen.virstop, scen.headway, scen.fleet_size
            operating_periods, microtransit_run = scen.operating_periods, scen.microtransit_run
            num_headway_scen, num_virstop_scen = scen.num_headway_scen, scen.num_virstop_scen
            num_fleet_size_scen, num_operating_periods_scen = scen.num_fleet_size_scen, scen.num_operating_periods_scen
            print("Current Scenario:", scenario_count, "th senario", "....headway",headway, "(mins),", "scen", num_headway_scen,
                  "; virtual_stop:", virstop, "(%),", "scen", num_virstop_scen,"; fleet_size:", fleet_size, "(veh),", "scen", num_fleet_size_scen,
                  "; operating_periods:", operating_periods, "scen,",num_operating_periods_scen,"microtransit_scen:",microtransit_run,";")

            run_scenario(cfg, area, scen, evaluation, log_f)
            scenario_count += 1

            timeatfinished = datetime.datetime.now()
            processingtime = timeatfinished - pre_timeatfinished
            pre_timeatfinished = timeatfinished
            print(scenario_count, "th scenario finished","...virtual_stop:", virstop, "(%)","headway", headway, "(mins)", "fleet_size", fleet_size, "(veh)", "operating_periods",operating_periods,"....... end time is:",timeatfinished,"run time is: ",processingtime)

        timeatfinished = datetime.datetime.now()
        processingtime = timeatfinished - start_time
        print("Study_area",study_area,"integrated system model run finished....... end time is:", timeatfinished, "total run time is: ", processingtime)


def run_scenario(cfg, area, scen, evaluation, log_f):
    """Iterate the choice model and FleetPy until the travelers' choices converge (or MAXIMUM_ITERATION), then write
    the scenario's results."""
    repositioning, scs_path, study_area = scen.repositioning, scen.scs_path, area.study_area

    iteration=0
    # FleetPy's rejection rates in the peak and the off-peak periods, for the rejection penalty (since 2026-12-28, I-59;
    # until then one rate for the whole day)
    rejection_rates = {g: cfg.initial_rejection_rate / 100 for g in (config.PEAK, config.OFFPEAK)}  # Ritun added: Feb 14
    last_rejection_rate = 0  # all day, for the results
    last_rejection_rates = {config.PEAK: 0, config.OFFPEAK: 0}  # for the results
    iter_agent_choice_prob=OrderedDict()
    converged=False

    # Metrics of turn-off microtransit (the fixed-route-only base case)
    base = BaseCase()

    num_converged=0

    # per-traveler values with microtransit, kept across the iterations
    state = TravelerState()

    # the car and FRT paths of each traveler, searched in the first iteration and reused (iteration.run_iteration)
    fixed_paths = {}
    # the walk + transit path of each traveler outside the operating periods, likewise (since 2026-12-06)
    fixed_off_period_paths = {}

    iter_sum_sq_per_diff=[]

    rejection_rates_dict = {}  # Ritun added Feb 14

    last_fleetpy_wait_time = 0
    wait_times = None  # FleetPy's waiting times per period, from the previous iteration


    while converged==False:
        # Ritun added Feb 14
        rejection_rates_dict[iteration] = rejection_rates
        window = config.PARAMETERS[gp.G_REJECTION_RATE_WINDOW]
        if iteration >= window:  # the average rejection rates of the last <window> iterations
            rejection_rates = {g: sum(rejection_rates_dict[iteration - k][g] for k in range(1, window + 1)) / window
                               for g in rejection_rates}
        rejection_penalties = {g: rate * cfg.micro_rejection_penalty for g, rate in rejection_rates.items()}
        print(f"REJECTION PENALTY PER MICROTRANSIT RIDE ($): {rejection_penalties}")

        print("iteration:",iteration)
        iter_agent_choice_prob[iteration]=OrderedDict()
        log_level = "info"

        if repositioning == True:
            cc = os.path.join(scs_path, "%s_constant_config_ir_repo.csv"% str(study_area))
        else:
            cc = os.path.join(scs_path, "%s_constant_config_ir.csv" % str(study_area))


        print("Demand Component (choice model).....")
        # Read the updated super-network file
        read_iteration_networks(area, scen, iteration, converged)

        # Demand component: calculate how many travelers will choose transit, how many will choose auto;
        # write into FleetPy's demand input directly
        totals = run_iteration(cfg, area, scen, iteration=iteration, state=state, base=base,
                               iter_choice_prob=iter_agent_choice_prob[iteration],
                               rejection_penalties=rejection_penalties, wait_times=wait_times,
                               fixed_paths=fixed_paths, fixed_off_period_paths=fixed_off_period_paths)


        if scen.microtransit_run == "frt_only":
            # no microtransit (I-54, 2026-12-05): nothing changes between iterations (no FleetPy, the paths are
            # fixed), so the results are written after the first one, without FleetPy and the convergence test
            write_converged_results(cfg, area, scen, evaluation, state=state, base=base, totals=totals,
                                    iter_sum_sq_per_diff=iter_sum_sq_per_diff, last_fleetpy_wait_time=last_fleetpy_wait_time,
                                    last_rejection_rate=last_rejection_rate, last_rejection_rates=last_rejection_rates,
                                    rejected={})
            break

        ####################
        #Convergence test right after the Binary Choice Model
        ##########################################
        # Individual-level test, conv_test.indiv_convergence_test(). For every traveler it compares the choice
        # probabilities [prob_Auto, prob_T] with the previous iteration and sums (p_now - p_before)^2 / p_before over all
        # travelers and both modes. An iteration passes if the sum is <= CONVERGENCE_GAP. The model has converged after
        # two passing iterations (num_converged == 2), or at MAXIMUM_ITERATION. (An aggregate-level test on the
        # microtransit mode share, never used and unfinished, was removed on 2026-11-23; docs/open_issues.md, I-16.)
        if iteration >= 1:
            print("convergence check.....")
            converged_, sum_sq_per_diff = conv_test.indiv_convergence_test(iter_agent_choice_prob[iteration], iter_agent_choice_prob[iteration - 1],config.CONVERGENCE_GAP)

            iter_sum_sq_per_diff.append((iteration,sum_sq_per_diff))

            if converged_ == True:
                num_converged += 1
                if num_converged == 2:
                    converged = True


            if iteration == config.MAXIMUM_ITERATION:
                # stop after MAXIMUM_ITERATION iterations even if the test has not passed twice
                converged = True

            print("Individual Level Convergence Test:","sum of square percentage difference ", sum_sq_per_diff, "converged",converged)
            if converged == True:
                rejected = None
                if config.REJECTED_TO_BASE_CHOICE:
                    # I-57 (since 2026-12-30, user's decisions): FleetPy once more, on the demand of this last
                    # iteration (the FleetPy results until now are of the previous one), so that its results and its
                    # rejections describe the final choices; the travelers it rejects take their base-case choice
                    print("Final FleetPy run on the last iteration's demand (rejected_to_base_choice)")
                    wait_times, rejection_rates, last_rejection_rate, last_fleetpy_wait_time = run_fleetpy_and_update_networks(
                        cfg, area, scen, cc=cc, log_level=log_level, log_f=log_f, iteration=iteration)
                    last_rejection_rates = rejection_rates
                    rejected = rejected_travelers.rejected_travelers(fleetpy_user_stats_file(repositioning),
                                                                     state.fleetpy_request_owner)
                    rejected_travelers.apply_base_choice(state, base, totals, rejected, area.tt_num_agents)
                write_converged_results(cfg, area, scen, evaluation, state=state, base=base, totals=totals,
                                        iter_sum_sq_per_diff=iter_sum_sq_per_diff, last_fleetpy_wait_time=last_fleetpy_wait_time,
                                        last_rejection_rate=last_rejection_rate, last_rejection_rates=last_rejection_rates,
                                        rejected=rejected)
        if converged == False:
            wait_times, rejection_rates, last_rejection_rate, last_fleetpy_wait_time = run_fleetpy_and_update_networks(
                cfg, area, scen, cc=cc, log_level=log_level, log_f=log_f, iteration=iteration)
            last_rejection_rates = rejection_rates


        iteration+=1
