"""Gate 1: ac_branch_margin has NO hidden fallback - must come from config only,
and must equal 0.99 (the single truth set). Fails loud if config missing key."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

def test():
    import importlib
    import robust_planner_v3 as rp
    importlib.reload(rp)
    assert rp.AC_MARGIN == 0.99, f"active margin is {rp.AC_MARGIN}, must be 0.99"
    # verify the source has no numeric fallback left
    src = open(os.path.join(os.path.dirname(__file__), "..", "src", "robust_planner_v3.py")).read()
    assert '.get("ac_branch_margin", 0.97)' not in src, "hidden 0.97 fallback still present"
    assert 'raise ValueError' in src and 'REQUIRED' in src, "missing explicit config requirement"
    print("PROVENANCE MARGIN PASS: 0.99 is the only truth set, no hidden fallback")

if __name__=="__main__": test()
