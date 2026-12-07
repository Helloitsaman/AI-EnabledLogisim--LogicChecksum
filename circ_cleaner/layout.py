"""Layout graph and deterministic grid-aligned layered placement.

Only runs on circuits where every component has known geometry (see
components.has_known_geometry); callers enforce that. Produces new anchor
locations; wiring is recomputed afterwards by routing.py and the whole candidate
is rejected unless the bit-level signature is unchanged.

The algorithm is intentionally simple (longest-path layering by signal flow,
stable ordering by original position to minimise displacement). Crossing
reduction by barycenter sweeps and a move-budget are left for later; the safety
gate does not depend on layout quality.
"""
from __future__ import annotations

from .components import GRID, port_points
from .connectivity import build_netlist
from .ir import Circuit, Point

COL_SPACING = 90   # grid-aligned horizontal gap between layers
ROW_SPACING = 60   # grid-aligned vertical gap within a layer
ORIGIN = (50, 50)


def _snap(v: int) -> int:
    return round(v / GRID) * GRID


def place(circuit: Circuit) -> list[Point]:
    """Return a new loc per component, in circuit.components order."""
    n = len(circuit.components)
    uf = build_netlist(circuit, use_tunnels=True)

    # net root -> producers (out ports) and consumers (in ports)
    producers: dict[Point, list[int]] = {}
    consumers: dict[Point, list[int]] = {}
    for ci, comp in enumerate(circuit.components):
        for pt, _w, direction in port_points(comp):
            root = uf.find(pt)
            if direction == "out":
                producers.setdefault(root, []).append(ci)
            elif direction == "in":
                consumers.setdefault(root, []).append(ci)

    # Flow edges producer -> consumer sharing a net.
    edges: list[tuple[int, int]] = []
    for root, outs in producers.items():
        for u in outs:
            for v in consumers.get(root, []):
                if u != v:
                    edges.append((u, v))

    # Longest-path layering (bounded iterations handle any cycles gracefully).
    layer = [0] * n
    for _ in range(n):
        changed = False
        for u, v in edges:
            if layer[v] < layer[u] + 1:
                layer[v] = layer[u] + 1
                changed = True
        if not changed:
            break

    # Group by layer, order within a layer by original position (least movement).
    by_layer: dict[int, list[int]] = {}
    for ci in range(n):
        by_layer.setdefault(layer[ci], []).append(ci)

    new_locs: list[Point] = [circuit.components[ci].loc for ci in range(n)]
    for lyr, members in by_layer.items():
        members.sort(key=lambda ci: (circuit.components[ci].loc[1], circuit.components[ci].loc[0]))
        x = _snap(ORIGIN[0] + lyr * COL_SPACING)
        for row, ci in enumerate(members):
            y = _snap(ORIGIN[1] + row * ROW_SPACING)
            new_locs[ci] = (x, y)
    return new_locs
