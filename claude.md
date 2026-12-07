# AI-Enabled Logisim Circuit Cleaner

## Project purpose

Build a local desktop companion for Logisim Evolution that cleans up existing circuits while preserving their logic. The primary value is readable circuit layout: component placement, grouping, wiring, labels, and overlap prevention. Validation protects the cleanup; logic redesign is outside the first release.

Deliver two modes using one shared backend:

1. **Live Assistant** detects when the user is working in Logisim, monitors saved project changes, finds layout problems, and offers contextual improvements.
2. **Project Cleanup** analyzes every circuit and subcircuit in a selected project, previews a cleaned version, and creates a separate file only after the user approves.

Start on Windows, with a platform-independent circuit engine so macOS and Linux support can follow.

## Product principles

- Preserve the circuit's components, properties, subcircuit interfaces, pin-to-net connectivity, bus widths, splitter bit mappings, and tunnel semantics in layout-only mode.
- Move components and reroute wires to improve readability; do not rewrite Boolean logic or replace components.
- Never silently overwrite the original project or write a modified file without approval.
- Keep all project parsing, layout, and verification local. Do not upload circuits, screenshots, netlists, or telemetry.
- Use the saved .circ project as the source of truth. Screen observation identifies context and presents the assistant; it is not used to infer electrical connectivity.
- Preview changes, report checks, preserve an untouched original, and make the result easy to discard.
- Preserve unknown XML content. If a component or connectivity case cannot be understood safely, leave the affected circuit unchanged and explain why.
- Use deterministic algorithms for connectivity and layout. AI can optionally explain issues or suggest names, but must not be trusted to preserve logic.

## User experience

### Live Assistant

- The user opts in to monitoring from the tray app or settings.
- When Logisim becomes active, the assistant identifies its project path when possible and watches for saved changes.
- It debounces file writes, waits for a stable saved file, analyzes it in the background, then presents issues in a side panel or notification.
- It identifies overlaps, crowded placement, inconsistent spacing, confusing or long wire routes, and unclear labels.
- The user previews proposed changes, accepts selected suggestions or a cleanup pass, and can undo/discard the candidate.
- Optional auto-apply is limited to user-selected low-risk visual rules such as alignment and spacing.
- The assistant does not modify an open source file in place. Unsaved Logisim state must be saved before file-based processing. Accepted changes create a new copy or staged candidate.
- If the project path is ambiguous, ask the user to select it. Do not guess from a screenshot.

### Project Cleanup

1. User selects a .circ project.
2. Detect project version and list all circuits and subcircuits.
3. Analyze every circuit; mark each cleanable, unchanged, or blocked with an explanation.
4. User chooses cleanup strength, flow direction, labels, locked regions, and other constraints.
5. Generate an in-memory candidate and structured change list.
6. Run mandatory static validation and optional Logisim simulation checks.
7. Show before/after previews and a summary.
8. Ask the user to approve file creation and show the full output path.
9. Save a separate file atomically. Default to the source folder with a _cleaned suffix; allow the user to choose another path. Never overwrite the source.
10. Optionally open the cleaned copy in Logisim after a separate user action.

## Implementation stack

### Desktop companion

- Python 3.12
- PySide6 for UI, tray, settings, notifications, preview, and suggestion panel.
- watchdog for file monitoring.
- Windows UI Automation for active-window and project context detection where available.
- Platform adapters around window detection and file watching to support macOS/Linux later.

Use a companion window, tray app, persistent suggestion panel, and optional always-on-top preview for the Grammarly-like experience. Do not inject code into Logisim or simulate mouse and keyboard input in the normal workflow. Screen capture can be an optional user-enabled preview aid; it must never be the connectivity source.

### Backend engine

Implement the backend as a pure Python package named circ_cleaner, executed locally in a worker thread/process and called through typed request/result objects. No web server or cloud service is needed.

