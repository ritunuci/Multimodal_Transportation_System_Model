"""The optimizer's settings of a study area, mtsm_data/<area>/optimizer_settings.csv (since 2026-12-28; until then written
into Bayesian_optimization_script.py for Lemon Grove): the bounds of the seven design variables and the reference point
of the hypervolume. Only the optimizer reads the file; a single model run does not."""
import csv
import math
import os

# design variable (the optimizer's name) -> name in the file, followed by _min and _max; the order is the optimizer's
VARIABLES = {
    "Transit Fare ($)": "transit_fare",
    "Micro distance based fare ($/mile)": "microtransit_dist_based_rate",
    "Micro start fare ($)": "microtransit_start_fare",
    "Fleet size": "fleet_size",
    "Peak fare factor": "pk_fare_factor",
    "Micro to fixed factor": "micro2fixed_factor",
    "FRT Headway (min)": "frt_headway",
}
WHOLE_NUMBERS = ("fleet_size", "frt_headway")
REFERENCE_POINT = ("ref_point_subsidy", "ref_point_logsum")  # in the order of the two objectives


def read_optimizer_settings(path):
    """(bounds, ref_point): {design variable: (lower, upper)} as floats and [subsidy, logsum]. ValueError with every
    problem of the file: a missing, unknown, repeated or empty line (empty = not decided yet), not a number, a lower
    bound not below the upper one, a fleet size or headway that is not a whole number above 0."""
    if not os.path.isfile(path):
        raise ValueError("no such file: %s (copy another area's and set the values)" % path)
    expected = [n + end for n in VARIABLES.values() for end in ("_min", "_max")] + list(REFERENCE_POINT)
    values, problems, seen = {}, [], set()
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not {"parameter_name", "parameter_value"} <= set(reader.fieldnames or []):
            raise ValueError("%s: needs the columns parameter_name and parameter_value" % path)
        for row in reader:
            name, text = (row["parameter_name"] or "").strip(), (row["parameter_value"] or "").strip()
            if name not in expected:
                problems.append("unknown line %r" % name)
                continue
            if name in seen:
                problems.append("%s is there twice" % name)
            seen.add(name)
            if not text:
                problems.append("%s is empty (not decided yet)" % name)
                continue
            try:
                values[name] = float(text)
            except ValueError:
                values[name] = math.nan
            if not math.isfinite(values[name]):
                problems.append("%s is not a number: %r" % (name, text))
                del values[name]
    problems += ["%s is missing" % n for n in expected if n not in seen]
    for n in VARIABLES.values():
        low, high = values.get(n + "_min"), values.get(n + "_max")
        if n in WHOLE_NUMBERS:
            problems += ["%s must be a whole number above 0" % (n + end) for end, v in (("_min", low), ("_max", high))
                         if v is not None and (v != int(v) or v <= 0)]
        elif low is not None and low < 0:
            problems.append("%s_min is below 0" % n)
        if low is not None and high is not None and not low < high:
            problems.append("%s_min is not below %s_max" % (n, n))
    if problems:
        raise ValueError("%s: %s" % (path, "; ".join(problems)))
    return ({v: (values[n + "_min"], values[n + "_max"]) for v, n in VARIABLES.items()},
            [values[n] for n in REFERENCE_POINT])
