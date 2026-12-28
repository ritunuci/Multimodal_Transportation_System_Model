"""The transit path search compiled with Numba (since 2026-12-07; used when numba_path_search is True).

A second implementation of network_algorithms.transit_label_search, which stays the reference: the same algorithm,
the same arithmetic in the same order (no fast math), and the same heap behaviour (a copy of heapq's siftup/siftdown
comparing on the cost only, as _Label does), so both return the same nine values, bit for bit and with the same
Python types. Measured on a 25 % optimizer candidate (2026-12-06/07, docs/progress.md): 13x faster, 0 differences in
88,861 searches.

What differs from the reference is only the data layout: the network as flat arrays (network_arrays), the label keys
as integers, the per-key fronts as linked lists in arrays, and a Python wrapper (transit_label_search below) that
rebuilds the reference's return values and error messages.

CHANGING THE FARE RULES OR THE SEARCH: change the reference (network_algorithms.transit_label_search) and _core below
the same way, then run `python tools/check_transit_search.py`. It compares both on many travelers, networks and fare
settings and, if they agree, records their fingerprint in transit_search_nb_checked.csv. A run with numba_path_search
True stops while either version differs from the recorded fingerprint (check_fingerprint). Until the compiled version
is updated, set numba_path_search to False: the run then uses the reference (README.md, "Transit path search")."""
import datetime
import hashlib
import inspect
import os
import sys

import numpy as np
from numba import njit

from mtsm_model import config
from mtsm_model import mtsm_global_parameters as gp
from mtsm_model.helpers import network_algorithms as n_a

FINGERPRINT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transit_search_nb_checked.csv")
CHECK_TOOL = "tools/check_transit_search.py"
NO_ROUTE = -(2 ** 62)  # the route of the origin label (the reference's None)


# ---------------------------------------------------------------------------------------------------------------------
# fingerprint gate
# ---------------------------------------------------------------------------------------------------------------------