Use a typed internal representation, explicit Logisim version adapters, lossless XML parsing/writing, deterministic graph layout, grid-based orthogonal routing, and a geometry/spatial-index module for collision checks. Keep netlist extraction and equivalence logic under project control. Use a graph library only where useful; do not delegate correctness to an opaque layout package.

Use Logisim Evolution itself as an independent compatibility check when the user configures a local executable or JAR. Do not assume all Logisim versions expose identical command-line options.

## Architecture

The data path is:

Project discovery → version-aware XML reader → Circuit IR → connectivity/netlist model → diagnostics → grouping and layout → wire routing → validators → XML patch writer → preview or approved cleaned copy.

Suggested modules:

- circ_cleaner.io: project discovery, format detection, lossless XML parse/write, atomic output.
- circ_cleaner.ir: project, circuit, component, port, net, wire, label, geometry, and user-constraint types.
- circ_cleaner.components: versioned component registry, port geometry, bounds, and component-specific layout handlers.
- circ_cleaner.connectivity: grid geometry, junctions, port attachment, tunnels, splitters, buses, widths, and canonical netlist generation.
- circ_cleaner.layout: grouping, layer assignment, placement, spacing, constraints, and objective scoring.
- circ_cleaner.routing: orthogonal wire routing, bus routing, obstacle avoidance, and route cleanup.
- circ_cleaner.labels: safe naming suggestions and visual annotations.
- circ_cleaner.validation: semantic equivalence, XML compatibility, geometry, and optional simulator checks.
- circ_cleaner.diff: structured changes and before/after preview data.
- circ_cleaner.monitor: active-project detection, save debounce, and file change tracking.
- app: PySide6 screens, settings, permissions, notifications, and job orchestration.

## Circuit representation

Parse each project into a project model containing all circuits. The circuit model must retain:

- Source version and original XML nodes/attributes.
- Component stable IDs, library/type, original XML, attributes, location, orientation, and computed bounds.
- Ports with component-relative identity, direction where known, width, and world coordinates.
- Orthogonal wire segments, endpoints, bends, and intersections.
- Splitters with bit-width and bit mapping.
- Tunnels and labels, which affect connectivity.
- Text and visual annotations, stored separately from electrical components.
- Subcircuit references and interface pins.
- Project options, appearance data, ROM contents, and other unmodified content.
- User constraints: locked components, fixed groups/regions, preferred flow direction, excluded circuits.

Unknown XML and attributes must survive a round trip unchanged. Unsupported components are preserved as-is. If their geometry or connectivity cannot be established, freeze the circuit or affected region instead of guessing.

## Connectivity extraction

This is the correctness-critical subsystem. Logisim treats wires, buses, tunnels, splitters, and component endpoints as distinct connectivity cases. Match the targeted Logisim version's semantics; do not treat the canvas as a generic picture.

For each circuit:

1. Resolve components and port geometry with the versioned component registry.
2. Expand wire segments into a grid-aware graph of endpoints, bends, and intersections.
3. Apply Logisim's exact junction rules; visual crossing alone is not sufficient evidence of connection.
4. Attach each component port at its exact connection coordinate.
5. Resolve same-label tunnels using Logisim rules.
6. Apply splitter bit mappings and bus widths.
7. Produce a canonical netlist mapping every component-port identity and bus bit to a canonical net identity.
8. Record ambiguous/unsupported cases as blockers.

The authoritative Logisim source has a dedicated CircuitWires connectivity implementation for wires, tunnels, splitters, and buses. Use that source and fixtures made with Logisim to guide the version adapters. Do not assume a generic XML parser can infer all electrical meaning.

## Layout and routing engine

The initial engine changes presentation and geometry only. It does not optimize logic.

### Grouping and graph analysis

- Preserve existing subcircuit hierarchy as a strong boundary.
- Group by subcircuit, explicit user selection, signal flow, shared connectivity, and existing names.
- Use labels and port names as hints, and make inferred groups editable.
- Detect registers and flip-flops as state boundaries so feedback does not break placement.
- Condense strongly connected graph regions into placement units.
- Respect locked components, fixed regions, pins, existing user-pinned positions, and user flow direction.

