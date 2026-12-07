"""Backend entry point: typed request/result for the UI/CLI.

Flow per circuit: normalize wires (always, safe) -> optionally lay out and
reroute (only when every component has known geometry) -> gate on exact
bit-level signature equality -> build candidate. No file is written here; the
caller writes the approved candidate via save().

strength:
  "normalize" - safe wire cleanup only (never moves components).
  "layout"    - also place + reroute eligible circuits; others stay normalized.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from . import cleanup, components, connectivity, io, layout, routing, validation
from .ir import Circuit, Wire


@dataclass
class AnalysisResult:
    source_path: str
    source_version: str | None
    default_output: str
    diagnostics: list[cleanup.CircuitDiagnostics]
    changes: list[cleanup.CircuitChange]
    checks: list[validation.Check]
    candidate_bytes: bytes
    changed: bool
    strength: str

    @property
    def savable(self) -> bool:
        return self.changed and validation.all_passed(self.checks)

    @property
    def circuits_changed(self) -> list[str]:
        return [c.name for c in self.changes if c.changed]


def _eligible(circuit: Circuit) -> bool:
    return (
        circuit.frozen_reason is None
        and len(circuit.components) > 0
        and all(components.has_known_geometry(c) for c in circuit.components)
    )


def _tidy(wires: list[Wire]) -> list[Wire]:
    wires, _ = cleanup._dedupe(wires)
    wires, _ = cleanup._merge_bends(wires)
    return wires


def _try_layout(normalized: Circuit) -> tuple[list, list[Wire]] | None:
    """Place + reroute; return (new_locs, wires) iff the signature is preserved."""
    new_locs = layout.place(normalized)
    if new_locs == [c.loc for c in normalized.components]:
        return None  # nothing moved
    clusters = connectivity.wire_clusters(normalized)
    wires = routing.route(normalized, new_locs, clusters)
    if wires is None:
        return None
    wires = _tidy(wires)
    candidate = Circuit(
        name=normalized.name,
        components=[replace(c, loc=loc) for c, loc in zip(normalized.components, new_locs)],
        wires=wires,
    )
    if connectivity.signature(candidate) != connectivity.signature(normalized):
        return None  # safety gate: reject any connectivity change
    return new_locs, wires


def analyze(path: str, strength: str = "normalize") -> AnalysisResult:
    loaded = io.load(path)
    diagnostics = [cleanup.diagnose(c) for c in loaded.project.circuits]

    changes: list[cleanup.CircuitChange] = []
    changed = False
    for circ in loaded.project.circuits:
        new_wires, change = cleanup.clean_circuit(circ)
        normalized = Circuit(name=circ.name, components=circ.components, wires=new_wires)

        if strength == "layout":
            if _eligible(circ):
                moved = _try_layout(normalized)
                if moved is not None:
                    new_locs, routed = moved
                    change.new_locs = new_locs
                    change.moved_components = sum(
                        1 for c, l in zip(circ.components, new_locs) if c.loc != l
                    )
                    change.new_wires = routed
                    change.wires_after = len(routed)
                    change.notes.append(f"laid out {change.moved_components} component(s)")
                else:
                    change.notes.append("layout skipped (no safe improvement found)")
            else:
                change.notes.append("frozen for movement (unknown component geometry)")

        changes.append(change)
        if change.changed:
            changed = True
            io.apply_wires(loaded, circ.name, change.new_wires)
            if change.new_locs is not None:
                loaded.apply_locs(circ.name, change.new_locs)

    candidate_bytes = io.serialize(loaded, changed)
    checks = validation.validate(io.load(path), candidate_bytes) if changed else []

    return AnalysisResult(
        source_path=path,
        source_version=loaded.project.source_version,
        default_output=io.cleaned_path(path),
        diagnostics=diagnostics,
        changes=changes,
        checks=checks,
        candidate_bytes=candidate_bytes,
        changed=changed,
        strength=strength,
    )


def save(result: AnalysisResult, dest: str | None = None, *, overwrite: bool = False) -> str:
    dest = dest or result.default_output
    if dest == result.source_path:
        raise ValueError("refusing to overwrite the source project")
    if not result.savable:
        raise ValueError("candidate did not pass validation; not saving")
    io.atomic_write(result.candidate_bytes, dest, overwrite=overwrite)
    return dest
