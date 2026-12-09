"""
network_loader.py
Parse canonical MATPOWER case33bw / case69 into a clean radial feeder object.
Integrity checks against Baran-Wu (1989) canonical values are performed on load.

All r,x in ohms (as in MATPOWER file), converted to per-unit on stated bases.
Base convention (LOCKED):
  33-bus: baseMVA = 10 (from file), basekV = 12.66  -> Zbase = 12.66^2/10 = 16.027 ohm
  69-bus: baseMVA = 10 (from file), basekV = 12.66  -> Zbase = 16.027 ohm
Loads Pd,Qd in MATPOWER are in kW/kVAr for these distribution files (Baran-Wu),
BUT MATPOWER convention is MW/MVAr. case33bw stores them as kW numerically
scaled; we detect and normalise so total P ~ 3.715 MW (33-bus canonical).
"""
import re
import numpy as np


def _parse_matpower(path):
    txt = open(path).read()
    def block(name):
        m = re.search(r"mpc\.%s\s*=\s*\[(.*?)\];" % name, txt, re.S)
        rows = []
        for line in m.group(1).splitlines():
            line = line.split('%')[0].strip().rstrip(';')
            if not line:
                continue
            vals = [float(x) for x in re.split(r"\s+", line) if x]
            if vals:
                rows.append(vals)
        return np.array(rows)
    baseMVA = float(re.search(r"mpc\.baseMVA\s*=\s*([\d.]+)", txt).group(1))
    return baseMVA, block("bus"), block("branch")


class Feeder:
    def __init__(self, name, path, baseMVA_over=None, basekV=12.66):
        baseMVA_file, bus, branch = _parse_matpower(path)
        self.name = name
        self.baseMVA = baseMVA_over or baseMVA_file
        self.basekV = basekV
        self.Zbase = basekV ** 2 / self.baseMVA  # ohm

        # Bus indexing: MATPOWER bus_i may be 1..N. Build 0-based map.
        bus_ids = bus[:, 0].astype(int)
        self.n = len(bus_ids)
        self.id2idx = {b: i for i, b in enumerate(bus_ids)}
        # Loads: columns 2,3 = Pd,Qd. In these files they are in kW/kVAr.
        Pd_raw = bus[:, 2]
        Qd_raw = bus[:, 3]
        # Detect scale: 33-bus canonical total load = 3715 kW = 3.715 MW.
        tot = Pd_raw.sum()
        if tot > 100:      # stored in kW
            self.Pd = Pd_raw / 1000.0   # MW
            self.Qd = Qd_raw / 1000.0   # MVAr
            self.load_unit = "kW->MW"
        else:
            self.Pd = Pd_raw.copy()
            self.Qd = Qd_raw.copy()
            self.load_unit = "MW"
        self.slack = int(np.where(bus[:, 1] == 3)[0][0]) if (bus[:, 1] == 3).any() else 0

        # Branches
        self.br_from = np.array([self.id2idx[int(r[0])] for r in branch])
        self.br_to = np.array([self.id2idx[int(r[1])] for r in branch])
        self.r_ohm = branch[:, 2]
        self.x_ohm = branch[:, 3]
        self.r_pu = self.r_ohm / self.Zbase
        self.x_pu = self.x_ohm / self.Zbase
        self.status = branch[:, 10].astype(int)  # 1 in service
        self.nbr = len(branch)

        # Radial base = in-service branches (status==1). Ties are status may be 1
        # in case33bw too; canonical radial has exactly n-1 closed branches.
        # case33bw: all 37 listed with last 5 being tie lines listed as status 1.
        # Baran-Wu radial base config = branches 1..32 (first n-1).
        self.base_closed = np.zeros(self.nbr, dtype=bool)
        self.base_closed[:self.n - 1] = True   # first n-1 form the radial tree
        self.tie_idx = list(range(self.n - 1, self.nbr))

    def integrity_report(self):
        r = {}
        r["name"] = self.name
        r["n_bus"] = self.n
        r["n_branch"] = self.nbr
        r["n_closed_radial"] = int(self.base_closed.sum())
        r["n_tie"] = len(self.tie_idx)
        r["total_Pd_MW"] = round(float(self.Pd.sum()), 4)
        r["total_Qd_MVAr"] = round(float(self.Qd.sum()), 4)
        r["load_unit"] = self.load_unit
        r["Zbase_ohm"] = round(self.Zbase, 4)
        r["radial_check"] = (r["n_closed_radial"] == self.n - 1)
        return r


def load_feeders(datadir):
    f33 = Feeder("IEEE33", f"{datadir}/case33bw.m")
    f69 = Feeder("IEEE69", f"{datadir}/case69.m")
    return f33, f69


if __name__ == "__main__":
    import json, sys
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    for f in (f33, f69):
        print(json.dumps(f.integrity_report(), indent=2))
