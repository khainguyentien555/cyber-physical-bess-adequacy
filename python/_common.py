"""
Shared helpers for the repository-level tooling in ``python/``.

The canonical computational workflow lives in ``workflow/`` and is a
byte-identical subset of the frozen research snapshot (see
docs/PROVENANCE_AND_EXCLUSIONS.md). Nothing in this package modifies it; the
helpers only locate the repository root, hash files and make the canonical
modules importable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Keys in canonical artifacts that legitimately change on every regeneration.
VOLATILE_KEYS = {"generated_at", "wall_s", "seconds", "solve_s", "pass1_solve_s", "pass2_solve_s",
                 "build_s", "elapsed_s", "runtime_s", "time_s", "_runtime",
                 "invocations", "machine",          # checkpoint invocation count and host description
                 "python_version", "numpy_version", "scipy_version"}  # environment record in registry _meta
# PuLP's version is NOT volatile: it carries the solver binary and must match.


def make_parser(description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--root", default=str(REPO_ROOT),
                        help="Repository root to operate on (default: the repository containing this script).")
    return parser


def parse_root(parser: argparse.ArgumentParser) -> tuple[Path, argparse.Namespace]:
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not (root / "VERSION").is_file():
        sys.exit(f"ERROR: {root} does not look like the repository root (VERSION missing).")
    return root, args


def workflow_dir(root: Path) -> Path:
    w = root / "workflow"
    if not (w / "src" / "robust_planner_v3.py").is_file():
        sys.exit(f"ERROR: canonical workflow not found in {w}")
    return w


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def load_json(path: Path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_version(root: Path) -> str:
    return (root / "VERSION").read_text(encoding="utf-8").strip()


os.environ.setdefault("MPLBACKEND", "Agg")
