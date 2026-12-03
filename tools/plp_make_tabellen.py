"""Rechnet die drei eingefrorenen Tabellen der Demo mit demselben Code wie die App.

    python tools/plp_make_tabellen.py            # alle drei schreiben
    python tools/plp_make_tabellen.py kanban     # nur eine (stationen, stoerung, kanban)
    python tools/plp_make_tabellen.py --check    # neu rechnen und mit den Dateien vergleichen (Simulationszahlen relativ 1e-9,
                                                 # Kettenwerte relativ 1e-9, Zählungen exakt), Rückgabewert 1 bei Abweichung

Simulationszahlen: Zufalls-Seed 2026, 600 Wiederholungen zu je 100 000 Aufträgen (stationen und stoerung brauchen zusammen
deutlich länger als eine halbe Stunde). Auf anderen Plattformen können sich letzte Stellen
unterscheiden (Logarithmen und Gamma-Quantile aus numpy/scipy)."""

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import plp_constants as C  # noqa: E402
import plp_evaluation as E  # noqa: E402
import plp_kanban as K  # noqa: E402

DATEIEN = {"stationen": "plp_tab_stationen.json", "stoerung": "plp_tab_stoerung.json", "kanban": "plp_tab_kanban.json"}
STOERUNG_N = (8, 12, 19, 27)
CV_N = (2, 3, 4, 6, 8, 12, 19, 27, 40)


def kopf(**extra):
    return {"zufalls_seed": C.TABELLEN_SEED, "wiederholungen": C.TABELLEN_WIEDERHOLUNGEN, "auftraege": C.TABELLEN_AUFTRAEGE,
            "einschwing_anteil": C.EINSCHWING_ANTEIL, **extra}


def melden(text):
    print("  " + text, flush=True)


def stationen():
    specs, stufen = [], []
    for cv2 in C.STATIONEN_CV2:
        for m in range(C.M_MIN, C.M_MAX + 1):
            for stufe in C.STUFEN:
                specs.append((m, stufe * (m - 1), cv2, "keine", (0.0, 1.0)))
                stufen.append(stufe)
    zellen = E.lange_zellen(specs, melden=melden)
    for zelle, stufe in zip(zellen, stufen):
        zelle["stufe"] = stufe
    return {"parameter": kopf(), "zellen": zellen}


def stoerung():
    gestoert = [(4, N, 1.0, st, (0.0, 1.0)) for st in C.STOERUNGEN[1:] for N in STOERUNG_N]
    streuung = [(4, N, cv2, "keine", (0.0, 1.0)) for cv2 in C.CV2_WERTE for N in CV_N]
    zellen = E.lange_zellen(gestoert + streuung, melden=melden)
    return {"parameter": kopf(m=4), "zellen": zellen[:len(gestoert)], "streuung": zellen[len(gestoert):]}


def kanban():
    verteilungen, summen = [], {}
    for s in range(C.KANBAN_M, C.KANBAN_SUMME_TABELLE + 1):
        zeilen = []
        for k in K.verteilungen(s, C.KANBAN_M):
            p = E.kanban_punkt(k)
            zeilen.append((p["verhaeltnis"], p["th"], p["bestand"], list(k)))
            verteilungen.append(list(k) + [p["th"], p["bestand"]])
        beste = min(zeilen)
        summen[str(s)] = {
            "anzahl": len(zeilen), "unter_eins": sum(z[0] < 1 for z in zeilen), "knapp_an_eins": sum(abs(z[0] - 1) < 1e-6 for z in zeilen),
            "beste": beste[3], "beste_verh": beste[0], "beste_th": beste[1], "beste_bestand": beste[2],
            "th_max": max(z[1] for z in zeilen),
        }
    gleich = {}
    for k in range(C.K_MIN, C.K_MAX + 1):
        a, b = E.kanban_punkt((k,) * 4), E.kanban_punkt((1, k, k, k))
        gleich[str(k)] = {"th": a["th"], "bestand": a["bestand"], "verhaeltnis": a["verhaeltnis"], "bestand_eins": b["bestand"],
                          "th_eins": b["th"], "verhaeltnis_eins": b["verhaeltnis"]}
    return {"spalten": ["k1", "k2", "k3", "k4", "durchsatz", "bestand"], "summen": summen, "gleich": gleich, "verteilungen": verteilungen}


RECHNER = {"stationen": stationen, "stoerung": stoerung, "kanban": kanban}


def abweichungen(neu, alt, pfad="", tol=1e-9):
    if isinstance(neu, dict):
        if set(neu) != set(alt):
            return [f"{pfad}: Schlüssel {sorted(set(neu) ^ set(alt))}"]
        return [f for k in neu for f in abweichungen(neu[k], alt[k], f"{pfad}/{k}", tol)]
    if isinstance(neu, list):
        if len(neu) != len(alt):
            return [f"{pfad}: Länge {len(neu)} gegen {len(alt)}"]
        return [f for i, (a, b) in enumerate(zip(neu, alt)) for f in abweichungen(a, b, f"{pfad}/{i}", tol)]
    if isinstance(neu, float) or isinstance(alt, float):
        return [] if math.isclose(neu, alt, rel_tol=tol, abs_tol=1e-9) else [f"{pfad}: {neu!r} gegen {alt!r}"]
    return [] if neu == alt else [f"{pfad}: {neu!r} gegen {alt!r}"]


def main(argv):
    pruefen = "--check" in argv
    namen = [a for a in argv if a in DATEIEN] or list(DATEIEN)
    schlecht = 0
    for name in namen:
        t = time.perf_counter()
        neu = json.loads(json.dumps(RECHNER[name]()))
        ziel = ROOT / DATEIEN[name]
        if pruefen:
            fehler = abweichungen(neu, json.loads(ziel.read_text(encoding="utf-8")))
            schlecht += bool(fehler)
            print(f"{ziel.name}: {'gleich' if not fehler else f'{len(fehler)} Abweichungen, z. B. {fehler[:3]}'} ({time.perf_counter() - t:.0f} s)")
        else:
            ziel.write_text(json.dumps(neu, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
            print(f"{ziel.name} geschrieben ({time.perf_counter() - t:.0f} s)")
    return 1 if schlecht else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
