"""Gemeinsame Fixtures: das Handbeispiel „Wohin die Wartezeit geht“ (zwei Stationen, vier Aufträge), von Hand gerechnet."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def mini():
    """A = Nachfragezeitpunkte, S = Dauern je Auftrag und Station. Von Hand: Push-Fertigstellungen 3, 6, 7, 9; CONWIP mit Deckel 1 gibt
    bei 0, 3, 7, 11 frei und ist bei 3, 7, 11, 14 fertig."""
    A = np.array([[0.0, 1.0, 2.0, 3.0]])
    S = np.array([[[2.0, 1.0], [1.0, 3.0], [3.0, 1.0], [1.0, 2.0]]])
    return A, S
