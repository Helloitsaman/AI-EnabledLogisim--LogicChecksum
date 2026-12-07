"""Component geometry registry.

Connectivity correctness depends ONLY on exact port world-coordinates. Bounds
are used for overlap/obstacle checks (readability), so an approximate box is
acceptable there, but a port offset must be exact or the component must be
treated as unknown and frozen.

Only components whose single port sits exactly on the anchor (loc) are given a
handler here, because that offset is definitional and needs no calibration.
Gates, splitters, muxes, arithmetic, memory, flip-flops, subcircuits, etc. have
offset/mapped ports whose exact coordinates must be calibrated against real
Logisim Evolution output (see docs/test_vector.md and Pin.java). Until that
calibration exists they return None -> the circuit is frozen for movement.
"""
from __future__ import annotations

from dataclasses import dataclass

from .ir import Component, Point

GRID = 10

# Single port exactly on the anchor; the wiring library's connection point.
_PORT_AT_ANCHOR = {"Pin", "Tunnel", "Constant", "Clock", "Ground", "Power"}


@dataclass(frozen=True)
class PortGeom:
    dx: int
    dy: int
    width: int
    direction: str  # 'in' | 'out' | 'inout' (flow hint only; not correctness)


@dataclass(frozen=True)
class Geom:
    ports: tuple[PortGeom, ...]
    # (left, top, right, bottom) relative to anchor; obstacle/overlap use only.
    bounds: tuple[int, int, int, int]

    def port_points(self, loc: Point) -> list[tuple[Point, int, str]]:
        return [((loc[0] + p.dx, loc[1] + p.dy), p.width, p.direction) for p in self.ports]


def _width(comp: Component) -> int:
    try:
        return max(1, int(comp.attrs.get("width", "1")))
    except ValueError:
        return 1


def geometry(comp: Component) -> Geom | None:
    """Exact geometry, or None when it cannot be established safely."""
    if comp.name in _PORT_AT_ANCHOR:
        w = _width(comp)
        direction = "inout"
        if comp.name == "Pin":
            # An input pin drives the net (source); an output pin consumes it.
            direction = "in" if comp.attrs.get("output") == "true" else "out"
        elif comp.name in ("Constant", "Clock", "Power", "Ground"):
            direction = "out"
        return Geom(
            ports=(PortGeom(0, 0, w, direction),),
            bounds=(0, 0, 0, 0),  # single-cell: these parts are a point on the grid
        )
    return None  # unknown -> caller must freeze the circuit for movement


def port_points(comp: Component) -> list[tuple[Point, int, str]]:
    """Port world-points for connectivity. Falls back to the anchor as a single
    width-1 port when geometry is unknown (used only for the loc-anchor signature
    of frozen circuits; such circuits are never moved)."""
    g = geometry(comp)
    if g is None:
        return [(comp.loc, 1, "inout")]
    return g.port_points(comp.loc)


def has_known_geometry(comp: Component) -> bool:
    return geometry(comp) is not None
