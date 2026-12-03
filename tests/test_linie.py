"""Einheiten der Linie: Rekursionen, Messfenster, Prüfer, an Handbeispielen."""

import numpy as np
import pytest

import plp_evaluation as E
import plp_linie as L
import plp_zufall as Z


def test_push_handbeispiel(mini):
    A, S = mini
    D = L.push(A, S)
    assert D[0, :, 0].tolist() == [2, 3, 6, 7]
    assert D[0, :, 1].tolist() == [3, 6, 7, 9]


def test_conwip_deckel_eins_handbeispiel(mini):
    A, S = mini
    R, D = L.conwip(A, S, 1)
    assert R[0].tolist() == [0, 3, 7, 11]
    assert D[0, :, 0].tolist() == [2, 4, 10, 12]
    assert D[0, :, 1].tolist() == [3, 7, 11, 14]
    # Summe der Auftragszeiten: Push 19, CONWIP in der Linie 14, insgesamt 29
    assert float((L.push(A, S)[0, :, -1] - A[0]).sum()) == 19
    assert float((D[0, :, -1] - R[0]).sum()) == 14
    assert float((D[0, :, -1] - A[0]).sum()) == 29


def test_block_und_schleife_rechnen_dasselbe():
    rng = np.random.default_rng(1)
    S = rng.exponential(size=(3, 57, 3))
    A = np.cumsum(rng.exponential(size=(3, 57)), axis=1) * 0.7
    for N in (L.BLOCK_AB, L.BLOCK_AB + 3, 60):
        R, D = L.conwip(A, S, N)
        alt, L.BLOCK_AB = L.BLOCK_AB, 10**9
        try:
            R2, D2 = L.conwip(A, S, N)
        finally:
            L.BLOCK_AB = alt
        np.testing.assert_allclose(R, R2, rtol=0, atol=1e-9)
        np.testing.assert_allclose(D, D2, rtol=0, atol=1e-9)


def test_feste_dauern_geben_gleichen_bestand_bei_gleichem_durchsatz():
    # vier Stationen, Dauer 1, Deckel 3: Durchsatz 3/4, Bestand 3, Push alle 4/3 Minuten ebenfalls 3
    n = 400
    S = np.ones((1, n, 4))
    R, D = L.conwip(np.zeros((1, n)), S, 3)
    k = L.kennzahlen(np.zeros((1, n)), R, D[:, :, -1], 40, takt=3)
    assert k["th"][0] == pytest.approx(0.75, abs=1e-12)
    A = np.arange(1, n + 1)[None] * 4 / 3
    p = L.kennzahlen(A, A, L.push(A, S)[:, :, -1], 40)
    assert k["linie"][0] == pytest.approx(3.0, abs=1e-9)
    assert p["linie"][0] == pytest.approx(3.0, abs=0.01)


def test_flaeche_und_zahl_ueber_zeit():
    a = np.array([[0.0, 1.0, 5.0]])
    b = np.array([[4.0, 2.0, 9.0]])
    # Fenster [0, 10]: Verweilzeiten 4 + 1 + 4 = 9, Zeitmittel 0,9
    assert L.flaeche(a, b, [0.0], [10.0])[0] == pytest.approx(0.9)
    # Fenster [1, 3]: 2 + 1 + 0 = 3, Zeitmittel 1,5
    assert L.flaeche(a, b, [1.0], [3.0])[0] == pytest.approx(1.5)
    zahl = L.zahl_ueber_zeit(np.array([0.0, 1.0, 5.0]), np.array([2.0, 4.0, 9.0]), np.array([0.5, 1.5, 3.0, 4.5, 6.0]))
    assert zahl.tolist() == [1, 2, 1, 0, 1]


def test_pruefer_findet_verletzte_regeln(mini):
    A, S = mini
    R, D = L.conwip(A, S, 1)
    assert L.pruefe_linie(R, S, D, 1) == []
    zu_frueh = D.copy()
    zu_frueh[0, 1, 1] -= 1.5
    assert any("bevor" in f for f in L.pruefe_linie(R, S, zu_frueh, 1))
    spaet = D.copy()
    spaet[0, -1, -1] += 1.0
    assert any("still" in f for f in L.pruefe_linie(R, S, spaet, 1))
    P = L.push(A, S)
    assert L.pruefe_linie(A, S, P) == []
    assert any("Deckel" in f for f in L.pruefe_linie(A, S, P, 1))


def test_kennzahlen_zaehlen_durchsatz_ab_der_aufwaermphase():
    # Fertigstellungen alle 2 Minuten: Durchsatz 1/2, unabhängig vom Fenster
    R = np.arange(0, 40, 2.0)[None]
    Dm = R + 3.0
    k = L.kennzahlen(R, R, Dm, 5)
    assert k["th"][0] == pytest.approx(0.5)
    assert k["ct_mittel"][0] == pytest.approx(3.0)
    assert k["ct_std"][0] == 0
    assert k["linie"][0] == pytest.approx(1.5, abs=0.06)


def test_blockweise_zellen_gleich_der_rechnung_am_stueck():
    """Die vorgerechneten Tabellen rechnen die Wiederholungen in Blöcken; das Ergebnis ist das der Rechnung am Stück."""
    specs = [(4, 9, 1.0, "keine", (0.0, 1.0)), (2, 3, 1.0, "keine", (0.0,)), (4, 9, 1.0, "ausfall10", (0.0,))]
    zellen = E.lange_zellen(specs, seed=5, wiederholungen=7, n=3000, block=3)
    for (m, N, cv2, st, freigaben), zelle in zip(specs, zellen):
        lauf = E.durchsatz_lauf(m, N, cv2, st, 5, freigaben, wiederholungen=7, n=3000)
        assert zelle["th"] == lauf["rate"]
        for f in freigaben:
            b = E.zusammenfassung(lauf, f)["bestand"]
            assert (zelle["push"][str(f)]["bestand_p"], zelle["push"][str(f)]["halbbreite"]) == (b.mittel_b, b.halbbreite)
            assert zelle["push"][str(f)]["anzahl"] == 7


def test_wiederholungen_ab_einem_index_sind_dieselben_stroeme():
    np.testing.assert_array_equal(Z.dauern(3, 5, 200, 3, 1.0, "ruest")[2:], Z.dauern(3, 3, 200, 3, 1.0, "ruest", erste=2))
    np.testing.assert_array_equal(Z.freigaben(3, 5, 200, 0.8, 1.0)[2:], Z.freigaben(3, 3, 200, 0.8, 1.0, erste=2))
