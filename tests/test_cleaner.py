"""Self-checking tests for the safe cleanup engine.

Runnable either with pytest, or directly:  python tests/test_cleaner.py
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from circ_cleaner import connectivity, engine, io  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
MESSY = os.path.join(FIX, "messy.circ")
CLEAN = os.path.join(FIX, "clean.circ")
MOVABLE = os.path.join(FIX, "movable.circ")


def test_unmodified_roundtrips_byte_identical():
    loaded = io.load(CLEAN)
    assert io.serialize(loaded, changed=False) == loaded.raw
    assert engine.analyze(CLEAN).changed is False


def test_crossing_is_not_a_connection():
    # Pin net and the crossing vertical wire must be separate nets.
    circ = io.load(MESSY).project.circuits[0]
    uf = connectivity.build_netlist(circ)
    assert uf.find((100, 100)) == uf.find((300, 100))      # pin -- gate joined
    assert uf.find((100, 100)) != uf.find((250, 50))       # crossing NOT joined


def test_tunnels_same_label_are_one_net():
    circ = io.load(MESSY).project.circuits[0]
    uf = connectivity.build_netlist(circ)
    assert uf.find((400, 100)) == uf.find((400, 300))


def test_cleanup_reduces_wires_and_preserves_connectivity():
    r = engine.analyze(MESSY)
    assert r.changed is True
    main = next(c for c in r.changes if c.name == "main")
    assert main.wires_before == 5 and main.wires_after == 2  # dup + bends removed
    assert r.savable is True
    assert all(c.passed for c in r.checks), [c for c in r.checks if not c.passed]


def test_save_never_overwrites_source_and_leaves_it_unchanged():
    before = open(MESSY, "rb").read()
    r = engine.analyze(MESSY)
    with tempfile.TemporaryDirectory() as d:
        dest = os.path.join(d, "out.circ")
        written = engine.save(r, dest)
        assert written == dest and os.path.exists(dest)
        # Source byte-for-byte unchanged.
        assert open(MESSY, "rb").read() == before
        # Refuse to overwrite an existing destination.
        try:
            engine.save(r, dest)
            assert False, "should have refused to overwrite"
        except FileExistsError:
            pass
    # Refuse to write onto the source path.
    try:
        engine.save(r, MESSY)
        assert False, "should refuse to write onto source"
    except ValueError:
        pass


def test_layout_moves_components_and_preserves_connectivity():
    before = open(MOVABLE, "rb").read()
    r = engine.analyze(MOVABLE, strength="layout")
    main = next(c for c in r.changes if c.name == "main")
    assert main.moved_components > 0, "expected components to move"
    assert r.savable is True
    assert all(c.passed for c in r.checks), [c for c in r.checks if not c.passed]
    # Source untouched.
    assert open(MOVABLE, "rb").read() == before


def test_layout_freezes_circuit_with_unknown_geometry():
    # messy.circ contains an AND Gate -> no known geometry -> never moved,
    # but the safe wire normalizer still runs.
    r = engine.analyze(MESSY, strength="layout")
    main = next(c for c in r.changes if c.name == "main")
    assert main.moved_components == 0
    assert any("frozen for movement" in n for n in main.notes)
    assert main.wires_after == 2 and r.savable is True


def _run_all():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} checks passed.")


if __name__ == "__main__":
    _run_all()
