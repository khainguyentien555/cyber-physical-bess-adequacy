"""
Manuscript-anchor validation.

Expected values: transcribed from the submitted manuscript (December 2026
revision) into ``data/published/manuscript_anchors.csv``, one row per printed
number or printed qualitative claim, with its manuscript location and printed
precision.

Observed values: recomputed by ``python/manuscript_quantities.py`` from an
artifact directory -- by default the frozen reference set
``results/reference/current``; with ``--artifacts`` any regenerated set (for
example ``results/reproduced/workspace/results/current`` after a full
regeneration). The quantities are recomputed from raw artifact fields; no
manuscript text or pre-formatted value is read.

Acceptance rules
  num    |observed - expected| <= 0.5*10^-d (+1e-9), d = printed decimals,
         i.e. the observed value must round to the printed one
  sci2   format(observed, ".1e") must equal the printed string (Table III)
  exact  string equality (integers, bus sets, verdicts such as yes/feasible)
  lt     observed < expected (printed upper bounds such as "below 1e-5")

Exit status 0 only if every evaluated anchor passes.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

from _common import make_parser, parse_root
import manuscript_quantities as mq

RUNTIME_KEYS = {"SOLVE"}


def judge(row: dict, observed) -> tuple[bool, str]:
    cmp, exp = row["comparison"], row["expected"]
    if observed is None:
        return False, "quantity not computed (key missing)"
    if cmp == "exact":
        obs_s = str(observed)
        return obs_s == exp, f"{obs_s} == {exp}"
    if cmp == "sci2":
        obs_s = format(float(observed), ".1e")
        return obs_s == exp, f"{obs_s} == {exp}"
    x, e = float(observed), float(exp)
    if cmp == "num":
        d = int(row["printed_decimals"] or 0)
        tol = 0.5 * 10 ** (-d) + 1e-9
        return abs(x - e) <= tol, f"|{x:.8g} - {e}| <= {tol:.2g}"
    if cmp == "lt":
        return x < e, f"{x:.3g} < {e}"
    raise ValueError(f"unknown comparison {cmp!r} in {row['anchor_id']}")


def main() -> int:
    parser = make_parser("Validate manuscript anchors against canonical (or regenerated) artifacts.")
    parser.add_argument("--artifacts", default=None,
                        help="artifact directory (default: results/reference/current)")
    parser.add_argument("--skip-runtime", action="store_true",
                        help="do not evaluate wall-clock anchors (use for regenerated artifacts)")
    parser.add_argument("--report", default=None,
                        help="JSON report (default: results/validation/manuscript_anchor_report.json)")
    root, args = parse_root(parser)
    cur, cfg, ref = mq.default_paths(root)
    if args.artifacts:
        cur = Path(args.artifacts).resolve()
    rows = list(csv.DictReader(open(root / "data" / "published" / "manuscript_anchors.csv",
                                    encoding="utf-8", newline="")))
    t0 = time.perf_counter()
    Q = mq.compute_all(cur, cfg, ref)
    elapsed = time.perf_counter() - t0

    results, n_pass, n_eval = [], 0, 0
    by_item: dict[str, list[int]] = {}
    for r in rows:
        if args.skip_runtime and r["quantity_key"] in RUNTIME_KEYS:
            results.append({**r, "observed": None, "passed": None, "rule": "skipped (runtime)"})
            continue
        obs = Q.get(r["quantity_key"])
        ok, how = judge(r, obs)
        n_eval += 1
        n_pass += ok
        by_item.setdefault(r["paper_item"], [0, 0])
        by_item[r["paper_item"]][0] += ok
        by_item[r["paper_item"]][1] += 1
        results.append({**r, "observed": obs, "passed": bool(ok), "rule": how})

    try:
        shown = cur.relative_to(root).as_posix()
    except ValueError:
        shown = str(cur)
    print(f"Manuscript-anchor validation (expected = manuscript; observed = {shown})")
    print("=" * 88)
    for item, (p, n) in sorted(by_item.items()):
        print(f"  {p:>3}/{n:<3}  {item}")
    for r in results:
        if r["passed"] is False:
            print(f"  FAIL {r['anchor_id']} [{r['manuscript_location']}] {r['quantity']}: "
                  f"observed={r['observed']} expected={r['expected']} ({r['rule']})")
    print("=" * 88)
    status = "PASS" if n_pass == n_eval else "FAIL"
    skipped = len(rows) - n_eval
    print(f"MANUSCRIPT ANCHORS: {status} ({n_pass}/{n_eval}"
          + (f", {skipped} runtime anchor skipped" if skipped else "") + f") — recomputation {elapsed:.2f} s")

    report = root / (args.report or "results/validation/manuscript_anchor_report.json")  # relative paths: repository root
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"status": status, "passed": n_pass, "evaluated": n_eval, "total": len(rows),
                                  "artifacts": shown, "anchors": results}, indent=2, default=str) + "\n",
                      encoding="utf-8")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
