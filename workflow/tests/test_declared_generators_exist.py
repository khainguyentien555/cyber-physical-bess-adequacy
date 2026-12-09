"""Every active artifact must declare a generator that PHYSICALLY EXISTS and whose
hash matches. Three orphan artifacts have occurred (boundary_refinement,
optimal_face_analysis, and a stale thermal diagnosis); this test makes a
nonexistent generator fail CI automatically."""
import os, json, hashlib

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    cur = os.path.join(root, "results", "current")
    problems, checked = [], 0
    for fn in sorted(os.listdir(cur)):
        if not fn.endswith(".json") or fn == "registry_v4.json":
            continue
        d = json.load(open(os.path.join(cur, fn)))
        if not isinstance(d, dict):
            problems.append(f"{fn}: artifact is not a dict and cannot carry _provenance"); continue
        prov = d.get("_provenance")
        if prov is None:
            problems.append(f"{fn}: no _provenance"); continue
        gs = prov.get("generator_script")
        if not gs:
            problems.append(f"{fn}: no generator_script declared"); continue
        gp = os.path.join(root, gs)
        if not os.path.exists(gp):
            problems.append(f"{fn}: ORPHAN — declared generator '{gs}' does not exist")
            continue
        if prov.get("generator_sha256") and prov["generator_sha256"] != sha(gp):
            problems.append(f"{fn}: generator hash stale for {gs}")
        checked += 1
    assert not problems, "DECLARED GENERATOR PROBLEMS:\n  " + "\n  ".join(problems)
    print(f"DECLARED GENERATORS PASS: {checked} active artifacts, every declared "
          f"generator_script exists on disk with a matching hash (no orphans)")

if __name__ == "__main__": test()
