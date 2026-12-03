"""Orakel: jede Größe auf einem anderen Weg aus den Regeln der Linie neu bestimmt.

* Rekursionen (Push, CONWIP, Kanban) gegen eine Ereignissimulation mit Ereignisliste.
* Durchsatz des geschlossenen Netzes: volle Markov-Kette und Faltung nach Buzen.
* Push in festem Takt, eine Station: D/M/1. Push mit Poisson-Abständen: Jackson.
* Nachfragegetriebenes CONWIP: volle Markov-Kette mit Warteraum.
* Kanban: eigene Kette mit Brüchen; Rekursion als Simulation; Sonderfall zwei Stationen (B + 2)/(B + 3).
* Bestand als Fläche, als Summe der Verweilzeiten und als Mittel über zufällige Abtastzeitpunkte."""

import heapq
from collections import deque
from fractions import Fraction
from itertools import product

import numpy as np
import pytest

import plp_constants as C
import plp_evaluation as E
import plp_exakt as X
import plp_kanban as K
import plp_linie as L
import plp_zufall as Z


# --- Ereignissimulation ----------------------------------------------------------------------------------------------------------------

def ereignissimulation(A, S, N=None, karten=None):
    """A: Zeitpunkte, ab denen Aufträge bereitstehen; S: (n, m). N: CONWIP-Deckel; karten: Kanban. Rückgabe (R, D)."""
    n, m = len(S), len(S[0])
    warte = [deque() for _ in range(m)]
    arbeitet, fertig = [None] * m, [None] * m
    R, D = np.full(n, np.nan), np.full((n, m), np.nan)
    ereignisse = [(float(a), -1) for a in A]                 # (Zeit, Station); -1 = ein Auftrag steht bereit
    heapq.heapify(ereignisse)
    naechster, in_linie = 0, 0

    def belegt(i):
        return len(warte[i]) + (arbeitet[i] is not None) + (fertig[i] is not None)

    while ereignisse:
        t = ereignisse[0][0]
        weiter = True
        while weiter:
            weiter = False
            while ereignisse and ereignisse[0][0] <= t:
                _, i = heapq.heappop(ereignisse)
                if i >= 0:
                    fertig[i], arbeitet[i] = arbeitet[i], None
                weiter = True
            for i in range(m - 1, -1, -1):                   # fertige Aufträge weitergeben, hinten zuerst
                if fertig[i] is not None and (i == m - 1 or karten is None or belegt(i + 1) < karten[i + 1]):
                    j, fertig[i] = fertig[i], None
                    D[j, i] = t
                    if i < m - 1:
                        warte[i + 1].append(j)
                    else:
                        in_linie -= 1
                    weiter = True
            while (naechster < n and A[naechster] <= t and (N is None or in_linie < N) and (karten is None or belegt(0) < karten[0])):
                warte[0].append(naechster)
                R[naechster] = t
                naechster += 1
                in_linie += 1
                weiter = True
            for i in range(m):
                if arbeitet[i] is None and fertig[i] is None and warte[i]:
                    arbeitet[i] = warte[i].popleft()
                    heapq.heappush(ereignisse, (t + float(S[arbeitet[i]][i]), i))
                    weiter = True
    return R, D


def _instanz(seed):
    rng = np.random.default_rng(seed)
    m = int(rng.integers(1, 6))
    n = int(rng.integers(5, 60))
    if seed % 2:
        S = rng.integers(0, 4, size=(n, m)).astype(float)    # ganze Zahlen: viele Gleichstände
        A = np.sort(rng.integers(0, 2 * n, size=n)).astype(float)
    else:
        S = rng.exponential(size=(n, m))
        A = np.cumsum(rng.exponential(size=n))
    if seed % 5 == 0:
        A = np.zeros(n)                                      # gesättigt
    return rng, m, n, A, S


