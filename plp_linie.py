"""Rekursionen der Linie (FIFO, ein Auftrag zur Zeit je Station), Kennzahlen im Messfenster und ein Zulässigkeitsprüfer.

Rekursion: D[j][i] = max(D[j][i-1], D[j-1][i]) + S[j][i], vor Station 1 steht die Freigabezeit R[j].
Push: R = A (Freigabeplan). CONWIP mit Deckel N: R[j] = max(A[j], D[j-N][m]); gesättigt heißt A = 0.

Arrays: S und D (Wiederholungen, Aufträge, Stationen); A, R und Dm (Wiederholungen, Aufträge). Die Wiederholungen werden gemeinsam gerechnet."""

import numpy as np

BLOCK_AB = 4  # ab diesem Deckel lohnt das blockweise Rechnen


def _block(t, S, letzter):
    """Eine Gruppe aufeinanderfolgender Aufträge durch alle Stationen. t: Freigabezeiten (W, k); S: (W, k, m);
    letzter: Abgangszeit des Vorgängers je Station (W, m), wird fortgeschrieben. Rückgabe D (W, k, m)."""
    D = np.empty(S.shape)
    for i in range(S.shape[2]):
        summe = np.cumsum(S[:, :, i], axis=1)
        d = summe + np.maximum(np.maximum.accumulate(t - (summe - S[:, :, i]), axis=1), letzter[:, i, None])
        D[:, :, i] = d
        letzter[:, i] = d[:, -1]
        t = d
    return D


def push(R, S):
    """Abgangszeiten D bei vorgegebenen Freigabezeiten R."""
    return _block(R, S, np.zeros((S.shape[0], S.shape[2])))


def conwip(A, S, N):
    """CONWIP mit Deckel N. A: Zeitpunkte, ab denen ein Auftrag bereitsteht (gesättigt: Nullen). Rückgabe (R, D)."""
    w, n, m = S.shape
    R = np.empty((w, n))
    D = np.empty((w, n, m))
    letzter = np.zeros((w, m))
    if N >= BLOCK_AB:
        for a in range(0, n, N):
            b = min(a + N, n)
            r = np.array(A[:, a:b], dtype=float)
            if a >= N:
                r = np.maximum(r, D[:, a - N:b - N, m - 1])
            R[:, a:b] = r
            D[:, a:b, :] = _block(r, S[:, a:b, :], letzter)
        return R, D
    for j in range(n):
        r = np.array(A[:, j], dtype=float)
        if j >= N:
            r = np.maximum(r, D[:, j - N, m - 1])
        R[:, j] = r
        t = r
        for i in range(m):
            d = np.maximum(letzter[:, i], t) + S[:, j, i]
            letzter[:, i] = d
            D[:, j, i] = d
            t = d
    return R, D


def kanban(A, S, K):
    """Kanban mit Blockieren nach der Bedienung, eine Wiederholung. Station i hält höchstens K[i] Aufträge (wartend, in Bedienung,
    fertig und blockiert). S: (n, m). Rückgabe (R = Eintritt in Station 1, V = Zeitpunkt, zu dem der Auftrag Station i verlässt)."""
    n, m = S.shape
    zeiten = S.tolist()
    bereit = np.asarray(A, dtype=float).tolist()
    V = [[0.0] * m for _ in range(n)]
    R = [0.0] * n
    for j in range(n):
        e = bereit[j]
        if j >= K[0]:
            e = max(e, V[j - K[0]][0])
        R[j] = e
        for i in range(m):
            start = max(e, V[j - 1][i]) if j >= 1 else e
            fertig = start + zeiten[j][i]
            if i + 1 < m and j >= K[i + 1]:
                fertig = max(fertig, V[j - K[i + 1]][i + 1])  # blockiert, bis die Folgestation einen Platz hat
            V[j][i] = fertig
            e = fertig
    return np.array(R), np.array(V)


