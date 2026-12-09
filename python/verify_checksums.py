"""
Verify the archival SHA-256 manifest (cross-platform equivalent of
``sha256sum --check --strict``) and its coverage.

Checks
  1. every manifest line is well formed: 64 lowercase hex chars, two spaces,
     a repository-relative POSIX path with no '..' and no absolute prefix;
  2. no duplicate paths; deterministic (byte-order) sorting;
  3. every listed file exists and its SHA-256 matches;
  4. coverage: every file inside the archival scope (python/checksum_scope.py)
     is listed — an unlisted file in a protected directory is a failure.

A mismatch is never "fixed" by this script. If a canonical file changed, find
out why before considering python/generate_checksums.py.

Exit status 0 only if all checks pass.
"""
from __future__ import annotations

import re
import sys

from _common import make_parser, parse_root, sha256_file
from checksum_scope import scoped_files

LINE = re.compile(r"^([0-9a-f]{64})  ([^\s].*)$")


def main() -> int:
    parser = make_parser("Verify checksums/REFERENCE_SHA256SUMS.txt.")
    root, _ = parse_root(parser)
    manifest = root / "checksums" / "REFERENCE_SHA256SUMS.txt"
    if not manifest.is_file() or manifest.stat().st_size == 0:
        print("FAIL: checksums/REFERENCE_SHA256SUMS.txt missing or empty")
        return 1
    raw = manifest.read_bytes()
    problems: list[str] = []
    if b"\r" in raw:
        problems.append("manifest contains CR characters (line endings were altered)")
    entries: list[tuple[str, str]] = []
    for i, line in enumerate(raw.decode("utf-8").splitlines(), start=1):
        m = LINE.match(line)
        if not m:
            problems.append(f"line {i}: malformed entry")
            continue
        h, p = m.groups()
        if p.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", p) or ".." in p.split("/") or "\\" in p:
            problems.append(f"line {i}: path is not repository-relative POSIX: {p}")
        entries.append((h, p))
    paths = [p for _, p in entries]
    if len(set(paths)) != len(paths):
        problems.append("duplicate paths in manifest")
    if paths != sorted(paths, key=lambda s: s.encode("utf-8")):
        problems.append("manifest is not in deterministic byte order")

    ok_count = 0
    for h, p in entries:
        f = root / p
        if not f.is_file():
            problems.append(f"MISSING  {p}")
        elif sha256_file(f) != h:
            problems.append(f"MODIFIED {p}  (checksum did NOT match)")
        else:
            ok_count += 1

    unlisted = sorted(set(scoped_files(root)) - set(paths))
    for p in unlisted:
        problems.append(f"UNLISTED {p}  (file inside the archival scope is not in the manifest)")

    for msg in problems:
        print(f"  {msg}")
    status = "PASS" if not problems else "FAIL"
    print(f"CHECKSUM VALIDATION: {status} — {ok_count}/{len(entries)} files verified, "
          f"{len(unlisted)} unlisted in scope")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
