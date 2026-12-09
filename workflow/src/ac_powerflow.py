"""
ac_powerflow.py
Backward/forward sweep AC power flow for radial distribution feeders.
This is the nonlinear AC certifier: the planning model is convex/linear,
but every reported boundary solution is re-checked here on the full AC model.

Convention: all P,Q in MW/MVAr on system base; voltages in p.u.
Slack at self.slack with V=1.0/_0.
NaN guard included: a bare "converged" flag can be spuriously true when
voltages diverge to NaN; we explicitly assert finiteness.
"""
import numpy as np


def build_tree(feeder, closed_mask):
    """Return parent array and ordered bus list (BFS from slack) for closed set."""
    n = feeder.n
    adj = {i: [] for i in range(n)}
    for k in range(feeder.nbr):
        if closed_mask[k]:
            a, b = feeder.br_from[k], feeder.br_to[k]
            adj[a].append((b, k))
            adj[b].append((a, k))
    parent = [-1] * n
    parent_br = [-1] * n
    order = []
    visited = [False] * n
    stack = [feeder.slack]
    visited[feeder.slack] = True
    while stack:
        u = stack.pop()
        order.append(u)
        for (v, k) in adj[u]:
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                parent_br[v] = k
                stack.append(v)
    if not all(visited):
        raise ValueError("Feeder not connected under given closed set")
    return parent, parent_br, order


def ac_pf(feeder, Pinj, Qinj, closed_mask=None, tol=1e-8, maxit=200, vslack=1.0):
    """
    Pinj, Qinj: net injection at each bus (generation - load) in MW/MVAr,
                positive = injection into bus. Slack bus value ignored.
    Returns dict with Vmag, branch P/Q flows, current mag (p.u. of Sbase/Vbase),
    losses, converged, and finiteness.
    """
    if closed_mask is None:
        closed_mask = feeder.base_closed
    n = feeder.n
    Sbase = feeder.baseMVA
    parent, parent_br, order = build_tree(feeder, closed_mask)
    children = {i: [] for i in range(n)}
    for v in range(n):
        if parent[v] >= 0:
            children[parent[v]].append(v)

    # per-unit injections (load convention: S_bus = -(Pinj+jQinj) drawn)
    p = -Pinj / Sbase  # power drawn at bus (load - gen)
    q = -Qinj / Sbase
    r = feeder.r_pu
    x = feeder.x_pu

    V = np.ones(n, dtype=complex) * vslack
    rev = order[::-1]
    for it in range(maxit):
        Vprev = V.copy()
        # backward sweep: branch currents
        Ibus = np.conj((p + 1j * q) / V)  # current drawn at bus
        Ibr = np.zeros(n, dtype=complex)   # current in branch feeding bus v
        for v in rev:
            if v == feeder.slack:
                continue
            tot = Ibus[v]
            for c in children[v]:
                tot += Ibr[c]
            Ibr[v] = tot
        # forward sweep: voltages
        for v in order:
            if v == feeder.slack:
                V[v] = vslack + 0j
                continue
            k = parent_br[v]
            z = r[k] + 1j * x[k]
            V[v] = V[parent[v]] - z * Ibr[v]
        if not np.all(np.isfinite(V)):
            return {"converged": False, "finite": False, "iter": it}
        if np.max(np.abs(V - Vprev)) < tol:
            break

    Vmag = np.abs(V)
    # branch flows (sending-end) and current magnitudes
    br_P = np.full(feeder.nbr, np.nan)
    br_Q = np.full(feeder.nbr, np.nan)
    br_I = np.full(feeder.nbr, np.nan)
    for v in order:
        if v == feeder.slack:
            continue
        k = parent_br[v]
        Iv = Ibr[v]
        Ssend = V[parent[v]] * np.conj(Iv)
        br_P[k] = Ssend.real * Sbase
        br_Q[k] = Ssend.imag * Sbase
        br_I[k] = np.abs(Iv)
    losses_P = 0.0
    for k in range(feeder.nbr):
        if closed_mask[k] and np.isfinite(br_I[k]):
            losses_P += feeder.r_pu[k] * br_I[k] ** 2 * Sbase
    finite = bool(np.all(np.isfinite(V)))
    return {
        "converged": bool(np.max(np.abs(V - Vprev)) < tol) and finite,
        "finite": finite,
        "iter": it,
        "Vmag": Vmag,
        "Vmin": float(np.min(Vmag)),
        "Vmax": float(np.max(Vmag)),
        "br_P": br_P, "br_Q": br_Q, "br_I": br_I,
        "loss_MW": float(losses_P),
    }


if __name__ == "__main__":
    import sys
    from network_loader import load_feeders
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    for f in (f33, f69):
        Pinj = -f.Pd.copy()
        Qinj = -f.Qd.copy()
        res = ac_pf(f, Pinj, Qinj)
        print(f"{f.name}: conv={res['converged']} Vmin={res['Vmin']:.4f} "
              f"Vmax={res['Vmax']:.4f} loss_MW={res['loss_MW']:.4f} iters={res['iter']}")
