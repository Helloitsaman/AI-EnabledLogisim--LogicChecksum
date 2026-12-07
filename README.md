# Logisim Circuit Cleaner

Local, deterministic cleanup for Logisim Evolution `.circ` projects. It improves
layout **without changing the circuit's logic**, keeps the original untouched,
and only writes a separate `_cleaned` copy after you approve it.

Everything runs locally. No network, no uploads.

## Run

No dependencies needed for the engine or CLI (pure Python ≥ 3.10):

```sh
python -m circ_cleaner.cli path/to/project.circ                    # normalize wires
python -m circ_cleaner.cli path/to/project.circ --strength layout  # also move+reroute
python -m circ_cleaner.cli path/to/project.circ --out other.circ --yes
```

GUI (optional):

```sh
pip install PySide6
python -m app.main
```

Tests:

```sh
python tests/test_cleaner.py        # or: pytest
```

## What it does today

- **Lossless parse/write.** Unmodified projects round-trip byte-for-byte.
  Unknown components, libs, options, appearance and ROM data are preserved.
- **Canonical, bit-level connectivity signature** with Logisim's junction rule:
  shared endpoints and T-junctions connect; a pure crossing does **not**;
  same-label tunnels form one net. The signature partitions every
  `(component, port, bit)` into nets (multiset-exact), and is the pass/fail gate
  for any change.
- **Safe wire normalization** (`--strength normalize`, always on): drops
  duplicate wires and merges collinear wires meeting at a point touched by no
  other wire. Provably connectivity-preserving; components are never moved.
- **Layout mover** (`--strength layout`): grid-aligned layered placement +
  orthogonal rerouting, then it **rebuilds the signature and rejects the
  candidate unless connectivity is byte-identical.** So it can improve layout
  but can never corrupt a circuit — worst case it declines to move.
- **Mandatory validation** before anything is savable: well-formed XML, version
  and circuits retained, identical component inventory, exact connectivity
  signature per circuit, and no component overlap.
- **Safe output:** atomic write to a separate file, never the source, never
  silently overwriting an existing destination.

## The honest boundary: what moves and what freezes

The mover only touches a circuit where **every** component has an exact,
calibration-free port position — currently the single-port wiring parts whose
port sits on the anchor: `Pin, Tunnel, Constant, Clock, Ground, Power`
(`circ_cleaner/components.py`). Any circuit containing a gate, splitter, mux,
register, memory, arithmetic block or subcircuit is **frozen for movement** and
only gets the safe wire normalization.

Why: moving a component relocates its ports, so the port offsets must be exact.
For gates/splitters those offsets depend on size, orientation and attributes and
**must be calibrated against real Logisim Evolution output** — a wrong-but-
consistent guess would pass the signature gate while being wrong in Logisim. The
project's rule is to freeze rather than guess, so gate/splitter geometry handlers
are left unimplemented until real fixtures exist to calibrate and test them. The
registry, layout graph, router and safety gate are all in place; adding a
handler per component type is what unlocks movement for it.

**To unlock gates/splitters:** add real Logisim-exported fixtures to
`tests/fixtures/`, then implement their handlers in `components.geometry()`
(bounds + exact port offsets per orientation/width, splitter bit-to-end
mapping), with a round-trip test that reopens the cleaned file in Logisim.

Not built yet: the live tray monitor, Logisim executable re-open check, A\*
congestion-aware routing (current router uses obstacle-checked L-routes), move
budgets, and the visual before/after preview.

## Layout

```
circ_cleaner/
  ir.py            typed circuit model
  io.py            lossless .circ read/write, comp-loc patch, atomic output
  components.py    geometry registry (exact port offsets; None => freeze)
  connectivity.py  union-find netlist + bit-level signature (junction rule)
  cleanup.py       diagnostics + safe wire-normalization transforms
  layout.py        layout graph + grid-aligned layered placement
  routing.py       orthogonal rerouting (obstacle-checked L-routes)
  validation.py    mandatory checks (inventory + signature + overlap)
  engine.py        analyze(strength) / save() request-result entry points
  cli.py           headless analyze + approve + write
app/main.py        minimal PySide6 approval UI over the engine
tests/             self-checking tests + fixtures
```
