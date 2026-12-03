"""Zahlen der README: aus den vorgerechneten Dateien (exakt gerundet) und, wo es schnell geht, neu gerechnet (exakt bei Ketten und
Zählungen, als Band bei Simulationen)."""

import json
import re
from pathlib import Path

import numpy as np
import pytest

import plp_constants as C
import plp_evaluation as E
import plp_exakt as X
import plp_frozen as F
import plp_kanban as K

ROOT = Path(__file__).resolve().parent.parent
M = json.loads((ROOT / "plp_messung.json").read_text(encoding="utf-8"))
README = (ROOT / "README.md").read_text(encoding="utf-8")


def zellen(cv2=None, m=None):
    return [z for z in F.stationen()["zellen"] if (cv2 is None or z["cv2"] == cv2) and (m is None or z["m"] == m)]


def urteile(zs, key="0.0"):
    return [z["push"][key]["urteil"] for z in zs]


def verh(zs, key="0.0"):
    return [z["push"][key]["verhaeltnis"] for z in zs]


def spanne(werte, stellen):
    return round(min(werte), stellen), round(max(werte), stellen)


def test_stationen_tabelle():
    assert F.stationen()["parameter"] == {"zufalls_seed": 2026, "wiederholungen": 600, "auftraege": 100000, "einschwing_anteil": 0.1}
    assert len(zellen()) == 42
    assert urteile(zellen(), "1.0") == ["weniger"] * 42
    assert spanne(verh(zellen(1.0, 2), "1.0"), 3) == (0.499, 0.5)
    assert spanne(verh(zellen(1.0, 4), "1.0"), 3) == (0.749, 0.751)
    assert spanne(verh(zellen(1.0, 8), "1.0"), 3) == (0.875, 0.876)
    # Probe der Messgenauigkeit: gegen Poisson ist (m - 1) / m exakt bekannt
    for z in zellen(1.0):
        p, exakt = z["push"]["1.0"], X.verhaeltnis_poisson(z["m"])
        assert abs(p["verhaeltnis"] / exakt - 1) < 0.003
        assert abs(p["verhaeltnis"] - exakt) < p["halbbreite"] / p["bestand_p"]
    assert urteile(zellen(m=2)) == ["weniger"] * 6 and spanne(verh(zellen(m=2)), 2) == (0.78, 0.86)
    assert urteile(zellen(m=3)) == ["weniger"] * 6 and spanne(verh(zellen(m=3)), 2) == (0.95, 0.97)
    assert urteile(zellen(m=4)) == ["mehr"] * 6 and spanne(verh(zellen(m=4)), 3) == (1.012, 1.015)
    gross = [z for z in zellen() if z["m"] >= 5]
    assert urteile(gross) == ["mehr"] * 24 and spanne(verh(gross), 3) == (1.031, 1.064)
    for key in ("0.0", "1.0"):
        assert [z["push"][key]["ct_std_urteil"] for z in zellen()] == ["weniger"] * 42
    # die drei Zellen exponentiell, Deckel 9 (m - 1), die in der README einzeln genannt sind
    for m, wert in ((3, 0.958), (4, 1.015), (5, 1.041)):
        assert round(F.stationen_zellen(1.0, 9)[m]["push"]["0.0"]["verhaeltnis"], 3) == wert
    halb = [z["push"]["0.0"]["halbbreite"] / z["push"]["0.0"]["bestand_p"] for z in zellen(m=4)]
    assert 0.0006 < min(halb) < 0.0008 and 0.0065 < max(halb) < 0.0072


@pytest.mark.parametrize("m,urteil,unten,oben", [(2, "weniger", 0.76, 0.83), (4, None, 0.98, 1.05), (8, "mehr", 1.04, 1.09)])
def test_stationen_zellen_neu_gerechnet(m, urteil, unten, oben):
    z = E.tabellenzelle(m, 9 * (m - 1), 1.0, "keine", wiederholungen=12)       # kurze Fassung; die Datei hat 600 Wiederholungen
    t = z["push"]["0.0"]
    assert unten < t["verhaeltnis"] < oben
    if urteil:
        assert t["urteil"] == urteil
    assert z["push"]["1.0"]["verhaeltnis"] == pytest.approx(X.verhaeltnis_poisson(m), abs=0.02)
    lang = F.stationen_zellen(1.0, 9)[m]["push"]["0.0"]                          # 600 Wiederholungen; hier nur die ersten 12
    assert abs(t["verhaeltnis"] - lang["verhaeltnis"]) < t["halbbreite"] / t["bestand_p"]


