"""Zusatzmessungen für die README, mit demselben Code wie die App. Ergebnis: plp_messung.json (im Wurzelordner).

    python tools/plp_messung.py            # alles messen und schreiben (länger als eine Viertelstunde)
    python tools/plp_messung.py --check    # neu messen und mit der Datei vergleichen (relativ 1e-9, Zählungen exakt)
    python tools/plp_messung.py NAME ...   # nur die genannten Abschnitte (die übrigen bleiben)

Die Tabellen zu Stationszahl, Störungen, Streuung und Kanban stehen in plp_tab_*.json (tools/plp_make_tabellen.py)."""

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import plp_constants as C  # noqa: E402
import plp_evaluation as E  # noqa: E402
import plp_exakt as X  # noqa: E402
import plp_linie as L  # noqa: E402
import plp_zufall as Z  # noqa: E402
from plp_make_tabellen import abweichungen  # noqa: E402
from plp_rng import gleich, schluessel  # noqa: E402

ZIEL = ROOT / "plp_messung.json"
SEED = C.TABELLEN_SEED


def pfadvergleich(szenarien=400, auftraege=3000):
    """Nachfragegetriebenes CONWIP gegen Push in zufälligen Linien: Abgänge je Auftrag und Station vergleichen."""
    u = gleich(schluessel(SEED, 900), szenarien * 12).reshape(szenarien, 12)
    verglichen = frueher = nie = weniger_system = 0
    for s in range(szenarien):
        z = u[s]
        m = 1 + int(z[0] * 8)
        cv2 = C.CV2_WERTE[int(z[1] * 4)]
        N = 1 + int(z[2] * 40)
        r = 0.3 + 0.9 * z[3]
        stoerung = C.STOERUNGEN[int(z[4] * 6)]
        S = Z.dauern(SEED + 1000 + s, 1, auftraege, m, cv2, stoerung)
        A = Z.freigaben(SEED + 1000 + s, 1, auftraege, r, 1.0 if s % 2 == 0 else 0.0, zweck=Z.ZWECK_NACHFRAGE)
        Dp = L.push(A, S)
        R, Dc = L.conwip(A, S, N)
        verglichen += Dc.size
        frueher += int(np.sum(Dc < Dp - E.FRUEHER_TOL))
        nie += int(np.array_equal(R, A))
        t0, t1 = A[:, auftraege // 10], A[:, -1]
        weniger_system += int(L.flaeche(A, Dc[:, :, -1], t0, t1)[0] < L.flaeche(A, Dp[:, :, -1], t0, t1)[0] - 1e-8)
    return {"szenarien": szenarien, "abgangszeiten": verglichen, "frueher": frueher, "deckel_nie_bindend": nie,
            "weniger_im_system": weniger_system}


def melden(text):
    print("  " + text, flush=True)


def hohe_streuung():
    """Dauern mit cv² = 4 über die Stationszahl: Verhältnis CONWIP / getaktet (Datenmenge der vorgerechneten Tabellen)."""
    specs, stufen = [], []
    for m in (2, 3, 4, 6, 8):
        for stufe in C.STUFEN:
            specs.append((m, stufe * (m - 1), 4.0, "keine", (0.0,)))
            stufen.append(stufe)
    zellen = E.lange_zellen(specs, melden=melden)
    for zelle, stufe in zip(zellen, stufen):
        zelle["stufe"] = stufe
    return zellen


def freigabestreuung():
    """Verhältnis CONWIP / Push über die Streuung der Freigabeabstände, Deckel 9 (m - 1), exponentiell."""
    ms = (2, 4, 8)
    zellen = E.lange_zellen([(m, 9 * (m - 1), 1.0, "keine", C.FREIGABE_WERTE) for m in ms], melden=melden)
    return {str(m): {k: {x: v[x] for x in ("verhaeltnis", "differenz", "halbbreite", "bestand_p", "conwip_weniger", "anzahl", "urteil")}
                     for k, v in z["push"].items()} for m, z in zip(ms, zellen)}


def einzellaeufe(seeds=40):
    """Ein Lauf je Zufalls-Seed mit 20 000 Aufträgen: wie weit streut das Verhältnis?"""
    out = {}
    for m, N in ((2, 9), (4, 27)):
        werte = {0.0: [], 1.0: []}
        for s in range(seeds):
            lauf = E.durchsatz_lauf(m, N, 1.0, "keine", s, (0.0, 1.0), wiederholungen=1)
            for f in werte:
                werte[f].append(float(lauf["conwip"]["linie"][0] / lauf["push"][f]["linie"][0]))
        out[f"m{m}"] = {str(f): {"min": min(v), "median": float(np.median(v)), "max": max(v), "unter_eins": sum(x < 1 for x in v),
                                 "anzahl": seeds} for f, v in werte.items()}
    return out


def live_urteile(seeds=40):
    """Das Verdikt der App (12 Wiederholungen zu je 20 000 Aufträgen) über 40 Zufalls-Seeds, mit der halben Breite des Intervalls.

    halbbreite_median: halbe Breite des 95-%-Intervalls relativ zum Push-Bestand; se_aus_intervall: die Standardabweichung, die dieses
    Intervall unterstellt (halbe Breite durch das t-Quantil); sd_zwischen_seeds: tatsächliche Standardabweichung des Verhältnisses
    über die Zufalls-Seeds."""
    out = {}
    for name, m, N, f in (("takt_m2", 2, 9, 0.0), ("takt_m4_N9", 4, 9, 0.0), ("takt_m4", 4, 27, 0.0), ("takt_m4_N57", 4, 57, 0.0),
                          ("takt_m8", 8, 63, 0.0), ("poisson_m4", 4, 27, 1.0)):
        urteile, verh, halb = [], [], []
        for s in range(seeds):
            z = E.zusammenfassung(E.durchsatz_lauf(m, N, 1.0, "keine", s, (f,)), f)["bestand"]
            urteile.append(z.urteil)
            verh.append(z.verhaeltnis)
            halb.append(z.halbbreite / z.mittel_b)
        out[name] = {"m": m, "N": N, "weniger": urteile.count("weniger"), "gleich": urteile.count("gleich"), "mehr": urteile.count("mehr"),
                     "min": min(verh), "max": max(verh), "anzahl": seeds, "halbbreite_median": float(np.median(halb)),
                     "sd_zwischen_seeds": float(np.std(verh, ddof=1)),
                     "se_aus_intervall": float(np.median(halb)) / E.t_quantil(C.WIEDERHOLUNGEN - 1)}
    return out


def einschwingen(seeds=100, wiederholungen=60):
    """Push mit Poisson-Nachfrage an der größten Last der App (0,95), Live-Länge, gegen die exakte Jackson-Formel.

    Je Zufalls-Seed 1 bis 100 eine Gruppe von 60 Läufen. defizit = 1 - Mittel / exakt (positiv: unter der Formel)."""
    out = {}
    for m in (4, 8):
        exakt = X.push_poisson_bestand(np.ones(m), C.R_MAX)
        gruppen = []
        for seed in range(1, seeds + 1):
            S = Z.dauern(seed, wiederholungen, C.AUFTRAEGE, m, 1.0)
            A = Z.freigaben(seed, wiederholungen, C.AUFTRAEGE, C.R_MAX, 1.0, zweck=Z.ZWECK_NACHFRAGE)
            D = L.push(A, S)[:, :, -1]
            gruppen.append(float(L.kennzahlen(A, A, D, L.warmlauf(C.AUFTRAEGE, C.EINSCHWING_ANTEIL))["linie"].mean()))
        defizit = 1.0 - np.array(gruppen) / exakt
        out[f"m{m}"] = {"exakt": exakt, "seeds": seeds, "wiederholungen": wiederholungen, "defizit_mittel": float(defizit.mean()),
                        "defizit_standardfehler": float(defizit.std(ddof=1) / np.sqrt(seeds)), "defizit_min": float(defizit.min()),
                        "defizit_max": float(defizit.max()), "unter_formel": int(np.sum(defizit > 0)),
                        "ab_5_prozent": int(np.sum(defizit >= 0.05))}
    return out


def ausfall_live(seeds=40):
    """Reparaturen von 100 min bei m = 4: das Verhältnis der Live-Rechnung (12 Wiederholungen zu je 20 000 Aufträgen) über 40 Zufalls-Seeds."""
    out = {}
    for N in (8, 27):
        verh = []
        for s in range(seeds):
            z = E.zusammenfassung(E.durchsatz_lauf(4, N, 1.0, "ausfall100", s, (0.0,)), 0.0)
            if z is not None:
                verh.append(z["bestand"].verhaeltnis)
        out[str(N)] = {"min": min(verh), "median": float(np.median(verh)), "max": max(verh), "vergleichbar": len(verh), "anzahl": seeds}
    return out


def live_nachfrage(seeds=40):
    """Die Live-Rechnung „Wartezeit vor der Linie“ (m = 4, Nachfrage 0,9, Deckel 40) über 40 Zufalls-Seeds."""
    verh = [E.wartezeit_lauf(4, 40, 1.0, 0.9, s, reihe=False)["system"].verhaeltnis for s in range(seeds)]
    return {"min": min(verh), "median": float(np.median(verh)), "max": max(verh), "ueber_eins": sum(v > 1 for v in verh), "anzahl": seeds}


def nachfrage_anker(wiederholungen=300, n=200000):
    """Nachfragegetriebenes CONWIP, m = 4, exponentiell, Nachfrage 0,9: 300 Wiederholungen zu je 200 000 Aufträgen, in Blöcken."""
    out = {}
    for N in (40, 60, 100):
        teile = [E.wartezeit_lauf(4, N, 1.0, 0.9, SEED, wiederholungen=C.TABELLEN_BLOCK, n=n, reihe=False, erste=a)
                 for a in range(0, wiederholungen, C.TABELLEN_BLOCK)]
        c, p = ({k: np.concatenate([t[s][k] for t in teile]) for k in teile[0][s]} for s in ("conwip", "push"))
        system = E.paarvergleich(c["system"], p["system"])
        out[str(N)] = {
            "wiederholungen": len(c["system"]), "auftraege": n,
            "push_system": float(p["system"].mean()), "linie": float(c["linie"].mean()), "system": float(c["system"].mean()),
            "verhaeltnis_system": system.verhaeltnis, "halbbreite_rel": system.halbbreite / system.mittel_b, "system_urteil": system.urteil,
            "frueher": sum(t["frueher"] for t in teile),
            "push_lz_mittel": float(p["lz_mittel"].mean()), "push_lz_std": float(p["lz_std"].mean()),
            "lz_mittel": float(c["lz_mittel"].mean()), "lz_std": float(c["lz_std"].mean()),
            "ct_mittel": float(c["ct_mittel"].mean()), "ct_std": float(c["ct_std"].mean()),
        }
        melden(f"Deckel {N} fertig")
    return out


def ueberlast():
    """Alle Stufen von kappa, beide Streuungen (12 Wiederholungen, Horizont 20 000 Minuten)."""
    return {f"{k}|{cv2}": E.kapazitaet_lauf(k, cv2, SEED, reihe=False)["systeme"] for k in C.KAPPA_WERTE for cv2 in C.CV2_KAPPA_WERTE}


def deckel_90(seeds=(SEED, 1, 2, 3, 4, 5), wiederholungen=12):
    """Kleinster Deckel mit 90 % der Kapazität (m = 4), je Streuung der Dauern.

    cv² = 1: Formel. cv² = 0,25 (Erlang-4): exakte Markov-Kette über die Phasen. cv² = 4: Simulation (12 Wiederholungen zu je 100 000
    Aufträgen) je Zufalls-Seed; der Durchsatz ändert sich dort je zusätzlichem Auftrag so wenig, dass die Zahl vom Seed abhängt."""
    N = 1
    while X.th_erlang(N, 4, 4) < 0.9:
        N += 1
    out = {"0.25": {"deckel": N, "durchsatz": X.th_erlang(N, 4, 4), "durchsatz_darunter": X.th_erlang(N - 1, 4, 4)},
           "1.0": {"deckel": X.deckel_fuer_anteil(0.9, 4)}}
    warm = L.warmlauf(C.TABELLEN_AUFTRAEGE, C.EINSCHWING_ANTEIL)
    je_seed = {}
    for seed in seeds:
        S = Z.dauern(seed, wiederholungen, C.TABELLEN_AUFTRAEGE, 4, 4.0)
        null = np.zeros(S.shape[:2])

        def th(N):
            R, D = L.conwip(null, S, N)
            return float(L.kennzahlen(null, R, D[:, :, -1], warm, takt=N)["th"].mean())

        unten, oben = 1, 400                       # Durchsatz wächst monoton mit dem Deckel (gleiche Dauern)
        while unten < oben:
            mitte = (unten + oben) // 2
            if th(mitte) >= 0.9:
                oben = mitte
            else:
                unten = mitte + 1
        je_seed[str(seed)] = unten
        melden(f"cv² = 4, Zufalls-Seed {seed}: {unten}")
    out["4.0"] = {"je_seed": je_seed, "wiederholungen": wiederholungen}
    return out


MESSUNGEN = {
    "pfadvergleich": pfadvergleich, "hohe_streuung": hohe_streuung, "freigabestreuung": freigabestreuung, "einzellaeufe": einzellaeufe,
    "live_urteile": live_urteile, "einschwingen": einschwingen, "nachfrage_anker": nachfrage_anker, "ausfall_live": ausfall_live,
    "live_nachfrage": live_nachfrage, "ueberlast": ueberlast, "deckel_90": deckel_90,
}


def main(argv):
    namen = [a for a in argv if a in MESSUNGEN] or list(MESSUNGEN)
    neu = {}
    for name in namen:
        t = time.perf_counter()
        neu[name] = MESSUNGEN[name]()
        print(f"{name}: {time.perf_counter() - t:.0f} s", flush=True)
    neu = json.loads(json.dumps(neu))
    if "--check" in argv:
        alt = json.loads(ZIEL.read_text(encoding="utf-8"))
        fehler = abweichungen(neu, alt if len(namen) == len(MESSUNGEN) else {k: alt[k] for k in namen})
        print("gleich" if not fehler else f"{len(fehler)} Abweichungen, z. B. {fehler[:5]}")
        return 1 if fehler else 0
    alt = json.loads(ZIEL.read_text(encoding="utf-8")) if len(namen) < len(MESSUNGEN) else {}
    zusammen = {k: neu[k] if k in neu else alt[k] for k in MESSUNGEN}
    ZIEL.write_text(json.dumps(zusammen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{ZIEL.name} geschrieben")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
