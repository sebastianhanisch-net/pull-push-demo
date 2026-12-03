"""Kanban-Kette an Handwerten und die Aufzählung der Verteilungen."""

import pytest

import plp_kanban as K


def test_zwei_stationen_je_eine_karte():
    # drei Zustände zu je 1/3: Station 2 leer, beide arbeiten, Station 1 blockiert
    erg = K.kette((1, 1))
    assert erg["zustaende"] == 3
    assert erg["th"] == pytest.approx(2 / 3)
    assert erg["bestand"] == pytest.approx(5 / 3)


def test_drei_stationen_je_eine_karte():
    erg = K.kette((1, 1, 1))
    assert erg["zustaende"] == 8
    assert erg["th"] == pytest.approx(22 / 39)
    assert erg["bestand"] == pytest.approx(92 / 39)


def test_zusatzkarten_an_station_eins_warten_nur():
    a, b = K.kette((1, 2, 3)), K.kette((4, 2, 3))
    assert b["th"] == pytest.approx(a["th"], rel=1e-12)
    assert b["bestand"] == pytest.approx(a["bestand"] + 3, rel=1e-12)


def test_verteilungen_vollstaendig_und_ohne_doppelte():
    for summe, anzahl in ((4, 1), (8, 35), (12, 165), (16, 455), (20, 969)):
        liste = list(K.verteilungen(summe, 4))
        assert len(liste) == anzahl == len(set(liste))
        assert all(sum(v) == summe and min(v) >= 1 for v in liste)


def test_vergleich_mit_conwip():
    conwip, verh = K.vergleich(0.75, 8.0, 4)
    assert conwip == pytest.approx(9.0) and verh == pytest.approx(8 / 9)
