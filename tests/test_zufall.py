"""Zufall: SplitMix64 (gleiche Folge wie die ganzzahlige Vorlage), Dauern, Störungen, Freigaben."""

import numpy as np
import pytest

import plp_constants as C
import plp_rng as R
import plp_zufall as Z


def _splitmix(seed, n):
    """Referenz in reiner Ganzzahlarithmetik (Steele, Lea, Flood)."""
    maske = (1 << 64) - 1
    x = seed
    out = []
    for _ in range(n):
        x = (x + 0x9E3779B97F4A7C15) & maske
        z = x
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & maske
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & maske
        out.append(z ^ (z >> 31))
    return out


def test_vektor_gleich_ganzzahlreferenz():
    for seed in (0, 7, 2026, 2**63 + 11):
        assert R.u64(seed, 50).tolist() == _splitmix(seed, 50)


def test_gleichverteilung_im_halboffenen_einheitsintervall():
    u = R.gleich(R.schluessel(1, 2, 3), 100000)
    assert 0 <= u.min() and u.max() < 1
    assert u.mean() == pytest.approx(0.5, abs=0.005)


def test_schluessel_unterscheidet_teile():
    assert len({R.schluessel(1, 2), R.schluessel(2, 1), R.schluessel(1, 2, 0), R.schluessel(1)}) == 4


@pytest.mark.parametrize("cv2", C.CV2_WERTE + (0.5, 2.0))
def test_mittel_und_streuung_der_dauern(cv2):
    x = Z.einheitsdauer(R.schluessel(5, 5), 200000, cv2)
    assert x.mean() == pytest.approx(1.0, abs=0.02)
    assert x.var() / x.mean() ** 2 == pytest.approx(cv2, abs=0.06 + 0.02 * cv2)
    assert x.min() >= 0


def test_gemeinsame_zufallszahlen_ueber_die_stationszahl():
    # eine zusätzliche Station ändert die Dauern der vorhandenen Stationen nicht
    a = Z.dauern(3, 2, 100, 3, 1.0)
    b = Z.dauern(3, 2, 100, 5, 1.0)
    np.testing.assert_array_equal(a, b[:, :, :3])


def test_stoerung_trifft_nur_station_drei():
    ohne = Z.dauern(3, 2, 5000, 4, 1.0)                     # lang genug, damit auch seltene Ausfälle (Reparatur 100 min) vorkommen
    for st in C.STOERUNGEN[1:]:
        mit = Z.dauern(3, 2, 5000, 4, 1.0, st)
        np.testing.assert_array_equal(np.delete(mit, 2, axis=2), np.delete(ohne, 2, axis=2))
        assert np.all(mit[:, :, 2] >= ohne[:, :, 2] - 1e-12)
        assert mit[:, :, 2].sum() > ohne[:, :, 2].sum()
    assert Z.gestoerte_station(2) == 1 and Z.gestoerte_station(8) == 2


def test_effektive_mittel_und_kapazitaet():
    assert Z.effektive_mittel(4, "keine").tolist() == [1, 1, 1, 1]
    assert Z.effektive_mittel(4, "engpass125")[2] == pytest.approx(1.25)
    # betriebsabhängige Ausfälle mit Verfügbarkeit 0,9: belegte Zeit 1 / 0,9
    for st in ("ausfall10", "ausfall100"):
        assert Z.effektive_mittel(4, st)[2] == pytest.approx(1 / 0.9)
        assert Z.kapazitaet(4, st) == pytest.approx(0.9)
    assert Z.effektive_mittel(4, "ruest")[2] == pytest.approx(1.5)


@pytest.mark.parametrize("st", ["engpass110", "ausfall10", "ausfall100", "ruest"])
def test_gemessene_mittel_der_gestoerten_station(st):
    S = Z.dauern(11, 4, 100000, 4, 1.0, st)
    assert S[:, :, 2].mean() == pytest.approx(Z.effektive_mittel(4, st)[2], rel=0.03)


def test_faktor_verlaengert_alle_dauern():
    a = Z.dauern(1, 1, 50, 3, 1.0)
    b = Z.dauern(1, 1, 50, 3, 1.0, faktor=1.25)
    np.testing.assert_allclose(b, 1.25 * a)


def test_freigaben_takt_und_zufall():
    A = Z.freigaben(1, 2, 10, 0.5, 0.0)
    np.testing.assert_allclose(A[0], np.arange(1, 11) * 2.0)
    P = Z.freigaben(1, 3, 100000, 0.8, 1.0)
    d = np.diff(P, axis=1)
    assert d.mean() == pytest.approx(1.25, rel=0.02)
    assert d.std() == pytest.approx(1.25, rel=0.03)
    assert np.all(d >= 0)
    # Push und Nachfrage sind verschiedene Ströme
    assert not np.array_equal(Z.freigaben(1, 1, 10, 1.0, 1.0), Z.freigaben(1, 1, 10, 1.0, 1.0, zweck=Z.ZWECK_NACHFRAGE))


def test_poisson_inversion():
    u = R.gleich(R.schluessel(9), 200000)
    k = Z.poisson_aus_gleich(u, np.full(len(u), 0.3))
    assert k.mean() == pytest.approx(0.3, abs=0.01)
    assert k.var() == pytest.approx(0.3, abs=0.01)
