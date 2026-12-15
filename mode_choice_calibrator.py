"""Mode choice model calibration (branch modechoice-model-calibration, started 2026-12-14).

Work in progress. So far this script holds the code that draws each trip's beta parameters, brought from
build_abm3_demand_files.py of the TRA_input_data_prep repo (github.com/ritunuci/TRA_input_data_prep, commit 2d55aea:
BETAS, INCOME_FLOOR, and the draws in build_area). The draws are unchanged.

How build_abm3_demand_files.py draws the betas (per study area):
  - one rng, np.random.default_rng(42), for all of the area's draws. Before the betas it draws rq_time
    (integers(0, 1800, n)) and two uniforms for the start and end nodes (random(n), random(n)), where n is the number of
    trips left after the income-0 trips were dropped. The trips are in trip_id order. The betas come next, after the
    trips without a distinct end node have been dropped;
  - for each column of BETAS in turn, n draws: max(normal(mean, sd), floor). bt_c_0 (sd 0) also uses up n draws;
  - the cost beta bt_c_gas has a mean per trip: 0.5 * mean_income / max(income, INCOME_FLOOR). Here income is the
    household income per worker and mean_income is the mean (unfloored) income of the trips written. Here it is
    hard-coded for Lemon Grove (LEMON_GROVE_MEAN_INCOME), so it no longer depends on which trips are drawn for;
  - bt_t_fr = bt_c_gas.
"""
import numpy as np
import pandas as pd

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


def draw_betas(income, rng, mean_income=LEMON_GROVE_MEAN_INCOME):
    """The betas of n trips, as build_abm3_demand_files.build_area draws them.

    income: pandas Series of the trips' income per worker, in the order of the draws (trip_id order there).
    rng: a np.random.Generator in the state it has when the betas are drawn.
    mean_income: the area's mean income in the cost-beta mean (default: Lemon Grove's).
    Returns a DataFrame with the columns BETA_COLS and income's index.
    """
    n = len(income)
    t = pd.DataFrame(index=income.index)
    beta_income = np.maximum(income.values, INCOME_FLOOR)
    for col, mean, sd, floor in BETAS:
        m = 0.5 * mean_income / beta_income if mean is None else mean
        t[col] = np.maximum(rng.normal(m, sd, n), floor)
    t["bt_t_fr"] = t.bt_c_gas
    return t