def test_push_und_conwip_gegen_ereignissimulation():
    for seed in range(60):
        rng, m, n, A, S = _instanz(seed)
        R, D = ereignissimulation(A, S)
        np.testing.assert_allclose(L.push(A[None], S[None])[0], D, atol=1e-9, err_msg=str(seed))
        N = int(rng.integers(1, 12))
        R, D = ereignissimulation(A, S, N=N)
        Rd, Dd = L.conwip(A[None], S[None], N)
        np.testing.assert_allclose(Dd[0], D, atol=1e-9, err_msg=str(seed))
        np.testing.assert_allclose(Rd[0], R, atol=1e-9, err_msg=str(seed))


def test_kanban_gegen_ereignissimulation():
    for seed in range(60):
        rng, m, n, A, S = _instanz(seed)
        karten = tuple(int(x) for x in rng.integers(1, 4, size=m))
        R, D = ereignissimulation(A, S, karten=karten)
        Rd, V = L.kanban(A, S, karten)
        np.testing.assert_allclose(V, D, atol=1e-9, err_msg=f"{seed} {karten}")
        np.testing.assert_allclose(Rd, R, atol=1e-9, err_msg=f"{seed} {karten}")


# --- geschlossenes Netz --------------------------------------------------------------------------------------------------------------

def _kompositionen(summe, m):
    return [z for z in product(range(summe + 1), repeat=m) if sum(z) == summe]


def _stationaer(zustaende, uebergaenge):
    nummer = {z: k for k, z in enumerate(zustaende)}
    Q = np.zeros((len(zustaende), len(zustaende)))
    for von, nach, rate in uebergaenge:
        Q[nummer[von], nummer[nach]] += rate
        Q[nummer[von], nummer[von]] -= rate
    A = np.vstack([Q.T, np.ones(len(zustaende))])
    b = np.zeros(len(zustaende) + 1)
    b[-1] = 1
    return np.linalg.lstsq(A, b, rcond=None)[0]


def kette_geschlossen(mittel, N):
    m = len(mittel)
    zustaende = _kompositionen(N, m)
    uebergaenge = []
    for z in zustaende:
        for i in range(m):
            if z[i]:
                neu = list(z)
                neu[i] -= 1
                neu[(i + 1) % m] += 1
                uebergaenge.append((z, tuple(neu), 1 / mittel[i]))
    pi = _stationaer(zustaende, uebergaenge)
    return float(sum(p / mittel[-1] for p, z in zip(pi, zustaende) if z[-1]))


def buzen(mittel, N):
    G = [1.0] + [0.0] * N
    for d in mittel:
        for k in range(1, N + 1):
            G[k] += d * G[k - 1]
    return G[N - 1] / G[N]


def test_mva_gegen_volle_kette_und_buzen():
    assert kette_geschlossen([1, 1, 1], 2) == pytest.approx(0.5)             # Handbeispiel zur Prüfung des Orakels
    assert buzen([1, 2], 2) == pytest.approx(3 / 7)
    rng = np.random.default_rng(3)
    for _ in range(40):
        m = int(rng.integers(2, 5))
        N = int(rng.integers(1, 7))
        mittel = rng.uniform(0.3, 2.0, size=m)
        TH, _ = X.mva(mittel, N)
        assert TH[N] == pytest.approx(kette_geschlossen(mittel, N), rel=1e-9)
        assert TH[N] == pytest.approx(buzen(mittel, N), rel=1e-9)


def test_erlang_kette_gegen_formel_und_simulation():
    """Phasenkette (Dauern aus k exponentiellen Anteilen): k = 1 gegen Buzen, ein Auftrag gegen 1/m, sonst gegen eine Simulation mit
    unabhängig gezogenen Gamma-Dauern."""
    for m, N in ((2, 3), (3, 4), (4, 5)):
        assert X.th_erlang(N, m, 1) == pytest.approx(buzen([1.0] * m, N), rel=1e-10)
    assert X.th_erlang(1, 4, 4) == pytest.approx(0.25, rel=1e-10)                     # ein Auftrag allein: 4 Minuten je Umlauf
    for m, N, k in ((2, 2, 2), (3, 4, 4)):
        S = np.random.default_rng(11).gamma(k, 1.0 / k, size=(40, 20000, m))
        R, D = L.conwip(np.zeros((40, 20000)), S, N)
        th = L.kennzahlen(np.zeros((40, 20000)), R, D[:, :, -1], 2000, takt=N)["th"]
        se = th.std(ddof=1) / np.sqrt(len(th))
        assert abs(th.mean() - X.th_erlang(N, m, k)) < 4 * se + 2e-4, (m, N, k)


