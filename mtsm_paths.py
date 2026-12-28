"""Folder locations of the self-contained data tree mtsm_data/ (see docs/progress.md).

Every path is derived from the location of this file, so the codebase keeps working when it is moved or copied.
A study area's folders and input files come from area_paths(area) (since 2026-11-24; docs/study_area_plan.md,
Phase 1 steps 1-2); until then they were the Lemon Grove constants LG_*.
"""
import csv
import os
from dataclasses import dataclass

CODE_ROOT = os.path.dirname(os.path.abspath(__file__))
MTSM_DIR = os.path.join(CODE_ROOT, "mtsm_data")

# inputs shared by all study areas
INPUT_PARAMETER_DIR = os.path.join(MTSM_DIR, "input_parameter")             # Bayesian_Optimization/Input_parameter
# the optimizer's results, one folder per study area (optimization_results_dir; since 2026-11-26, I-42)
OPTIMIZATION_OUTPUT_DIR = os.path.join(MTSM_DIR, "Bayesian_optimization_output")
# (REGION_DIR, region/, and ACTIVITYSIM_DIR, region/activitysim_output/, held the accessibility inputs: removed
# 2026-11-24)

# FleetPy (upstream TUM-VT/FleetPy, see fleetpy/LOCAL_CHANGES.md); it finds data/ and studies/ next to its src/
FLEETPY_DIR = os.path.join(CODE_ROOT, "fleetpy")
FLEETPY_RESULTS_DIR = os.path.join(FLEETPY_DIR, "studies", "example_study", "results")


@dataclass(frozen=True)
class AreaPaths:
    """The folders and input files of one study area (docs/study_area_inputs.md; layout since 2026-11-24, Phase 1
    step 2 of docs/study_area_plan.md). The comment names the old Lemon Grove constant or file."""
    area: str
    dir: str  # mtsm_data/<area>/ (LG_DIR)
    # ---- inputs ----
    area_parameter_file: str  # area_parameters.csv, file 1 (since 2026-11-24; the values were in the model file)
    optimizer_settings_file: str  # optimizer_settings.csv, read by the optimizer only (since 2026-12-28)
    demand_dir: str  # demand/ (until 2026-11-24 demand_data/; LG_DEMAND_DIR)
    networks_dir: str  # networks/ (until 2026-11-24 the inputs were in initial_network/ and transit/)
    demand_file: str  # demand/demand.csv (demand_data/lemon_grove_trips_nodes_study_area_with_beta.csv)
    super_network_frt_file: str  # file 4 (initial_network/base_super_network_lemon_grove_non_micro_hw_10.csv)
    super_network_frt_base_headway_file: str  # file 9 (initial_network/initial_super_network_non_micro_hw_20.csv)
    car_network_file: str  # file 5 (initial_network/auto_edges.csv)
    frt_links_file: str  # file 6 (transit/super_network_transit_edges.csv)
    frt_routes_file: str  # file 10, the FRT route table (since 2026-11-24; TRA_input_data_prep's frt_routes.csv)
    nodes_file: str  # file 7, optional (transit/network_folder/pre_nodes.csv)
    manifest_file: str  # checksums of the area's frozen inputs, optional (tools/check_inputs.py)
    # the area's inputs for FleetPy, in FleetPy's folder layout (data/..., studies/...); fleetpy_runner copies them
    # into fleetpy/ before each FleetPy run
    fleetpy_inputs_dir: str  # fleetpy/ (until 2026-11-24 fleetpy_inputs/; LG_FLEETPY_INPUTS_DIR)
    fleetpy_scenarios_dir: str  # LG_FLEETPY_SCENARIOS_DIR
    fleetpy_staged: tuple  # FleetPy inputs besides the two config files, relative to fleetpy_inputs_dir and fleetpy/
    # ---- written by the run ----
    initial_network_dir: str  # the networks per scenario headway (LG_INITIAL_NETWORK_DIR; inputs too until 2026-11-24)
    final_network_dir: str  # LG_FINAL_NETWORK_DIR; Bayesian_Optimization/lemon_grove/final_network_folder
    indiv_output_dir: str  # LG_INDIV_OUTPUT_DIR; Data/0719_input/indiv_output_folder
    output_dir: str  # LG_OUTPUT_DIR; Bayesian_Optimization/lemon_grove/output_folder
    # (optimization_output_dir, mtsm_data/<area>/optimization_output, the optimizer's: removed 2026-11-26, I-42; see
    # optimization_results_dir)
    fleetpy_demand_dir: str  # LG_FLEETPY_DEMAND_DIR: inside fleetpy/; the run writes FleetPy's demand there
    # (LG_TRANSIT_DIR and LG_TRANSIT_NETWORK_DIR: their files are in networks/ since 2026-11-24;
    # LG_INITIAL_NETWORK_0719_DIR and LG_MGRA_NODE_MAPPING_DIR, accessibility only, removed 2026-11-24)

    def super_network_micro_file(self, virstop, period=None):
        """file 3: the super-network with microtransit and `virstop` % virtual stops
        (initial_network/base_super_network_lemon_grove_micro_hw_10_virstop_75.csv); with `period`, that period's file
        super_network_micro_virstop_<v>_<P>.csv (since 2026-11-24)"""
        suffix = "" if period is None else "_%s" % period
        return os.path.join(self.networks_dir, "super_network_micro_virstop_%s%s.csv" % (virstop, suffix))

    def fleetpy_network_dir(self):
        """FleetPy's network folder, relative to fleetpy_inputs_dir and fleetpy/: data/networks/<area>_example_network"""
        return "data/networks/%s_example_network" % self.area

    def fleetpy_dynamic_inputs(self):
        """FleetPy's travel times per period, relative to fleetpy_inputs_dir and fleetpy/ (since 2026-11-24;
        docs/period_networks_and_car_availability_plan.md, step 5): network_dynamics.csv in FleetPy's network folder
        and the edges_td_att.csv of each folder it names (column travel_time_folder); [] without network_dynamics.csv
        (FleetPy then uses base/ for the whole day). Unreadable entries are left to tools/check_study_area.py."""
        rel = self.fleetpy_network_dir() + "/network_dynamics.csv"
        path = os.path.join(self.fleetpy_inputs_dir, *rel.split("/"))
        if not os.path.isfile(path):
            return []
        with open(path, newline="") as f:
            folders = [row.get("travel_time_folder", "") for row in csv.DictReader(f)]
        return [rel] + ["%s/%s/edges_td_att.csv" % (self.fleetpy_network_dir(), str(x).strip()) for x in folders
                        if str(x).strip()]

    def car_network_period_file(self, period):
        """file 5 of one time period: car_network_<P>.csv (since 2026-11-24)"""
        return os.path.join(self.networks_dir, "car_network_%s.csv" % period)

    def micro_network_files(self, virstop, periods):
        """{period: file 3} for the time periods `periods`: one file per period, or the whole-day file for all
        (period_network_files)"""
        return period_network_files(self.super_network_micro_file(virstop),
                                    {p: self.super_network_micro_file(virstop, p) for p in periods})

    def car_network_files(self, periods):
        """{period: file 5}: one file per period, or the whole-day file for all (period_network_files)"""
        return period_network_files(self.car_network_file, {p: self.car_network_period_file(p) for p in periods})


