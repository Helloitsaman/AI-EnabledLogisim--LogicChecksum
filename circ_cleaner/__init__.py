"""circ_cleaner: local, deterministic Logisim circuit cleanup engine.

Layout-only cleanup that preserves connectivity exactly. See engine.analyze /
engine.save for the request/result entry points.
"""
from .engine import AnalysisResult, analyze, save

__all__ = ["analyze", "save", "AnalysisResult"]
__version__ = "0.1.0"
