"""Lossless .circ read/write and atomic output.

We keep the parsed ElementTree as the source of truth and only ever rewrite
<wire> elements inside a <circuit>. Everything else (libs, options, appearance,
ROM contents, unknown components and attributes) is carried through verbatim.

An unmodified project is written back byte-for-byte by copying the original
bytes, satisfying the lossless round-trip acceptance criterion exactly.
"""
from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from typing import Optional

from .ir import Circuit, Component, Point, Project, Wire, format_point, parse_point

_XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'


class LoadedProject:
    """A Project plus the live ElementTree it was parsed from."""

    def __init__(self, project: Project, tree: ET.ElementTree, raw: bytes):
        self.project = project
        self.tree = tree
        self.raw = raw  # original bytes, for byte-identical no-op output
        # circuit name -> <circuit> element, for targeted wire rewriting
        self._circuit_elems: dict[str, ET.Element] = {}
        # circuit name -> <comp> elements in document order (== components order
        # for circuits with no skipped comps, i.e. every movable circuit)
        self._comp_elems: dict[str, list[ET.Element]] = {}
        for ce in tree.getroot().findall("circuit"):
            name = ce.get("name", "")
            self._circuit_elems[name] = ce
            self._comp_elems[name] = [c for c in ce if c.tag == "comp"]

    def circuit_element(self, name: str) -> ET.Element:
        return self._circuit_elems[name]

    def apply_locs(self, name: str, locs: list[Point]) -> None:
        elems = self._comp_elems[name]
        if len(elems) != len(locs):
            raise ValueError(f"{name}: comp/loc count mismatch ({len(elems)} vs {len(locs)})")
        for el, loc in zip(elems, locs):
            el.set("loc", format_point(loc))


def load_from_bytes(raw: bytes, path: Optional[str] = None) -> LoadedProject:
    tree = ET.ElementTree(ET.fromstring(raw))
    root = tree.getroot()
    if root.tag != "project":
        raise ValueError(f"not a Logisim project (root <{root.tag}>)")
    project = Project(
        source_version=root.get("source"),
        circuits=[_read_circuit(ce) for ce in root.findall("circuit")],
        path=path,
    )
    return LoadedProject(project, tree, raw)


def load(path: str) -> LoadedProject:
    with open(path, "rb") as fh:
        raw = fh.read()
    return load_from_bytes(raw, path)


def _read_circuit(ce: ET.Element) -> Circuit:
    name = ce.get("name", "")
    circ = Circuit(name=name)
    for child in ce:
        if child.tag == "comp":
            loc = child.get("loc")
            if loc is None:
                # A component with no location cannot be reasoned about: freeze.
                circ.frozen_reason = "component without loc"
                continue
            attrs = {
                a.get("name"): a.get("val", "")
                for a in child.findall("a")
                if a.get("name") is not None
            }
            circ.components.append(
                Component(
                    lib=child.get("lib"),
                    name=child.get("name", ""),
                    loc=parse_point(loc),
                    attrs=attrs,  # type: ignore[arg-type]
                )
            )
        elif child.tag == "wire":
            a, b = child.get("from"), child.get("to")
            if a is None or b is None:
                circ.frozen_reason = "wire without endpoints"
                continue
            pa, pb = parse_point(a), parse_point(b)
            if pa == pb:
                continue  # zero-length: dropped on read, harmless
            circ.wires.append(Wire(pa, pb))
    return circ


def apply_wires(loaded: LoadedProject, circuit_name: str, wires: list[Wire]) -> None:
    """Replace every <wire> in the named circuit with the given list, in place,
    preserving element ordering of all non-wire children."""
    ce = loaded.circuit_element(circuit_name)
    children = list(ce)
    # Find index of the first wire to keep insertion position stable.
    first_wire_idx = next((i for i, c in enumerate(children) if c.tag == "wire"), len(children))
    for c in children:
        if c.tag == "wire":
            ce.remove(c)
    for offset, w in enumerate(wires):
        el = ET.Element("wire")
        el.set("from", format_point(w.a))
        el.set("to", format_point(w.b))
        el.tail = "\n    "
        ce.insert(first_wire_idx + offset, el)
    # Make the last child align the closing </circuit> tag.
    kids = list(ce)
    if kids:
        kids[-1].tail = "\n  "


def serialize(loaded: LoadedProject, changed: bool) -> bytes:
    """Bytes for the output file. If nothing changed, return the original bytes
    unchanged (guaranteed lossless). Otherwise serialize the tree."""
    if not changed:
        return loaded.raw
    body = ET.tostring(loaded.tree.getroot(), encoding="unicode")
    return (_XML_DECL + body + "\n").encode("utf-8")


def atomic_write(data: bytes, dest: str, *, overwrite: bool = False) -> None:
    """Write to a temp file in the same directory, then rename into place.
    Refuses to clobber an existing destination unless overwrite is set."""
    if os.path.exists(dest) and not overwrite:
        raise FileExistsError(dest)
    tmp = dest + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, dest)


def cleaned_path(src: str) -> str:
    """Default output path: source folder, _cleaned suffix, never the source."""
    base, ext = os.path.splitext(src)
    return f"{base}_cleaned{ext or '.circ'}"
