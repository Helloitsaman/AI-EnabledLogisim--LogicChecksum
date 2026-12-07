"""Orthogonal wire routing on Logisim's grid after a move.

Recreates exactly the wire-only clusters from the original circuit (same-label
tunnels carry the rest for free). Each cluster's ports are connected with
axis-aligned L-shaped routes that avoid other components' bounds and the wires
of already-routed clusters, so no route creates an unintended junction with a
different net. The final candidate is accepted only if the bit-level signature
matches (engine.py); a route that cannot be found simply fails and the circuit
is left unmoved.

Shortcut: L-routes (at most one bend) with an obstacle check, not full A* with
congestion/crossing cost. Upgrade to A* when gate geometry is calibrated and
denser circuits become movable.
"""
from __future__ import annotations

from .components import GRID, geometry
from .ir import Circuit, Point, Wire


def _box_cells(loc: Point, geom) -> set[Point]:
    l, t, r, b = geom.bounds
    cells = set()
    for x in range(loc[0] + l, loc[0] + r + 1, GRID):
        for y in range(loc[1] + t, loc[1] + b + 1, GRID):
            cells.add((x, y))
    return cells


def _segment_cells(a: Point, b: Point) -> list[Point]:
    (x1, y1), (x2, y2) = a, b
    cells = []
    if y1 == y2:
        step = GRID if x2 >= x1 else -GRID
        for x in range(x1, x2 + step, step):
            cells.append((x, y1))
    elif x1 == x2:
        step = GRID if y2 >= y1 else -GRID
        for y in range(y1, y2 + step, step):
            cells.append((x1, y))
    else:
        raise ValueError("non-orthogonal segment")
    return cells


def _l_paths(a: Point, b: Point) -> list[list[Point]]:
    """Two candidate L-routes between a and b (corner at each elbow)."""
    if a[0] == b[0] or a[1] == b[1]:
        return [[a, b]]
    return [[a, (b[0], a[1]), b], [a, (a[0], b[1]), b]]


def _path_clear(path: list[Point], blocked: set[Point], allow: set[Point]) -> bool:
    for i in range(len(path) - 1):
        for cell in _segment_cells(path[i], path[i + 1]):
            if cell in blocked and cell not in allow:
                return False
    return True


def _path_wires(path: list[Point]) -> list[Wire]:
    return [Wire(path[i], path[i + 1]) for i in range(len(path) - 1) if path[i] != path[i + 1]]


def route(circuit: Circuit, new_locs: list[Point], clusters: list[list[tuple[int, int]]]) -> list[Wire] | None:
    """Return recomputed wires, or None if any cluster cannot be routed cleanly."""
    # Static obstacles: every component's bounding box.
    static: set[Point] = set()
    for ci, comp in enumerate(circuit.components):
        g = geometry(comp)
        if g is not None:
            static |= _box_cells(new_locs[ci], g)

    def port_world(ci: int, pi: int) -> Point:
        g = geometry(circuit.components[ci])
        assert g is not None
        return g.port_points(new_locs[ci])[pi][0]

    routed: set[Point] = set()
    wires: list[Wire] = []
    for cluster in clusters:
        points = [port_world(ci, pi) for ci, pi in cluster]
        # Ports of this cluster are legal endpoints even though they sit in a box.
        allow = set(points)
        connected = [points[0]]
        pending = points[1:]
        while pending:
            # connect the nearest pending point to the current tree
            best = None
            for p in pending:
                for anchor in connected:
                    for path in _l_paths(anchor, p):
                        if _path_clear(path, static | routed, allow):
                            d = abs(anchor[0] - p[0]) + abs(anchor[1] - p[1])
                            if best is None or d < best[0]:
                                best = (d, p, path)
            if best is None:
                return None  # cannot route -> reject candidate, leave circuit unmoved
            _d, p, path = best
            for seg in _path_wires(path):
                for cell in _segment_cells(seg.a, seg.b):
                    routed.add(cell)
                wires.append(seg)
            connected.append(p)
            pending.remove(p)
    return wires