def test_conwip_simulation_gegen_formel():
    for m, N in ((2, 3), (4, 9), (4, 27), (8, 21)):
        S = Z.dauern(101, 20, 20000, m, 1.0)
        R, D = L.conwip(np.zeros((20, 20000)), S, N)
        th = L.kennzahlen(np.zeros((20, 20000)), R, D[:, :, -1], 2000, takt=N)["th"]
        se = th.std(ddof=1) / np.sqrt(len(th))
        assert abs(th.mean() - N / (N + m - 1)) < 4 * se + 1e-3, (m, N)


# --- offene Linien -----------------------------------------------------------------------------------------------------------------------

def test_getaktete_station_gegen_dm1():
    # D/M/1: sigma = exp(-(1 - sigma) / r), mittlere Zahl im System r / (1 - sigma)
    for r in (0.5, 0.7, 0.9):
        sigma = 0.5
        for _ in range(500):
            sigma = np.exp(-(1 - sigma) / r)
        S = Z.dauern(5, 20, 20000, 1, 1.0)
        A = Z.freigaben(5, 20, 20000, r, 0.0)
        werte = L.kennzahlen(A, A, L.push(A, S)[:, :, -1], 2000)["linie"]
        assert werte.mean() == pytest.approx(r / (1 - sigma), rel=0.03 if r < 0.9 else 0.05)


def test_poisson_push_gegen_jackson():
    for m, r, st in ((2, 0.6, "keine"), (4, 0.75, "keine"), (4, 0.6, "engpass125")):
        S = Z.dauern(8, 20, 20000, m, 1.0, st)
        A = Z.freigaben(8, 20, 20000, r, 1.0)
        werte = L.kennzahlen(A, A, L.push(A, S)[:, :, -1], 2000)["linie"]
        assert werte.mean() == pytest.approx(X.push_poisson_bestand(Z.stationsmittel(m, st), r), rel=0.04), (m, r, st)


