"""
Structural, metadata and public-release-hygiene validation of the repository.

Checks (each reported PASS/FAIL; any FAIL -> exit status 1)
  S1  required files exist and are non-empty
  S2  version string is identical in VERSION, CITATION.cff, citation.bib,
      README.md, CHANGELOG.md and docs/GITHUB_RELEASE_NOTES.md
  S3  network data (MATPOWER case files) describe connected radial trees with
      33/32 and 69/68 buses/branches and non-negative loads
  S4  results/reference is a byte-identical mirror of the canonical artifact
      set in workflow/results (21 artifacts + generated scenario), all valid JSON
  S5  every reference artifact carries provenance whose declared generator
      exists in workflow/ and whose recorded generator hash and configuration
      hash match the files on disk
  S6  manuscript-anchor table: required columns, unique ids, known comparisons
  S7  every script referenced by .github/workflows/*.yml exists
  S8  relative links in Markdown files resolve to existing files
  S9  no file reaches GitHub's 100 MiB hard limit (files above the 25 MiB
      web-upload limit are listed; they must be pushed with git)
  S10 no private absolute paths, credentials or key material in text files
  S11 replay outputs are separated from frozen references (.gitignore)
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import deque
from pathlib import Path

from _common import make_parser, parse_root, read_version

REQUIRED = [
    "README.md", "CITATION.cff", "citation.bib", "CHANGELOG.md", "VERSION", "LICENSE", "LICENSE-CC-BY-4.0.md",
    "LICENSE_NOTICE.md", ".gitignore", ".gitattributes", "requirements.txt",
    "environment/ENVIRONMENT.md", "environment/requirements-lock.txt",
    "data/README.md", "data/published/manuscript_anchors.csv",
    "workflow/FREEZE.md", "workflow/pytest.ini", "workflow/requirements.txt", "workflow/run_manifest.json",
    "workflow/config/config.yml", "workflow/config/cost_model.yml",
    "workflow/data/case33bw.m", "workflow/data/case69.m",
    "workflow/src/robust_planner_v3.py", "workflow/src/recovery_certificate.py",
    "workflow/src/independent_replay.py", "workflow/src/ac_powerflow.py", "workflow/src/resumable.py",
    "workflow/src/build_registry.py", "workflow/results/current/registry_v4.json",
    "workflow/submission_v2/model/reference_optima.json",
    "results/reference/README.md", "results/reference/generated_scenario.json",
    "figures/README.md",
    "python/run_canonical_suite.py", "python/full_regeneration.py", "python/compare_artifacts.py",
    "python/manuscript_quantities.py", "python/validate_manuscript_anchors.py", "python/cross_solver_check.py",
    "python/verify_checksums.py", "python/generate_checksums.py",
    "checksums/REFERENCE_SHA256SUMS.txt", "checksums/FILE_INVENTORY.csv",
    "docs/REPRODUCIBILITY.md", "docs/PAPER_TO_CODE_MAP.md", "docs/NUMERICAL_LINEAGE.md",
    "docs/DATA_DICTIONARY.md", "docs/PROVENANCE_AND_EXCLUSIONS.md", "docs/VALIDATION_PROTOCOL.md",
    "docs/KNOWN_LIMITATIONS.md", "docs/DISCREPANCY_REGISTER.md", "docs/PUBLICATION_METADATA.md",
    "docs/GITHUB_RELEASE_NOTES.md", "docs/GITHUB_RELEASE_CHECKLIST.md",
    ".github/workflows/validate.yml",
]
TEXT_SUFFIXES = {".py", ".md", ".csv", ".json", ".txt", ".yml", ".yaml", ".cff", ".bib", ".toml", ".cfg",
                 ".ini", ".m", ".log", ""}
PRIVATE_PATTERNS = [
    (re.compile(r"[A-Za-z]:\\Users\\", re.I), "Windows user path"),
    (re.compile(r"/Users/[A-Za-z]"), "macOS user path"),
    (re.compile(r"/home/[a-z]"), "Linux home path"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"(?i)(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"]{6,}"), "credential-like assignment"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "GitHub token"),
]
EXPECTED_ARTIFACTS = 21


class Report:
    def __init__(self):
        self.rows: list[tuple[str, bool, str]] = []

    def add(self, cid, ok, detail=""):
        self.rows.append((cid, bool(ok), detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {cid} {detail}")


def tracked_files(root: Path):
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if rel.startswith((".git/", "results/reproduced/")) or "__pycache__" in rel or ".pytest_cache" in rel:
                continue
            yield rel, p


def matpower_block(txt: str, name: str) -> list[list[float]]:
    m = re.search(rf"mpc\.{name}\s*=\s*\[(.*?)\];", txt, re.S)
    rows = []
    for line in m.group(1).splitlines():
        line = line.split("%")[0].strip().rstrip(";").strip()
        if line:
            rows.append([float(x) for x in line.split()])
    return rows


def check_radial(path: Path, nb: int) -> tuple[bool, str]:
    txt = path.read_text(encoding="utf-8")
    bus = matpower_block(txt, "bus")
    br = [r for r in matpower_block(txt, "branch") if len(r) < 11 or r[10] != 0]  # in-service branches only
    ids = {int(r[0]) for r in bus}
    adj = {b: [] for b in ids}
    for r in br:
        f, t = int(r[0]), int(r[1])
        if f not in ids or t not in ids:
            return False, f"{path.name}: branch endpoint not a bus"
        adj[f].append(t); adj[t].append(f)
    start = min(ids)
    seen, q = {start}, deque([start])
    while q:
        u = q.popleft()
        for w in adj[u]:
            if w not in seen:
                seen.add(w); q.append(w)
    neg = [r for r in bus if r[2] < 0 or r[3] < 0]
    ok = len(bus) == nb and len(br) == nb - 1 and len(seen) == nb and not neg
    return ok, f"{path.name}: {len(bus)} buses, {len(br)} branches, connected={len(seen) == nb}, nonneg loads={not neg}"


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> int:
    parser = make_parser("Structural and metadata validation of the repository.")
    root, _ = parse_root(parser)
    R = Report()
    ver = read_version(root)
    W = root / "workflow"

    missing = [f for f in REQUIRED if not (root / f).is_file() or (root / f).stat().st_size == 0]
    R.add("S1 required files", not missing, f"({len(REQUIRED) - len(missing)}/{len(REQUIRED)})" +
          (f" missing/empty: {missing}" if missing else ""))

    probs = []
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        probs.append("VERSION is not MAJOR.MINOR.PATCH")
    checks = {"CITATION.cff": rf'^version:\s*"?{re.escape(ver)}"?\s*$', "citation.bib": rf"version\s*=\s*\{{{re.escape(ver)}\}}",
              "README.md": rf"v{re.escape(ver)}", "CHANGELOG.md": rf"\[{re.escape(ver)}\]",
              "docs/GITHUB_RELEASE_NOTES.md": rf"v{re.escape(ver)}"}
    for f, pat in checks.items():
        p = root / f
        if not p.is_file() or not re.search(pat, p.read_text(encoding="utf-8"), re.M):
            probs.append(f"{f} does not state version {ver}")
    R.add("S2 version consistency", not probs, f"(v{ver})" + (f" {probs}" if probs else ""))

    try:
        res = [check_radial(W / "data" / "case33bw.m", 33), check_radial(W / "data" / "case69.m", 69)]
        R.add("S3 network-data invariants", all(o for o, _ in res), "; ".join(m for _, m in res))
    except Exception as e:  # noqa: BLE001
        R.add("S3 network-data invariants", False, repr(e))

    ref, can = root / "results" / "reference" / "current", W / "results" / "current"
    rn, cn = sorted(p.name for p in ref.glob("*.json")), sorted(p.name for p in can.glob("*.json"))
    diff = [n for n in rn if not (can / n).is_file() or (can / n).read_bytes() != (ref / n).read_bytes()]
    bad_json = []
    for n in rn:
        try:
            json.loads((ref / n).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            bad_json.append(n)
    scen_same = (root / "results/reference/generated_scenario.json").read_bytes() == \
        (W / "results/generated_scenario.json").read_bytes()
    R.add("S4 reference mirror == canonical artifacts",
          rn == cn and len(rn) == EXPECTED_ARTIFACTS and not diff and not bad_json and scen_same,
          f"({len(rn)} artifacts, generated scenario identical={scen_same})" +
          (f" differ: {diff}" if diff else "") + (f" invalid JSON: {bad_json}" if bad_json else ""))

    gen = json.loads((W / "results/generated_scenario.json").read_text(encoding="utf-8"))
    cfg16 = gen["_config_sha256"][:16]
    pv = []
    for n in rn:
        a = json.loads((ref / n).read_text(encoding="utf-8"))
        if n == "registry_v4.json":
            sh = a["_meta"].get("source_hashes", {})
            for src_rel, h in sh.items():
                if not (W / src_rel).is_file():
                    pv.append(f"{n}: hashed source {src_rel} not in workflow/")
                elif sha16(W / src_rel) != h:
                    pv.append(f"{n}: source hash differs for {src_rel}")
            if a["_meta"].get("config_sha256", "")[:16] != cfg16:
                pv.append(f"{n}: config hash differs")
            continue
        p = a.get("_provenance")
        if not isinstance(p, dict):
            pv.append(f"{n}: no provenance block"); continue
        gs = p.get("generator_script") or p.get("generator")
        if not gs or not (W / gs).is_file():
            pv.append(f"{n}: declared generator {gs!r} not in workflow/"); continue
        if p.get("generator_sha256") and p["generator_sha256"] != sha16(W / gs):
            pv.append(f"{n}: generator hash differs from {gs}")
        c = p.get("config_sha256")
        if c and c[:16] != cfg16:
            pv.append(f"{n}: config hash {c[:16]} != {cfg16}")
    R.add("S5 artifact provenance resolves to workflow/", not pv,
          f"({len(rn) - len(pv)}/{len(rn)} artifacts)" + (f" {pv[:6]}" if pv else ""))

    try:
        rows = list(csv.DictReader(open(root / "data/published/manuscript_anchors.csv", encoding="utf-8")))
        need = {"anchor_id", "paper_item", "manuscript_location", "quantity", "quantity_key", "expected",
                "unit", "printed_decimals", "comparison", "notes"}
        ids = [r["anchor_id"] for r in rows]
        okc = need <= set(rows[0].keys()) and len(set(ids)) == len(ids) and \
            all(r["comparison"] in {"num", "exact", "lt", "sci2"} for r in rows) and \
            all(str(r["printed_decimals"]).isdigit() for r in rows if r["comparison"] == "num")
        R.add("S6 manuscript-anchor table", okc, f"({len(rows)} anchors)")
    except Exception as e:  # noqa: BLE001
        R.add("S6 manuscript-anchor table", False, repr(e))

    wf_missing = []
    for wf in sorted((root / ".github/workflows").glob("*.yml")):
        txt = wf.read_text(encoding="utf-8")
        for m in re.finditer(r"\b((?:python|tests|workflow)/[\w./-]+\.py|requirements\.txt|environment/[\w.-]+\.txt)", txt):
            if not (root / m.group(1)).exists():
                wf_missing.append(f"{wf.name}: {m.group(1)}")
    R.add("S7 workflow references exist", not wf_missing, ", ".join(wf_missing))

    broken = []
    for rel, p in tracked_files(root):
        if p.suffix == ".md" and not rel.startswith("workflow/"):
            for m in re.finditer(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", p.read_text(encoding="utf-8")):
                tgt = m.group(1)
                if re.match(r"^[a-z]+://|^mailto:", tgt):
                    continue
                if not (p.parent / tgt).resolve().exists():
                    broken.append(f"{rel} -> {tgt}")
    R.add("S8 internal Markdown links", not broken, (f"broken: {broken[:8]}" if broken else ""))

    sizes = [(p.stat().st_size, rel) for rel, p in tracked_files(root)]
    hard = [rel for s, rel in sizes if s >= 100 * 1024 * 1024]
    web = sorted(rel for s, rel in sizes if s > 25 * 1024 * 1024)
    largest = max(sizes, default=(0, ""))
    R.add("S9 file-size limits", not hard, f"largest: {largest[1]} ({largest[0] / 2**20:.1f} MiB)" +
          (f"; above 25 MiB web-upload limit (push with git): {web}" if web else ""))

    leaks = []
    for rel, p in tracked_files(root):
        if p.suffix.lower() not in TEXT_SUFFIXES or rel == "python/validate_repository.py":
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pat, what in PRIVATE_PATTERNS:
            if pat.search(txt):
                leaks.append(f"{rel}: {what}")
    R.add("S10 no private paths / credentials", not leaks, "; ".join(leaks[:8]))

    gi = [ln.strip() for ln in (root / ".gitignore").read_text(encoding="utf-8").splitlines()
          if ln.strip() and not ln.lstrip().startswith("#")] if (root / ".gitignore").is_file() else []
    protected = ("results/reference", "workflow/src", "workflow/tests", "workflow/results/current",
                 "workflow/data", "workflow/config", "figures/")
    sep = "results/reproduced/" in gi and not any(ln.startswith(protected) or ln.rstrip("/") == "workflow"
                                                   for ln in gi)
    R.add("S11 reference/replay separation", sep, "replay writes only to results/reproduced/ and a temporary copy")

    n_fail = sum(1 for _, ok, _ in R.rows if not ok)
    print(f"REPOSITORY VALIDATION: {'PASS' if n_fail == 0 else 'FAIL'} ({len(R.rows) - n_fail}/{len(R.rows)})")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