def _digest(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def source_fingerprints():
    """{"reference": sha256 of the source of network_algorithms._Label and transit_label_search, "compiled": sha256 of
    this file}; line endings do not count."""
    reference = inspect.getsource(n_a._Label) + inspect.getsource(n_a.transit_label_search)
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        compiled = f.read()
    return {"reference": _digest(reference), "compiled": _digest(compiled)}


def recorded_fingerprints():
    """The fingerprints the check tool recorded when both versions last agreed ({} if there is no record)."""
    if not os.path.isfile(FINGERPRINT_FILE):
        return {}
    with open(FINGERPRINT_FILE, encoding="utf-8") as f:
        rows = [line.strip().split(",", 1) for line in f if line.strip() and not line.startswith("#")]
    return {k: v for k, v in rows if k in ("reference", "compiled", "checked")}


def write_fingerprints(note):
    """Record the current fingerprints (only the check tool calls this, after both versions agreed)."""
    fp = source_fingerprints()
    lines = ["# written by %s when the reference and the compiled transit search agreed; do not edit" % CHECK_TOOL,
             "reference,%s" % fp["reference"], "compiled,%s" % fp["compiled"],
             "checked,%s %s" % (datetime.date.today().isoformat(), note)]
    with open(FINGERPRINT_FILE, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    return fp


def check_fingerprint():
    """Stop the run unless both versions are the ones the check tool last found to agree."""
    now, rec = source_fingerprints(), recorded_fingerprints()
    changed = [name for name in ("reference", "compiled") if rec.get(name) != now[name]]
    if changed:
        what = {"reference": "the reference transit search (network_algorithms.transit_label_search / _Label)",
                "compiled": "the compiled transit search (mtsm_model/helpers/transit_search_nb.py)"}
        sys.exit("ERROR: %s changed since the two versions were last found to agree (%s). Either set "
                 "numba_path_search to False (the run then uses the reference), or make the same change in the other "
                 "version and run `python %s`." % (" and ".join(what[c] for c in changed),
                                                   rec.get("checked", "no record"), CHECK_TOOL))


# ---------------------------------------------------------------------------------------------------------------------
# network as arrays
# ---------------------------------------------------------------------------------------------------------------------

def network_arrays(graph):
    """The network's outgoing links as CSR arrays, in the order of network_algorithms.out_links (which decides between
    paths of equal cost), and the work arrays over all label keys (each search resets the entries it used). Built at
    the first search on a network and kept on the graph, as out_links (a network is not changed after reading)."""
    arr = graph.graph.get("nb_arrays")
    if arr is not None:
        return arr
    links = n_a.out_links(graph)
    max_node = max(max(links, default=0), max((e[0] for out in links.values() for e in out), default=0))
    routes = sorted({e[4] for out in links.values() for e in out})
    route_idx = {r: i + 1 for i, r in enumerate(routes)}  # 0: no route in the key (the reference's None)
    n_links = sum(len(out) for out in links.values())
    offs = np.zeros(max_node + 2, np.int64)
    to = np.empty(n_links, np.int64)
    tt = np.empty(n_links, np.float64)
    lt = np.empty(n_links, np.int64)
    ln = np.empty(n_links, np.float64)
    rt = np.empty(n_links, np.int64)
    ri = np.empty(n_links, np.int64)
    k = 0
    for node in range(max_node + 1):
        offs[node] = k
        for edge, t, typ, length, route in links.get(node, ()):
            to[k], tt[k], lt[k], ln[k], rt[k], ri[k] = edge, t, typ, length, route, route_idx[route]
            k += 1
    offs[max_node + 1] = k
    n_route_keys = len(routes) + 1
    n_keys = (max_node + 1) * 8 * n_route_keys
    head = np.full(n_keys, -1, np.int64)
    settled = np.empty(n_keys, np.float64)
    has_settled = np.zeros(n_keys, np.bool_)
    arr = (offs, to, tt, lt, ln, rt, ri, max_node, n_route_keys, head, settled, has_settled)
    graph.graph["nb_arrays"] = arr
    return arr


# ---------------------------------------------------------------------------------------------------------------------
# the compiled search (mirrors network_algorithms.transit_label_search line by line where it can)
# ---------------------------------------------------------------------------------------------------------------------

@njit(cache=True)
def _grow(a, n):
    b = np.empty(n, a.dtype)
    b[:a.shape[0]] = a
    return b


@njit(cache=True)
def _core(offs, to, tt, lt, ln, rt, ri, max_node, n_route_keys, head, settled, has_settled,
          initial, dest, bt_t_0, bt_t_wk, bt_m_wt, bt_f_wt, bt_m_ivt, bt_f_ivt, bt_f_trfer, bt_t_fr, bt_c_ivt, bt_c_gas,
          last_walk_node, first_frt_stop, last_frt_stop, first_micro_node, last_micro_node, car_gas_cost_per_meter,
          penalty_on, transit_fare_set, microtransit_start_fare, microtransit_dist_based_rate, peak_factor,
          Fixed2MicroFactor, Micro2FixedFactor, total_rejection_penalty, iteration):
    max_discount = (1 - Micro2FixedFactor) * transit_fare_set  # D
    key_ready_f = Micro2FixedFactor != 1
    key_ready_m = Fixed2MicroFactor != 1

    # label instances (parallel arrays, grown when full); index 0 is the origin. L_fflt / L_mflt: an FRT / a
    # microtransit fare was added on the path (the reference's fares stay the int 0 until then)
    cap = 1024
    L_node = np.empty(cap, np.int64); L_pred = np.empty(cap, np.int64); L_lt = np.empty(cap, np.int64)
    L_route = np.empty(cap, np.int64); L_cost = np.empty(cap, np.float64); L_time = np.empty(cap, np.float64)
    L_dist = np.empty(cap, np.float64); L_fare = np.empty(cap, np.float64); L_ffare = np.empty(cap, np.float64)
    L_mfare = np.empty(cap, np.float64); L_used = np.empty(cap, np.bool_); L_rf = np.empty(cap, np.bool_)
    L_rm = np.empty(cap, np.bool_); L_m = np.empty(cap, np.float64); L_adj = np.empty(cap, np.float64)
    L_key = np.empty(cap, np.int64); L_fflt = np.empty(cap, np.bool_); L_mflt = np.empty(cap, np.bool_)

    # fronts: per key a linked list of the (cost, adjusted cost) pushed (the reference's `front` dict)
    fcap = 1024
    F_c = np.empty(fcap, np.float64); F_a = np.empty(fcap, np.float64); F_next = np.empty(fcap, np.int64)
    n_f = 0

    heap = np.empty(1024, np.int64)  # label indices; compared on L_cost only (the reference's _Label)
    n_heap = 0

    L_node[0] = initial; L_pred[0] = -1; L_lt[0] = 0; L_route[0] = NO_ROUTE
    L_cost[0] = bt_t_0; L_time[0] = 0.0; L_dist[0] = 0.0; L_fare[0] = 0.0; L_ffare[0] = 0.0; L_mfare[0] = 0.0
    L_used[0] = False; L_rf[0] = False; L_rm[0] = False; L_m[0] = 0.0; L_adj[0] = bt_t_0
    L_fflt[0] = False; L_mflt[0] = False
    k0 = (initial * 8) * n_route_keys  # key (initial, None/False, None/False, None/False, None)
    L_key[0] = k0
    head[k0] = 0; F_c[0] = bt_t_0; F_a[0] = bt_t_0; F_next[0] = -1; n_f = 1
    n_lab = 1
    heap[0] = 0; n_heap = 1

    dest_label = -1
    n_wait_print = 0
    err = 0; err_node = 0; err_edge = 0; err_lt = 0; err_g = 0.0

    while n_heap > 0:
        # heapq.heappop: take the last item, put it at the root, _siftup
        n_heap -= 1
        last = heap[n_heap]
        if n_heap > 0:
            i = heap[0]
            heap[0] = last
            endpos = n_heap
            pos = 0
            newitem = heap[0]
            childpos = 1
            while childpos < endpos:
                rightpos = childpos + 1
                if rightpos < endpos and not (L_cost[heap[childpos]] < L_cost[heap[rightpos]]):
                    childpos = rightpos
                heap[pos] = heap[childpos]
                pos = childpos
                childpos = 2 * pos + 1
            heap[pos] = newitem
            newitem = heap[pos]  # _siftdown(heap, 0, pos)
            while pos > 0:
                parentpos = (pos - 1) >> 1
                parent = heap[parentpos]
                if L_cost[newitem] < L_cost[parent]:
                    heap[pos] = parent
                    pos = parentpos
                    continue
                break
            heap[pos] = newitem
        else:
            i = last

        k = L_key[i]
        a_i = L_adj[i]
        if has_settled[k] and settled[k] <= a_i:  # a label taken earlier is at most as large on both values
            continue
        settled[k] = a_i
        has_settled[k] = True
        node = L_node[i]
        if node == dest:
            dest_label = i
            break
        if node > max_node:  # no outgoing links
            continue
        cost_i = L_cost[i]; time_i = L_time[i]; dist_i = L_dist[i]
        fare_i = L_fare[i]; ffare_i = L_ffare[i]; mfare_i = L_mfare[i]
        transit_used = L_used[i]; ready_f = L_rf[i]; ready_m = L_rm[i]; m_since = L_m[i]
        lt_pre = L_lt[i]; route_pre = L_route[i]
        fflt_i = L_fflt[i]; mflt_i = L_mflt[i]
        for e in range(offs[node], offs[node + 1]):
            edge = to[e]; link_travel_time = tt[e]; link_type_ = lt[e]; link_length = ln[e]; route = rt[e]
            transit_fare = 0.0
            micro_fare = 0.0
            t_flt = False
            m_flt = False
            g = 0.0
            n_used = transit_used; n_ready_f = ready_f; n_ready_m = ready_m; n_m = m_since
            if link_type_ == 0:  # walking link
                g = bt_t_wk * link_travel_time / 60
            elif link_type_ == 1:  # FRT in-vehicle link
                g = bt_f_ivt * link_travel_time / 60
                if penalty_on and lt_pre == 1 and route != route_pre:  # route change at a shared stop
                    g += bt_f_trfer
                n_used = True; n_ready_m = True
            elif link_type_ == 2:  # FRT waiting link (boarding or alighting)
                if node <= last_walk_node and first_frt_stop <= edge and edge <= last_frt_stop:  # boarding
                    if ready_f:  # the first boarding after a microtransit ride: the discount, with the floor
                        transit_fare = transit_fare_set - min(m_since, max_discount)
                    else:
                        transit_fare = transit_fare_set
                    t_flt = True
                    n_ready_f = False; n_m = 0.0
                g = bt_f_wt * link_travel_time / 60 + bt_t_fr * transit_fare
                if penalty_on and node <= last_walk_node and transit_used:  # FRT boarding after a transit leg
                    g += bt_f_trfer
            elif link_type_ == 4:  # microtransit in-vehicle link
                micro_fare = microtransit_dist_based_rate * link_length * peak_factor
                if ready_m:  # the first microtransit ride after an FRT ride
                    micro_fare = micro_fare * Fixed2MicroFactor
                m_flt = True
                g = bt_m_ivt * link_travel_time / 60 + bt_t_fr * micro_fare
                n_used = True; n_ready_f = True; n_m = m_since + micro_fare
            elif link_type_ == 5:  # microtransit waiting link (boarding or alighting)
                if node <= last_walk_node and first_micro_node <= edge and edge <= last_micro_node:  # boarding
                    micro_fare = microtransit_start_fare * (Fixed2MicroFactor if ready_m else 1.0) * peak_factor
                    m_flt = True
                    n_m = m_since + micro_fare
                else:  # alighting: the ride after an FRT ride ends
                    n_ready_m = False
                if iteration > 0:
                    if link_travel_time == 180:
                        n_wait_print += 1
                g = bt_m_wt * link_travel_time / 60 + bt_t_fr * micro_fare
                # the rejection penalty once per ride, at the boarding (I-58)
                if node <= last_walk_node and first_micro_node <= edge and edge <= last_micro_node:
                    g += bt_t_fr * total_rejection_penalty
                if penalty_on and node <= last_walk_node and transit_used:  # microtransit boarding after a transit leg
                    g += bt_f_trfer
            elif link_type_ == 7:  # car link
                gas_cost = car_gas_cost_per_meter * link_length
                g = bt_c_ivt * link_travel_time / 60 + bt_c_gas * gas_cost
            else:
                err = 1; err_node = node; err_edge = edge; err_lt = link_type_
                break
            if g < 0:
                err = 2; err_node = node; err_edge = edge; err_lt = link_type_; err_g = g
                break
            c = cost_i + g
            a = c - bt_t_fr * min(n_m, max_discount) if key_ready_f else c
            # key (node, ready_f | None, ready_m | None, transit_used | None, route_in | None) as an integer
            kb = edge * 8
            if key_ready_f and n_ready_f:
                kb += 4
            if key_ready_m and n_ready_m:
                kb += 2
            if penalty_on and n_used:
                kb += 1
            nk = kb * n_route_keys + (ri[e] if (penalty_on and link_type_ == 1) else 0)
            h = head[nk]
            if h == -1:
                if n_f == F_c.shape[0]:
                    F_c = _grow(F_c, 2 * n_f); F_a = _grow(F_a, 2 * n_f); F_next = _grow(F_next, 2 * n_f)
                F_c[n_f] = c; F_a[n_f] = a; F_next[n_f] = -1
                head[nk] = n_f
                n_f += 1
            else:
                dominated = False
                j = h
                while j != -1:
                    if F_c[j] <= c and F_a[j] <= a:
                        dominated = True
                        break
                    j = F_next[j]
                if dominated:
                    continue
                # drop the entries the new one dominates, then append it
                prev = -1
                tail = -1
                j = h
                while j != -1:
                    nxt = F_next[j]
                    if c <= F_c[j] and a <= F_a[j]:
                        if prev == -1:
                            head[nk] = nxt
                        else:
                            F_next[prev] = nxt
                    else:
                        prev = j
                        tail = j
                    j = nxt
                if n_f == F_c.shape[0]:
                    F_c = _grow(F_c, 2 * n_f); F_a = _grow(F_a, 2 * n_f); F_next = _grow(F_next, 2 * n_f)
                F_c[n_f] = c; F_a[n_f] = a; F_next[n_f] = -1
                if tail == -1:
                    head[nk] = n_f
                else:
                    F_next[tail] = n_f
                n_f += 1
            if n_lab == L_node.shape[0]:
                n2 = 2 * n_lab
                L_node = _grow(L_node, n2); L_pred = _grow(L_pred, n2); L_lt = _grow(L_lt, n2)
                L_route = _grow(L_route, n2); L_cost = _grow(L_cost, n2); L_time = _grow(L_time, n2)
                L_dist = _grow(L_dist, n2); L_fare = _grow(L_fare, n2); L_ffare = _grow(L_ffare, n2)
                L_mfare = _grow(L_mfare, n2); L_used = _grow(L_used, n2); L_rf = _grow(L_rf, n2)
                L_rm = _grow(L_rm, n2); L_m = _grow(L_m, n2); L_adj = _grow(L_adj, n2)
                L_key = _grow(L_key, n2); L_fflt = _grow(L_fflt, n2); L_mflt = _grow(L_mflt, n2)
            L_node[n_lab] = edge; L_pred[n_lab] = i; L_lt[n_lab] = link_type_; L_route[n_lab] = route
            L_cost[n_lab] = c; L_time[n_lab] = time_i + link_travel_time; L_dist[n_lab] = dist_i + link_length
            L_fare[n_lab] = fare_i + transit_fare + micro_fare
            L_ffare[n_lab] = ffare_i + transit_fare
            L_mfare[n_lab] = mfare_i + micro_fare
            L_used[n_lab] = n_used; L_rf[n_lab] = n_ready_f; L_rm[n_lab] = n_ready_m; L_m[n_lab] = n_m
            L_adj[n_lab] = a; L_key[n_lab] = nk
            L_fflt[n_lab] = fflt_i or t_flt
            L_mflt[n_lab] = mflt_i or m_flt
            # heapq.heappush: append, _siftdown(heap, 0, n - 1)
            if n_heap == heap.shape[0]:
                heap = _grow(heap, 2 * n_heap)
            heap[n_heap] = n_lab
            pos = n_heap
            n_heap += 1
            newitem = n_lab
            while pos > 0:
                parentpos = (pos - 1) >> 1
                parent = heap[parentpos]
                if L_cost[newitem] < L_cost[parent]:
                    heap[pos] = parent
                    pos = parentpos
                    continue
                break
            heap[pos] = newitem
            n_lab += 1
        if err != 0:
            break

    # reset the work arrays (every key used is the key of a label)
    for j in range(n_lab):
        head[L_key[j]] = -1
        has_settled[L_key[j]] = False

    # the path's labels, destination first
    path = np.empty(0, np.int64)
    if err == 0 and dest_label >= 0:
        n_path = 0
        j = dest_label
        while L_pred[j] != -1:
            n_path += 1
            j = L_pred[j]
        path = np.empty(n_path, np.int64)
        j = dest_label
        p = 0
        while L_pred[j] != -1:
            path[p] = j
            p += 1
            j = L_pred[j]
    return (err, err_node, err_edge, err_lt, err_g, dest_label, n_wait_print, path,
            L_node, L_lt, L_route, L_cost, L_time, L_dist, L_fare, L_ffare, L_mfare, L_fflt, L_mflt)


# ---------------------------------------------------------------------------------------------------------------------
# the replacement of network_algorithms.transit_label_search
# ---------------------------------------------------------------------------------------------------------------------

# the argument types for which the wrapper reproduces the reference's return types (with an int fare, for example, the
# reference's fares would stay ints; with an np.float32 its arithmetic would change); the model's parameters are read
# as float (config.convert_parameter), the betas too (network_algorithms.read_request)
_FLOAT = (float,)
_PENALTY = (float, int, np.float64)  # from iteration 1 the rejection penalty is an np.float64; 0 can be an int


def _check_types(agent, values, penalty):
    """Stop with a clear message on an argument type for which the wrapper would not reproduce the reference's
    return types (_FLOAT, _PENALTY)."""
    for name in ("bt_t_0", "bt_t_wk", "bt_m_wt", "bt_f_wt", "bt_m_ivt", "bt_f_ivt", "bt_f_trfer", "bt_t_fr", "bt_c_ivt",
                 "bt_c_gas"):
        if type(getattr(agent, name)) not in _FLOAT:
            raise TypeError("compiled transit search: agent.%s is a %s (expected float)"
                            % (name, type(getattr(agent, name)).__name__))
    for v in values:
        if type(v) not in _FLOAT:
            raise TypeError("compiled transit search: a fare argument is a %s (expected float)" % type(v).__name__)
    if type(penalty) not in _PENALTY:
        raise TypeError("compiled transit search: total_rejection_penalty is a %s" % type(penalty).__name__)


def transit_label_search(graph, agent, transit_fare_set, microtransit_start_fare, microtransit_dist_based_rate,
                         peak_factor, Fixed2MicroFactor, Micro2FixedFactor, total_rejection_penalty, iteration):
    """Drop-in replacement of network_algorithms.transit_label_search: the same arguments, the same nine return values
    (values, Python types and trajectories) and the same errors."""
    fares = (transit_fare_set, microtransit_start_fare, microtransit_dist_based_rate, peak_factor, Fixed2MicroFactor,
             Micro2FixedFactor)
    _check_types(agent, fares, total_rejection_penalty)
    initial, dest = agent.rq_O, agent.rq_D
    r = _core(*network_arrays(graph),
              initial, dest, float(agent.bt_t_0), float(agent.bt_t_wk), float(agent.bt_m_wt), float(agent.bt_f_wt),
              float(agent.bt_m_ivt), float(agent.bt_f_ivt), float(agent.bt_f_trfer), float(agent.bt_t_fr),
              float(agent.bt_c_ivt), float(agent.bt_c_gas),
              config.LAST_WALK_NODE, config.FIRST_FRT_STOP, config.LAST_FRT_STOP, config.MICROTRANSIT_NODE_OFFSET,
              config.LAST_MICROTRANSIT_NODE, float(config.PARAMETERS[gp.G_CAR_GAS_COST_PER_METER]),
              bool(config.PARAMETERS[gp.G_ENABLE_NUM_TRANSFER_PENALTY]),
              *(float(v) for v in fares), float(total_rejection_penalty), int(iteration))
    (err, err_node, err_edge, err_lt, err_g, d, n_wait_print, path,
     L_node, L_lt, L_route, L_cost, L_time, L_dist, L_fare, L_ffare, L_mfare, L_fflt, L_mflt) = r
    for _ in range(n_wait_print):
        print(f"WAITING LINK = {180.0}")  # as the reference (the link time is a float)
    if err == 1:
        raise ValueError("link type %s on link %s -> %s is not handled by the transit search"
                         % (err_lt, err_node, err_edge))
    if err == 2:
        raise ValueError("negative generalized link cost %s on link %s -> %s (link type %s), traveler %s"
                         % (err_g, err_node, err_edge, err_lt, agent.rq_id))
    if d < 0:
        raise KeyError("traveler %s: destination %s cannot be reached from %s" % (agent.rq_id, dest, initial))

    path = path.tolist()[::-1]
    nodes = L_node[path].tolist()
    lts = L_lt[path].tolist()
    routes = L_route[path].tolist()

    def trajectory(values):
        return [initial] + list(zip(nodes, values[path].tolist(), lts, routes)) + [dest]

    # the reference's cost takes the penalty's type at the first microtransit waiting link (+ bt_t_fr x
    # total_rejection_penalty) and keeps it: np.float64 from iteration 1; the values are the same
    cost_traj = trajectory(L_cost)
    if type(total_rejection_penalty) is np.float64 and 5 in lts:
        first5 = lts.index(5) + 1  # + 1: the origin entry
        cost_traj = cost_traj[:first5] + [(nd, np.float64(v), t, rt_) for nd, v, t, rt_ in cost_traj[first5:-1]] \
            + [dest]
    dest_cost = cost_traj[-2][1] if path else float(L_cost[d])

    def scalar(values, added):
        return float(values[d]) if added else 0  # the reference's int 0 until something was added

    moved = bool(path)  # the destination is not the origin
    fflt, mflt = bool(L_fflt[d]), bool(L_mflt[d])
    return ({dest: dest_cost}, {dest: scalar(L_time, moved)}, {dest: scalar(L_dist, moved)},
            {dest: scalar(L_fare, fflt or mflt)}, {dest: scalar(L_ffare, fflt)}, {dest: scalar(L_mfare, mflt)},
            cost_traj, trajectory(L_time), trajectory(L_dist))