def test_erste_bloecke_der_tabelle_neu_gerechnet():
    """Der erste Block der vorgerechneten Zelle m = 4, N = 9 mit demselben Code: die 12 Wiederholungen passen zum langen Wert."""
    z = E.tabellenzelle(4, 9, 1.0, "keine", wiederholungen=20)
    lang = F.stationen_zellen(1.0, 3)[4]
    assert z["th"] == pytest.approx(lang["th"], rel=2e-3)
    assert z["push"]["0.0"]["verhaeltnis"] == pytest.approx(lang["push"]["0.0"]["verhaeltnis"], abs=0.006)


def test_hohe_streuung():
    zs = {(z["m"], z["stufe"]): z["push"]["0.0"] for z in M["hohe_streuung"]}
    assert all(p["anzahl"] == 600 for p in zs.values())
    kleine = [zs[m, s] for m in (2, 3) for s in C.STUFEN]
    assert all(p["urteil"] == "weniger" for p in kleine) and spanne([p["verhaeltnis"] for p in kleine], 2) == (0.54, 0.95)
    assert [zs[4, s]["urteil"] for s in C.STUFEN] == ["weniger", "mehr", "mehr"]
    assert [round(zs[4, s]["verhaeltnis"], 3) for s in C.STUFEN] == [0.959, 1.007, 1.016]
    grosse = [zs[m, s] for m in (6, 8) for s in C.STUFEN]
    assert all(p["urteil"] == "mehr" for p in grosse) and spanne([p["verhaeltnis"] for p in grosse], 2) == (1.05, 1.07)


def test_einzellaeufe_und_urteile():
    e = M["einzellaeufe"]
    assert (round(e["m4"]["0.0"]["min"], 2), round(e["m4"]["0.0"]["max"], 2), e["m4"]["0.0"]["unter_eins"]) == (0.97, 1.06, 12)
    assert (round(e["m2"]["0.0"]["min"], 2), round(e["m2"]["0.0"]["max"], 2), e["m2"]["0.0"]["unter_eins"]) == (0.73, 0.86, 40)
    u = M["live_urteile"]
    assert (u["takt_m4"]["N"], u["takt_m4"]["gleich"], u["takt_m4"]["mehr"], u["takt_m4"]["weniger"]) == (27, 36, 4, 0)
    assert (u["takt_m4_N9"]["gleich"], u["takt_m4_N9"]["mehr"]) == (19, 21)
    assert (u["takt_m4_N57"]["gleich"], u["takt_m4_N57"]["mehr"]) == (39, 1)
    assert (u["takt_m8"]["N"], u["takt_m8"]["mehr"], u["takt_m2"]["N"], u["takt_m2"]["weniger"]) == (63, 40, 9, 40)
    assert u["poisson_m4"]["weniger"] == 40
    assert [round(100 * u[k]["halbbreite_median"], 1) for k in ("takt_m4_N9", "takt_m4", "takt_m4_N57")] == [1.3, 3.2, 6.5]
    anteile = [v["sd_zwischen_seeds"] / v["se_aus_intervall"] for v in u.values()]
    assert 0.5 <= round(min(anteile), 1) and round(max(anteile), 1) <= 0.7                  # das Intervall ist vorsichtig


def test_einzellaeufe_neu_gerechnet():
    werte = []
    for s in range(10):
        lauf = E.durchsatz_lauf(2, 9, 1.0, "keine", s, (0.0,), wiederholungen=1)
        werte.append(float(lauf["conwip"]["linie"][0] / lauf["push"][0.0]["linie"][0]))
    assert all(0.6 < v < 0.95 for v in werte)


def test_freigabestreuung():
    f = M["freigabestreuung"]
    soll = {"2": [0.79, 0.69, 0.61, 0.50, 0.37], "4": [1.015, 0.93, 0.86, 0.75, 0.61], "8": [1.062, 1.004, 0.96, 0.88, 0.76]}
    for m, zeile in soll.items():
        ist = [f[m][str(w)]["verhaeltnis"] for w in C.FREIGABE_WERTE]
        assert [round(v, 3 if s > 1 else 2) for v, s in zip(ist, zeile)] == zeile
        assert [f[m][str(w)]["urteil"] for w in C.FREIGABE_WERTE] == ["mehr" if s > 1 else "weniger" for s in zeile]
        assert all(f[m][str(w)]["anzahl"] == 600 for w in C.FREIGABE_WERTE)


