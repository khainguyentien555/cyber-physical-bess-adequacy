"""
Re-run the canonical figure scripts and the companion-workbook builder on a
disposable copy of the workflow, and compare what can be compared exactly.

  * five figure scripts (workflow/submission_v2/figures/src/fig*.py) read only
    the frozen artifacts in results/current; their PDF/PNG/SVG outputs are
    collected in results/reproduced/figures/. Rendered bytes depend on the
    Matplotlib/FreeType version and embed creation dates, so images are NOT
    compared byte-for-byte; success means every script ran and wrote its three
    formats. The manuscript figures themselves were composed manually from
    these outputs (figures/manuscript_submitted/, see figures/README.md).
  * the companion workbook (cyres_evcs_companion.xlsx) is rebuilt and every
    cell (value or formula) of every sheet is compared with the frozen
    workbook; workbook metadata (timestamps) is ignored.

Exit status 0 only if every script succeeds and the workbook cells match.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from _common import make_parser, parse_root, workflow_dir

FIGS = ["fig1_framework", "fig2_spatial", "fig3_latency", "fig4_recovery", "fig5_mechanism"]


NUM = re.compile(r"(?<![A-Za-z$])(\d+\.?\d*(?:[eE][-+]?\d+)?)")


def _norm(v):
    """Neutralise serialisation differences between openpyxl versions: floats are
    stored with 15 vs 17 significant digits, and numeric literals inside formulas
    may be written as 0.000000001 or 1E-9. Values are compared to 12 significant
    digits; formula literals are compared as numbers."""
    if isinstance(v, float):
        return float(f"{v:.12g}")
    if isinstance(v, str) and v.startswith("="):
        return NUM.sub(lambda m: f"{float(m.group(1)):.12g}", v)
    return v


def cells(path: Path) -> dict:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=False)
    return {ws.title: [[_norm(c.value) for c in row] for row in ws.iter_rows()] for ws in wb.worksheets}


def main() -> int:
    parser = make_parser("Regenerate figures and the companion workbook from the frozen artifacts.")
    root, _ = parse_root(parser)
    out = root / "results" / "reproduced"
    ws = out / "figures_workspace"
    if ws.exists():
        shutil.rmtree(ws)
    shutil.copytree(workflow_dir(root), ws, ignore=shutil.ignore_patterns("__pycache__", "*.mps"))
    figdir = ws / "submission_v2" / "figures"
    for p in figdir.glob("fig*.*"):
        p.unlink()                        # the scripts must recreate every output
    env = dict(os.environ, MPLBACKEND="Agg", PYTHONDONTWRITEBYTECODE="1")
    collected = out / "figures"
    collected.mkdir(parents=True, exist_ok=True)
    results, ok_all = {}, True
    for f in FIGS:
        r = subprocess.run([sys.executable, f"{f}.py"], cwd=figdir / "src", env=env, capture_output=True, text=True)
        made = sorted(p.name for p in figdir.glob(f"{f}.*"))
        ok = r.returncode == 0 and made == [f"{f}.pdf", f"{f}.png", f"{f}.svg"]
        ok_all &= ok
        for m in made:
            shutil.copy2(figdir / m, collected / m)
        results[f] = {"ok": ok, "exit_code": r.returncode, "outputs": made}
        print(f"  {'OK  ' if ok else 'FAIL'} {f}.py -> {', '.join(made) or 'no output'}")
        if not ok:
            print(r.stderr[-800:])

    sp = ws / "submission_v2" / "spreadsheets"
    frozen = workflow_dir(root) / "submission_v2" / "spreadsheets" / "cyres_evcs_companion.xlsx"
    (sp / "cyres_evcs_companion.xlsx").unlink()
    r = subprocess.run([sys.executable, "build_workbook.py"], cwd=sp, env=env, capture_output=True, text=True)
    wb_ok = r.returncode == 0 and (sp / "cyres_evcs_companion.xlsx").is_file()
    detail = "builder failed"
    if wb_ok:
        a, b = cells(sp / "cyres_evcs_companion.xlsx"), cells(frozen)
        diff = [s for s in set(a) | set(b) if a.get(s) != b.get(s)]
        n_cells = sum(len(r_) for rows in b.values() for r_ in rows)
        wb_ok = not diff
        detail = f"{len(b)} sheets, {n_cells} cells identical" if wb_ok else f"sheets differ: {sorted(diff)}"
        shutil.copy2(sp / "cyres_evcs_companion.xlsx", collected / "cyres_evcs_companion.xlsx")
    print(f"  {'OK  ' if wb_ok else 'FAIL'} build_workbook.py -> {detail}")
    results["companion_workbook"] = {"ok": wb_ok, "detail": detail}
    ok_all &= wb_ok
    status = "PASS" if ok_all else "FAIL"
    print(f"FIGURE/WORKBOOK REGENERATION: {status} — outputs in results/reproduced/figures/")
    (out / "figure_regeneration.json").write_text(json.dumps({"status": status, **results}, indent=2) + "\n",
                                                   encoding="utf-8")
    shutil.rmtree(ws, ignore_errors=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
