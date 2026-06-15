"""conftest.py — ensures the source package is importable from any Python environment."""
import sys
from pathlib import Path

# Insert src/ into sys.path so neo_mcp is importable (handles stale site-packages installs)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))