def test_stoerung_tabelle():
    zs = F.stoerung()["zellen"]
    vergleichbar = [z for z in zs if "0.0" in z["push"]]
    assert len(vergleichbar) == 18
    assert sum(z["push"]["0.0"]["urteil"] == "weniger" for z in vergleichbar) == 16
    ausnahmen = {(z["stoerung"], z["N"]): z["push"]["0.0"] for z in vergleichbar if z["push"]["0.0"]["urteil"] != "weniger"}
    assert set(ausnahmen) == {("engpass110", 8), ("engpass110", 12)}
    assert all(p["urteil"] == "mehr" for p in ausnahmen.values())
    assert [round(ausnahmen["engpass110", N]["verhaeltnis"], 3) for N in (8, 12)] == [1.007, 1.002]

    def bereich(st):
        return [z["push"]["0.0"]["verhaeltnis"] for z in vergleichbar if z["stoerung"] == st]

    assert spanne(bereich("ausfall10"), 2) == (0.76, 0.84)
    assert spanne(bereich("ausfall100"), 2) == (0.24, 0.28)
    assert spanne(bereich("engpass125"), 2) == (0.39, 0.97)
    assert [round(v, 2) for v in bereich("ruest")] == [0.83, 0.47]
    nahe = {(z["stoerung"], z["N"]) for z in vergleichbar if z["th"] > C.KAPAZITAET_WARNUNG * z["kapazitaet"]}
    assert nahe == {("engpass125", 19), ("engpass125", 27), ("ruest", 12)}


def test_streuung_tabelle():
    zs = F.stoerung()["streuung"]
    mit = [z for z in zs if "1.0" in z["push"]]
    assert len(zs) == 36 and len(mit) == 29 and all(z["push"]["1.0"]["urteil"] == "weniger" for z in mit)
    assert spanne([z["push"]["1.0"]["verhaeltnis"] for z in mit], 2) == (0.47, 0.91)
    takt = {(z["cv2"], z["N"]): (z, z["push"]["0.0"]) for z in zs if "0.0" in z["push"]}
    hoch = [v["verhaeltnis"] for z, v in takt.values() if z["th"] >= 0.75 - 1e-9]
    assert len(hoch) == 12 and spanne(hoch, 3) == (1.0, 1.016)
    assert [takt[1.0, N][1]["urteil"] for N in (2, 3)] == ["weniger"] * 2
    assert [round(takt[1.0, N][1]["verhaeltnis"], 3) for N in (2, 3)] == [0.982, 0.998]
    ab_vier = [takt[1.0, N][1] for N in (4, 6, 8, 12, 19, 27, 40)]
    assert all(v["urteil"] == "mehr" for v in ab_vier) and spanne([v["verhaeltnis"] for v in ab_vier], 3) == (1.004, 1.016)
    unter = [takt[4.0, N][1] for N in (2, 3, 4, 6, 8, 12, 19)]
    assert all(v["urteil"] == "weniger" for v in unter) and spanne([v["verhaeltnis"] for v in unter], 3) == (0.767, 0.998)
    assert [takt[4.0, N][1]["urteil"] for N in (27, 40)] == ["mehr"] * 2
    assert [round(takt[4.0, N][1]["verhaeltnis"], 3) for N in (27, 40)] == [1.007, 1.014]
    viertel = [v for k, (z, v) in takt.items() if k[0] == 0.25]
    assert len(viertel) == 9 and all(v["urteil"] == "mehr" for v in viertel) and spanne([v["verhaeltnis"] for v in viertel], 3) == (1.011, 1.033)
    for N in (2, 3):
        assert takt[0.0, N][1]["urteil"] == "gleich" and takt[0.0, N][1]["verhaeltnis"] == pytest.approx(1.0, abs=1e-6)
    groesser = {k for k, (z, v) in takt.items() if v["ct_std_urteil"] == "mehr"}
    assert groesser == {(0.25, 2), (0.25, 3)}
    assert [round(takt[0.25, N][0]["ct_std_c"], 2) for N in (2, 3)] == [1.06, 1.13]
    assert [round(takt[0.25, N][1]["ct_std_p"], 2) for N in (2, 3)] == [0.99, 1.07]
    assert all(v["ct_std_urteil"] == ("gleich" if k[0] == 0.0 else "weniger") for k, (z, v) in takt.items() if k not in groesser)