def period_network_files(whole_day_file, period_files):
    """{period: file} of a network that can be given per time period (since 2026-11-24;
    docs/period_networks_and_car_availability_plan.md, decision 2): the period files when all of them exist, the
    whole-day file for every period when only it exists. ValueError for anything else (some period files missing,
    or both forms, or neither)."""
    present = [p for p, f in period_files.items() if os.path.isfile(f)]
    whole_day = os.path.isfile(whole_day_file)
    if not present and whole_day:
        return {p: whole_day_file for p in period_files}
    if len(present) == len(period_files) and not whole_day:
        return dict(period_files)
    if present and whole_day:
        raise ValueError("both the whole-day network %s and period files (%s) exist; give one form"
                         % (whole_day_file, ", ".join(present)))
    if present:
        missing = [p for p in period_files if p not in present]
        raise ValueError("period files of %s are missing for the periods %s (given: %s)"
                         % (whole_day_file, ", ".join(missing), ", ".join(present)))
    raise ValueError("network missing: %s (or one file per time period, %s)"
                     % (whole_day_file, ", ".join(os.path.basename(f) for f in period_files.values())))


def area_paths(area):
    """The folders and input files of the study area `area` (a folder name in mtsm_data/, e.g. "lemon_grove")."""
    if not area or os.path.basename(area) != area or area in (".", ".."):
        raise ValueError("study area must be a plain folder name in mtsm_data/, got %r" % (area,))
    area_dir = os.path.join(MTSM_DIR, area)
    networks_dir = os.path.join(area_dir, "networks")
    fleetpy_inputs_dir = os.path.join(area_dir, "fleetpy")
    return AreaPaths(
        area=area,
        dir=area_dir,
        area_parameter_file=os.path.join(area_dir, "area_parameters.csv"),
        optimizer_settings_file=os.path.join(area_dir, "optimizer_settings.csv"),
        demand_dir=os.path.join(area_dir, "demand"),
        networks_dir=networks_dir,
        demand_file=os.path.join(area_dir, "demand", "demand.csv"),
        super_network_frt_file=os.path.join(networks_dir, "super_network_frt.csv"),
        super_network_frt_base_headway_file=os.path.join(networks_dir, "super_network_frt_base_headway.csv"),
        car_network_file=os.path.join(networks_dir, "car_network.csv"),
        frt_links_file=os.path.join(networks_dir, "frt_links.csv"),
        frt_routes_file=os.path.join(networks_dir, "frt_routes.csv"),
        nodes_file=os.path.join(networks_dir, "nodes.csv"),
        manifest_file=os.path.join(area_dir, "MANIFEST.csv"),
        fleetpy_inputs_dir=fleetpy_inputs_dir,
        fleetpy_scenarios_dir=os.path.join(fleetpy_inputs_dir, "studies", "example_study", "scenarios"),
        fleetpy_staged=(
            "data/networks/%s_example_network/base/nodes.csv" % area,
            "data/networks/%s_example_network/base/edges.csv" % area,
            "data/networks/%s_example_network/base/crs.info" % area,
            "data/fleetctrl/initial_vehicle_distribution/%s_example_network/imbalanced.csv" % area,
            "data/vehicles/%s_vehtype.csv" % area,
        ),
        initial_network_dir=os.path.join(area_dir, "initial_network"),
        final_network_dir=os.path.join(area_dir, "final_network"),
        indiv_output_dir=os.path.join(area_dir, "indiv_output"),
        output_dir=os.path.join(area_dir, "output"),
        fleetpy_demand_dir=os.path.join(FLEETPY_DIR, "data", "demand", "%s_example_demand" % area, "matched",
                                        "%s_example_network" % area),
    )


