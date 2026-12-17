import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
FIX = Path(__file__).resolve().parent / "fixtures"


def poly(pts):
    """2D の点列から build123d の面を作る（距離と面積をはかるため）。"""
    from build123d import Face, Wire
    return Face(Wire.make_polygon([(x, y, 0) for x, y in pts], close=True))