def test_pfadvergleich_und_nachfrage():
    p = M["pfadvergleich"]
    assert (p["szenarien"], p["abgangszeiten"], p["frueher"], p["deckel_nie_bindend"], p["weniger_im_system"]) == (400, 5385000, 0, 110, 0)
    a = M["nachfrage_anker"]["40"]
    assert (a["wiederholungen"], a["auftraege"]) == (300, 200000)
    assert [round(a[k], 1) for k in ("linie", "push_system", "system")] == [31.6, 36.1, 42.0]
    assert round(a["verhaeltnis_system"], 2) == 1.16 and a["frueher"] == 0
    assert [round(a[k], 1) for k in ("lz_mittel", "push_lz_mittel", "lz_std", "push_lz_std", "ct_std")] == [46.6, 40.1, 26.6, 20.0, 11.3]
    assert round(100 * (M["nachfrage_anker"]["60"]["verhaeltnis_system"] - 1), 1) == 1.2
    hundert = M["nachfrage_anker"]["100"]
    assert hundert["system_urteil"] == "mehr" and round(100 * (hundert["verhaeltnis_system"] - 1), 2) == 0.01
    live = M["live_nachfrage"]
    assert [round(live[k], 2) for k in ("min", "median", "max")] == [1.08, 1.14, 1.24] and live["ueber_eins"] == 40
    assert round(X.th_ausgeglichen(40, 4), 3) == 0.93
    kurz = E.wartezeit_lauf(4, 40, 1.0, 0.9, C.DEFAULT_SEED, reihe=False)
    assert kurz["frueher"] == 0 and 1.05 < kurz["system"].verhaeltnis < 1.3


def test_ueberlast_und_deckel():
    u = M["ueberlast"]["0.8|1.0"]
    assert [round(u[n]["th"], 3) for n in ("push_takt", "push_poisson", "conwip_satt", "conwip_nachfrage")] == [0.791, 0.791, 0.722, 0.746]
    assert [round(u[n]["linie"]) for n in ("push_takt", "push_poisson", "conwip_satt", "conwip_nachfrage")] == [2088, 2035, 27, 40]
    assert round(u["conwip_nachfrage"]["offen"]) == 2776
    q = M["ueberlast"]["0.8|0.25"]
    assert [round(q[n]["th"], 3) for n in ("push_takt", "conwip_satt", "conwip_nachfrage")] == [0.798, 0.778, 0.784]
    assert (round(q["conwip_nachfrage"]["offen"]), round(q["push_poisson"]["offen"])) == (2042, 1910)
    d = M["ueberlast"]["0.95|1.0"]
    assert (round(d["conwip_nachfrage"]["th"], 3), round(d["push_poisson"]["th"], 3)) == (0.884, 0.894)
    assert (round(d["conwip_nachfrage"]["offen"]), round(d["push_poisson"]["offen"])) == (301, 59)
    assert round(0.95 * X.th_ausgeglichen(40, 4), 3) == 0.884 and 0.8 * X.th_ausgeglichen(27, 4) == pytest.approx(0.72)
    for kappa in ("1.1", "1.25"):
        assert M["ueberlast"][f"{kappa}|1.0"]["conwip_satt"]["th"] > 0.95
    neu = E.kapazitaet_lauf(0.8, 1.0, C.TABELLEN_SEED, reihe=False)["systeme"]
    assert neu["conwip_satt"]["th"] == pytest.approx(0.72, abs=0.01)
    assert neu["conwip_nachfrage"]["offen"] > neu["push_poisson"]["offen"] > 1500
    dk = M["deckel_90"]
    assert (dk["0.25"]["deckel"], dk["1.0"]["deckel"]) == (9, 27)
    assert (round(dk["0.25"]["durchsatz_darunter"], 6), round(dk["0.25"]["durchsatz"], 6)) == (0.885131, 0.900253)
    assert dk["0.25"]["durchsatz"] >= 0.9 > dk["0.25"]["durchsatz_darunter"]
    assert dk["4.0"]["je_seed"] == {"2026": 101, "1": 101, "2": 101, "3": 104, "4": 102, "5": 99}