### Placement

Use deterministic grid-aligned layered placement:

1. Identify combinational source-to-sink regions.
2. Place state elements and major boundaries as anchors.
3. Assign layers using dependency/longest-path information where possible.
4. Order components within layers using median or barycenter crossing-reduction sweeps.
5. Set spacing from component bounds, port locations, wire lanes, and label extents.
6. Keep splitter groups and bus lanes together.
7. Preserve a region's existing arrangement when it is already readable, unless the user requests a stronger cleanup.
8. Allow component/group locks and rerun around them.

The objective score has hard constraints and soft costs. Hard constraints: no component/text overlap, no unintended net joins, no invalid port movement, no off-grid geometry, no broken splitter mapping. Soft costs: crossings, bends, wire length, congestion, component displacement, inconsistent spacing, excessive canvas area, and broken grouping. Never trade a hard constraint for a better soft score.

### Wire routing

- Route orthogonally on Logisim's grid.
- Treat components, labels, unrelated wires, ports, and protected regions as obstacles.
- Use A* or similar deterministic grid search with costs for length, bends, congestion, and crossings.
- Route buses as bundles and preserve widths and bit mapping.
- Reuse existing junctions only when they belong to the same net.
- Avoid any point that Logisim could interpret as an unintended connection.
- Simplify redundant bends and short collinear segments.
- Recompute the canonical netlist after routing; reject any candidate whose connectivity differs.

### Labels

- Preserve existing component and net labels by default.
- Suggest names from existing pin names, tunnel names, subcircuit names, and signal direction.
- Let the user edit label suggestions in preview.
- Use non-electrical text annotations for new wire/net labels by default.
- A Logisim tunnel label is electrical: adding or renaming one can join nets. Tunnel changes require explicit approval and a passing equivalence check.
- Position labels clear of components, ports, wires, and other labels.

## Mandatory validation

A candidate can be saved as a layout-only cleanup only if all mandatory checks pass:

1. XML is well formed; source version and required project content are retained.
2. Every modified component has a supported geometry/port handler.
3. Component inventory and semantic properties match the source.
4. Canonical component-port-to-net and bus-bit connectivity signatures match exactly.
5. Splitter maps, bus widths, tunnel connections, and subcircuit interface mappings match.
6. No prohibited component, label, or wire collisions remain.
7. No route creates a new junction or disconnects a port.
8. Candidate reopens in the targeted Logisim version when a local executable is configured.

Optional checks include running user-supplied test vectors or test benches against both files, comparing simulation results, and producing a human-readable validation report. Logisim Evolution documents both combinational and sequential test-vector behavior. Exact netlist preservation is the primary proof for a layout-only change; simulation is a useful independent check.

If a mandatory check fails, do not create a completed cleaned file. Present the failure and retain diagnostics/preview for investigation.

## Labels and overlap policy

Overlap checking must use component-specific geometric bounds and include text, labels, ports, wire segments, and protected areas. Use a spatial index to find candidate collisions efficiently, followed by exact geometry checks.

Distinguish two label types:

- Visual annotation: descriptive text placed near a component or net; does not affect connectivity.
- Electrical label/tunnel: participates in connectivity and can join nets.

The first release adds visual annotations automatically. Electrical tunnel edits are explicit opt-in operations and are subjected to netlist equivalence checks.

## Live monitor safety

- Monitoring is opt-in and can be stopped from the tray or settings.
- Detect the active Logisim window and project path where possible.
- Debounce file-change notifications and wait for a stable file before reading.
- Ask the user to choose a project if detection is ambiguous.
- Analyze saved data only; alert when the active project has unsaved changes.
- Suggestions are passive until accepted. Auto-apply is opt-in and restricted to selected low-risk visual rules.
- Never rewrite the source project in place.
- A future live-edit integration requires a documented stable API, version detection, backups, and undo. UI automation is not an acceptable substitute for a safe edit interface.

## Preview, permissions, and output

