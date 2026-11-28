"""Pauti Mitra server. Puts engine/ on sys.path so `import heirs, papers, bhoomi` keep working."""
import sys
from pathlib import Path

_ENGINE = str(Path(__file__).resolve().parents[1] / "engine")
if _ENGINE not in sys.path:
    sys.path.insert(0, _ENGINE)
