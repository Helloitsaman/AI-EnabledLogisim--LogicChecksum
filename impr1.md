# Improvement Proposal 1: Readability, Safety, and Workflow

## Purpose and scope

This document adds feature proposals to the AI-Enabled Logisim Circuit Cleaner plan while Claude continues building the current project. It does not replace the current implementation plan.

The additions build on the existing connectivity model, deterministic layout engine, validation pipeline, preview, Live Assistant, and Project Cleanup modes. Layout-only cleanup remains the default: it improves readability while preserving components, properties, interfaces, and connectivity. Any electrical or structural change requires explicit approval and equivalence checks.

## Priority summary

### Build early

1. Golden-file regression suite.
2. Readability score with metric breakdown.
3. Interactive diff viewer.
4. Read-only design lint.
5. Risk and component-coverage report.
6. Choose-project-file workflow as the reliable primary entry point.

### Add after basic cleanup is reliable

- Move budgets and minimal-diff mode.
- Undo and run history.
- Bus-aware styling.
- Layout templates and style profiles.
- Annotation helpers and documentation export.
- Incremental re-layout.
- Batch and command-line mode.

### Require explicit approval and equivalence checks

- Tunnel-to-wire or wire-to-tunnel suggestions.
- Electrical tunnel label changes.
- Hierarchy extraction suggestions.
- Any other structural transformation.

## Readability score

Show a per-circuit score before and after cleanup. Use the score to rank Live Assistant suggestions and compare layout options. The score describes readability, not correctness.

Initial metrics:

- Wire crossings and intersections.
- Wire bends and total route length.
- Component, label, and text overlap count.
- Density and spacing consistency.
- Label coverage for components, nets, buses, clock, and reset.
- Bus lane consistency and splitter fan-out clarity.
- Component displacement.

Normalize metrics into documented ranges. Show the largest factors affecting the score. A failed hard validation must never be presented as successful because its readability score improved. Store metric breakdowns in the run report and compute before/after scores with identical formulas.

## Interactive diff viewer

Add controls to compare the original and candidate:

- Before/after toggle and side-by-side views.
- Show only changed items.
- Highlight moved components, rerouted wires, label/annotation changes, and subcircuit appearance changes.
- Highlight a selected net through the circuit.
- Accept or reject changes per group.
- Show validation and net-signature status for each circuit/group.
- Zoom, pan, select components, and inspect properties.

Group acceptance is transactional. Rejecting a group restores its original geometry and routing, after which the remaining candidate is revalidated. Changes that may affect tunnels, buses, or connectivity must be reviewed as a complete dependent group.

## Move budget and minimal-diff mode

Let users cap cleanup disruption:

- Minimal diff: fix local overlaps and routing while leaving unrelated components fixed.
- Balanced: allow local groups to move to improve routes and spacing.
- Full layout: allow the selected circuit to be reorganized.
- Maximum displacement in grid units.
- Maximum number or percentage of components that may move.
- Locks for selected components or groups.

Include displacement in the layout objective. If the constraints cannot be met within the budget, return a lower-change candidate or explain the constraint conflict. Never silently exceed the user's budget.

## Undo and run history

Keep local records of candidate runs: source fingerprint, tool version, project version, settings, changed objects, validation report, readability metrics, and output path. Keep the source untouched.

Users can reopen, compare, export, or delete a run. Identical tool version, source, and settings should produce the same output. Make retention configurable. Do not upload run history.

## Risk and component-coverage report

Before cleanup, show a transparent risk/coverage summary for each circuit. It is not a formal probability.

Factors include:

- Fraction of components with known geometry and port handlers.
- Unsupported/custom library components.
- Ambiguous wire crossings or tunnel cases.
- Whether splitter mappings and bus widths were resolved.
- Project version confidence.
- Availability of static equivalence and simulator checks.

Show the factors and affected elements. Hard connectivity ambiguity blocks changes regardless of the summary score. Higher-risk circuits default to report/preview only until the user approves the stated limitations.

## Unsupported-component fallback

Use unknown components as fixed opaque obstacles when their bounds and pin anchors are trustworthy. Preserve their original XML and do not move them. Route around them; leave their connected region fixed when the pins or connectivity are uncertain. If bounds or pins cannot be trusted, freeze the whole affected circuit. Report which element caused the fallback. Never drop or invent component attributes.

