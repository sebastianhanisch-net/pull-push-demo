"""Verdikte: jeder Zweig, mit konstruierten Zahlen oder kleinen Läufen."""

import numpy as np
import pytest

import plp_constants as C
import plp_evaluation as E
import plp_frozen as F


def _paar(verh, urteil, a=10.0):
    b = a / verh
    return E.Paar(a, b, verh, a - b, 0.1, urteil, 0, 12)


def _vergleich(verh, urteil, std="weniger"):
    s = E.Paar(5.0, 10.0 if std == "weniger" else 5.0, 0.5, -5.0, 0.1, std, 12, 12)
    return {"bestand": _paar(verh, urteil), "ct_std": s, "ct_p95": s, "ct_mittel": s, "th_c": 0.9, "th_p": 0.9}


def test_zahlen_mit_komma_und_tausendertrenner():
    assert E.zahl(0.5) == "0,50" and E.ganz(2100) == "2100" and E.ganz(240000) == "240 000"
    assert E.auftraege(27.04) == "27,0" and E.auftraege(150.4) == "150"
    assert E.prozent(0.5, 1) == "50,0 %"


def test_paarvergleich_urteile():
    a = np.array([1.0, 2.0, 3.0, 4.0])
    assert E.paarvergleich(a, a + 1.0 + 0.01 * a).urteil == "weniger"
    assert E.paarvergleich(a + 1.0, a).urteil == "mehr"
    assert E.paarvergleich(a, a[::-1]).urteil == "gleich"
    assert E.paarvergleich(a, a + 1e-12).urteil == "gleich"                 # Rundungsrest ist kein Unterschied
    assert E.paarvergleich(a - 1, a).a_kleiner == 4


def test_t_quantil():
    assert E.t_quantil(11) == pytest.approx(2.2010, abs=1e-4)


@pytest.mark.parametrize("urteil,verh,art,wort", [("weniger", 0.79, "success", "21 % weniger"), ("mehr", 1.02, "warning", "2,0 % mehr"),
                                                  ("gleich", 1.001, "info", "mit diesem kurzen Lauf nicht unterscheidbar")])
def test_verdict_durchsatz_nennt_richtung_und_voraussetzungen(urteil, verh, art, wort):
    kind, text = E.verdict_durchsatz(4, 27, 1.0, "keine", 0.0, 0.9, 1.0, _vergleich(verh, urteil))
    assert kind == art and wort in text
    assert "4 Stationen" in text and "exponentielle Dauern" in text and "Deckel N = 27" in text and "in festem Takt" in text


def test_abstand_text_und_intervall():
    assert E.abstand_text(1.0000001, "gleich") == "kein Unterschied"                    # exakt gleiche Werte
    assert E.abstand_text(1.01, "gleich", 0.032) == "nicht unterscheidbar (± 3,2 %)"
    assert E.abstand_text(1.0019, "mehr") == "0,2 % mehr" and E.abstand_text(1.0004, "mehr") == "0,04 % mehr"
    assert E.plus_minus(0.0018) == "± 0,18 %" and E.plus_minus(1e-6) == "unter ± 0,01 %"


def test_nicht_unterscheidbar_ist_kein_befund_ueber_die_linie():
    zelle = F.lange_zelle(4, 27, 1.0, "keine")
    kind, text = E.verdict_durchsatz(4, 27, 1.0, "keine", 0.0, 0.9, 1.0, _vergleich(1.001, "gleich"), lang=zelle)
    # die lange Messung urteilt, der kurze Live-Lauf wird nur dazu genannt
    assert kind == "warning" and text.startswith("Genaue Messung für diese Linie") and "1,5 % mehr" in text and "600 Wiederholungen" in text
    assert "Ihr kurzer Live-Lauf: Verhältnis 1,001, nicht unterscheidbar (± " in text and "folgt daraus nicht" in text
    # sagt der Live-Lauf selbst eine Richtung, fehlt der Satz über seine Länge
    assert "folgt daraus nicht" not in E.verdict_durchsatz(4, 27, 1.0, "keine", 0.0, 0.9, 1.0, _vergleich(1.02, "mehr"), lang=zelle)[1]
    # ohne passende Zelle (andere Freigabe): Urteil des Live-Laufs mit Verweis
    kind, text = E.verdict_durchsatz(4, 27, 1.0, "keine", 0.25, 0.9, 1.0, _vergleich(1.001, "gleich"), lang=zelle)
    assert kind == "info" and "löst kleine Unterschiede nicht auf" in text and "stehen unter" in text
    # ohne passende Zelle (andere Freigabe, anderer Deckel) nur der Verweis
    assert "stehen unter „Wie viele Stationen?“" in E.lang_text(zelle, 0.25)
    assert F.lange_zelle(4, 26, 1.0, "keine") is None and "stehen unter" in E.lang_text(None, 0.0)
    assert F.lange_zelle(4, 12, 1.0, "ruest")["stoerung"] == "ruest" and F.lange_zelle(5, 12, 1.0, "ruest") is None
    assert F.lange_zelle(4, 6, 4.0, "keine")["cv2"] == 4.0


