"""Safe, connectivity-preserving wire cleanup, plus diagnostics.

What this does (and only this), because each step is provably safe:
  1. Drop exact duplicate wire segments.
  2. Merge two collinear wires that meet at a point touched by no other wire
     (a redundant bend / continuation). The merged segment still covers that
     point, so anything attached there stays on the same net.

What this deliberately does NOT do: move components, reroute nets, or edit
tunnels/splitters. Those need exact per-component port geometry and an A*
router; until that exists the rest of each circuit is left byte-identical.
This matches the spec's rule: if a case can't be changed safely, leave it.

Every candidate is checked by connectivity.signature() equality before it is
offered (see validation.py); this module's job is to only ever produce
candidates that pass.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .ir import Circuit, Point, Wire


@dataclass
class CircuitDiagnostics:
    name: str
    duplicate_wires: int = 0
    redundant_bends: int = 0
    overlapping_components: int = 0
    off_grid_points: int = 0
    frozen_reason: str | None = None

    @property
    def cleanable(self) -> bool:
        return self.frozen_reason is None and (self.duplicate_wires or self.redundant_bends)


@dataclass
class CircuitChange:
    name: str
    wires_before: int
    wires_after: int
    new_wires: list[Wire] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    moved_components: int = 0
    new_locs: list | None = None  # Point per component, when moved

    @property
    def changed(self) -> bool:
        return self.wires_before != self.wires_after or self.moved_components > 0


def _dedupe(wires: list[Wire]) -> tuple[list[Wire], int]:
    seen: set[Wire] = set()
    out: list[Wire] = []
    removed = 0
    for w in wires:
        c = w.canonical()
        if c in seen:
            removed += 1
            continue
        seen.add(c)
        out.append(c)
    return out, removed


def _collinear(w1: Wire, w2: Wire) -> bool:
    if w1.horizontal and w2.horizontal and w1.a[1] == w2.a[1]:
        return True
    if w1.vertical and w2.vertical and w1.a[0] == w2.a[0]:
        return True
    return False


def _interior_contains(w: Wire, p: Point) -> bool:
    (x1, y1), (x2, y2) = w.a, w.b
    x, y = p
    if y1 == y2:
        return y == y1 and min(x1, x2) < x < max(x1, x2)
    if x1 == x2:
        return x == x1 and min(y1, y2) < y < max(y1, y2)
    return False


def _merge_bends(wires: list[Wire]) -> tuple[list[Wire], int]:
    """Repeatedly merge collinear pairs meeting at a degree-2, untouched point."""
    wires = list(wires)
    merged = 0
    changed = True
    while changed:
        changed = False
        # endpoint -> indices of wires with an endpoint there
        incidence: dict[Point, list[int]] = {}
        for i, w in enumerate(wires):
            incidence.setdefault(w.a, []).append(i)
            incidence.setdefault(w.b, []).append(i)

        for q, idxs in incidence.items():
            if len(idxs) != 2 or idxs[0] == idxs[1]:
                continue
            i, j = idxs
            w1, w2 = wires[i], wires[j]
            if not _collinear(w1, w2):
                continue
            # q must not sit on the interior of any OTHER wire (hidden junction).
            if any(k not in (i, j) and _interior_contains(wires[k], q) for k in range(len(wires))):
                continue
            far1 = w1.b if w1.a == q else w1.a
            far2 = w2.b if w2.a == q else w2.a
            if far1 == far2:  # fully overlapping; just drop one
                new = Wire(q, far1)
            else:
                new = Wire(far1, far2).canonical()
            wires = [w for k, w in enumerate(wires) if k not in (i, j)]
            wires.append(new)
            merged += 1
            changed = True
            break
    return wires, merged


def diagnose(circuit: Circuit, grid: int = 10) -> CircuitDiagnostics:
    d = CircuitDiagnostics(name=circuit.name, frozen_reason=circuit.frozen_reason)
    if circuit.frozen_reason:
        return d
    _, dup = _dedupe(circuit.wires)
    deduped, _ = _dedupe(circuit.wires)
    _, bends = _merge_bends(deduped)
    d.duplicate_wires = dup
    d.redundant_bends = bends

    locs: dict[Point, int] = {}
    for c in circuit.components:
        locs[c.loc] = locs.get(c.loc, 0) + 1
    d.overlapping_components = sum(n - 1 for n in locs.values() if n > 1)

    pts: set[Point] = set()
    for w in circuit.wires:
        pts.add(w.a)
        pts.add(w.b)
    for c in circuit.components:
        pts.add(c.loc)
    d.off_grid_points = sum(1 for (x, y) in pts if x % grid or y % grid)
    return d


def clean_circuit(circuit: Circuit) -> tuple[list[Wire], CircuitChange]:
    """Return the cleaned wire list and a change record. Components untouched."""
    before = len(circuit.wires)
    if circuit.frozen_reason:
        return list(circuit.wires), CircuitChange(
            circuit.name, before, before, list(circuit.wires),
            notes=[f"frozen: {circuit.frozen_reason}"],
        )
    wires, dup = _dedupe(circuit.wires)
    wires, bends = _merge_bends(wires)
    notes = []
    if dup:
        notes.append(f"removed {dup} duplicate wire(s)")
    if bends:
        notes.append(f"merged {bends} redundant bend(s)")
    return wires, CircuitChange(circuit.name, before, len(wires), wires, notes)