def test_einschwingzeit_an_der_groessten_last():
    """Größte Last der App (0,95), mindestens 50 Läufe: lange Läufe treffen die Formel; ein Mittel über 60 kurze Läufe schwankt um mehrere
    Prozent (die App weist darauf hin; über viele Zufalls-Seeds gemessen in plp_messung.json, „einschwingen“)."""
    exakt = X.push_poisson_bestand(np.ones(4), C.R_MAX)
    S = Z.dauern(C.TABELLEN_SEED, 60, C.AUFTRAEGE, 4, 1.0)
    A = Z.freigaben(C.TABELLEN_SEED, 60, C.AUFTRAEGE, C.R_MAX, 1.0, zweck=Z.ZWECK_NACHFRAGE)
    live = L.kennzahlen(A, A, L.push(A, S)[:, :, -1], L.warmlauf(C.AUFTRAEGE, C.EINSCHWING_ANTEIL))["linie"].mean()
    assert 0.88 * exakt < live < 1.08 * exakt
    n = 200000
    S = Z.dauern(C.TABELLEN_SEED, 50, n, 4, 1.0)
    A = Z.freigaben(C.TABELLEN_SEED, 50, n, C.R_MAX, 1.0, zweck=Z.ZWECK_NACHFRAGE)
    lang = L.kennzahlen(A, A, L.push(A, S)[:, :, -1], n // 10)["linie"]
    assert abs(lang.mean() - exakt) < 4 * lang.std(ddof=1) / np.sqrt(50)
    assert E.hinweis_einschwingen(C.R_MAX) is not None


# --- nachfragegetriebenes CONWIP ------------------------------------------------------------------------------------------------------

def kette_nachfrage(m, N, r, warteraum=400):
    """Zustand (Aufträge je Station, Zahl im Warteraum). Rückgabe: mittlere Zahl in der Linie und insgesamt."""
    linien = [z for z in product(range(N + 1), repeat=m) if sum(z) <= N]
    zustaende = [(z, 0) for z in linien if sum(z) < N] + [(z, q) for z in linien if sum(z) == N for q in range(warteraum + 1)]
    uebergaenge = []
    for z, q in zustaende:
        if sum(z) < N:
            uebergaenge.append(((z, q), ((z[0] + 1,) + z[1:], q), r))
        elif q < warteraum:
            uebergaenge.append(((z, q), (z, q + 1), r))
        for i in range(m):
            if not z[i]:
                continue
            neu = list(z)
            neu[i] -= 1
            qn = q
            if i + 1 < m:
                neu[i + 1] += 1
            elif q:
                neu[0] += 1
                qn = q - 1
            uebergaenge.append(((z, q), (tuple(neu), qn), 1.0))
    from scipy.sparse import coo_matrix, csc_matrix
    from scipy.sparse.linalg import spsolve

    nummer = {s: k for k, s in enumerate(zustaende)}
    k = len(zustaende)
    zeilen = [nummer[b] for a, b, _ in uebergaenge] + [nummer[a] for a, _, _ in uebergaenge]
    spalten = [nummer[a] for a, _, _ in uebergaenge] * 2
    werte = [x for _, _, x in uebergaenge] + [-x for _, _, x in uebergaenge]
    Q = coo_matrix((werte, (zeilen, spalten)), shape=(k, k)).tolil()
    Q[0, :] = 1
    b = np.zeros(k)
    b[0] = 1
    pi = spsolve(csc_matrix(Q), b)
    linie = float(sum(p * sum(z) for p, (z, _) in zip(pi, zustaende)))
    insgesamt = float(sum(p * (sum(z) + q) for p, (z, q) in zip(pi, zustaende)))
    return linie, insgesamt


def test_nachfragegetrieben_gegen_volle_kette():
    # Handbeispiel (Pollaczek-Chintschin): zwei Stationen, Deckel 1, Nachfrage 2/5: 4/5 in der Linie, 16/5 insgesamt; Push 4/3
    linie, insgesamt = kette_nachfrage(2, 1, 0.4)
    assert linie == pytest.approx(0.8, rel=1e-9) and insgesamt == pytest.approx(3.2, rel=1e-9)
    assert X.push_poisson_bestand([1, 1], 0.4) == pytest.approx(4 / 3)
    for m, N, r in ((2, 1, 0.4), (2, 4, 0.6), (3, 3, 0.45)):
        linie, insgesamt = kette_nachfrage(m, N, r)
        lauf = E.wartezeit_lauf(m, N, 1.0, r, 31, n=60000, reihe=False)
        assert lauf["conwip"]["linie"].mean() == pytest.approx(linie, rel=0.03), (m, N, r)
        assert lauf["conwip"]["system"].mean() == pytest.approx(insgesamt, rel=0.05), (m, N, r)


# --- Kanban ----------------------------------------------------------------------------------------------------------------------------

def kette_mit_bruechen(karten):
    """Eigene Kette: Zustand je Station (Zahl, blockiert); Gleichgewicht mit Brüchen. Rückgabe (Durchsatz, Bestand, Zustände)."""
    m = len(karten)

    def nachruecken(zahl, block):
        geaendert = True
        while geaendert:
            geaendert = False
            for i in range(m - 1):
                if block[i] and zahl[i + 1] < karten[i + 1]:
                    block[i], geaendert = False, True
                    zahl[i] -= 1
                    zahl[i + 1] += 1
            if zahl[0] < karten[0]:
                zahl[0], geaendert = karten[0], True

    start = (tuple([karten[0]] + [0] * (m - 1)), (False,) * m)
    zustaende, reihe, rand = {start: 0}, [start], []
    for zahl0, block0 in reihe:
        for i in range(m):
            if zahl0[i] == 0 or block0[i]:
                continue
            zahl, block = list(zahl0), list(block0)
            if i == m - 1:
                zahl[i] -= 1
            else:
                block[i] = True
            nachruecken(zahl, block)
            ziel = (tuple(zahl), tuple(block))
            if ziel not in zustaende:
                zustaende[ziel] = len(reihe)
                reihe.append(ziel)
            rand.append((zustaende[(zahl0, block0)], zustaende[ziel]))
    k = len(reihe)
    M = [[Fraction(0)] * (k + 1) for _ in range(k)]
    for a, b in rand:
        M[b][a] += 1
        M[a][a] -= 1
    M[0] = [Fraction(1)] * (k + 1)                           # Normierung
    for s in range(k):
        p = next(z for z in range(s, k) if M[z][s])
        M[s], M[p] = M[p], M[s]
        for z in range(k):
            if z != s and M[z][s]:
                f = M[z][s] / M[s][s]
                M[z] = [x - f * y for x, y in zip(M[z], M[s])]
    pi = [M[s][k] / M[s][s] for s in range(k)]
    th = sum(p for p, (z, _) in zip(pi, reihe) if z[-1])
    bestand = sum(p * sum(z) for p, (z, _) in zip(pi, reihe))
    return th, bestand, k


def test_kanban_kette_gegen_brueche():
    assert kette_mit_bruechen((1, 1))[:2] == (Fraction(2, 3), Fraction(5, 3))             # Handbeispiele zur Prüfung des Orakels
    assert kette_mit_bruechen((1, 1, 1)) == (Fraction(22, 39), Fraction(92, 39), 8)
    for karten in ((1, 1), (2, 3), (3, 1, 2), (1, 2, 2), (2, 2, 1), (1, 1, 1, 1), (1, 2, 1, 2), (2, 1, 2, 1)):
        th, bestand, zahl = kette_mit_bruechen(karten)
        erg = K.kette(karten)
        assert erg["th"] == pytest.approx(float(th), rel=1e-9), karten
        assert erg["bestand"] == pytest.approx(float(bestand), rel=1e-9), karten
        assert erg["zustaende"] == zahl, karten


def test_kanban_kette_gegen_rekursion():
    for karten in ((1, 1), (2, 2, 2), (1, 2, 3, 4), (5, 5, 5, 5)):
        sim = E.kanban_simulation(karten, 17, n=200000)
        erg = K.kette(karten)
        assert sim["th"] == pytest.approx(erg["th"], rel=0.01), karten
        assert sim["bestand"] == pytest.approx(erg["bestand"], rel=0.01), karten


def test_zwei_stationen_gegen_pufferformel():
    for B in range(41):
        assert K.kette((1, B + 1))["th"] == pytest.approx((B + 2) / (B + 3), rel=1e-10), B


# --- Definition gegen zweite Definition ------------------------------------------------------------------------------------------------

def test_bestand_als_flaeche_verweilzeit_und_abtastung():
    S = Z.dauern(9, 1, 5000, 3, 1.0)
    R, D = L.conwip(np.zeros((1, 5000)), S, 8)
    Dm = D[0, :, -1]
    T = Dm[-1]
    flaeche = L.flaeche(R, Dm[None], [0.0], [T])[0]
    assert flaeche == pytest.approx((Dm - R[0]).sum() / T, rel=1e-12)                          # Little auf dem Pfad
    zeiten = np.sort(np.random.default_rng(1).uniform(0, T, 40000))
    assert L.zahl_ueber_zeit(R[0], Dm, zeiten).mean() == pytest.approx(flaeche, rel=0.01)


def test_gleicher_durchsatz_gemessen_und_aus_der_formel():
    lauf = E.durchsatz_lauf(4, 27, 1.0, "keine", 77, (1.0,))
    assert lauf["rate"] == pytest.approx(X.th_ausgeglichen(27, 4), abs=0.01)
    z = E.zusammenfassung(lauf, 1.0)
    assert z["th_p"] == pytest.approx(z["th_c"], rel=0.01)
    assert z["bestand"].verhaeltnis == pytest.approx(X.verhaeltnis_poisson(4), abs=0.05)
