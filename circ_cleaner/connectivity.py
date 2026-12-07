"""Canonical connectivity (netlist) extraction and signature.

Correctness-critical. Applies Logisim's wire-junction rule (shared endpoints and
T-junctions connect; a pure crossing does not) and same-label tunnel joining.

The signature is now PORT- and BIT-level: it partitions every
(component-identity, port-index, bit) into nets, using exact port coordinates
from the geometry registry. For a layout-only change (components unchanged, only
positions/wires), equal signatures certify identical connectivity down to the
bit — this is the pass/fail gate before any component is allowed to move.

Splitter/bus bit-threading through a splitter is not resolved yet (the splitter
geometry handler is not calibrated); splitter attributes are part of each
component's identity, so a splitter change is still caught, and any circuit
containing one is frozen for movement.
"""
from __future__ import annotations

from .components import geometry, port_points
from .ir import Circuit, Point, Wire


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[Point, Point] = {}

    def add(self, p: Point) -> None:
        self.parent.setdefault(p, p)

    def find(self, p: Point) -> Point:
        self.add(p)
        root = p
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[p] != root:
            self.parent[p], p = root, self.parent[p]
        return root

    def union(self, a: Point, b: Point) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def _on_segment_interior(p: Point, seg: Wire) -> bool:
    (x1, y1), (x2, y2) = seg.a, seg.b
    x, y = p
    if y1 == y2:
        return y == y1 and min(x1, x2) < x < max(x1, x2)
    if x1 == x2:
        return x == x1 and min(y1, y2) < y < max(y1, y2)
    return False


def build_netlist(circuit: Circuit, *, use_tunnels: bool = True) -> _UnionFind:
    uf = _UnionFind()

    endpoints: set[Point] = set()
    for w in circuit.wires:
        uf.union(w.a, w.b)
        endpoints.add(w.a)
        endpoints.add(w.b)

    port_pts: set[Point] = set()
    for comp in circuit.components:
        for pt, _w, _d in port_points(comp):
            uf.add(pt)
            port_pts.add(pt)

    # T-junctions: any endpoint or port lying on a wire interior joins that wire.
    candidates = endpoints | port_pts
    for w in circuit.wires:
        for p in candidates:
            if _on_segment_interior(p, w):
                uf.union(p, w.a)

    if use_tunnels:
        by_label: dict[str, list[Point]] = {}
        for comp in circuit.components:
            if comp.name == "Tunnel" and comp.label:
                by_label.setdefault(comp.label, []).append(comp.loc)
        for locs in by_label.values():
            for other in locs[1:]:
                uf.union(locs[0], other)

    return uf


def signature(circuit: Circuit) -> frozenset:
    """Bit-level connectivity signature: the multiset of nets, each net being the
    multiset of (identity, port, bit) members on it. Multiset counts are kept so
    that identical components on a net, or two identical nets, cannot be dropped.
    Equal signatures == equivalent connectivity for a layout-only change."""
    from collections import Counter

    uf = build_netlist(circuit, use_tunnels=True)
    nets: dict[Point, Counter] = {}
    for comp in circuit.components:
        ident = comp.identity()
        for idx, (pt, width, _dir) in enumerate(port_points(comp)):
            root = uf.find(pt)
            net = nets.setdefault(root, Counter())
            for bit in range(width):
                net[(ident, idx, bit)] += 1
    net_multiset: Counter = Counter()
    for net in nets.values():
        net_multiset[frozenset(net.items())] += 1
    return frozenset(net_multiset.items())


def wire_clusters(circuit: Circuit) -> list[list[tuple[int, int]]]:
    """Groups of (component_index, port_index) that are joined by WIRES only
    (tunnel-label joins excluded). These are exactly the connections a router
    must recreate after a move; same-label tunnels carry the rest for free."""
    uf = build_netlist(circuit, use_tunnels=False)
    groups: dict[Point, list[tuple[int, int]]] = {}
    for ci, comp in enumerate(circuit.components):
        for pi, (pt, _w, _d) in enumerate(port_points(comp)):
            groups.setdefault(uf.find(pt), []).append((ci, pi))
    return [g for g in groups.values() if len(g) >= 2]
