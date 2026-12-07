"""Headless cleanup: analyze a .circ, show the report, write on approval.

    python -m circ_cleaner.cli path/to/project.circ [--out other.circ] [--yes]

Never overwrites the source. Writes a separate _cleaned copy by default.
"""
from __future__ import annotations

import argparse
import sys

from . import engine


def _print_report(r: engine.AnalysisResult) -> None:
    print(f"Project: {r.source_path}  (Logisim source {r.source_version})")
    print("-" * 60)
    for d in r.diagnostics:
        if d.frozen_reason:
            print(f"  {d.name}: FROZEN ({d.frozen_reason})")
            continue
        print(
            f"  {d.name}: dup_wires={d.duplicate_wires} "
            f"redundant_bends={d.redundant_bends} "
            f"overlaps={d.overlapping_components} off_grid={d.off_grid_points}"
        )
    print("-" * 60)
    if not r.changed:
        print("No safe changes found. Source would round-trip unchanged.")
        return
    print(f"Circuits changed: {', '.join(r.circuits_changed)}")
    for c in r.changes:
        if c.changed:
            moved = f", moved {c.moved_components} comp(s)" if c.moved_components else ""
            print(f"  {c.name}: {c.wires_before} -> {c.wires_after} wires{moved}  ({'; '.join(c.notes)})")
    print("Validation:")
    for chk in r.checks:
        mark = "PASS" if chk.passed else "FAIL"
        print(f"  [{mark}] {chk.name}" + (f" - {chk.detail}" if chk.detail else ""))
    print(f"Candidate is {'SAVABLE' if r.savable else 'NOT savable'}.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="circ_cleaner", description=__doc__)
    ap.add_argument("project", help="path to a .circ project")
    ap.add_argument("--out", help="output path (default: <name>_cleaned.circ)")
    ap.add_argument("--yes", action="store_true", help="write without prompting")
    ap.add_argument(
        "--strength", choices=["normalize", "layout"], default="normalize",
        help="normalize = safe wire cleanup only; layout = also move + reroute "
             "circuits whose components all have known geometry",
    )
    args = ap.parse_args(argv)

    try:
        result = engine.analyze(args.project, strength=args.strength)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 2

    _print_report(result)
    if not result.savable:
        return 0

    dest = args.out or result.default_output
    if not args.yes:
        reply = input(f"\nWrite cleaned copy to {dest}? [y/N] ").strip().lower()
        if reply not in ("y", "yes"):
            print("Discarded. Source unchanged.")
            return 0
    try:
        written = engine.save(result, dest)
    except FileExistsError:
        print(f"error: {dest} already exists (not overwriting)", file=sys.stderr)
        return 3
    print(f"Wrote {written}. Source left unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
