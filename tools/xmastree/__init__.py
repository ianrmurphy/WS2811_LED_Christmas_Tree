"""Tools for a 3D-mapped WS2811 Christmas tree."""
from .geometry import Tree, synthetic_tree
from .effects import EFFECTS, by_name

__all__ = ["Tree", "synthetic_tree", "EFFECTS", "by_name"]
