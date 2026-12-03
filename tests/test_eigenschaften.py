"""Eigenschaften, die aus den Regeln folgen, auf vielen Zufallsinstanzen."""

import numpy as np
import pytest

import plp_constants as C
import plp_evaluation as E
import plp_exakt as X
import plp_kanban as K
import plp_linie as L
import plp_zufall as Z


def _zufallslinie(seed):
    rng = np.random.default_rng(seed)
    m = int(rng.integers(1, 9))
    cv2 = float(C.CV2_WERTE[rng.integers(4)])
    stoerung = C.STOERUNGEN[rng.integers(len(C.STOERUNGEN))]
    n = 400
    S = Z.dauern(seed, 2, n, m, cv2, stoerung)
    A = Z.freigaben(seed, 2, n, float(rng.uniform(0.3, 1.2)), float(rng.choice([0.0, 1.0])), zweck=Z.ZWECK_NACHFRAGE)
    return rng, A, S


@pytest.mark.parametrize("seed", range(40))
def test_conwip_nie_frueher_als_push(seed):
    rng, A, S = _zufallslinie(seed)
    N = int(rng.integers(1, 40))
    R, D = L.conwip(A, S, N)
    assert np.all(R >= A - 1e-12)
    assert np.all(D >= L.push(A, S) - E.FRUEHER_TOL)


@pytest.mark.parametrize("seed", range(30))
def test_groesserer_deckel_macht_keinen_auftrag_spaeter(seed):
    rng, A, S = _zufallslinie(seed)
    N = int(rng.integers(1, 30))
    _, D1 = L.conwip(A, S, N)
    _, D2 = L.conwip(A, S, N + int(rng.integers(1, 10)))
    assert np.all(D2 <= D1 + 1e-8)


@pytest.mark.parametrize("seed", range(20))
def test_deckel_ab_auftragszahl_ist_push_und_zeiten_skalieren(seed):
    _, A, S = _zufallslinie(seed)
    R, D = L.conwip(A, S, S.shape[1])
    np.testing.assert_array_equal(R, A)
    np.testing.assert_allclose(D, L.push(A, S), rtol=0, atol=1e-8)
    _, D3 = L.conwip(3.0 * A, 3.0 * S, 5)
    np.testing.assert_allclose(D3, 3.0 * L.conwip(A, S, 5)[1], rtol=1e-10)


def test_gleicher_seed_gleiche_ausgabe_anderer_seed_andere():
    a = E.durchsatz_lauf(3, 6, 1.0, "keine", 5, (0.0,), n=2000)
    b = E.durchsatz_lauf(3, 6, 1.0, "keine", 5, (0.0,), n=2000)
    c = E.durchsatz_lauf(3, 6, 1.0, "keine", 6, (0.0,), n=2000)
    np.testing.assert_array_equal(a["conwip"]["linie"], b["conwip"]["linie"])
    assert not np.array_equal(a["push"][0.0]["linie"], c["push"][0.0]["linie"])


def test_kanban_zusatzkarten_an_station_eins():
    for m in (2, 3, 4):
        for karten in K.verteilungen(m + 4, m):
            basis = (1,) + karten[1:]
            a, b = K.kette(karten), K.kette(basis)
            assert a["th"] == pytest.approx(b["th"], rel=1e-10)
            assert a["bestand"] == pytest.approx(b["bestand"] + karten[0] - 1, rel=1e-10)


def test_kanban_spiegelsymmetrie_der_durchsaetze():
    # umgekehrte Linie hat denselben Durchsatz (bei einer Karte an der gesättigten Station)
    for a, b, c in ((1, 2, 3), (4, 2, 1), (3, 3, 5), (2, 5, 4)):
        assert K.kette((1, a, b, c))["th"] == pytest.approx(K.kette((1, c, b, a))["th"], rel=1e-10)


def test_reihenfolge_der_stationen_aendert_den_exakten_durchsatz_nicht():
    rng = np.random.default_rng(2)
    for _ in range(20):
        mittel = rng.uniform(0.4, 2.0, size=int(rng.integers(2, 6)))
        N = int(rng.integers(1, 10))
        assert X.mva(mittel, N)[0][N] == pytest.approx(X.mva(rng.permutation(mittel), N)[0][N], rel=1e-12)


def test_pruefer_findet_in_den_laeufen_nichts():
    for seed in range(20):
        rng, A, S = _zufallslinie(100 + seed)
        N = int(rng.integers(1, 20))
        R, D = L.conwip(A, S, N)
        assert L.pruefe_linie(R, S, D, N) == []
        assert L.pruefe_linie(A, S, L.push(A, S)) == []
