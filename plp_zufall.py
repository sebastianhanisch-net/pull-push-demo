"""Bearbeitungszeiten, Störungen und Freigabezeitpunkte der erfundenen Linie.

Jeder Zweck hat einen eigenen Zufallsstrom je (Zufalls-Seed, Wiederholung): so bekommen CONWIP und Push dieselben Bearbeitungszeiten
(gemeinsame Zufallszahlen), und eine zusätzliche Station oder Störung verschiebt die anderen Ströme nicht.

Arrays haben die Form (Wiederholungen, Aufträge, Stationen)."""

from functools import lru_cache

import numpy as np

import plp_constants as C
from plp_rng import exponential, gleich, schluessel

ZWECK_DAUER, ZWECK_PUSH, ZWECK_NACHFRAGE, ZWECK_AUSFALL, ZWECK_REPARATUR, ZWECK_RUEST = 1, 2, 3, 4, 5, 6
ZWISCHENSPEICHER_BIS = 30000


def gestoerte_station(m: int) -> int:
    """Index (ab 0) der gestörten Station: Station 3, bei weniger als drei Stationen die letzte."""
    return min(2, m - 1)


def stationsmittel(m: int, stoerung: str) -> np.ndarray:
    """Mittlere Bearbeitungszeit je Station ohne Ausfälle und Rüstzeit (nur der Engpass ändert sie)."""
    mittel = np.ones(m)
    if stoerung in C.ENGPASS:
        mittel[gestoerte_station(m)] = C.ENGPASS[stoerung]
    return mittel


def ausfallrate(stoerung: str) -> float:
    """Ausfälle je Minute Bearbeitung, so dass die Verfügbarkeit stimmt: phi = (1 - A) / (A * mittlere Reparatur)."""
    a = C.VERFUEGBARKEIT
    return (1.0 - a) / (a * C.REPARATUR[stoerung])


def effektive_mittel(m: int, stoerung: str) -> np.ndarray:
    """Mittlere belegte Zeit je Auftrag und Station, Ausfälle und Rüstzeit eingerechnet (Erwartungswert, nicht gemessen)."""
    mittel = stationsmittel(m, stoerung)
    s = gestoerte_station(m)
    if stoerung in C.REPARATUR:
        mittel[s] *= 1.0 + ausfallrate(stoerung) * C.REPARATUR[stoerung]
    if stoerung == "ruest":
        mittel[s] += C.RUEST_ANTEIL * C.RUEST_ZEIT
    return mittel


def kapazitaet(m: int, stoerung: str) -> float:
    """Größter möglicher Durchsatz in Aufträgen je Minute: Kehrwert der größten mittleren belegten Zeit."""
    return float(1.0 / effektive_mittel(m, stoerung).max())


def einheitsdauer(start: int, n: int, cv2: float) -> np.ndarray:
    """n Gamma-verteilte Zahlen mit Mittel 1 und quadriertem Variationskoeffizienten cv2 (0 = fest 1). Nur lesen: die Live-Länge wird
    je Strom zwischengespeichert, weil mehrere Ansichten dieselben Ströme brauchen."""
    if n <= ZWISCHENSPEICHER_BIS:
        return _gespeichert(start, n, cv2)
    return _ziehe(start, n, cv2)


@lru_cache(maxsize=192)
def _gespeichert(start: int, n: int, cv2: float) -> np.ndarray:
    werte = _ziehe(start, n, cv2)
    werte.setflags(write=False)
    return werte


def _ziehe(start: int, n: int, cv2: float) -> np.ndarray:
    if cv2 == 0:
        return np.ones(n)
    if cv2 == 1:
        return exponential(start, n)
    form = 1.0 / cv2
    if form == int(form):                                   # Erlang: Summe aus `form` exponentiellen Anteilen
        k = int(form)
        return exponential(start, n * k).reshape(n, k).sum(axis=1) / k
    if cv2 == 2:                                            # Gamma mit Form 1/2: Quadrat einer Normalzahl (Box-Muller)
        u = gleich(start, 2 * n).reshape(n, 2)
        return -2.0 * np.log1p(-u[:, 0]) * np.cos(2.0 * np.pi * u[:, 1]) ** 2
    from scipy.special import gammaincinv                  # nur für andere Formen nötig (cv2 = 4)

    return gammaincinv(form, gleich(start, n)) * cv2


def poisson_aus_gleich(u: np.ndarray, lam: np.ndarray) -> np.ndarray:
    """Poisson-Zahlen mit Mittel lam durch Inversion der Verteilungsfunktion (lam klein)."""
    p = np.exp(-lam)
    cdf = p.copy()
    k = np.zeros(u.shape, dtype=np.int64)
    for j in range(1, 200):
        offen = u > cdf
        if not offen.any():
            break
        k[offen] = j
        p = p * lam / j
        cdf = cdf + p
    return k


def dauern(seed: int, wiederholungen: int, n: int, m: int, cv2: float, stoerung: str = "keine", faktor: float = 1.0,
           erste: int = 0) -> np.ndarray:
    """Matrix S der belegten Zeiten, Form (Wiederholungen, n, m). `faktor` verlängert alle Bearbeitungen (Überlast: 1/kappa).

    Ausfälle sind betriebsabhängig: Zahl je Auftrag Poisson(phi * Bearbeitungszeit), jede Reparatur exponentiell; die Summe verlängert
    die belegte Zeit dieses Auftrags. Dadurch hängen die Zeiten nicht davon ab, wann freigegeben wird.

    erste: Nummer der ersten Wiederholung; so lassen sich viele Wiederholungen in Blöcken mit denselben Strömen rechnen."""
    mittel = stationsmittel(m, stoerung) * faktor
    s = gestoerte_station(m)
    S = np.empty((wiederholungen, n, m))
    for w in range(wiederholungen):
        nr = erste + w
        for i in range(m):
            S[w, :, i] = mittel[i] * einheitsdauer(schluessel(seed, nr, ZWECK_DAUER, i), n, cv2)
        if stoerung in C.REPARATUR:
            zahl = poisson_aus_gleich(gleich(schluessel(seed, nr, ZWECK_AUSFALL), n), ausfallrate(stoerung) * S[w, :, s])
            reparatur = np.zeros(n)
            for j in range(1, int(zahl.max(initial=0)) + 1):
                reparatur += np.where(zahl >= j, exponential(schluessel(seed, nr, ZWECK_REPARATUR, j), n), 0.0)
            S[w, :, s] += C.REPARATUR[stoerung] * reparatur
        if stoerung == "ruest":
            S[w, :, s] += C.RUEST_ZEIT * (gleich(schluessel(seed, nr, ZWECK_RUEST), n) < C.RUEST_ANTEIL)
    return S


def freigaben(seed: int, wiederholungen: int, n: int, rate: float, cv2_a: float, zweck: int = ZWECK_PUSH, erste: int = 0) -> np.ndarray:
    """Freigabezeitpunkte (Wiederholungen, n) mit mittlerem Abstand 1/rate; cv2_a = 0 ist der feste Takt, 1 ist Poisson."""
    A = np.empty((wiederholungen, n))
    for w in range(wiederholungen):
        if cv2_a == 0:
            A[w] = np.arange(1, n + 1) / rate
        else:
            A[w] = np.cumsum(einheitsdauer(schluessel(seed, erste + w, zweck, int(round(cv2_a * 100))), n, cv2_a)) / rate
    return A