def test_lange_messung_nur_fuer_genau_diese_linie_und_freigabe():
    zelle = F.lange_zelle(4, 27, 1.0, "keine")
    messung = E.lange_messung(zelle, 0.0)
    assert messung["urteil"] == "mehr" and messung["verhaeltnis"] == pytest.approx(messung["conwip"] / messung["push"], rel=1e-3)
    assert messung["anzahl"] == C.TABELLEN_WIEDERHOLUNGEN and not messung["nahe_kapazitaet"]
    assert E.lange_messung(zelle, 1.0)["verhaeltnis"] == pytest.approx(0.75, abs=0.005)
    assert E.lange_messung(zelle, 0.25) is None and E.lange_messung(None, 0.0) is None


def test_verdict_durchsatz_exakte_marke_und_kein_vergleich():
    _, text = E.verdict_durchsatz(4, 27, 1.0, "keine", 1.0, 0.9, 1.0, _vergleich(0.75, "weniger"), exakt_marke=0.75)
    assert "(m − 1)/m = 0,750" in text and "Poisson" in text
    kind, text = E.verdict_durchsatz(2, 19, 0.0, "keine", 0.0, 1.0, 1.0, None)
    assert kind == "warning" and "Kein Vergleich" in text and "feste Dauern" in text
    assert "wächst" not in text and "99,5 %" in text                                      # fester Takt an der Grenze: nichts wächst
    _, text = E.verdict_durchsatz(4, 57, 1.0, "keine", 0.0, 0.999, 1.0, None)
    assert "keinen verlässlichen Mittelwert" in text and "wächst" not in text
    _, text = E.verdict_durchsatz(4, 12, 0.0, "ruest", 0.0, 0.666, 0.667, None)
    assert "feste Bearbeitungszeiten ohne die Störung" in text and "keinen verlässlichen Mittelwert" in text
    _, text = E.verdict_durchsatz(4, 8, 1.0, "ausfall10", 0.0, 0.9, 0.9, None)
    assert "Station 3 gestört" in text


def test_verdict_durchsatz_exakt_gleich():
    p = E.Paar(3.0, 3.0, 1.0, 0.0, 0.0, "gleich", 0, 12)
    z = _vergleich(1.0, "gleich")
    z["bestand"] = p
    _, text = E.verdict_durchsatz(4, 3, 0.0, "keine", 0.0, 0.75, 1.0, z)
    assert "**kein Unterschied**" in text and "außerhalb" not in text


def test_verdict_streuung_zweige():
    kind, text = E.verdict_streuung(_vergleich(0.8, "weniger"), 0.0)
    assert kind == "success" and "streut bei CONWIP **weniger**" in text and "Wo die Aufträge warten" in text
    kind, text = E.verdict_streuung(_vergleich(1.02, "mehr", std="gleich"), 1.0)
    assert kind == "info" and "**nicht unterscheidbar**" in text and "mit diesem Lauf" in text and "Wo die Aufträge" not in text


def test_verdict_stationen_zaehlt_alle_stationen_und_poisson():
    _, text = E.verdict_stationen(F.stationen_zellen(1.0, 9), 1.0, 9)
    for m in range(2, 9):
        assert f"m = {m}:" in text
    assert "(m − 1)/m" in text and "nicht untersucht" in text
    _, text = E.verdict_stationen(F.stationen_zellen(0.25, 3), 0.25, 3)
    assert "Verhältnis 0," in text and "(m − 1)/m" not in text


def _wartelauf(**kw):
    basis = {"r": 0.9, "N": 40, "grenze": 0.93, "grenze_exakt": True, "instabil": False, "nahe_grenze": False, "nie_bindend": False,
             "frueher": 0, "conwip": {"linie": np.array([30.0]), "system": np.array([42.0])}, "push": {"system": np.array([36.0])},
             "system": E.Paar(42.0, 36.0, 42 / 36, 6.0, 1.0, "mehr", 0, 12)}
    return basis | kw


