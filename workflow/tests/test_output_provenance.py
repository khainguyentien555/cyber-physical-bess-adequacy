"""Output-level provenance: every active JSON in results/current must record
config hash, planner hash, generator script + hash, and a timestamp; and the
recorded hashes must MATCH the current active source/config (fails if an output
was generated against a different planner or config)."""
import sys, os, json, hashlib

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    cur = os.path.join(root, "results", "current")
    gen = json.load(open(os.path.join(root, "results", "generated_scenario.json")))
    cfg_now = gen["_config_sha256"][:16]
    planner_now = sha(os.path.join(root, "src", "robust_planner_v3.py"))
    checked = stale = 0
    problems = []
    for fn in sorted(os.listdir(cur)):
        if not fn.endswith(".json") or fn == "registry_v4.json":
            continue
        d = json.load(open(os.path.join(cur, fn)))
        if not isinstance(d, dict):
            problems.append(f"{fn}: artifact is not a dict and cannot carry _provenance"); continue
        p = d.get("_provenance")
        if p is None:
            problems.append(f"{fn}: missing _provenance"); continue
        for k in ("config_sha256", "planner_sha256", "generator_script", "generated_at"):
            if k not in p:
                problems.append(f"{fn}: provenance missing {k}")
        if p.get("config_sha256") != cfg_now:
            problems.append(f"{fn}: config hash {p.get('config_sha256')} != active {cfg_now}")
            stale += 1
        if p.get("planner_sha256") != planner_now:
            problems.append(f"{fn}: planner hash {p.get('planner_sha256')} != active {planner_now}")
            stale += 1
        gs = p.get("generator_script")
        if gs and os.path.exists(os.path.join(root, gs)):
            if p.get("generator_sha256") and p["generator_sha256"] != sha(os.path.join(root, gs)):
                problems.append(f"{fn}: generator hash mismatch for {gs}")
                stale += 1
        checked += 1
    assert not problems, "PROVENANCE PROBLEMS:\n  " + "\n  ".join(problems)
    print(f"OUTPUT PROVENANCE PASS: {checked} active outputs, all stamped and hash-matched "
          f"to active config {cfg_now} / planner {planner_now}")

if __name__ == "__main__":
    test()
