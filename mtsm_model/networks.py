"""Read the super-networks of an iteration (restructuring step 6, docs/entry_script_refactor_plan.md).

Moved unchanged from run_examples_new_parking.py.

"""
from mtsm_model.helpers import network_algorithms as n_a
from mtsm_model import config


def read_period_networks(files, micro_time_factor=1.0):
    """{period: network} from {period: file}, each distinct file read once: in whole-day mode one network object for
    every period (since 2026-11-24; docs/period_networks_and_car_availability_plan.md, step 4); the microtransit
    in-vehicle times (type 4) x `micro_time_factor` (since 2026-12-04, I-35)"""
    networks = {f: n_a.read_super_network(f, micro_time_factor) for f in dict.fromkeys(files.values())}
    return {period: networks[f] for period, f in files.items()}


def read_iteration_networks(area, scen, iteration, converged):
    """Read the networks the travelers use in this iteration into initial_super_network / final_super_network:
    in iteration 0 the initial super-network with microtransit (its type-4 times x initial_detour_factor since
    2026-12-04, I-35), later the final ones that the previous iteration
    updated with FleetPy's results (per time period); and the fixed-route-only network at the base headway.
    area: scenarios.StudyArea, scen: scenarios.Scenario."""
    microtransit_run, headway, virstop = scen.microtransit_run, scen.headway, scen.virstop
    M_operating_hrs, fleet_size, operating_periods = scen.M_operating_hrs, scen.fleet_size, scen.operating_periods
    time_periods = area.time_periods
    initial_super_network, initial_super_network_dir = area.initial_super_network, area.initial_super_network_dir
    final_super_network, final_super_network_dir = area.final_super_network, area.final_super_network_dir

    if microtransit_run == "micro_only":
        if iteration == 0:
            # {time period: network} (since 2026-12-05, I-53; until then one network, read again for each period); the
            # microtransit links (car time in the files) x initial_detour_factor (I-35, 2026-12-04)
            initial_super_network[microtransit_run][virstop][M_operating_hrs] = read_period_networks(initial_super_network_dir[microtransit_run][virstop][M_operating_hrs], config.INITIAL_DETOUR_FACTOR)
        for time_period in time_periods:
            if iteration > 0:
                final_super_network[microtransit_run][virstop][M_operating_hrs][time_period][fleet_size]=n_a.read_super_network(final_super_network_dir[microtransit_run][virstop][M_operating_hrs][time_period][fleet_size])
    elif microtransit_run=="micro":
        if iteration == 0:
            # {time period: network} (since 2026-11-24; until then one network, read again for each period)
            # the microtransit links (car time in the files since 2026-12-04; until then car time x 1.4) x
            # initial_detour_factor (I-35)
            initial_super_network[microtransit_run][headway][virstop][M_operating_hrs] = read_period_networks(initial_super_network_dir[microtransit_run][headway][virstop][M_operating_hrs], config.INITIAL_DETOUR_FACTOR)
        else:
            for time_period in time_periods:
                try:
                    final_super_network[microtransit_run][headway][virstop][M_operating_hrs][time_period][fleet_size]=n_a.read_super_network(final_super_network_dir[microtransit_run][headway][virstop][M_operating_hrs][time_period][fleet_size])
                except:
                    raise Exception("iteration",iteration,"converged",converged,"....headway",headway, "(mins),", "microtransit", microtransit_run,"; virtual_stop:", virstop, "(%),", "time_period", time_period,"; fleet_size:", fleet_size, "(veh)," ,"; operating_periods:", operating_periods,";")
    initial_super_network["non_micro"][
        config.BASE_FRT_HEADWAY] = n_a.read_super_network(
        initial_super_network_dir["non_micro"][
            config.BASE_FRT_HEADWAY])
    if microtransit_run == "micro_only":
        # the walk links of the FRT-only network (file 4's walk links are file 3's): "micro_only"'s non-car option
        # without microtransit, in the base case and outside the operating periods (since 2026-12-05, I-53 (a2))
        initial_super_network["walk_only"] = n_a.walk_only_network(
            initial_super_network["non_micro"][config.BASE_FRT_HEADWAY])
    if microtransit_run in ("micro", "frt_only"):
        # the FRT-only network at the scenario's headway (I-38, since 2026-11-24): for the scenario's travelers outside
        # the microtransit operating periods; for "frt_only" in every period (I-54, 2026-12-05)
        initial_super_network["frt_scenario"][headway] = n_a.read_super_network(
            initial_super_network_dir["frt_scenario"][headway])