def test_verdict_wartezeit_zweige():
    kind, text = E.verdict_wartezeit(_wartelauf())
    assert kind == "warning" and "17 % mehr" in text and "Kein Auftrag ist früher" in text and "Losbildung" in text
    assert "hier nicht gezeigt" in text and "gilt nicht" not in text
    assert "schwanken" in E.verdict_wartezeit(_wartelauf(nahe_grenze=True))[1]
    kind, text = E.verdict_wartezeit(_wartelauf(instabil=True))
    assert kind == "warning" and "Instabil" in text and "exakt" in text
    assert "gemessen" in E.verdict_wartezeit(_wartelauf(instabil=True, grenze_exakt=False))[1]
    assert "identisch mit Push" in E.verdict_wartezeit(_wartelauf(nie_bindend=True))[1]
    gleich = _wartelauf(system=E.Paar(36.1, 36.0, 1.0, 0.1, 1.0, "gleich", 0, 12))
    kind, text = E.verdict_wartezeit(gleich)
    assert kind == "info" and "nicht nachweisbar" in text and "± " in text


def test_verdict_orte_zweige():
    assert "Warteraum" in E.verdict_orte(_wartelauf())[1]
    assert E.verdict_orte(_wartelauf(instabil=True))[0] == "warning"
    assert "band nie" in E.verdict_orte(_wartelauf(nie_bindend=True))[1]


def _kapazitaetslauf(kappa, cs=0.72, cn=0.75, pt=0.8, pp=0.8, offen=(2000.0, 2800.0)):
    s = {"push_takt": {"th": pt, "linie": 2100.0, "offen": 2100.0}, "push_poisson": {"th": pp, "linie": offen[0], "offen": offen[0]},
         "conwip_satt": {"th": cs, "linie": 27.0, "offen": 27.0}, "conwip_nachfrage": {"th": cn, "linie": 40.0, "offen": offen[1]}}
    return {"kappa": kappa, "systeme": s}


def test_verdict_kapazitaet_zweige_nennen_immer_die_offenen_auftraege():
    faelle = {
        "ueberlast": _kapazitaetslauf(0.8),
        "grenzfall": _kapazitaetslauf(0.9, 0.81, 0.84, 0.89, 0.89, (300.0, 1100.0)),
        "mehr_als_plan": _kapazitaetslauf(1.25, 1.12, 0.9, 0.9, 0.9, (9.0, 9.0)),
        "deckel": _kapazitaetslauf(0.95, 0.86, 0.884, 0.9, 0.894, (60.0, 300.0)),
        "sonst": _kapazitaetslauf(1.0, 0.9, 0.895, 0.9, 0.895, (35.0, 38.0)),
    }
    texte = {k: E.verdict_kapazitaet(v)[1] for k, v in faelle.items()}
    assert all("Offene Aufträge mit Warteraum" in t for t in texte.values())
    assert "weniger" in texte["ueberlast"] and "0,72 bis 0,75" in texte["ueberlast"]
    assert "Grenzfall" in texte["grenzfall"]
    assert "kein Vorteil" in texte["mehr_als_plan"]
    assert "Deckel 40 begrenzt" in texte["deckel"]
    assert "Kapazität von 0,95 Aufträgen je Minute über der Plan-Rate 0,90" in texte["deckel"] and "schneller" not in texte["deckel"]
    assert "schafft nur 0,80 Aufträge je Minute" in texte["ueberlast"]
    assert "Deckel 40 begrenzt" not in texte["sonst"]
    # gleiche Durchsätze bei Pull werden nur einmal genannt
    assert "(0,75 gegen" in E.verdict_kapazitaet(_kapazitaetslauf(0.8, 0.75, 0.75))[1]


def test_verdict_kanban_zweige():
    tabelle = F.kanban()
    kind, text = E.verdict_kanban(E.kanban_lauf((5, 5, 5, 5), tabelle))
    assert kind == "warning" and "27 % mehr" in text and "4 Aufträge warteten" in text and "969" in text and "(1, 3, 6, 10)" in text
    kind, text = E.verdict_kanban(E.kanban_lauf((1, 5, 5, 5), tabelle))
    assert kind == "success" and "warteten" not in text
    assert "ein Auftrag wartete" in E.verdict_kanban(E.kanban_lauf((2, 1, 1, 1), tabelle))[1]
    assert "nur diese eine Verteilung" in E.verdict_kanban(E.kanban_lauf((1, 1, 1, 1), tabelle))[1]
    assert "nicht alle Verteilungen" in E.verdict_kanban(E.kanban_lauf((10, 10, 10, 10), tabelle))[1]


def test_hinweis_einschwingen():
    assert E.hinweis_einschwingen(C.LAST_HINWEIS - 0.01) is None
    text = E.hinweis_einschwingen(0.95)
    assert "95 %" in text and "20 000" in text
