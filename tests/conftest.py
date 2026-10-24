"""Expose the existing observation/scripts package when testing from the root."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "observation"))
