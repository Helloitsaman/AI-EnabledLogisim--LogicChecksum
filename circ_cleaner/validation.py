"""Mandatory validation. A candidate is savable only if every check passes.

The proof for a layout-only change is exact canonical connectivity equality
plus an identical component inventory. We re-parse the candidate bytes from
scratch (not from in-memory state) so the check sees exactly what would land
on disk.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from . import connectivity, io
from .ir import Project


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def _inventory(project: Project) -> Counter:
    return Counter(
        c.identity() for circ in project.circuits for c in circ.components
    )


def validate(original: io.LoadedProject, candidate_bytes: bytes) -> list[Check]:
    checks: list[Check] = []

    # 1. Well-formed XML, version and circuits retained.
    try:
        candidate = io.load_from_bytes(candidate_bytes)
    except Exception as exc:  # noqa: BLE001 - surface any parse failure
        return [Check("xml_well_formed", False, str(exc))]
    checks.append(Check("xml_well_formed", True))

    orig, cand = original.project, candidate.project
    checks.append(Check(
        "source_version_retained",
        orig.source_version == cand.source_version,
        f"{orig.source_version} -> {cand.source_version}",
    ))
    orig_names = [c.name for c in orig.circuits]
    cand_names = [c.name for c in cand.circuits]
    checks.append(Check(
        "circuits_retained",
        orig_names == cand_names,
        f"{orig_names} vs {cand_names}",
    ))

    # 2. Component inventory (type + attributes + loc) unchanged.
    oi, ci = _inventory(orig), _inventory(cand)
    checks.append(Check(
        "component_inventory_match",
        oi == ci,
        "" if oi == ci else f"delta={ (oi - ci) + (ci - oi) }",
    ))

    # 3/4/5. Canonical connectivity signature identical per circuit.
    if orig_names == cand_names:
        for oc, cc in zip(orig.circuits, cand.circuits):
            so, sc = connectivity.signature(oc), connectivity.signature(cc)
            checks.append(Check(
                f"connectivity[{oc.name}]",
                so == sc,
                "" if so == sc else "net partition changed",
            ))

    # 6. Hard constraint: no two components share an anchor (gross overlap).
    for cc in cand.circuits:
        locs = [c.loc for c in cc.components]
        dup = len(locs) != len(set(locs))
        if dup:
            checks.append(Check(f"no_overlap[{cc.name}]", False, "components share a loc"))
    if not any(c.name.startswith("no_overlap[") for c in checks):
        checks.append(Check("no_overlap", True))
    return checks


def all_passed(checks: list[Check]) -> bool:
    return all(c.passed for c in checks)