def flaeche(a, b, t0, t1):
    """Zeitmittel der Zahl der Intervalle [a, b), die im Fenster [t0, t1] offen sind (je Wiederholung)."""
    t0 = np.asarray(t0, dtype=float)[:, None]
    t1 = np.asarray(t1, dtype=float)[:, None]
    return np.clip(np.minimum(b, t1) - np.maximum(a, t0), 0.0, None).sum(axis=1) / (t1 - t0)[:, 0]


def warmlauf(n: int, anteil: float) -> int:
    return int(round(n * anteil))


def kennzahlen(A, R, Dm, warm, fenster="freigabe", takt=1):
    """Kennzahlen je Wiederholung nach den ersten `warm` Aufträgen.

    Fenster „freigabe“: von der Freigabe des Auftrags `warm` bis zur letzten Freigabe.
    Fenster „nachfrage“: von A[warm] bis zur letzten Nachfrage (für Vergleiche „insgesamt“: für beide Systeme dasselbe Fenster).
    linie = Zeitmittel der Aufträge zwischen Freigabe und Fertigstellung (Fläche unter N(t)), system = zwischen A und Fertigstellung,
    th = Fertigstellungen je Minute ab der Fertigstellung des Auftrags `warm`, gezählt über eine durch `takt` teilbare Zahl von Aufträgen
    (bei CONWIP takt = Deckel: dann ist der Wert bei festen Dauern exakt, obwohl die Fertigstellungen in Gruppen kommen);
    ct = Durchlaufzeit (Freigabe bis fertig), lz = Lieferzeit (A bis fertig)."""
    quelle = R if fenster == "freigabe" else A
    zaehl = max(1, (Dm.shape[1] - 1 - warm) // takt) * takt
    zaehl = min(zaehl, Dm.shape[1] - 1 - warm)
    t0 = quelle[:, warm]
    t1 = quelle[:, -1]
    ct = Dm[:, warm:] - R[:, warm:]
    lz = Dm[:, warm:] - A[:, warm:]
    return {
        "linie": flaeche(R, Dm, t0, t1),
        "system": flaeche(A, Dm, t0, t1),
        "th": zaehl / (Dm[:, warm + zaehl] - Dm[:, warm]),
        "ct_mittel": ct.mean(axis=1),
        "ct_std": ct.std(axis=1),
        "ct_p95": np.quantile(ct, 0.95, axis=1),
        "lz_mittel": lz.mean(axis=1),
        "lz_std": lz.std(axis=1),
    }


def zahl_ueber_zeit(beginn, ende, zeiten):
    """Zahl der Aufträge mit Beginn <= t < Ende an den Zeitpunkten `zeiten` (eine Wiederholung; beide Arrays aufsteigend)."""
    return np.searchsorted(beginn, zeiten, side="right") - np.searchsorted(ende, zeiten, side="right")


def pruefe_linie(R, S, D, N=None, tol=1e-6):
    """Unabhängige Prüfung eines Ergebnisses gegen die Regeln der Linie; Rückgabe: Liste der verletzten Regeln (leer = zulässig)."""
    fehler = []
    ein = np.concatenate([R[:, :, None], D[:, :, :-1]], axis=2)         # Ankunft an jeder Station
    vor = np.concatenate([np.zeros((D.shape[0], 1, D.shape[2])), D[:, :-1, :]], axis=1)  # Abgang des Vorgängers
    if np.any(D < ein + S - tol):
        fehler.append("Ein Auftrag verlässt eine Station, bevor er dort fertig bearbeitet sein kann.")
    if np.any(D < vor + S - tol):
        fehler.append("Zwei Aufträge werden an einer Station gleichzeitig bearbeitet oder überholen sich.")
    if np.any(D > np.maximum(ein, vor) + S + tol):
        fehler.append("Eine Station steht still, obwohl ein Auftrag wartet.")
    if N is not None and R.shape[1] > N and np.any(R[:, N:] < D[:, :-N, -1] - tol):
        fehler.append("Der Deckel ist überschritten.")
    return fehler