## Wire-crossing and tunnel advisor

Suggest converting long or visually confusing routes to tunnels, or replacing unnecessary tunnel pairs with direct wires. These are electrical edits, separate from ordinary layout cleanup.

For every suggestion:

- Show the affected nets and expected readability benefit.
- Check tunnel names against existing names.
- Show the before/after canonical connectivity signature.
- Require approval per suggestion or approved batch.
- Recompute project connectivity after the edit.
- Reject any proposal whose netlist differs.

Rank suggestions by expected crossing/length reduction and readability improvement. Keep the ordinary layout-only pass free of tunnel edits unless the user enables this advisor.

## Bus-aware styling

Treat buses as first-class routed objects:

- Keep lanes parallel and consistently spaced.
- Place splitters near block boundaries when feasible.
- Order fan-outs to match bit order and avoid twisted paths.
- Display bus width and bit order in preview and documentation.
- Preserve every splitter mapping and bus width.
- Route scalar branches from their correct bit positions with consistent visual conventions.

Require bit-level connectivity equivalence after routing.

## Layout templates and style profiles

Offer layout presets that seed, rather than override, existing layout constraints:

- Datapath: left-to-right signal flow.
- FSM: state register, next-state logic, and decode regions.
- Register file: address/control, storage, and read/write paths.
- ALU with mux trees: operation units grouped before selection.
- General logic: inferred source-to-sink layers.

Templates supply preferred grouping, orientation, and anchors. User locks and circuit connectivity remain authoritative. Allow users to save a successful layout as a project or team profile.

Style profiles can configure naming, fonts, spacing, clock/reset placement, active-low notation, and annotation conventions. Save settings locally and make them exportable for classes or teams.

## Subcircuit appearance cleanup

Tidy a subcircuit's symbol/appearance independently of its internal circuit:

- Inputs on the left and outputs on the right by default.
- Configurable placement for clock and reset pins.
- Group pins by function.
- Resize the appearance box for pin labels and spacing.
- Preview the symbol in parent circuits.
- Preserve pin names, widths, and mappings.

Verify subcircuit interface mapping remains identical. Keep these appearance changes separate from electrical edits.

## Annotation helpers

Add section titles, frames around detected groups, bus-width legends, clock/reset markers, and active-low notation. Keep these as visual annotations by default so they do not affect connectivity. Preserve user-authored annotations and let users lock annotation styles so later cleanup passes leave them alone.

## Read-only design lint

Add analysis-only diagnostics; lint findings are never auto-fixed in the first release.

Possible checks:

- Floating or unconnected inputs.
- Unconnected outputs.
- Bus-width or splitter mapping mismatches.
- Multiple drivers on a net.
- Unused subcircuits.
- Duplicate, conflicting, or confusing tunnel names.
- Unused components or likely dead-end logic.

Each finding includes circuit and object location, severity, explanation, and a preview highlight. Separate electrical warnings from visual readability suggestions. Mark ambiguous cases as uncertain instead of asserting an error.

## Hierarchy suggestions

Detect repeated gate patterns, such as similar logic across bits, and suggest extracting a reusable subcircuit. This is a structural change, so it is not part of layout-only mode.

Show the repeated regions, proposed interface pins, and rationale. Generate a separate candidate project, require explicit approval, and compare behavior with available test vectors or equivalence checks. Keep the original unchanged. Add this only after connectivity/equivalence support is mature.

## Documentation export

Allow users to export per-circuit PNG/SVG images and optional PDF reports containing:

- Component inventory and counts.
- Net/bus summary with widths and labels.
- Readability scores and lint results.
- Cleanup settings and validation report.
- Unsupported or ambiguous elements.

Use the same renderer as the preview so exports match the approved candidate. Export locally on user request.

## Incremental re-layout

For the Live Assistant, re-layout only the changed region when possible:

1. Compare saved project versions and identify changed components/nets.
2. Find the affected connected region and nearby obstacles.
3. Hold unaffected components/routes fixed.
4. Expand the region only when constraints cannot be satisfied locally.
5. Report when local cleanup required wider movement.

