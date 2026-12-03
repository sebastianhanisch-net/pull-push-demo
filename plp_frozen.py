"""Eingefrorene Tabellen lesen (erzeugt von tools/plp_make_tabellen.py) und für die Anzeige aufbereiten."""

import json
from functools import lru_cache
from pathlib import Path

ORDNER = Path(__file__).resolve().parent


@lru_cache(maxsize=None)
def _lade(name: str):
    return json.loads((ORDNER / name).read_text(encoding="utf-8"))


def stationen():
    return _lade("plp_tab_stationen.json")


def stoerung():
    return _lade("plp_tab_stoerung.json")



def kanban():
    return _lade("plp_tab_kanban.json")


def stationen_zellen(cv2: float, stufe: int) -> dict:
    """m -> Zelle für eine Streuung und eine Deckelstufe."""
    return {z["m"]: z for z in stationen()["zellen"] if z["cv2"] == cv2 and z["stufe"] == stufe}


def lange_zelle(m: int, N: int, cv2: float, art: str):
    """Zelle der vorgerechneten Tabellen für genau diese Linie und diesen Deckel (art: Störung), sonst None."""
    if art == "keine":
        kandidaten = stationen()["zellen"] + (stoerung()["streuung"] if m == 4 else [])
    else:
        kandidaten = stoerung()["zellen"] if m == 4 else []
    for z in kandidaten:
        if (z["m"], z["N"], z["cv2"], z["stoerung"]) == (m, N, cv2, art):
            return z
    return None


def kanban_punkte(summe: int):
    """Alle Verteilungen mit dieser Kartensumme als Zeilen (k1, k2, k3, k4, durchsatz, bestand)."""
    return [z for z in kanban()["verteilungen"] if sum(z[:4]) == summe]
