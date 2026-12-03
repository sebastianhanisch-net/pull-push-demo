"""Exakte Rechnungen für exponentielle Bearbeitungszeiten: Mean Value Analysis (geschlossenes Netz, CONWIP) und offenes
Jackson-Tandem (Push mit Poisson-Freigabe). Beides sind bekannte Lehrbuchergebnisse."""

import numpy as np


def mva(mittel, N: int):
    """Mean Value Analysis der Linie als geschlossenes Netz mit N Aufträgen (exponentielle Zeiten, FIFO).

    mittel: mittlere Bearbeitungszeit je Station. Rückgabe: (TH[0..N], Q[0..N][Station])."""
    mittel = np.asarray(mittel, dtype=float)
    Q = np.zeros((N + 1, len(mittel)))
    TH = np.zeros(N + 1)
    for k in range(1, N + 1):
        verweil = mittel * (1.0 + Q[k - 1])
        TH[k] = k / verweil.sum()
        Q[k] = TH[k] * verweil
    return TH, Q


def push_poisson_bestand(mittel, rate: float) -> float:
    """Mittlere Zahl in der Linie bei Poisson-Freigabe: Summe rho / (1 - rho) über die Stationen (Jackson); unendlich ab rho >= 1."""
    rho = rate * np.asarray(mittel, dtype=float)
    if np.any(rho >= 1.0):
        return float("inf")
    return float(np.sum(rho / (1.0 - rho)))


def th_ausgeglichen(N: int, m: int) -> float:
    """Durchsatz der ausgeglichenen exponentiellen Linie mit Deckel N (mittlere Dauer 1): N / (N + m - 1)."""
    return N / (N + m - 1)


def verhaeltnis_poisson(m: int) -> float:
    """Bestand CONWIP durch Bestand Push (Poisson) bei gleichem Durchsatz, ausgeglichene exponentielle Linie: (m - 1) / m."""
    return (m - 1) / m


def deckel_fuer_anteil(anteil: float, m: int) -> int:
    """Kleinster Deckel, mit dem die ausgeglichene exponentielle Linie mindestens `anteil` der Kapazität erreicht."""
    N = 1
    while th_ausgeglichen(N, m) < anteil - 1e-12:
        N += 1
    return N


def conwip_bei_durchsatz(th: float, m: int) -> float:
    """Deckel (und damit Bestand), bei dem CONWIP in der ausgeglichenen exponentiellen Linie den Durchsatz th hat.

    Rechnerische Fortsetzung von N / (N + m - 1) auf nicht ganzzahlige N."""
    return th * (m - 1) / (1.0 - th)


def th_erlang(N: int, m: int, k: int) -> float:
    """Durchsatz der ausgeglichenen CONWIP-Linie mit Erlang-k-Dauern (Mittel 1, cv² = 1/k), exakt als Markov-Kette über die Phasen.

    Zustand: je Station (Zahl der Aufträge, Phase des Auftrags in Arbeit). Die Zustandszahl wächst schnell: nur für kleine N und m."""
    import scipy.sparse as sp                     # nur hier gebraucht
    from scipy.sparse.linalg import spsolve

    start = ((N, 0),) + ((0, 0),) * (m - 1)
    nummer, liste, von, nach = {start: 0}, [start], [], []
    for a, zustand in enumerate(liste):                          # die Liste wächst während der Schleife
        for i, (zahl, phase) in enumerate(zustand):
            if not zahl:
                continue
            neu = list(zustand)
            if phase + 1 < k:
                neu[i] = (zahl, phase + 1)
            else:                                                # letzte Phase: der Auftrag geht zur nächsten Station (im Kreis)
                neu[i] = (zahl - 1, 0)
                j = (i + 1) % m
                neu[j] = (neu[j][0] + 1, neu[j][1])
            neu = tuple(neu)
            if neu not in nummer:
                nummer[neu] = len(liste)
                liste.append(neu)
            von.append(a)
            nach.append(nummer[neu])
    z = len(liste)
    von, nach = np.array(von), np.array(nach)
    raten = np.full(len(von), float(k))
    aus = np.bincount(von, weights=raten, minlength=z)
    zeilen = np.concatenate([nach, np.arange(z)])
    spalten = np.concatenate([von, np.arange(z)])
    werte = np.concatenate([raten, -aus])
    behalten = zeilen != 0                                       # erste Gleichung durch die Normierung ersetzt
    zeilen = np.concatenate([zeilen[behalten], np.zeros(z, dtype=int)])
    spalten = np.concatenate([spalten[behalten], np.arange(z)])
    werte = np.concatenate([werte[behalten], np.ones(z)])
    b = np.zeros(z)
    b[0] = 1.0
    pi = np.atleast_1d(spsolve(sp.csc_matrix((werte, (zeilen, spalten)), shape=(z, z)), b))
    fertig = np.array([s[-1][0] > 0 and s[-1][1] == k - 1 for s in liste])
    return float(k * pi[fertig].sum())


def exakt_anwendbar(cv2: float, stoerung: str) -> bool:
    """Gilt die Produktform? Nur exponentielle Zeiten; ein Engpass (andere Rate) ist erlaubt, Ausfälle und Rüstzeit nicht."""
    return cv2 == 1.0 and stoerung in ("keine", "engpass110", "engpass125")
