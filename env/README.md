# Python environment

Lock files of the `fleetpy` conda env that the reference results (`docs/reference_results/`) were produced with:
Python 3.10.19 on Windows 10 (win-64). Written by `python tools/export_env.py --write`; see `docs/progress.md`, Phase 2b.
A machine also needs what is listed under "Outside the environment" below, in particular a valid Gurobi license.

| File | Content | Exact? |
|---|---|---|
| `fleetpy.conda-explicit.txt` | the 34 conda packages: download URL and MD5 of each build | yes (win-64 only) |
| `fleetpy.pip.txt` | the 104 packages pip installed (pandas, gurobipy, networkx, torch, ax-platform, numba, ...): `name==version` | versions yes, wheel hashes no |
| `fleetpy.environment.yml` | readable summary from `conda env export --no-builds` | no; for reading or other platforms |
| `fleetpy.system.txt` | what is outside the env: OS, CPU, conda, BLAS, Gurobi license type and expiry | record only |

Numba 0.61.2 and llvmlite 0.44.0 were added on 2026-12-07 (`pip install --no-deps`) for the compiled transit
search (`numba_path_search`, README.md); nothing else changed. A run with `numba_path_search` `False` does not
import them.

## Outside the environment

What the lock files cannot pin (recorded in `fleetpy.system.txt` as of the last `--write`):

- **OS / CPU**: Windows 10 (10.0.19045, 64-bit), Intel CPU with 12 logical CPUs. The conda file is win-64 only.
- **Math library**: numpy/scipy use Intel MKL 2024.2.2 (pinned in the conda file). MKL may pick different code
  paths on different CPUs, which can change floating-point results in the last digits. If a second machine does not
  reproduce, try setting `MKL_CBWR=COMPATIBLE` before the run (and on the reference machine, to compare).
- **Gurobi license** (not part of any package): an `ACADEMIC` license for Gurobi 12 in `gurobi.lic` in the user's home
  folder; it is per user and machine, so every machine needs its own (academic: request one at gurobi.com and install
  it with `grbgetkey`). The license key is never stored in this repository.
  - **The license on the reference machine expired on 2026-10-21.**
  - The reference run is not affected: Gurobi is used only by AlonsoMora repositioning, and only when a request was
    rejected since the last repositioning step. In the reference scenario, all 68 requests in each of the 5 iterations
    were served, so Gurobi is never started.
  - A parameter set that does lead to rejections (e.g. a smaller fleet, or an optimizer candidate) stops with
    `GurobiError: License expired` until the license is renewed.
- **Threads**: FleetPy runs with `n_cpu_per_sim = 1`, so a Gurobi solve uses one thread (deterministic).

## Recreate the environment

From the repository root (any env name works; the model run does not depend on it):

    conda create -n fleetpy --file env/fleetpy.conda-explicit.txt
    conda activate fleetpy
    python -m ensurepip
    python -m pip install --no-deps -r env/fleetpy.pip.txt
    python tools/export_env.py

The last command must print `environment ... matches ...`. `--no-deps` installs exactly the locked set; the lock is
complete (`pip check` reported no broken requirements when it was written).

`python -m ensurepip` is needed because pip itself is one of the pip packages (pip upgraded itself to the locked
version), so the conda file brings no pip. `ensurepip` installs Python's bundled pip, which the next command replaces
with the locked one; it leaves conda's setuptools as it is.

## Check an existing environment

    python tools/export_env.py

It compares the running interpreter's environment with the lock files and lists every package that is missing or
not in the lock (exit code 1 if anything differs).

## FleetPy's C++ router (build once per machine)

Since 2026-12-23 both study areas use FleetPy's C++ router (`network_type,NetworkBasicWithStoreCpp` in
`mtsm_data/<area>/fleetpy/studies/example_study/scenarios/<area>_constant_config_ir*.csv`). It gives the results of
the Python router and makes a run about 2.7-4 times faster (`docs/progress.md`, "FleetPy's C++ router"). Its compiled
file is not in the repository, so build it once in every clone, and again after a change in
`fleetpy/src/routing/cpp_router/` or to another Python or numpy version. With the environment active, from the
repository root:

    cd fleetpy/src/routing/cpp_router
    python setup.py build_ext --inplace
    cd ../../..
    python -c "from src.routing.NetworkBasicWithStoreCpp import NetworkBasicWithStoreCpp; print('router ok')"

(the last command runs in `fleetpy/`). Without the build, a run with microtransit stops at its first FleetPy run with
`No module named 'src.routing.cpp_router.PyNetwork'`.

After a `git pull` that changes the router's sources, build it again: the HPC job file refuses to start a new run while
a source file is newer than the built router. Before 2026-12-29 (I-60) the router gave travel times of 0 on Linux once
FleetPy loaded the travel times of a period; build it again in a clone that has an older build.

- **Windows:** needs Microsoft's C++ compiler (Visual Studio or its Build Tools, "Desktop development with C++"); the
  build finds it by itself. Here: Visual Studio 2015; it prints a few warnings and writes
  `PyNetwork.cp310-win_amd64.pyd`.
- **Linux / HPC3:** needs `g++` (check with `g++ --version`; if it is missing or old, load a `gcc` module, see
  `module avail gcc`). Writes `PyNetwork.cpython-310-x86_64-linux-gnu.so`. **Not built or tested there yet.** Build it in
  the clone the job file copies from (`SOURCE_DIR`); the copy to `$TMPDIR` takes the compiled file along.
