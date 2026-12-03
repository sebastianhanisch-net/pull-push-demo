"""Exakte Rechnungen an Handwerten: sechs Zustände, Engpass, Verhältnis (m − 1)/m."""

from fractions import Fraction

import numpy as np
import pytest

import plp_exakt as X


def test_drei_stationen_zwei_auftraege():
    # sechs gleich wahrscheinliche Zustände, Station 3 arbeitet in dreien: Durchsatz 1/2
    TH, Q = X.mva([1, 1, 1], 2)
    assert TH[2] == pytest.approx(0.5)
    assert Q[2].sum() == pytest.approx(2)
    assert X.push_poisson_bestand([1, 1, 1], 0.5) == pytest.approx(3.0)
    assert 2 / 3 == pytest.approx(X.verhaeltnis_poisson(3))


def test_engpass_zwei_stationen():
    # Raten 1 und 1/2, N = 2: Gewichte 1 : 2 : 4, Durchsatz 3/7; Push 3/4 + 6 = 27/4
    TH, _ = X.mva([1, 2], 2)
    assert TH[2] == pytest.approx(float(Fraction(3, 7)))
    assert X.push_poisson_bestand([1, 2], float(TH[2])) == pytest.approx(27 / 4)
    assert 2 / X.push_poisson_bestand([1, 2], float(TH[2])) == pytest.approx(8 / 27)


def test_formel_gegen_mva_und_umkehrung():
    for m in range(2, 9):
        for N in (1, 2, 5, 3 * (m - 1), 19 * (m - 1)):
            TH, _ = X.mva(np.ones(m), N)
            th = X.th_ausgeglichen(N, m)
            assert TH[N] == pytest.approx(th, rel=1e-12)
            assert X.conwip_bei_durchsatz(th, m) == pytest.approx(N)
            assert N / X.push_poisson_bestand(np.ones(m), th) == pytest.approx(X.verhaeltnis_poisson(m))


def test_kapazitaetsanteile():
    assert [X.deckel_fuer_anteil(a, 4) for a in (0.75, 0.9, 0.95)] == [9, 27, 57]
    assert X.th_ausgeglichen(19 * 7, 8) == pytest.approx(0.95)


def test_push_ueber_der_kapazitaet_ist_unendlich():
    assert X.push_poisson_bestand([1, 1], 1.0) == float("inf")
