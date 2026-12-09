"""
MAINTENANCE ONLY — regenerate the archival SHA-256 manifest and file inventory.

Do NOT run this to make a failing integrity check pass. Regenerate only after a
scientifically authorised canonical change or a documented packaging
transformation, and record the reason in CHANGELOG.md.

Writes:
  checksums/REFERENCE_SHA256SUMS.txt   GNU coreutils format ("<hash>  <path>"),
                                        compatible with `sha256sum --check`
  checksums/FILE_INVENTORY.csv         path, size, sha256, role, status, in_manifest

Usage:  python python/generate_checksums.py [--output-dir DIR]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from _common import make_parser, parse_root, sha256_file
from checksum_scope import role_of, scoped_files


def main() -> int:
    parser = make_parser("Regenerate the archival SHA-256 manifest (maintenance only).")
    parser.add_argument("--output-dir", default=None, help="write elsewhere (e.g. for review) instead of checksums/")
    root, args = parse_root(parser)
    outdir = Path(args.output_dir).resolve() if args.output_dir else root / "checksums"
    outdir.mkdir(parents=True, exist_ok=True)

    files = scoped_files(root)
    lines = [f"{sha256_file(root / f)}  {f}" for f in files]
    (outdir / "REFERENCE_SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    with open(outdir / "FILE_INVENTORY.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["path", "size_bytes", "sha256", "role", "canonical_status", "in_reference_manifest"])
        hashes = dict((l.split("  ", 1)[1], l.split("  ", 1)[0]) for l in lines)
        every = sorted((p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
                        and ".git" not in p.parts and "__pycache__" not in p.parts
                        and not p.relative_to(root).as_posix().startswith(("results/reproduced/", "figures/regenerated/"))
                        and not (p.parent == root / "results" / "validation" and p.suffix == ".json")),
                       key=lambda s: s.encode("utf-8"))
        for rel in every:
            role, status = role_of(rel)
            w.writerow([rel, (root / rel).stat().st_size, hashes.get(rel) or sha256_file(root / rel), role, status,
                        "yes" if rel in hashes else "no"])
    print(f"Wrote {len(files)} manifest entries and {len(every)} inventory rows to {outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
