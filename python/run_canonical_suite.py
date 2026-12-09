"""
Level-2 replay: run the authors' canonical regression suite (workflow/tests,
34 files) on a disposable copy of the canonical workflow.

Many of these tests are not static checks: they rebuild and re-solve the
planning MILP, re-run the joint recovery certificate at selected recovery
windows, re-execute the declared generator functions and compare with the
frozen artifacts (tolerance 1e-4 in the authors' tests), re-run the
independent replay and the AC power flow. Runtime is about 9-10 min on two
cores.

Known discrepancy D1 (docs/DISCREPANCY_REGISTER.md)
  ``tests/test_docs_and_discovery.py`` is a process gate written while the
  numerical lineage was still open: it requires FREEZE.md to say
  "PROVISIONALLY FROZEN". The final FREEZE.md states "Numerical lineage:
  CLOSED", so this test fails by design of the authors' own closure step.
  It concerns wording only. The suite is therefore run with that single test
  deselected, and the deselected test is then executed separately and must
  fail for exactly that one reason and no other (any additional problem, or
  an unexpected pass, makes this script fail). Nothing in ``workflow/`` is
  edited.

Exit status 0 only if the suite passes and D1 behaves exactly as registered.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from _common import make_parser, parse_root, workflow_dir

STALE_TEST = "tests/test_docs_and_discovery.py"
EXPECTED_ONLY_PROBLEM = "FREEZE.md must state PROVISIONALLY FROZEN while the gate is open"


def check_known_discrepancy(copy: Path) -> tuple[bool, str]:
    spec = importlib.util.spec_from_file_location("stale_docs_test", copy / STALE_TEST)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        mod.test()
    except AssertionError as exc:
        lines = [l.strip() for l in str(exc).splitlines()[1:] if l.strip()]
        if lines == [EXPECTED_ONLY_PROBLEM]:
            return True, "fails exactly as registered (FREEZE.md wording only)"
        return False, f"fails with unregistered problems: {lines}"
    return False, "unexpectedly PASSES: the registered discrepancy D1 no longer applies; update the register"


def main() -> int:
    parser = make_parser("Run the canonical workflow test suite on a disposable copy.")
    parser.add_argument("--keep", action="store_true", help="keep the temporary copy")
    parser.add_argument("--report", default=None,
                        help="JSON report (default: results/validation/canonical_suite_report.json)")
    parser.add_argument("pytest_args", nargs="*", help="extra arguments passed to pytest (after --)")
    root, args = parse_root(parser)
    tmp = Path(tempfile.mkdtemp(prefix="canonical_suite_"))
    copy = tmp / "workflow"
    shutil.copytree(workflow_dir(root), copy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    env = dict(os.environ, MPLBACKEND="Agg", PYTHONDONTWRITEBYTECODE="1")
    junit = tmp / "junit.xml"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rfE",
           "--deselect", f"{STALE_TEST}::test", f"--junitxml={junit}", *args.pytest_args]
    print("$ (in a copy of workflow/) " + " ".join(cmd[1:]))
    t0 = time.time()
    rc = subprocess.run(cmd, cwd=copy, env=env).returncode
    elapsed = time.time() - t0
    n_tests = n_fail = None
    if junit.is_file():
        import xml.etree.ElementTree as ET
        ts = ET.parse(junit).getroot()
        ts = ts if ts.tag == "testsuite" else ts.find("testsuite")
        n_tests = int(ts.get("tests")); n_fail = int(ts.get("failures")) + int(ts.get("errors"))
    d1_ok, d1_msg = check_known_discrepancy(copy)
    print(f"Known discrepancy D1 ({STALE_TEST}): {'OK' if d1_ok else 'FAIL'} — {d1_msg}")
    status = "PASS" if rc == 0 and d1_ok else "FAIL"
    print(f"CANONICAL SUITE: {status} — pytest exit {rc}; {n_tests} tests run, {n_fail} failed; "
          f"1 deselected (D1); {elapsed:.0f} s")
    report = root / (args.report or "results/validation/canonical_suite_report.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"status": status, "pytest_exit_code": rc, "tests_run": n_tests,
                                  "failed": n_fail, "deselected": [f"{STALE_TEST}::test"],
                                  "known_discrepancy_D1": {"ok": d1_ok, "detail": d1_msg},
                                  "seconds": round(elapsed, 1), "python": sys.version.split()[0]},
                                 indent=2) + "\n", encoding="utf-8")
    if not args.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
