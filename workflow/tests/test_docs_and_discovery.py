"""Items 8/9/10: freeze doc must not claim finality while the gate is open; test
discovery must be reproducible; canonical and exported propositions must match."""
import os, hashlib, configparser

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    problems = []
    fz = open(os.path.join(root, "FREEZE.md")).read()
    if "PROVISIONALLY FROZEN" not in fz:
        problems.append("FREEZE.md must state PROVISIONALLY FROZEN while the gate is open")
    import re
    if re.search(r"\b\d+/\d+\s+(tests?\s+)?pass", fz, re.I):
        problems.append("FREEZE.md hard-codes a test count; it must be derived automatically")
    ini = os.path.join(root, "pytest.ini")
    if not os.path.exists(ini):
        problems.append("pytest.ini missing: clean discovery not reproducible")
    else:
        c = configparser.ConfigParser(); c.read(ini)
        if c.get("pytest", "testpaths", fallback="") != "tests":
            problems.append("pytest testpaths must be 'tests' so archive/ is never collected")
    # canonical vs exported propositions
    canon = os.path.join(root, "manuscript", "propositions.md")
    exported = "/mnt/user-data/outputs/propositions.md"
    if os.path.exists(exported) and os.path.exists(canon):
        if sha(canon) != sha(exported):
            problems.append("exported propositions.md differs from canonical manuscript source")
    assert not problems, "DOC/DISCOVERY PROBLEMS:\n  " + "\n  ".join(problems)
    print("DOCS & DISCOVERY PASS: FREEZE.md provisional with no hard-coded count; "
          "pytest testpaths=tests; canonical/exported propositions consistent")

if __name__ == "__main__": test()