The preview must provide circuit selection, zoom/pan, before/after toggle or side-by-side comparison, highlighted moved components, rerouted/added wires, label changes, fixed/remaining issues, unsupported elements, and validation status.

Before writing, show the output path, circuits changed, change summary, and check results. Request approval for creating the copy. Use atomic write/rename and do not overwrite an existing destination without separate explicit confirmation. Leave the original byte-for-byte unchanged.

## Delivery phases

### Phase 1: batch cleanup MVP

- Windows UI with file picker.
- One explicitly supported Logisim Evolution format/version.
- Lossless project parse/write.
- Common pins, gates, wires, tunnels, splitters, and subcircuits.
- Canonical connectivity model and signature comparison.
- Basic component bounds, alignment, spacing, orthogonal routing, and overlap detection.
- Preview, report, and user-approved separate output.
- Unsupported circuits remain unchanged with reasons.

### Phase 2: layout quality and labels

- More standard components, including arithmetic, registers, clocks, memories.
- Better bus-aware placement and routing.
- Safe visual component/net annotations.
- User-defined constraints, locked groups, layout strength, and flow direction.
- Optional Logisim executable integration and user test vectors.

### Phase 3: Live Assistant

- Tray app and active-window/project detection.
- Save debounce and background analysis.
- Suggestion panel and preview overlay.
- Opt-in auto-apply for selected safe visual changes.
- Candidate copy/reopen flow and undo/backup support.

### Later

- macOS/Linux monitoring adapters.
- Direct Logisim extension only if a stable supported interface becomes available.
- Optional AI for diagnostic explanations, semantic naming suggestions, and grouping suggestions.
- Reusable style profiles and templates.

## Out of scope for first release

- Replacing gates or changing Boolean expressions.
- Functional optimization or logic minimization.
- Automatically splitting/merging subcircuits.
- Editing unsaved Logisim state through simulated mouse/keyboard input.
- Cloud uploads.
- Guaranteed support for every third-party library.
- Claims of formal verification based solely on AI.

## Acceptance criteria

- A fixture corpus covers supported versions, gates, buses, splitters, tunnels, subcircuits, stateful components, labels, ROM/RAM data, and unknown components.
- Unmodified projects round-trip losslessly.
- Every accepted layout-only candidate has exact canonical connectivity equality.
- Supported geometry has no generated collisions.
- No accidental connections occur at crossings or tunnels.
- Unknown cases are reported and left untouched instead of corrupting output.
- The user approves every cleaned project file creation.
- Source files remain unchanged.
- Identical inputs/settings produce deterministic output.
- Preview and change reports match the actual file changes.
- The application performs no network transmission of project data.

## Risks and mitigations

- **Incomplete component geometry:** versioned registry; freeze unsupported components/regions.
- **Logisim connectivity edge cases:** fixtures from Logisim and comparison with its own connectivity behavior.
- **Valid but unreadable layouts:** human-readable scoring, hierarchy preservation, strength presets, locks.
- **Tunnel labels change logic:** default to text annotations; gate tunnel edits behind approval and equivalence.
- **Version differences:** version adapters, preserve unknown XML, reopen with matching Logisim.
- **Concurrent writes/unsaved changes:** debounce and require stable saved source.
- **Overactive live mode:** default to suggestions; auto-apply only after user opts in.

## Reference material

- Connectivity semantics: https://github.com/logisim-evolution/logisim-evolution/blob/main/src/main/java/com/cburch/logisim/circuit/CircuitWires.java
- XML reader: https://github.com/logisim-evolution/logisim-evolution/blob/main/src/main/java/com/cburch/logisim/file/XmlReader.java
- XML writer: https://github.com/logisim-evolution/logisim-evolution/blob/main/src/main/java/com/cburch/logisim/file/XmlWriter.java
- Test-vector documentation: https://github.com/logisim-evolution/logisim-evolution/blob/main/docs/test_vector.md
- Logisim Evolution: https://github.com/logisim-evolution/logisim-evolution

