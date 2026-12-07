"""Minimal PySide6 Project Cleanup screen over the circ_cleaner engine.

This is the approval surface required by the spec: pick a .circ, see the
diagnostics / change summary / validation report, and only on an explicit
button press write a SEPARATE _cleaned copy. It never touches the source.

The engine (circ_cleaner) has zero GUI dependencies and is fully usable and
tested from circ_cleaner.cli without PySide6. Install PySide6 to use this UI:

    pip install PySide6
    python -m app.main
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from PySide6 import QtWidgets
except ImportError:  # pragma: no cover - GUI optional
    sys.exit("PySide6 is not installed. Run: pip install PySide6")

from circ_cleaner import engine  # noqa: E402


class Window(QtWidgets.QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Logisim Circuit Cleaner — Project Cleanup")
        self.result: engine.AnalysisResult | None = None

        pick = QtWidgets.QPushButton("Open .circ project…")
        pick.clicked.connect(self._open)
        self.save_btn = QtWidgets.QPushButton("Approve & write cleaned copy")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save)
        self.report = QtWidgets.QPlainTextEdit(readOnly=True)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(pick)
        layout.addWidget(self.report, 1)
        layout.addWidget(self.save_btn)
        self.resize(640, 480)

    def _open(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Open Logisim project", "", "Logisim (*.circ)"
        )
        if not path:
            return
        try:
            self.result = engine.analyze(path)
        except Exception as exc:  # noqa: BLE001
            self.report.setPlainText(f"Error: {exc}")
            self.save_btn.setEnabled(False)
            return
        self.report.setPlainText(self._format(self.result))
        self.save_btn.setEnabled(self.result.savable)

    def _save(self) -> None:
        assert self.result
        dest, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Write cleaned copy", self.result.default_output, "Logisim (*.circ)"
        )
        if not dest:
            return
        try:
            written = engine.save(self.result, dest, overwrite=True)
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.critical(self, "Write failed", str(exc))
            return
        QtWidgets.QMessageBox.information(
            self, "Done", f"Wrote:\n{written}\n\nSource left unchanged."
        )

    @staticmethod
    def _format(r: engine.AnalysisResult) -> str:
        lines = [f"Project: {r.source_path}", f"Logisim source: {r.source_version}", ""]
        for d in r.diagnostics:
            if d.frozen_reason:
                lines.append(f"  {d.name}: FROZEN ({d.frozen_reason})")
            else:
                lines.append(
                    f"  {d.name}: dup_wires={d.duplicate_wires} "
                    f"redundant_bends={d.redundant_bends} "
                    f"overlaps={d.overlapping_components} off_grid={d.off_grid_points}"
                )
        lines.append("")
        if not r.changed:
            lines.append("No safe changes found. Source would round-trip unchanged.")
            return "\n".join(lines)
        lines.append(f"Circuits changed: {', '.join(r.circuits_changed)}")
        for c in r.changes:
            if c.changed:
                lines.append(f"  {c.name}: {c.wires_before} -> {c.wires_after} wires "
                             f"({'; '.join(c.notes)})")
        lines.append("")
        lines.append("Validation:")
        for chk in r.checks:
            lines.append(f"  [{'PASS' if chk.passed else 'FAIL'}] {chk.name}"
                         + (f" - {chk.detail}" if chk.detail else ""))
        lines.append("")
        lines.append(f"Default output: {r.default_output}")
        lines.append("SAVABLE" if r.savable else "NOT savable (nothing written)")
        return "\n".join(lines)


def main() -> None:
    app = QtWidgets.QApplication(sys.argv)
    win = Window()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