def run_demand_file(area, params):
    """The demand file of a run (docs/study_area_inputs.md, file 2): demand/demand.csv, or, with demand_upscaling True
    (since 2026-11-25, docs/open_issues.md I-32), the sample file named by sample_demand_file, a path relative to
    mtsm_data/<area>/. params: the run's parameters (config.PARAMETERS). ValueError if the sample file is not named."""
    paths = area_paths(area)
    if not params["demand_upscaling"]:
        return paths.demand_file
    name = params["sample_demand_file"].strip()
    parts = name.replace("\\", "/").split("/")
    if not name or name.lower() == "none" or os.path.isabs(name) or ".." in parts:
        raise ValueError("demand_upscaling is True, so sample_demand_file must name the sample demand file, a path "
                         "relative to mtsm_data/%s/ (e.g. demand/demand_sample.csv), not %r" % (area, name))
    return os.path.join(paths.dir, *parts)


def optimization_results_dir(area):
    """The optimizer's results for a study area: mtsm_data/Bayesian_optimization_output/BO_results_<area>/ (since
    2026-11-26, docs/open_issues.md I-42; until then mtsm_data/<area>/optimization_output/LG_submission_results_R2)."""
    return os.path.join(OPTIMIZATION_OUTPUT_DIR, "BO_results_%s" % area)


# ---- names of the files a run writes (since 2026-11-25, docs/open_issues.md I-40; before, each was written where it is
# used, with the leftover parts zonal_partition_False, debug_False and scen_10, kept in the comments) ----
def evaluation_file(area):
    """The evaluation file of a study area (was <area>_evaluation_zonal_partition_False.csv)."""
    return os.path.join(area_paths(area).output_dir, "%s_evaluation.csv" % area)


def individual_results_file(area, microtransit, fleet_size, operating_hours, headway, virstop):
    """The individual results of a scenario; microtransit "micro" (the scenario), "non_micro" (the base case) or
    "micro_only" (was ..._virstop_<v>_scen_10.csv)."""
    return os.path.join(area_paths(area).output_dir, "individual_results_%s_M_fsize_%s_op_hr_%s_hw_%s_virstop_%s.csv"
                        % (microtransit, fleet_size, operating_hours, headway, virstop))


def frt_ridership_file(area, microtransit, fleet_size, operating_hours, headway, virstop):
    """The FRT link ridership of a scenario (was debug_False_<area>_..._transit_edges_rders_scen_10.csv)."""
    return os.path.join(area_paths(area).output_dir, "%s_%s_%s_op_hr_%s_hw_%s_virstop_%s_transit_edges_rders.csv"
                        % (area, microtransit, fleet_size, operating_hours, headway, virstop))


def fleetpy_demand_name(area):
    """FleetPy's demand file of an iteration, in area_paths(area).fleetpy_demand_dir and in FleetPy's scenario file
    (was <area>_debug_False_fleetpy_demand.csv)."""
    return "%s_fleetpy_demand.csv" % area


def frt_demand_file(area, fleet_size, operating_hours, headway, virstop):
    """The FRT legs of an iteration; written, read by no code (was debug_False_F_transit_demand_...)."""
    return os.path.join(area_paths(area).fleetpy_demand_dir, "F_transit_demand_%s_op_hr_%s_hw_%s_virstop_%s.csv"
                        % (fleet_size, operating_hours, headway, virstop))


def not_self_contained(what):
    """Stop on a code branch whose folders are still outside the codebase.

    The old absolute paths of such a branch are kept next to the call as '# STALE:' comments.
    """
    raise NotImplementedError("%s is not self-contained (mtsm_data/) yet; its folders are outside the codebase. "
                              "See docs/progress.md." % what)
