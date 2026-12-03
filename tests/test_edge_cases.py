"""Randfälle und Zweige: Grenzen der Regler, entartete Linien, Abweichung je Variante."""

import os
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

import plp_constants as C
import plp_evaluation as E
import plp_linie as L
import plp_pdf_export as PDF
import plp_visualization as V
import plp_zufall as Z


def test_eine_station_und_deckel_eins():
    S = np.ones((1, 10, 1))
    R, D = L.conwip(np.zeros((1, 10)), S, 1)
    assert D[0, :, 0].tolist() == list(range(1, 11))
    assert E.durchsatz_lauf(2, 1, 1.0, "keine", 1, (0.0,), n=3000)["rate"] == pytest.approx(0.5, abs=0.02)


def test_feste_dauern_an_der_kapazitaet_ohne_push_lauf():
    lauf = E.durchsatz_lauf(2, 19, 0.0, "keine", 1, (0.0, 1.0), n=2000, histogramm=True, pruefen=True)
    assert lauf["ausser_reichweite"] and lauf["push"] == {} and lauf["fehler"] == []
    assert E.zusammenfassung(lauf, 0.0) is None
    assert set(lauf["hist"]["anteile"]) == {"conwip"}


def test_stoerung_bei_zwei_stationen_trifft_station_zwei():
    S = Z.dauern(1, 1, 2000, 2, 1.0, "engpass125")
    T = Z.dauern(1, 1, 2000, 2, 1.0)
    np.testing.assert_array_equal(S[:, :, 0], T[:, :, 0])
    np.testing.assert_allclose(S[:, :, 1], 1.25 * T[:, :, 1])


def test_jede_freigabe_und_stoerung_ist_ein_eigener_zweig():
    basis = E.durchsatz_lauf(4, 12, 1.0, "keine", 3, C.FREIGABE_WERTE, n=4000)
    werte = [float(basis["push"][f]["linie"].mean()) for f in C.FREIGABE_WERTE]
    assert len(set(werte)) == len(werte)
    assert werte == sorted(werte)                              # mehr Streuung der Freigabe, mehr Bestand
    raten = {st: E.durchsatz_lauf(4, 12, 1.0, st, 3, (0.0,), n=20000)["rate"] for st in C.STOERUNGEN}
    assert len(set(raten.values())) == len(raten)
    assert all(raten["keine"] > v for k, v in raten.items() if k != "keine")


def test_cv2_zweige_unterscheiden_sich():
    raten = [E.durchsatz_lauf(4, 12, cv2, "keine", 3, (0.0,), n=4000)["rate"] for cv2 in C.CV2_WERTE]
    assert raten == sorted(raten, reverse=True) and len(set(raten)) == len(raten)


def test_nachfragegetrieben_nie_bindend_ist_push():
    lauf = E.wartezeit_lauf(4, 200, 1.0, 0.5, 2, n=3000)
    assert lauf["nie_bindend"] and lauf["frueher"] == 0
    np.testing.assert_allclose(lauf["conwip"]["linie"], lauf["push"]["linie"])
    assert lauf["system"].urteil == "gleich"


def test_instabile_nachfrage_und_gemessene_grenze():
    assert E.wartezeit_lauf(4, 27, 1.0, 0.9, 2, n=2000, reihe=False)["instabil"]          # exakt 27/30 = 0,9
    lauf = E.wartezeit_lauf(2, 1, 0.0, 0.5, 2, n=2000, reihe=False)
    assert lauf["instabil"] and not lauf["grenze_exakt"] and lauf["grenze"] == pytest.approx(0.5)


def test_horizont_abgedeckt_an_den_enden_von_kappa():
    for kappa in (C.KAPPA_WERTE[0], C.KAPPA_WERTE[-1]):
        assert E.kapazitaet_lauf(kappa, 0.25, 1, wiederholungen=2, reihe=False)["abgedeckt"]


def test_diagramme_bauen_und_sind_gesperrt():
    lauf = E.durchsatz_lauf(3, 6, 1.0, "keine", 1, (0.0, 1.0), n=2000, histogramm=True)
    zus = {f: E.zusammenfassung(lauf, f) for f in C.FREIGABE_WERTE}
    figuren = [V.bau_vergleich(3.0, 4.0, "getaktet"), V.bau_freigabekurve(zus, 3, True), V.bau_histogramm(lauf["hist"], 1.0),
               V.bau_wartezeit_balken(35.0, 30.0, 40.0)]
    warte = E.wartezeit_lauf(2, 4, 1.0, 0.5, 1, n=2000)
    figuren.append(V.bau_wartezeit_verlauf(warte["reihe"]))
    ue = E.kapazitaet_lauf(0.8, 1.0, 1, wiederholungen=2)
    figuren += [V.bau_ueberlast(ue, "linie", "a"), V.bau_ueberlast(ue, "offen", "b")]
    for fig in figuren:
        assert fig.layout.xaxis.fixedrange and fig.layout.yaxis.fixedrange
    assert len(figuren[-1].data) == len(figuren[-2].data) - 1                          # gesättigt fehlt beim Warteraum


def test_pdf_mit_sonderzeichen():
    daten = PDF.bericht([("Störung", "„keine“ − κ ≥ 1")], [("ρ", "0,9")], ["**Verdikt** – (m − 1)/m"])
    assert daten.startswith(b"%PDF") and len(daten) > 800
    assert PDF.latin1("κ − ≥ „x“") == 'kappa - >= "x"'


@pytest.mark.parametrize("werte", [
    {"m": "8", "n": "133", "cv2": "4.0", "stoerung": "ausfall100", "freigabe": "2.0"},
    {"ansicht": "wartezeit", "m": "8", "cv2": "4.0", "r": "0.95", "deckel": "200"},
    {"ansicht": "kanban", "k1": "10", "k2": "10", "k3": "10", "k4": "10"},
    {"ansicht": "kapazitaet", "kappa": "1.25", "kcv2": "0.25"},
])
def test_app_am_reglermaximum(werte):
    """Größte Rechnungen der App laufen durch (Zeitlimit statt Zeitmessung, DEMO-PLAYBOOK §1c)."""
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=int(os.environ.get("APPTEST_TIMEOUT", "300")))
    for k, v in werte.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    if "m" in werte:
        assert at.session_state["m_slider"] == 8
