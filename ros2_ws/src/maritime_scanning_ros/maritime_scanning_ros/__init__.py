"""ROS 2 Humble integration package for maritime_scanning."""

from pathlib import Path
import sys


def ensure_analytical_sim_on_path() -> Path:
    """Ensure the repository root containing analytical_sim/ is importable."""
    pkg_dir = Path(__file__).resolve().parent
    # Traverse upward to locate analytical_sim/
    for candidate in [pkg_dir, *pkg_dir.parents]:
        if (candidate / "analytical_sim").is_dir():
            s = str(candidate)
            if s not in sys.path:
                sys.path.insert(0, s)
            return candidate
    return pkg_dir