Always validate the full resulting circuit's connectivity, even when layout computation is incremental.

## Golden-file regression suite

Create this with the first parser/connectivity work, before broad component support. Maintain versioned real-project fixtures covering supported Logisim versions, tunnels, splitters, buses, subcircuits, labels, sequential components, memories, ROM contents, and unsupported/custom components.

For every fixture test:

- Parse/write round trip.
- XML preservation for unmodified data.
- Canonical connectivity extraction.
- Deterministic layout output.
- Net-signature equality after layout-only cleanup.
- Geometry and route validation.
- Reopening in the matching Logisim version where available.

Use golden summaries and geometry where stable. Review intentional changes as code changes. This suite protects against silent file corruption and semantic regressions.

## Plugin-style component handlers

Define an interface for built-in and third-party component handlers. Each handler supplies:

- Component/library identity and supported version range.
- Bounds and orientation transforms.
- Port locations, directions, and widths.
- Attributes that must be preserved.
- Routing obstacles and optional layout hints.
- Validation fixtures.

Register handlers by library and component identity. Unknown handlers use the opaque-block fallback. A handler cannot bypass connectivity checks or write to the source file.

## Local learned preferences

Record accepted/rejected suggestions locally and use them to adjust suggestion ranking or soft layout weights. Keep resulting settings explicit so the engine stays deterministic.

Provide inspect, reset, and export/import controls. Never learn or upload project contents. Hard safety constraints cannot be changed by learned preferences. Report when preferences affected a candidate and allow users to disable them for a run.

## Live Assistant controls and pre-share check

Add snooze, ignore-this-suggestion, ignore-this-circuit, per-rule toggles, frequency controls, and notification severity settings. Let users review ignored items later.

Add a one-click “Ready to submit” report with lint findings, overlaps, label coverage, unsupported elements, and validation status. The report is informational and does not claim functional correctness without tests.

Make “Choose project file” the reliable primary workflow. Active-window detection is a convenience because window titles, themes, and Logisim versions vary. Users can pin a chosen project for monitoring.

## Batch and command-line mode

Expose the same backend as a command-line interface for instructors, CI, and batch processing. Provide operations to inspect projects, run read-only lint, compute readability scores, generate candidates, validate a candidate, export documentation, and process folders with explicit recursion/output controls.

Defaults are non-destructive: never overwrite, never alter source, and report per-file status. Use distinct exit codes for parse failure, unsupported circuit, validation failure, and success. Desktop and command-line workflows must use the same engine, settings, and validation.

## Randomized equivalence checks

When no test bench exists, optionally generate random input vectors for combinational circuits and compare outputs. For sequential circuits, generate reproducible input sequences over many clock cycles with consistent reset states and compare output traces. Record the seed, inputs, cycle count, and mismatches.

Random tests are a secondary bug-finding check, not a proof. A layout-only candidate still requires exact canonical netlist equality. A passing random run never waives failed static equivalence.

## Release placement

### Early

- Golden-file regression suite.
- Readability score and metric explanation.
- Interactive diff viewer with per-group accept/reject.
- Read-only design lint.
- Risk/coverage report and safe unsupported-component fallback.
- Choose-project-file workflow.

### After core cleanup is reliable

- Move budgets and minimal-diff mode.
- Undo/history.
- Bus-aware routing.
- Style profiles, templates, and annotations.
- Documentation export.
- Incremental re-layout.
- Command-line and batch workflows.

### Later, approval-gated

- Tunnel/wire advisor.
- Electrical label edits.
- Hierarchy extraction.
- Local learned preferences.
- Expanded third-party handler ecosystem.

## Updated acceptance criteria

- Golden fixtures pass parse/write and connectivity regression tests.
- Readability metrics are documented and stable before/after.
- Diffs show exact changed objects and support group rejection.
- Move budgets and locks are honored or a clear constraint failure is reported.
- Unknown components are preserved and treated as fixed obstacles only when bounds/pins are trustworthy.
- Bus and splitter routing preserves bit mappings exactly.
- Tunnel suggestions are reviewable and equivalence checked.
- Lint stays read-only.
- Batch/CLI uses the same validators and never overwrites by default.
- History and learned preferences are local, inspectable, and reproducible.
- Exports match the approved preview.

