import sys
from pathlib import Path


def resource_path(relative_path: str) -> str:
    """
    Vrátí absolutní cestu k souboru přibalenému k aplikaci (ikona, version.txt).
    Funguje při spuštění přes Python (z libovolné složky)
    i po zabalení přes PyInstaller.
    """
    if hasattr(sys, "_MEIPASS"):
        base_path = Path(sys._MEIPASS)
    else:
        base_path = Path(__file__).resolve().parent.parent

    return str(base_path / relative_path)
