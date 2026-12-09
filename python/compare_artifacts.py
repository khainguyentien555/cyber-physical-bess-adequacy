"""
Compare a regenerated artifact set with the frozen reference set.

Usage
  python python/compare_artifacts.py --regenerated DIR [--atol 1e-6] [--rtol 1e-6]
                                     [--only a.json,b.json] [--report PATH]

Rules
  * Both sides are parsed as JSON and walked structurally. Dict keys must be
    identical; lists must have equal length; strings, booleans and None must be
    equal; numbers must satisfy |a-b| <= atol + rtol*|b|.
  * Volatile fields are ignored: wall-clock timestamps and timings
    (``generated_at``, ``wall_s``, ``*_solve_s``, ... see ``_common.VOLATILE_KEYS``).
    Everything else -- including the provenance hashes of configuration,
    planner, certificate module and generator -- must match.
  * An artifact absent from the regenerated set is reported as NOT_REGENERATED
    (not as a pass).
  * Registered differences (``results/reference/registered_differences.json``,
    see docs/DISCREPANCY_REGISTER.md) are applied only in the narrow form they
    are registered: for a listed array, every element of the REFERENCE array must
    be present, unchanged, in the regenerated array (matched by a key field), and
    extra regenerated elements are allowed; listed reference-only keys may be
    absent from the regenerated artifact; a listed boundary-search trace
    (``grid_tests``: the grid points a bisection happened to evaluate) may differ
    between runs, but every point on BOTH traces must be classified consistently
    with the (compared) boundary of its row: feasible iff T >= boundary.
    Everything else is compared as usual.
    Such an artifact is reported as MATCH_REGISTERED with the register id.

Exit status 0 only if every compared artifact matches.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from _common import VOLATILE_KEYS, load_json, make_parser, parse_root


def walk(a, b, path, atol, rtol, diffs, stats):
    if isinstance(b, dict):
        if not isinstance(a, dict):
            diffs.append((path, "type", a, b)); return
        ka, kb = set(a) - VOLATILE_KEYS, set(b) - VOLATILE_KEYS
        for k in sorted(ka ^ kb):
            diffs.append((f"{path}/{k}", "key present on one side only", k in ka, k in kb))
        for k in sorted(ka & kb):
            walk(a[k], b[k], f"{path}/{k}", atol, rtol, diffs, stats)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            diffs.append((path, "list length", len(a) if isinstance(a, list) else a, len(b))); return
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", atol, rtol, diffs, stats)
    elif isinstance(b, bool) or b is None or isinstance(b, str):
        if a != b:
            diffs.append((path, "value", a, b))
    elif isinstance(b, (int, float)):
        if isinstance(a, bool) or not isinstance(a, (int, float)):
            diffs.append((path, "type", a, b)); return
        stats["numbers"] += 1
        if math.isnan(b) and math.isnan(a):
            return
        d = abs(a - b)
        stats["max_abs"] = max(stats["max_abs"], d)
        if d > atol + rtol * abs(b):
            diffs.append((path, "number", a, b))
    else:
        if a != b:
            diffs.append((path, "value", a, b))


def _step(obj, part):
    return obj[int(part)] if isinstance(obj, list) else obj[part]


def _get(obj, path):
    for part in [p for p in path.split("/") if p]:
        obj = _step(obj, part)
    return obj


def _set(obj, path, value):
    parts = [p for p in path.split("/") if p]
    for part in parts[:-1]:
        obj = _step(obj, part)
    if isinstance(obj, list):
        obj[int(parts[-1])] = value
    else:
        obj[parts[-1]] = value


def _expand(obj, path):
    """Yield concrete paths for a pattern in which '*' matches every dict key or list index."""
    parts = [p for p in path.split("/") if p]

    def rec(o, i, acc):
        if i == len(parts):
            yield "/" + "/".join(acc)
            return
        if parts[i] == "*":
            keys = list(o.keys()) if isinstance(o, dict) else [str(j) for j in range(len(o))]
            for k in keys:
                yield from rec(o[k] if isinstance(o, dict) else o[int(k)], i + 1, acc + [k])
        elif isinstance(o, dict) and parts[i] in o:
            yield from rec(o[parts[i]], i + 1, acc + [parts[i]])
    yield from rec(obj, 0, [])


def apply_registered(a, b, rule, diffs):
    """Return (a', b') with a registered difference neutralised, or record why it cannot be."""
    for pat in rule.get("search_traces", []):
        for tp in _expand(b, pat):
            row_path = tp.rsplit("/", 1)[0]
            try:
                ra_row, rb_row = _get(a, row_path), _get(b, row_path)
            except (KeyError, IndexError, ValueError):
                diffs.append((row_path, "row missing in regenerated artifact", None, None)); continue
            bnd = rb_row.get("global_boundary_min")
            if ra_row.get("global_boundary_min") != bnd:
                continue                      # the boundary itself differs: reported by the normal walk
            for side, row in (("regenerated", ra_row), ("reference", rb_row)):
                bad = [t for t, ok in row["grid_tests"] if bool(ok) != (t >= bnd)]
                if bad:
                    diffs.append((tp, f"{side} search trace inconsistent with boundary {bnd}", bad, None))
            ra_row.pop("grid_tests", None); rb_row.pop("grid_tests", None)
    for lp in rule.get("subset_lists", []):
        key = rule["list_key"]
        ra, rb = _get(a, lp), _get(b, lp)
        index = {x[key]: x for x in ra}
        missing = [x[key] for x in rb if x[key] not in index]
        if missing:
            diffs.append((lp, "registered subset rule violated: reference elements missing", missing, None))
            continue
        _set(a, lp, [index[x[key]] for x in rb])
    for kp in rule.get("reference_only_keys", []):
        parts = [p for p in kp.split("/") if p]
        parent = _get(b, "/".join(parts[:-1]))
        if parts[-1] in _get(a, "/".join(parts[:-1])):
            diffs.append((kp, "registered reference-only key is present in the regenerated artifact", None, None))
        parent.pop(parts[-1], None)
    return a, b


def compare_dirs(regen: Path, ref: Path, atol: float, rtol: float, only=None, registered=None) -> dict:
    out = {}
    registered = registered or {}
    names = sorted(p.name for p in ref.glob("*.json"))
    if only:
        names = [n for n in names if n in only]
    for n in names:
        if not (regen / n).is_file():
            out[n] = {"status": "NOT_REGENERATED"}
            continue
        diffs, stats = [], {"numbers": 0, "max_abs": 0.0}
        a, b = load_json(regen / n), load_json(ref / n)
        rule = registered.get(n)
        if rule:
            a, b = apply_registered(a, b, rule, diffs)
        walk(a, b, "", atol, rtol, diffs, stats)
        ok_status = f"MATCH_REGISTERED ({rule['id']})" if rule else "MATCH"
        out[n] = {"status": ok_status if not diffs else "DIFFER", "numbers_compared": stats["numbers"],
                  "max_abs_difference": stats["max_abs"], "n_differences": len(diffs),
                  "first_differences": [{"path": p, "kind": k, "regenerated": a, "reference": b}
                                        for p, k, a, b in diffs[:25]]}
    return out


def main() -> int:
    parser = make_parser("Compare regenerated artifacts with results/reference/current.")
    parser.add_argument("--regenerated", required=True, help="directory with regenerated *.json artifacts")
    parser.add_argument("--reference", default=None, help="default: results/reference/current")
    parser.add_argument("--atol", type=float, default=1e-6)
    parser.add_argument("--rtol", type=float, default=1e-6)
    parser.add_argument("--only", default=None, help="comma-separated artifact names to compare")
    parser.add_argument("--report", default=None)
    parser.add_argument("--no-registered", action="store_true",
                        help="ignore results/reference/registered_differences.json (strict comparison)")
    root, args = parse_root(parser)
    ref = Path(args.reference) if args.reference else root / "results" / "reference" / "current"
    reg_p = root / "results" / "reference" / "registered_differences.json"
    registered = {} if args.no_registered or not reg_p.is_file() else \
        {k: v for k, v in load_json(reg_p).items() if not k.startswith("_")}
    res = compare_dirs(Path(args.regenerated), ref, args.atol, args.rtol,
                       set(args.only.split(",")) if args.only else None, registered)
    bad = 0
    for n, r in res.items():
        line = f"  {r['status']:<16} {n}"
        if "numbers_compared" in r:
            line += f"  ({r['numbers_compared']} numbers, max |diff| {r['max_abs_difference']:.2e})"
        print(line)
        for d in r.get("first_differences", [])[:5]:
            print(f"      {d['path']}: {d['kind']}: regenerated={d['regenerated']!r} reference={d['reference']!r}")
        bad += not r["status"].startswith("MATCH")
    status = "PASS" if bad == 0 else "FAIL"
    n_reg = sum(r["status"].startswith("MATCH_REGISTERED") for r in res.values())
    print(f"ARTIFACT COMPARISON: {status} — {len(res) - bad}/{len(res)} artifacts match "
          f"({n_reg} via a registered difference; atol={args.atol:g}, rtol={args.rtol:g}; "
          f"volatile timing fields ignored)")
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps({"status": status, "atol": args.atol, "rtol": args.rtol,
                                                 "artifacts": res}, indent=2, default=str) + "\n", encoding="utf-8")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
