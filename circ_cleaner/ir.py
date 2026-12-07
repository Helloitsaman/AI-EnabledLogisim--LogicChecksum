"""Typed internal representation for Logisim projects.

Only the fields the safe cleanup needs are modelled. Everything else in the
.circ file survives untouched because we keep the original ElementTree and only
ever replace <wire> elements (see io.py / cleanup.py). Unknown components are
preserved as-is and never interpreted.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

Point = tuple[int, int]

_LOC_RE = re.compile(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)")


def parse_point(text: str) -> Point:
    m = _LOC_RE.fullmatch(text.strip())
    if not m:
        raise ValueError(f"not a Logisim point: {text!r}")
    return int(m.group(1)), int(m.group(2))


def format_point(p: Point) -> str:
    return f"({p[0]},{p[1]})"


@dataclass(frozen=True)
class Wire:
    a: Point
    b: Point

    def __post_init__(self) -> None:
        if self.a == self.b:
            raise ValueError("zero-length wire")

    @property
    def horizontal(self) -> bool:
        return self.a[1] == self.b[1]

    @property
    def vertical(self) -> bool:
        return self.a[0] == self.b[0]

    def canonical(self) -> "Wire":
        """Endpoint order and direction do not matter electrically."""
        return self if self.a <= self.b else Wire(self.b, self.a)


@dataclass
class Component:
    lib: Optional[str]
    name: str
    loc: Point
    attrs: dict[str, str] = field(default_factory=dict)

    @property
    def label(self) -> Optional[str]:
        return self.attrs.get("label")

    def identity(self) -> tuple:
        """Position-independent identity: library, type and attributes (which
        include the label). loc is excluded so a component can be moved; the
        net partition in the signature carries connectivity, and the inventory
        check carries per-type counts. Two components with equal identity are
        electrically interchangeable, so a swap between them is a no-op."""
        return (self.lib, self.name, tuple(sorted(self.attrs.items())))


@dataclass
class Circuit:
    name: str
    components: list[Component] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    # Reasons the circuit (or part of it) was left untouched.
    frozen_reason: Optional[str] = None


@dataclass
class Project:
    source_version: Optional[str]
    circuits: list[Circuit] = field(default_factory=list)
    path: Optional[str] = None