def test_einschwingen_zahlen():
    e = M["einschwingen"]
    for m in ("m4", "m8"):
        assert (e[m]["seeds"], e[m]["wiederholungen"]) == (100, 60)
    # im Mittel rund 1 % bzw. 2 % unter der Formel, einzelne 60er-Gruppen um mehrere Prozent nach beiden Seiten
    assert [round(100 * e[m]["defizit_mittel"], 1) for m in ("m4", "m8")] == [0.8, 1.9]
    assert [round(100 * e[m]["defizit_standardfehler"], 1) for m in ("m4", "m8")] == [0.2, 0.2]
    assert [(round(100 * e[m]["defizit_min"]), round(100 * e[m]["defizit_max"])) for m in ("m4", "m8")] == [(-5, 7), (-4, 7)]
    assert [(e[m]["unter_formel"], e[m]["ab_5_prozent"]) for m in ("m4", "m8")] == [(64, 4), (83, 5)]
    text = E.hinweis_einschwingen(0.95)
    assert "rund 1 % (4 Stationen) bzw. 2 % (8 Stationen)" in text and "bis zu rund 7 %" in text


AUSFALL_SOLL = {"8": (40, 0.24, 0.34), "27": (40, 0.19, 0.35)}


def test_ausfaelle_mit_langer_reparatur_in_kurzen_laeufen():
    a = M["ausfall_live"]
    assert [a[N]["vergleichbar"] for N in ("8", "27")] == [AUSFALL_SOLL[N][0] for N in ("8", "27")]
    for N in ("8", "27"):
        assert (round(a[N]["min"], 2), round(a[N]["max"], 2)) == AUSFALL_SOLL[N][1:]


def test_kanban_zahlen():
    tab = F.kanban()
    soll = {8: (35, 7, [1, 1, 2, 4], 0.841), 12: (165, 22, [1, 2, 4, 5], 0.822), 16: (455, 52, [1, 3, 5, 7], 0.808),
            20: (969, 101, [1, 3, 6, 10], 0.795)}
    for summe, (anzahl, unter, beste, wert) in soll.items():
        punkte = [(k, E.kanban_punkt(k)) for k in K.verteilungen(summe, 4)]
        assert len(punkte) == anzahl and sum(p["verhaeltnis"] < 1 for _, p in punkte) == unter
        assert min(abs(p["verhaeltnis"] - 1) for _, p in punkte) > 1e-6
        k, p = min(punkte, key=lambda t: t[1]["verhaeltnis"])
        assert list(k) == beste and round(p["verhaeltnis"], 3) == wert
        assert max(p["th"] for _, p in punkte) < X.th_ausgeglichen(summe, 4)
        assert tab["summen"][str(summe)]["beste"] == beste
    for s, z in tab["summen"].items():
        assert z["th_max"] < X.th_ausgeglichen(int(s), 4)
    assert (round(tab["summen"]["20"]["th_max"], 3), round(X.th_ausgeglichen(20, 4), 3)) == (0.815, 0.87)
    gleich = [E.kanban_punkt((k,) * 4)["verhaeltnis"] for k in range(2, 11)]
    eins = [E.kanban_punkt((1, k, k, k))["verhaeltnis"] for k in range(2, 11)]
    assert (round(100 * (min(gleich) - 1)), round(100 * (max(gleich) - 1))) == (14, 32)
    assert (round(100 * (1 - max(eins))), round(100 * (1 - min(eins)))) == (6, 13)
    for k in range(2, 11):
        a, b = E.kanban_punkt((k,) * 4), E.kanban_punkt((1, k, k, k))
        assert a["th"] == pytest.approx(b["th"], rel=1e-10) and a["bestand"] - b["bestand"] == pytest.approx(k - 1, abs=1e-8)


def test_readme_nennt_die_gepruften_zahlen():
    for text in ("5 385 000", "16 von 18", "29 vergleichbaren", "(1,3,6,10)", "101 von 969", "36 von 40", "0,884", "42,0", "99 bis 104",
                 "0,900253", "600 Wiederholungen"):
        assert text in README, text
    assert not re.search(r"TESTZAHL|TODO:", README)
    assert np.isfinite(X.verhaeltnis_poisson(2))
