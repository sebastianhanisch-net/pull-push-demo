"""Kanban-Linie exakt: Markov-Kette für exponentielle Zeiten (Rate 1), Blockieren nach der Bedienung, Station 1 gesättigt.

Station i hält höchstens K[i] Aufträge (wartend, in Bedienung und fertig, aber blockiert). Station 1 hat immer Arbeit und hält deshalb
immer K[0] Aufträge. Zustand: (n_1..n_m, b_1..b_{m-1}); b_i = 1: der vorderste Auftrag an Station i ist fertig und wartet, weil Station i+1
voll ist. Bestand und Durchsatz zählen alle Aufträge an den Stationen, auch die vor Station 1 wartenden."""

import numpy as np

import plp_exakt as X


def _weiter(n, b, i):
    """Der vorderste Auftrag verlässt Station i; blockierte Vorgänger rücken nach (n und b werden geändert)."""
    m = len(n)
    n[i] -= 1
    if i < m - 1:
        b[i] = 0
        n[i + 1] += 1
    if i == 0:
        n[0] += 1                       # die Quelle füllt sofort auf
    elif b[i - 1]:
        _weiter(n, b, i - 1)


def zustaende(K):
    """Alle erreichbaren Zustände und die Übergänge (von, nach, Station, die fertig wird)."""
    m = len(K)
    start = (tuple([K[0]] + [0] * (m - 1)), tuple([0] * (m - 1)))
    nummer = {start: 0}
    liste = [start]
    uebergaenge = []
    k = 0
    while k < len(liste):
        n0, b0 = liste[k]
        for i in range(m):
            if n0[i] == 0 or (i < m - 1 and b0[i]):
                continue
            n, b = list(n0), list(b0)
            if i < m - 1 and n[i + 1] >= K[i + 1]:
                b[i] = 1
            else:
                _weiter(n, b, i)
            ziel = (tuple(n), tuple(b))
            if ziel not in nummer:
                nummer[ziel] = len(liste)
                liste.append(ziel)
            uebergaenge.append((k, nummer[ziel], i))
        k += 1
    return liste, uebergaenge


def kette(K):
    """Gleichgewicht der Kette. Rückgabe: dict mit th (Aufträge je Minute), bestand (Zeitmittel), zustaende."""
    import scipy.sparse as sp                     # nur hier gebraucht: kürzerer Start der App
    from scipy.sparse.linalg import spsolve

    liste, uebergaenge = zustaende(K)
    z = len(liste)
    von = np.array([u[0] for u in uebergaenge])
    nach = np.array([u[1] for u in uebergaenge])
    raten = np.ones(len(uebergaenge))
    aus = np.bincount(von, weights=raten, minlength=z)
    # Gleichungen pi Q = 0 als Q^T pi = 0; die erste Zeile wird durch die Normierung ersetzt
    zeilen = np.concatenate([nach, np.arange(z)])
    spalten = np.concatenate([von, np.arange(z)])
    werte = np.concatenate([raten, -aus])
    behalten = zeilen != 0
    zeilen = np.concatenate([zeilen[behalten], np.zeros(z, dtype=int)])
    spalten = np.concatenate([spalten[behalten], np.arange(z)])
    werte = np.concatenate([werte[behalten], np.ones(z)])
    A = sp.csc_matrix((werte, (zeilen, spalten)), shape=(z, z))
    b = np.zeros(z)
    b[0] = 1.0
    pi = np.atleast_1d(spsolve(A, b))
    bestand = float(pi @ np.array([sum(s[0]) for s in liste]))
    th = float(pi[np.array([s[0][-1] > 0 for s in liste])].sum())
    return {"th": th, "bestand": bestand, "zustaende": z}


def verteilungen(summe: int, m: int):
    """Alle Verteilungen von `summe` Karten auf m Stationen mit mindestens einer Karte je Station (lexikographisch)."""
    if m == 1:
        if summe >= 1:
            yield (summe,)
        return
    for erste in range(1, summe - m + 2):
        for rest in verteilungen(summe - erste, m - 1):
            yield (erste,) + rest


def vergleich(th: float, bestand: float, m: int):
    """Bestand Kanban durch Bestand CONWIP beim selben Durchsatz (CONWIP rechnerisch auf nicht ganzzahlige Deckel fortgesetzt)."""
    conwip = X.conwip_bei_durchsatz(th, m)
    return conwip, bestand / conwip
