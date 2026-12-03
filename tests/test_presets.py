"""Presets und Permalink: vollständig, innerhalb der Grenzen, jedes mit eigener Wirkung."""

import numpy as np
import pytest

import plp_constants as C
import plp_evaluation as E
import plp_frozen as F
import plp_presets as P


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_werte_innerhalb_der_regler(name):
    assert set(C.PRESETS[name]) <= set(P.PRESET_KEYS)
    werte = P.preset_werte(name)
    assert set(werte) == set(P.SETTING_SPECS)
    for key, wert in werte.items():
        spec = P.SETTING_SPECS[key]
        if spec.choices is not None:
            assert wert in spec.choices, key
        else:
            assert spec.lo <= wert <= spec.hi, key
    assert werte["n_slider"] <= P.deckel_maximum(werte["m_slider"])
    assert C.PRESET_HELP[name]


def test_presets_sind_verschieden():
    alle = [tuple(sorted(P.preset_werte(n).items())) for n in C.PRESETS]
    assert len(set(alle)) == len(alle)


def test_das_standard_szenario_ist_ein_preset():
    standard = {k: s.default for k, s in P.SETTING_SPECS.items()}
    assert [n for n in C.PRESETS if P.preset_werte(n) == standard] == ["Gegen getaktete Freigabe (4 Stationen)"]


def test_deckel_maximum_und_grenzen():
    assert P.deckel_maximum(2) == 19 and P.deckel_maximum(8) == P.N_HOECHSTENS == 133
    assert P.bounds("r_slider") == (0.5, 0.95)


@pytest.mark.parametrize("key,text,erwartet", [
    ("m_slider", "6", 6), ("m_slider", "99", 8), ("m_slider", "-1", 2), ("m_slider", "abc", None), ("cv2_select", "0.25", 0.25),
    ("cv2_select", "0.3", None), ("stoerung_select", "ruest", "ruest"), ("stoerung_select", "x", None), ("r_slider", "nan", None),
    ("r_slider", "2", 0.95), ("plp_ansicht", "kanban", "kanban"), ("plp_ansicht", "", None), ("seed_input", "1e9", None),
    ("kappa_select", "1.25", 1.25),
])
def test_werte_aus_der_adresszeile(key, text, erwartet):
    assert P.aus_adresse(P.SETTING_SPECS[key], text) == erwartet


def test_presets_haben_die_beschriebene_wirkung():
    """Jedes Preset liefert im Kern das, was sein Name sagt (mit dem Standard-Zufalls-Seed)."""
    def lauf(name):
        w = P.preset_werte(name)
        return w, E.durchsatz_lauf(w["m_slider"], w["n_slider"], w["cv2_select"], w["stoerung_select"], w["seed_input"], (w["freigabe_select"],))

    def vergleich(name):
        w, erg = lauf(name)
        return E.zusammenfassung(erg, w["freigabe_select"])["bestand"]

    assert vergleich("Gegen Zufallsfreigabe (4 Stationen)").urteil == "weniger"
    assert vergleich("Gegen getaktete Freigabe (4 Stationen)").urteil == "gleich"
    zwei = vergleich("Zwei Stationen")
    assert zwei.urteil == "weniger" and zwei.verhaeltnis < 0.85
    acht = vergleich("Acht Stationen")
    assert acht.urteil == "mehr" and acht.verhaeltnis > 1.02
    ausfall = vergleich("Ausfälle an Station 3")
    assert ausfall.urteil == "weniger" and ausfall.verhaeltnis < 0.9
    fest = vergleich("Feste Dauern (Gegenfall)")
    assert fest.urteil == "gleich" and fest.verhaeltnis == pytest.approx(1.0, abs=1e-6)


def test_uebrige_presets_haben_die_beschriebene_wirkung():
    w = P.preset_werte("Wartezeit vor der Linie")
    warte = E.wartezeit_lauf(w["m_slider"], w["nd_slider"], w["cv2_select"], w["r_slider"], w["seed_input"], reihe=False)
    assert not warte["instabil"] and not warte["nie_bindend"] and warte["frueher"] == 0 and warte["system"].urteil == "mehr"
    w = P.preset_werte("Überlast (κ = 0,8)")
    ue = E.kapazitaet_lauf(w["kappa_select"], w["kcv2_select"], w["seed_input"], reihe=False)
    assert ue["abgedeckt"] and ue["systeme"]["push_takt"]["linie"] > 20 * ue["systeme"]["conwip_nachfrage"]["linie"]

    def karten(name):
        return tuple(P.preset_werte(name)[f"k{i}_slider"] for i in range(1, 5))

    gleich = E.kanban_lauf(karten("Karten gleich verteilt"), F.kanban())["punkt"]
    hinten = E.kanban_lauf(karten("Karten nach hinten verteilt"), F.kanban())["punkt"]
    assert gleich["verhaeltnis"] > 1.2 and hinten["verhaeltnis"] < 0.92
    np.testing.assert_allclose(gleich["th"], hinten["th"], rtol=1e-10)
