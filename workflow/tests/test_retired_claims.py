"""Permanent regression blocks on retracted claims. Fails if any active manuscript
source reintroduces: (a) P5's tau>=T_ev attribution; (b) rho^CP bisection;
(c) the refuted backlog-competition mechanism; (d) the retired zero-backlog
recovery-headroom artifact in the active registry."""
import sys, os, json, re

def active_sources(root):
    """All active manuscript/research sources, excluding archive/."""
    out=[]
    for sub in ("manuscript","src","tests","results/current"):
        d=os.path.join(root,sub)
        if not os.path.isdir(d): continue
        for fn in os.listdir(d):
            if fn.endswith((".md",".tex",".py",".json")) and not fn.startswith("test_retired"):
                out.append(os.path.join(sub,fn))
    return out

BANNED = [
    (r"tau >= T_ev|τ ≥ T_ev", "P5 tau>=T_ev theorem"),
    (r"license the bisection", "empirical rho-bisection justification"),
    (r"rho\^CP|rho\^\{CP\}", "retired rho^CP quantity"),
    (r"0\.353 MW", "retired 0.353 MW recharge figure"),
    (r"sixfold|six ?times below rating", "retired sixfold recharge claim"),
    (r"compete for branch thermal headroom", "refuted backlog-competition mechanism"),
    (r"2\.9x|5\.1x|factor of 2\.9|factor 5\.1", "retired cross-feeder headroom factors"),
    (r"recovery_headroom", "retired zero-backlog recovery-only model"),
    (r"physical minimum P\^?\*|physical minimum power", "P3 restored as an independent bound"),
    (r"independently verified energy lower bound", "P4 restored as an independent bound"),
    (r"optimum proves its own lower bound", "circular lower-bound claim"),
    (r"recovery is branch-thermal-deliverability limited", "refuted recovery-only mechanism"),
    (r"investment adaptation (partially )?substitutes for recovery time", "retracted substitution claim"),
    (r"-40\.7|\+?127\.6|\+?209\.0", "retracted single-vertex mechanism percentages"),
    (r"two-clause wording licensed", "retracted single-vertex mechanism licence"),
    (r"without affecting the event trajectory", "range equality overstated as trajectory equality"),
    (r"topology-dependent recovery horizon", "causal overclaim; use feeder-dependent"),
    (r"fixed[- ]plan boundary.{0,40}90 min", "coarse-sampled IEEE69 90-min boundary"),
]
EXEMPT = ("RETRACT","REFUTED","REMOVED","retired","not supported","premise is false",
          "must not","blocked","banned","BANNED","no longer")

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    problems = []
    for rel in active_sources(root):
        p = os.path.join(root, rel)
        try: txt = open(p, encoding="utf-8").read()
        except Exception: continue
        for pat, why in BANNED:
            for m in re.finditer(pat, txt):
                a=max(0,m.start()-900); b=min(len(txt),m.end()+400)
                ctx=txt[a:b]
                if not any(e in ctx for e in EXEMPT):
                    problems.append(f"{rel}: {why} reappeared without retraction context")
                    break
    # (d) retired artifact must not be in the active registry
    reg = os.path.join(root, "results", "current", "registry_v4.json")
    if os.path.exists(reg):
        r = json.load(open(reg))
        blob = json.dumps(r)
        if '"recovery_mechanism"' in blob or "recovery_mechanism.json" in blob:
            problems.append("registry_v4 still references the retired zero-backlog recovery_mechanism artifact")
    assert not problems, "RETIRED CLAIMS RETURNED:\n  " + "\n  ".join(problems)
    print("RETIRED CLAIMS PASS: tau>=T_ev attribution, backlog-competition mechanism, "
          "rho^CP and the zero-backlog headroom artifact are all blocked from active sources")

if __name__ == "__main__": test()