- **No compiler:** set `network_type` back to `NetworkBasicWithStore` (the Python router, no build needed) in the area's
  constant configs. The results are the same up to rounding (below 1e-11 s in FleetPy's customer times), the run is
  slower, and the startup check reports the changed inputs.

## On the HPC (Linux): `TRA_fare_paper.yml`

`env/TRA_fare_paper.yml` (2026-12-16) is the same environment for Linux, named `TRA_fare_paper`, for running the
model and the optimizer on UCI's HPC3. It is written from the lock files above: the same version of every package,
except that the Windows-only conda packages are left out, the conda packages come from conda-forge (the conda file
is win-64 only; `libblas` build 35 `mkl` keeps numpy / scipy on MKL 2024.2.2 as here), and torch is the CPU build
`2.9.0+cpu` (PyPI's Linux torch is the CUDA build). Checked here before it was committed: conda solves its part for
linux-64 (with glibc 2.28), and pip resolves all 103 pip packages to the locked versions for Linux / Python 3.10 with
wheels only (the torch wheel needs glibc 2.28 or newer). Not yet installed on the HPC.

On a compute node (not the login node), from the repository root:

    srun -p free --pty --mem=8G -c 2 -t 03:00:00 /bin/bash -i
    module load anaconda/2024.06
    eval "$(/opt/apps/anaconda/2024.06/bin/conda shell.bash hook)"
    conda env create -f env/TRA_fare_paper.yml
    conda activate TRA_fare_paper
    pip check
    python -c "import numpy, scipy, torch, ax, botorch, gurobipy, numba, geopandas; print(torch.__version__)"

`python tools/export_env.py` there lists the conda packages as different (the lock is win-64) and torch as
`2.9.0+cpu`; nothing else should differ.

**Gurobi**: the license of this PC does not work there. Use HPC3's Gurobi if it has one (`module avail gurobi`; it
must cover gurobipy 12) or an academic WLS license from gurobi.com (its `gurobi.lic` in the HPC home folder or
`GRB_LICENSE_FILE`); check with `python -c "import gurobipy as g; g.Model()"`. The license never goes into the repository.

**FleetPy's C++ router**: build it once in the clone (section above), before the test run.

**Test run** (about 10 min here with the Python router, about 4 min with the C++ router):

    export MKL_THREADING_LAYER=SEQUENTIAL
    python run_examples_new_parking.py --config mtsm_data/input_parameter/bo_base_config_lemon_grove_25pct.csv

On this PC (2026-12-16) the evaluation file gave, column `FRT_only`: car 0.70866, FRT 0.00325, walk only 0.28809;
column `FRT_and_micro`: car 0.69776, FRT 0.00593, walk only 0.28140, microtransit 0.01482. `FRT_only` should be the
same; `FRT_and_micro` can differ in the last digits on another OS / CPU (`docs/progress.md`).
If `FRT_and_micro` is far off (for example `M_trips` 220, or `detour_ratio inf` in the run's output), the C++ router
is probably built from sources before 2026-12-29 (I-60): build it again.
Since 2026-12-30 (wait limit 1500 s, detour limit 50 %, rejection penalty $10, `maximum_iteration` 20; I-61)
`FRT_and_micro` gives here: `car_users` 29280, `M_trips` 448, `F_trips` 284, `rejection_rate` 0.0, `tot_sub ($)`
10608.68, `tt_mob_lgsm_inc_with_micro` 7855.96, after 11 iterations; `FRT_only` as above. (2026-12-29, 1800 s and
15 iterations: `M_trips` 276, `tot_sub ($)` 12086.64; 2026-12-28 to 2026-12-29: `M_trips` 632, `tot_sub ($)` 8956.99,
logsum 10306.39; HPC3 gave the same.)
Since I-57 (`rejected_to_base_choice` True) the evaluation file has two more lines, `rejected_travelers` and
`rejected_M_trips`, both 0 in this test; the values above do not change.
Since 2026-12-31 (rejection penalty $5, I-63) `FRT_and_micro` gives here: `car_users` 29168, `M_trips` 648,
`F_trips` 264, `rejection_rate` 0.0914, `tot_sub ($)` 9320.32, `tt_mob_lgsm_inc_with_micro` 11200.43,
`rejected_travelers` 52, `rejected_M_trips` 52, after 20 iterations (the base design swings and stops at the limit,
I-63); `FRT_only` as above. The values above ($10) are from before.

**Optimizer test** (2026-12-28; two short runs at the same time, which also shows whether the Gurobi license allows two
jobs), from the clone, after the build and the test run:

    sbatch --time=06:00:00 Bayesian_optimization_HPC.sub lemon_grove test1 --sobol 2 --iterations 1
    sbatch --time=06:00:00 Bayesian_optimization_HPC.sub lemon_grove test2 --sobol 2 --iterations 1
    squeue -u $USER

Both should end with `Job ending with status 0` in `~/slurm-TRA-BO-<jobid>.out` (the job's log is in the home folder;
errors and warnings in `~/slurm-TRA-BO-<jobid>.err`), and
`/dfs6b/pub/rituns/TRA_fare_paper/BO_runs/lemon_grove_test1/results/per_call_results.csv` (`../BO_runs/` from the
clone) should have 3 candidates; the first two lines are the same in both runs (the Sobol candidates are seeded, the BO
candidate is not). Then `seff <jobid>` for the memory, submit `lemon_grove test1` again with `--time=02:00:00
--iterations 2` to see it continue (without `--time` the job asks for the job file's 12 days), and delete the two test
folders.
Done on HPC3 on 2026-12-29: `docs/progress.md`, "HPC3: C++ router fixed for Linux".
