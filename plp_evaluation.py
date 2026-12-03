"""Läufe der vier Reiter und die Verdikte (reine Funktionen: Zahlen rein, (Art, Text) raus).

Zähleinheiten, die hier überall gelten:
  linie  = Aufträge zwischen Freigabe und Fertigstellung (Zeitmittel), die Wartenden vor Station 1 eingeschlossen
  system = Aufträge ab dem Zeitpunkt, zu dem sie bereitstehen (Nachfrage), also Linie plus Warteraum davor"""

from dataclasses import dataclass

import numpy as np

import plp_constants as C
import plp_exakt as X
import plp_kanban as K
import plp_linie as L
import plp_zufall as Z

FRUEHER_TOL = 1e-8  # Rundungsabstand zwischen den beiden Rechenreihenfolgen von Push und CONWIP


# --- Zahlen für Texte --------------------------------------------------------------------------------------------------------------------------

def zahl(x, stellen=2):
    """Zahl mit Dezimalkomma."""
    return f"{x:.{stellen}f}".replace(".", ",")


def ganz(x):
    """Ganze Zahl mit Leerzeichen als Tausendertrenner (ab fünf Stellen)."""
    t = f"{int(round(x))}"
    if len(t) <= 4:
        return t
    return f"{int(round(x)):,}".replace(",", " ")


def prozent(anteil, stellen=0):
    return f"{zahl(100 * anteil, stellen)} %"


def auftraege(x):
    """Bestandszahl: eine Nachkommastelle unter 100, sonst ganzzahlig."""
    return zahl(x, 1) if x < 100 else ganz(x)


# --- Statistik ---------------------------------------------------------------------------------------------------------------------------------

def t_quantil(freiheit: int) -> float:
    from scipy import stats                              # nur hier gebraucht

    return float(stats.t.ppf(0.975, freiheit))


@dataclass(frozen=True)
class Paar:
    """Gepaarter Vergleich zweier Größen über die Wiederholungen (a minus b)."""
    mittel_a: float
    mittel_b: float
    verhaeltnis: float
    differenz: float
    halbbreite: float       # halbe Breite des 95-%-Intervalls der gepaarten Differenz
    urteil: str             # "weniger", "mehr" oder "gleich" (a gegenüber b)
    a_kleiner: int          # in so vielen Wiederholungen ist a kleiner als b
    anzahl: int


def paarvergleich(a, b) -> Paar:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    d = a - b
    k = len(d)
    halb = float(t_quantil(k - 1) * d.std(ddof=1) / np.sqrt(k)) if k > 1 else float("inf")
    mittel = float(d.mean())
    schwelle = max(halb, 1e-6 * max(1.0, abs(float(b.mean()))))  # Rundungsreste (feste Dauern) sind kein Unterschied
    urteil = "gleich" if abs(mittel) <= schwelle else ("weniger" if mittel < 0 else "mehr")
    return Paar(float(a.mean()), float(b.mean()), float(a.mean() / b.mean()) if b.mean() else float("nan"), mittel, halb, urteil,
                int(np.sum(d < -1e-6)), k)


# --- Reiter 1: gleicher Durchsatz ----------------------------------------------------------------------------------------------------------------

def durchsatz_lauf(m, N, cv2, stoerung, seed, freigaben=(0.0,), wiederholungen=C.WIEDERHOLUNGEN, n=C.AUFTRAEGE, histogramm=False,
                   pruefen=False):
    """CONWIP gesättigt mit Deckel N, danach Push mit derselben Rate (Mittel des CONWIP-Durchsatzes) und denselben Bearbeitungszeiten.

    freigaben: quadrierte Variationskoeffizienten der Push-Abstände. Liegt die Rate zu nahe an der Kapazität, gibt es keinen Push-Lauf."""
    S = Z.dauern(seed, wiederholungen, n, m, cv2, stoerung)
    warm = L.warmlauf(n, C.EINSCHWING_ANTEIL)
    A0 = np.zeros((wiederholungen, n))
    R, D = L.conwip(A0, S, N)
    c = L.kennzahlen(A0, R, D[:, :, -1], warm, takt=N)
    rate = float(c["th"].mean())
    kap = Z.kapazitaet(m, stoerung)
    erg = {"m": m, "N": N, "cv2": cv2, "stoerung": stoerung, "kapazitaet": kap, "rate": rate, "conwip": c, "push": {}, "hist": {},
           "ausser_reichweite": rate >= C.KAPAZITAETSGRENZE * kap, "nahe_kapazitaet": rate > C.KAPAZITAET_WARNUNG * kap, "fehler": []}
    if pruefen:
        erg["fehler"] += L.pruefe_linie(R[:1], S[:1], D[:1], N)
    ct = {"conwip": D[:, warm:, -1] - R[:, warm:]}
    if not erg["ausser_reichweite"]:
        for f in freigaben:
            A = Z.freigaben(seed, wiederholungen, n, rate, f)
            Dp = L.push(A, S)
            erg["push"][f] = L.kennzahlen(A, A, Dp[:, :, -1], warm)
            if pruefen and f == freigaben[0]:
                erg["fehler"] += L.pruefe_linie(A[:1], S[:1], Dp[:1])
            if histogramm:
                ct[f] = Dp[:, warm:, -1] - A[:, warm:]
    if histogramm:
        oben = max(float(np.quantile(v, 0.99)) for v in ct.values())
        kanten = np.linspace(0.0, oben * 1.05, 61)
        erg["hist"] = {"kanten": kanten, "anteile": {k: np.histogram(v, bins=kanten)[0] / v.size for k, v in ct.items()}}
    return erg


def zusammenfassung(lauf, f):
    """Die Zahlen eines Vergleichs CONWIP gegen die Push-Freigabe f (None, wenn es keinen Push-Lauf gibt)."""
    if f not in lauf["push"]:
        return None
    c, p = lauf["conwip"], lauf["push"][f]
    return {
        "bestand": paarvergleich(c["linie"], p["linie"]),
        "ct_std": paarvergleich(c["ct_std"], p["ct_std"]),
        "ct_p95": paarvergleich(c["ct_p95"], p["ct_p95"]),
        "ct_mittel": paarvergleich(c["ct_mittel"], p["ct_mittel"]),
        "th_c": float(c["th"].mean()),
        "th_p": float(p["th"].mean()),
    }


def _zelle(lauf, freigaben):
    """JSON-taugliches dict einer Zelle aus einem Lauf (Form wie durchsatz_lauf)."""
    zelle = {"m": lauf["m"], "N": lauf["N"], "cv2": lauf["cv2"], "stoerung": lauf["stoerung"], "th": lauf["rate"],
             "kapazitaet": lauf["kapazitaet"], "bestand_c": float(lauf["conwip"]["linie"].mean()),
             "ct_std_c": float(lauf["conwip"]["ct_std"].mean()), "push": {}}
    for f in freigaben:
        z = zusammenfassung(lauf, f)
        if z is None:
            continue
        b, s = z["bestand"], z["ct_std"]
        zelle["push"][str(f)] = {
            "bestand_p": b.mittel_b, "verhaeltnis": b.verhaeltnis, "differenz": b.differenz, "halbbreite": b.halbbreite, "urteil": b.urteil,
            "conwip_weniger": b.a_kleiner, "anzahl": b.anzahl, "th_p": z["th_p"], "ct_std_p": s.mittel_b, "ct_std_urteil": s.urteil,
            "ct_std_conwip_kleiner": s.a_kleiner,
        }
    return zelle


def lange_zellen(specs, seed=C.TABELLEN_SEED, wiederholungen=C.TABELLEN_WIEDERHOLUNGEN, n=C.TABELLEN_AUFTRAEGE, block=C.TABELLEN_BLOCK,
                 melden=None):
    """Zellen der eingefrorenen Tabellen: dieselbe Rechnung wie live (durchsatz_lauf), mit viel mehr Daten.

    specs: Liste von (m, N, cv2, stoerung, freigaben). Die Wiederholungen werden in Blöcken gerechnet (Speicher); Zellen mit gleichen
    Dauern teilen sich die Zufallszahlen eines Blocks. Die Push-Rate einer Zelle ist das Mittel des CONWIP-Durchsatzes über alle
    Wiederholungen, deshalb gibt es zwei Durchgänge (erst CONWIP, dann Push)."""
    warm = L.warmlauf(n, C.EINSCHWING_ANTEIL)
    gruppen = {}
    for k, (m, _, cv2, stoerung, _) in enumerate(specs):
        station = None if stoerung == "keine" else Z.gestoerte_station(m)
        gruppen.setdefault((cv2, stoerung, station), []).append(k)

    def bloecke(durchgang):
        for start in range(0, wiederholungen, block):
            anzahl = min(block, wiederholungen - start)
            for (cv2, stoerung, _), nummern in gruppen.items():
                m_max = max(specs[k][0] for k in nummern)
                yield start, anzahl, Z.dauern(seed, anzahl, n, m_max, cv2, stoerung, erste=start), nummern
            if melden:
                melden(f"{durchgang}: {start + anzahl} von {wiederholungen} Wiederholungen")

    def zusammen(teile):
        return {name: np.concatenate([t[name] for t in teile]) for name in teile[0]}

    conwip = [[] for _ in specs]
    for _, anzahl, S, nummern in bloecke("CONWIP"):
        A0 = np.zeros((anzahl, n))
        for k in nummern:
            m, N = specs[k][:2]
            R, D = L.conwip(A0, S[:, :, :m], N)
            conwip[k].append(L.kennzahlen(A0, R, D[:, :, -1], warm, takt=N))
    conwip = [zusammen(teile) for teile in conwip]
    raten = [float(c["th"].mean()) for c in conwip]
    kap = [Z.kapazitaet(spec[0], spec[3]) for spec in specs]
    push = [{f: [] for f in spec[4]} if raten[k] < C.KAPAZITAETSGRENZE * kap[k] else {} for k, spec in enumerate(specs)]
    if any(push):
        for start, anzahl, S, nummern in bloecke("Push"):
            for k in nummern:
                for f, teile in push[k].items():
                    A = Z.freigaben(seed, anzahl, n, raten[k], f, erste=start)
                    Dp = L.push(A, S[:, :, :specs[k][0]])
                    teile.append(L.kennzahlen(A, A, Dp[:, :, -1], warm))
    zellen = []
    for k, (m, N, cv2, stoerung, freigaben) in enumerate(specs):
        lauf = {"m": m, "N": N, "cv2": cv2, "stoerung": stoerung, "kapazitaet": kap[k], "rate": raten[k], "conwip": conwip[k],
                "push": {f: zusammen(teile) for f, teile in push[k].items()}}
        zellen.append(_zelle(lauf, freigaben))
    return zellen


def tabellenzelle(m, N, cv2, stoerung, seed=C.TABELLEN_SEED, wiederholungen=C.TABELLEN_WIEDERHOLUNGEN, n=C.TABELLEN_AUFTRAEGE,
                  freigaben=(0.0, 1.0)):
    """Eine einzelne Zelle (siehe lange_zellen)."""
    return lange_zellen([(m, N, cv2, stoerung, tuple(freigaben))], seed, wiederholungen, n)[0]


# --- Reiter 2: nachfragegetriebenes CONWIP ----------------------------------------------------------------------------------------------------

def wartezeit_lauf(m, N, cv2, r, seed, wiederholungen=C.WIEDERHOLUNGEN, n=C.AUFTRAEGE, reihe=True, erste=0):
    """Poisson-Nachfrage der Rate r: Push gibt jeden Auftrag sofort frei, CONWIP höchstens N Aufträge in der Linie."""
    S = Z.dauern(seed, wiederholungen, n, m, cv2, erste=erste)
    warm = L.warmlauf(n, C.EINSCHWING_ANTEIL)
    if cv2 == 1.0:
        grenze, exakt = X.th_ausgeglichen(N, m), True
    else:
        A0 = np.zeros((wiederholungen, n))
        R0, D0 = L.conwip(A0, S, N)
        grenze, exakt = float(L.kennzahlen(A0, R0, D0[:, :, -1], warm, takt=N)["th"].mean()), False
    A = Z.freigaben(seed, wiederholungen, n, r, 1.0, zweck=Z.ZWECK_NACHFRAGE, erste=erste)
    Dp = L.push(A, S)[:, :, -1]
    R, Dc = L.conwip(A, S, N)
    fehler = L.pruefe_linie(R[:1], S[:1], Dc[:1], N)
    Dc = Dc[:, :, -1]
    kc = L.kennzahlen(A, R, Dc, warm, fenster="nachfrage")
    kp = L.kennzahlen(A, A, Dp, warm, fenster="nachfrage")
    erg = {"m": m, "N": N, "cv2": cv2, "r": r, "grenze": grenze, "grenze_exakt": exakt, "instabil": r >= grenze,
           "nahe_grenze": r > C.DECKEL_HINWEIS * grenze, "nie_bindend": bool(np.array_equal(R, A)),
           "frueher": int(np.sum(Dc < Dp - FRUEHER_TOL)), "verglichen": int(Dc.size), "conwip": kc, "push": kp, "fehler": fehler}
    erg["system"] = paarvergleich(kc["system"], kp["system"])
    erg["linie"] = paarvergleich(kc["linie"], kp["system"])
    if reihe:
        zeiten = np.linspace(float(A[0, 0]), float(A[0, -1]), 600)
        erg["reihe"] = {"zeit": zeiten, "push": L.zahl_ueber_zeit(A[0], Dp[0], zeiten), "conwip_system": L.zahl_ueber_zeit(A[0], Dc[0], zeiten),
                        "conwip_linie": L.zahl_ueber_zeit(R[0], Dc[0], zeiten)}
    return erg


# --- Reiter 3: falsch geschätzte Kapazität -------------------------------------------------------------------------------------------------------

UE_SYSTEME = {
    "push_takt": "Push getaktet",
    "push_poisson": "Push mit Poisson-Nachfrage",
    "conwip_satt": f"CONWIP gesättigt (N = {C.UE_N_GESAETTIGT})",
    "conwip_nachfrage": f"CONWIP nachfragegetrieben (N = {C.UE_N_NACHFRAGE})",
}


def kapazitaet_lauf(kappa, cv2, seed, wiederholungen=C.WIEDERHOLUNGEN, n=C.UE_AUFTRAEGE, horizont=C.UE_HORIZONT, reihe=True):
    """Alle Stationen arbeiten mit kappa-facher geplanter Geschwindigkeit; freigegeben wird nach dem Plan (Rate 0,9)."""
    S = Z.dauern(seed, wiederholungen, n, C.UE_M, cv2, faktor=1.0 / kappa)
    takt = Z.freigaben(seed, wiederholungen, n, C.UE_PLAN_RATE, 0.0)
    nachfrage = Z.freigaben(seed, wiederholungen, n, C.UE_PLAN_RATE, 1.0, zweck=Z.ZWECK_NACHFRAGE)
    null = np.zeros((wiederholungen, n))
    laeufe = {
        "push_takt": (takt, takt, L.push(takt, S)[:, :, -1]),
        "push_poisson": (nachfrage, nachfrage, L.push(nachfrage, S)[:, :, -1]),
    }
    R, D = L.conwip(null, S, C.UE_N_GESAETTIGT)
    laeufe["conwip_satt"] = (R, R, D[:, :, -1])              # gesättigt: Aufträge stehen immer bereit, gezählt wird nur die Linie
    R, D = L.conwip(nachfrage, S, C.UE_N_NACHFRAGE)
    laeufe["conwip_nachfrage"] = (nachfrage, R, D[:, :, -1])
    t0, t1 = np.full(wiederholungen, C.UE_FENSTER * horizont), np.full(wiederholungen, horizont)
    zeiten = np.linspace(0.0, horizont, 201)
    erg = {"kappa": kappa, "cv2": cv2, "horizont": horizont, "systeme": {}, "reihe": {}, "zeit": zeiten,
           "abgedeckt": bool(all((v[1][:, -1] >= horizont).all() for v in laeufe.values()))}
    for name, (A, Rr, Dm) in laeufe.items():
        erg["systeme"][name] = {
            "th": float((((Dm > t0[:, None]) & (Dm <= t1[:, None])).sum(axis=1) / (t1 - t0)).mean()),
            "linie": float(L.flaeche(Rr, Dm, t0, t1).mean()),
            "offen": float(L.flaeche(A, Dm, t0, t1).mean()),
        }
        if reihe:
            linie = np.mean([L.zahl_ueber_zeit(Rr[w], Dm[w], zeiten) for w in range(wiederholungen)], axis=0)
            offen = np.mean([L.zahl_ueber_zeit(A[w], Dm[w], zeiten) for w in range(wiederholungen)], axis=0)
            erg["reihe"][name] = {"linie": linie, "offen": offen}
    return erg


# --- Reiter 4: Kanban --------------------------------------------------------------------------------------------------------------------------

def kanban_punkt(karten):
    """Eine Verteilung exakt, mit dem CONWIP-Bestand beim selben Durchsatz."""
    erg = K.kette(karten)
    conwip, verh = K.vergleich(erg["th"], erg["bestand"], len(karten))
    return {"karten": tuple(karten), "th": erg["th"], "bestand": erg["bestand"], "conwip": conwip, "verhaeltnis": verh,
            "zustaende": erg["zustaende"]}


def kanban_simulation(karten, seed, n=100000):
    """Eine lange Wiederholung der Kanban-Rekursion mit exponentiellen Dauern (Gegenprobe zur Kette)."""
    S = Z.dauern(seed, 1, n, len(karten), 1.0)[0]
    R, V = L.kanban(np.zeros(n), S, tuple(karten))
    warm = L.warmlauf(n, C.EINSCHWING_ANTEIL)
    fertig = V[:, -1]
    return {"th": float((n - 1 - warm) / (fertig[-1] - fertig[warm])), "bestand": float(L.flaeche(R[None], fertig[None], R[None, warm], R[None, -1])[0]),
            "auftraege": n}


def exakt_netz(m, N, stoerung):
    """Exakte Werte für exponentielle Dauern: CONWIP als geschlossenes Netz, Push mit Poisson-Freigabe derselben Rate (Jackson)."""
    mittel = Z.stationsmittel(m, stoerung)
    TH, Q = X.mva(mittel, N)
    push = X.push_poisson_bestand(mittel, float(TH[N]))
    return {"th": float(TH[N]), "bestand_c": float(N), "bestand_p": push, "verhaeltnis": N / push, "je_station": [float(q) for q in Q[N]]}


def kanban_lauf(karten, tabelle):
    """Gewählte Verteilung, dieselbe mit einer Karte an Station 1 und (bis Kartensumme 20) die Zählung über alle Verteilungen."""
    punkt = kanban_punkt(karten)
    ergebnis = {"punkt": punkt, "eins": kanban_punkt((1,) + tuple(karten[1:])), "summe": int(sum(karten)), "alle": None}
    s = ergebnis["summe"]
    if s <= C.KANBAN_SUMME_TABELLE and str(s) in tabelle["summen"]:
        z = tabelle["summen"][str(s)]
        ergebnis["alle"] = {"anzahl": z["anzahl"], "unter_eins": z["unter_eins"], "beste": tuple(z["beste"]), "beste_verh": z["beste_verh"],
                            "beste_th": z["beste_th"], "th_max": z["th_max"], "th_conwip": X.th_ausgeglichen(s, C.KANBAN_M)}
    return ergebnis


# --- Verdikte ----------------------------------------------------------------------------------------------------------------------------------

def freigabe_name(f):
    if f == 0.0:
        return "in festem Takt"
    if f == 1.0:
        return "mit Poisson-Abständen"
    return f"mit Abständen der Streuung {zahl(f)}"


def linie_name(m, cv2, stoerung):
    fest = "feste Bearbeitungszeiten ohne die Störung" if stoerung in C.REPARATUR or stoerung == "ruest" else "feste Dauern"
    text = f"{m} Stationen, " + (fest if cv2 == 0 else "exponentielle Dauern" if cv2 == 1 else f"Dauern mit cv² = {zahl(cv2)}")
    if stoerung != "keine":
        text += f", Station {Z.gestoerte_station(m) + 1} gestört ({C.STOERUNG_NAMEN[stoerung]})"
    return text


def plus_minus(anteil):
    """Halbe Breite eines Intervalls relativ zum Push-Bestand, z. B. „± 3,2 %“."""
    if anteil < 0.00005:
        return "unter ± 0,01 %"
    return f"± {zahl(100 * anteil, 1 if anteil >= 0.0095 else 2)} %"


def halb_rel(paar):
    """Halbe Breite des 95-%-Intervalls der gepaarten Differenz, geteilt durch die Vergleichsgröße."""
    return paar.halbbreite / paar.mittel_b


def abstand_text(verh, urteil, halb=None):
    """„21 % weniger“ bzw. „2,0 % mehr“, Bezug ist die Push-Freigabe. halb: halbe Intervallbreite relativ zum Push-Bestand.

    „gleich“ heißt: Das Intervall schließt die Null ein. Das sagt etwas über die Datenmenge, nicht, dass beide gleich viel halten; nur bei
    exakt gleichen Werten (feste Dauern) steht „kein Unterschied“."""
    if urteil == "gleich":
        if abs(verh - 1) <= 1e-6:
            return "kein Unterschied"
        return "nicht unterscheidbar" + ("" if halb is None else f" ({plus_minus(halb)})")
    anteil = abs(1 - verh)
    stellen = 0 if anteil >= 0.095 else 1 if anteil >= 0.00095 else 2
    return f"{zahl(100 * anteil, stellen)} % {urteil}"


def lang_text(lang, freigabe):
    """Verweis auf die längere vorgerechnete Messung; mit Zahl, wenn es für diese Linie eine Zelle gibt (lang: Zelle oder None)."""
    p = None if lang is None else lang["push"].get(str(freigabe))
    if p is None:
        return ("Längere vorgerechnete Messungen stehen unter „Wie viele Stationen?“ (getaktet und Poisson) und, für Störungen, unter "
                "„Streuung und Störungen“ (getaktet).")
    halb = p["halbbreite"] / p["bestand_p"]
    if p["urteil"] == "gleich":
        befund = f"auch dort {abstand_text(p['verhaeltnis'], 'gleich', halb)}"
    else:
        befund = f"CONWIP hält **{abstand_text(p['verhaeltnis'], p['urteil'])}** ({plus_minus(halb)})"
    return (f"Längere vorgerechnete Messung für diese Linie ({ganz(p['anzahl'])} Wiederholungen zu je {ganz(C.TABELLEN_AUFTRAEGE)} "
            f"Aufträgen, Zufalls-Seed {C.TABELLEN_SEED}): {befund}.")


def lange_messung(zelle, freigabe):
    """Die Werte der vorgerechneten Messung für genau diese Linie (zelle) und diese Freigabe, sonst None."""
    p = None if zelle is None else zelle["push"].get(str(freigabe))
    if p is None:
        return None
    return {"conwip": zelle["bestand_c"], "push": p["bestand_p"], "verhaeltnis": p["verhaeltnis"], "differenz": p["differenz"],
            "urteil": p["urteil"], "halb": p["halbbreite"] / p["bestand_p"], "anzahl": p["anzahl"], "th": zelle["th"], "th_p": p["th_p"],
            "nahe_kapazitaet": zelle["th"] > C.KAPAZITAET_WARNUNG * zelle["kapazitaet"]}


def lange_quelle(messung):
    return (f"{ganz(messung['anzahl'])} Wiederholungen zu je {ganz(C.TABELLEN_AUFTRAEGE)} Aufträgen, Zufalls-Seed {C.TABELLEN_SEED}")


def verdict_durchsatz(m, N, cv2, stoerung, freigabe, rate, kapazitaet, vergleich, exakt_marke=None, lang=None):
    """Kernverdikt Reiter 1. vergleich: Ergebnis von zusammenfassung() oder None (kein Push-Lauf); lang: Zelle der langen Messung.

    Gibt es für Linie und Freigabe eine lange Messung, urteilt sie; der kurze Live-Lauf wird nur dazu genannt."""
    kontext = f"{linie_name(m, cv2, stoerung)}, Deckel N = {N}"
    if vergleich is None:
        text = (f"Kein Vergleich: CONWIP erreicht mit diesem Deckel {zahl(rate, 3)} Aufträge je Minute, {prozent(rate / kapazitaet, 1)} der "
                f"Kapazität. Eine Push-Freigabe mit derselben Rate läge an der Kapazitätsgrenze; ab {prozent(C.KAPAZITAETSGRENZE, 1)} "
                "vergleicht die Demo nicht.")
        if cv2 == 0 and stoerung not in C.REPARATUR and stoerung != "ruest":
            text += " Bei festen Dauern füllt ein Deckel in Höhe der Stationszahl die Linie schon ganz; jeder weitere Auftrag erhöht nur den Bestand."
        else:
            text += " Mit zufälligen Dauern oder Abständen gibt es dort keinen verlässlichen Mittelwert."
        return "warning", f"{text} ({kontext}.)"
    b = vergleich["bestand"]
    messung = lange_messung(lang, freigabe)
    if messung is not None:
        kopf = (f"Genaue Messung für diese Linie ({lange_quelle(messung)}): Bei gleichem Durchsatz ({zahl(messung['th'])} je Minute) hält "
                f"CONWIP **{auftraege(messung['conwip'])}** Aufträge in der Linie, die Freigabe {freigabe_name(freigabe)} "
                f"**{auftraege(messung['push'])}** (Verhältnis {zahl(messung['verhaeltnis'], 3)})")
        if messung["urteil"] != "gleich":
            art = "success" if messung["urteil"] == "weniger" else "warning"
            text = (f"{kopf}: CONWIP hält **{abstand_text(messung['verhaeltnis'], messung['urteil'])}** als dieser Push "
                    f"(95-%-Intervall {plus_minus(messung['halb'])}).")
        elif abs(messung["differenz"]) <= 1e-6 * max(1.0, messung["push"]):
            art, text = "info", f"{kopf}: **kein Unterschied**."
        else:
            art = "info"
            text = f"{kopf}: **auch mit dieser Datenmenge nicht unterscheidbar** (95-%-Intervall {plus_minus(messung['halb'])})."
        live = abstand_text(b.verhaeltnis, b.urteil, halb_rel(b))
        text += f" Ihr kurzer Live-Lauf: Verhältnis {zahl(b.verhaeltnis, 3)}, {live}."
        if b.urteil == "gleich" and messung["urteil"] != "gleich":
            text += " Er ist zu kurz, um diesen Unterschied aufzulösen; dass beide gleich viel halten, folgt daraus nicht."
        if exakt_marke is not None:
            text += f" Exakt (im Dauerzustand) ist das Verhältnis hier (m − 1)/m = {zahl(exakt_marke, 3)}."
        return art, f"{text} {kontext}."
    kopf = (f"Bei gleichem Durchsatz ({zahl(rate)} je Minute) hält CONWIP **{auftraege(b.mittel_a)}** Aufträge in der Linie, die Freigabe "
            f"{freigabe_name(freigabe)} **{auftraege(b.mittel_b)}** (Verhältnis {zahl(b.verhaeltnis)})")
    if b.urteil == "gleich":
        art = "info"
        if abs(b.differenz) <= 1e-6 * max(1.0, b.mittel_b):
            text = f"{kopf}: **kein Unterschied**."
        else:
            text = (f"{kopf}: **mit diesem kurzen Lauf nicht unterscheidbar** (95-%-Intervall {plus_minus(halb_rel(b))}). Er löst kleine "
                    f"Unterschiede nicht auf; dass beide gleich viel halten, folgt daraus nicht. {lang_text(lang, freigabe)}")
    else:
        art = "success" if b.urteil == "weniger" else "warning"
        text = f"{kopf}: CONWIP hält **{abstand_text(b.verhaeltnis, b.urteil)}** als dieser Push."
    if exakt_marke is not None:
        text += f" Exakt (im Dauerzustand) ist das Verhältnis hier (m − 1)/m = {zahl(exakt_marke, 3)}."
    text += f" {kontext}."
    return art, text


def verdict_streuung(vergleich, freigabe):
    """Verdikt zur Durchlaufzeit in der Linie (Streuung und 95-%-Quantil)."""
    s, q, b = vergleich["ct_std"], vergleich["ct_p95"], vergleich["bestand"]
    wort = {"weniger": "streut bei CONWIP **weniger**", "mehr": "streut bei CONWIP **mehr**",
            "gleich": "ist in ihrer Streuung mit diesem Lauf **nicht unterscheidbar**"}[s.urteil]
    text = (f"Die Zeit in der Linie {wort}: Standardabweichung {zahl(s.mittel_a, 1)} gegen {zahl(s.mittel_b, 1)} Minuten, 95-%-Quantil "
            f"{zahl(q.mittel_a, 1)} gegen {zahl(q.mittel_b, 1)} Minuten (Push {freigabe_name(freigabe)}).")
    if b.urteil == "weniger":
        text += " Wo die Aufträge warten, die nicht in der Linie sind, zeigt der Reiter „Wohin geht die Wartezeit?“."
    return ("success" if s.urteil == "weniger" else "info"), text


def verdict_stationen(zellen, cv2, stufe):
    """Verdikt zur Stationszahl aus den eingefrorenen Zellen (alle m einer Streuung und Stufe, ausgeglichen, ohne Störung)."""
    ms = sorted(zellen)
    teile = []
    for m in ms:
        p = zellen[m]["push"].get("0.0")
        if p is None:
            continue
        teile.append(f"m = {m}: {abstand_text(p['verhaeltnis'], p['urteil'], p['halbbreite'] / p['bestand_p'])}")
    text = (f"Gegen die getaktete Freigabe, {C.STUFEN_NAMEN[stufe]}, "
            + ("exponentielle Dauern" if cv2 == 1 else f"cv² = {zahl(cv2)}") + ", vorgerechnete Messung, CONWIP hält: " + "; ".join(teile) + ".")
    poisson = [zellen[m]["push"]["1.0"] for m in ms if "1.0" in zellen[m]["push"]]
    if poisson and all(p["urteil"] == "weniger" for p in poisson):
        text += " Gegen die Poisson-Freigabe hält CONWIP bei jeder gemessenen Stationszahl weniger"
        if cv2 == 1:
            text += " (im Dauerzustand exakt (m − 1)/m des Bestands)."
        else:
            werte = [p["verhaeltnis"] for p in poisson]
            text += f" (Verhältnis {zahl(min(werte))} bis {zahl(max(werte))})."
    text += " Gemessen für ausgeglichene Linien ohne Störung; die Ursache der Abhängigkeit von der Stationszahl ist nicht untersucht."
    return "info", text


# Zahlen aus plp_messung.json, Abschnitt „einschwingen“ (95 % Auslastung, Poisson-Freigabe, 100 Zufalls-Seeds mit je 60 Läufen)
EINSCHWING_SATZ = ("In einer Gegenprobe bei 95 % Auslastung und Poisson-Freigabe lag der Push-Bestand im Mittel über 100 Zufalls-Seeds rund "
                   "1 % (4 Stationen) bzw. 2 % (8 Stationen) unter der exakten Formel; schon Mittel über 60 Läufe wichen je nach "
                   "Zufalls-Seed um bis zu rund 7 % ab.")


def hinweis_einschwingen(last):
    """Hinweis bei hoher Auslastung (None darunter). Die Zahlen stammen aus plp_messung.json, Abschnitt „einschwingen“."""
    if last < C.LAST_HINWEIS:
        return None
    return (f"Auslastung {prozent(last)}: Für diese Last sind {ganz(C.AUFTRAEGE)} Aufträge je Wiederholung kurz. {EINSCHWING_SATZ}")


def verdict_wartezeit(lauf):
    """Verdikt Reiter 2."""
    r, N = lauf["r"], lauf["N"]
    if lauf["instabil"]:
        wie = "exakt" if lauf["grenze_exakt"] else "gemessen"
        return "warning", (f"**Instabil:** Die Nachfrage {zahl(r)} je Minute ist nicht kleiner als der Durchsatz, den die Linie mit Deckel {N} "
                           f"höchstens liefert ({zahl(lauf['grenze'], 3)}, {wie}). Der Warteraum wächst mit der Lauflänge, Mittelwerte sagen dann nichts.")
    b = lauf["system"]
    push = float(lauf["push"]["system"].mean())
    linie = float(lauf["conwip"]["linie"].mean())
    if lauf["nie_bindend"]:
        return "info", f"Der Deckel {N} band in diesem Lauf nie: CONWIP ist hier **identisch mit Push** ({auftraege(push)} Aufträge)."
    text = (f"Nachfrage {zahl(r)} je Minute, Deckel {N}: in der Linie **{auftraege(linie)}** Aufträge (Push: {auftraege(push)}), mit dem "
            f"Warteraum davor **{auftraege(b.mittel_a)}**")
    if b.urteil == "gleich":
        text += f" (Abstand zu Push mit diesem Lauf nicht nachweisbar, {plus_minus(halb_rel(b))})."
    else:
        text += f" ({zahl(100 * (b.verhaeltnis - 1), 0 if b.verhaeltnis >= 1.095 else 1)} % {b.urteil} als Push)."
    if lauf["frueher"] == 0:
        text += (" Kein Auftrag ist früher fertig als unter Push; das folgt hier aus der Rechenregel. Für Losbildung, Reihenfolgetausch "
                 "oder zeitabhängige Ausfälle ist der Satz hier nicht gezeigt.")
    if lauf["nahe_grenze"]:
        text += (f" Die Nachfrage liegt nahe am Durchsatz mit Deckel ({zahl(lauf['grenze'], 3)}): die Mittelwerte schwanken hier stark mit "
                 "Zufalls-Seed und Lauflänge.")
    return ("warning" if b.urteil == "mehr" else "info"), text


def verdict_orte(lauf):
    """Kurzfassung für die Kernfrage „Wo warten die Aufträge?“ (nachfragegetriebenes CONWIP)."""
    if lauf["instabil"]:
        return "warning", (f"Mit Deckel {lauf['N']} ist die Linie bei Nachfrage {zahl(lauf['r'])} instabil: Der Warteraum davor wächst mit der "
                           "Lauflänge.")
    linie, system = float(lauf["conwip"]["linie"].mean()), float(lauf["conwip"]["system"].mean())
    push = float(lauf["push"]["system"].mean())
    davor = max(0.0, system - linie)
    if lauf["nie_bindend"]:
        return "info", f"Der Deckel band nie: Alle {auftraege(system)} Aufträge sind in der Linie, wie bei Push."
    return "info", (f"Im **Warteraum vor der Linie**: im Mittel {auftraege(davor)} Aufträge; in der Linie {auftraege(linie)}, zusammen "
                    f"{auftraege(system)} (Push: {auftraege(push)}).")


def verdict_kapazitaet(lauf):
    """Verdikt Reiter 3. Jeder Fall nennt auch die offenen Aufträge mit Warteraum: sonst sähe Pull nur nach weniger Bestand aus."""
    k = lauf["kappa"]
    s = lauf["systeme"]
    plan = C.UE_PLAN_RATE
    pt, pp, cs, cn = s["push_takt"], s["push_poisson"], s["conwip_satt"], s["conwip_nachfrage"]
    offen = (f" Offene Aufträge mit Warteraum: nachfragegetrieben {auftraege(cn['offen'])}, Push mit derselben Nachfrage "
             f"{auftraege(pp['offen'])}.")
    if k < plan - 1e-9:
        text = (f"Die Linie schafft nur {zahl(k)} Aufträge je Minute, weniger als die Plan-Rate {zahl(plan)}: Push getaktet hält im "
                f"letzten Fünftel rund **{ganz(round(pt['linie'], -2))}** Aufträge in der Linie, CONWIP {ganz(cs['linie'])} (gesättigt) bzw. "
                f"{ganz(cn['linie'])} (nachfragegetrieben).")
        if max(cs["th"], cn["th"]) < pt["th"]:
            unten, oben = zahl(min(cs["th"], cn["th"])), zahl(max(cs["th"], cn["th"]))
            spanne = unten if unten == oben else f"{unten} bis {oben}"
            text += f" Geliefert wird bei Pull weniger ({spanne} gegen {zahl(pt['th'])} je Minute)."
        return "warning", text + offen
    zahlen = (f"Durchsatz im letzten Fünftel: Push getaktet {zahl(pt['th'])}, CONWIP gesättigt {zahl(cs['th'])}, nachfragegetrieben "
              f"{zahl(cn['th'])} je Minute (Plan {zahl(plan)}). In der Linie: Push getaktet {auftraege(pt['linie'])}, CONWIP "
              f"{auftraege(cs['linie'])} bzw. {auftraege(cn['linie'])} Aufträge.")
    if abs(k - plan) < 1e-9:
        return "warning", f"Grenzfall: Die Kapazität ist so groß wie die Plan-Rate. {zahlen}{offen}"
    if cs["th"] > plan * 1.005:
        return "info", (f"{zahlen} Gesättigtes CONWIP liefert **mehr** als geplant, weil es keine Nachfrage kennt; das ist ein anderer "
                        f"Vergleich, kein Vorteil.{offen}")
    if cn["th"] < pp["th"] - 0.005:
        return "warning", (f"{zahlen} Obwohl die Kapazität von {zahl(k)} Aufträgen je Minute über der Plan-Rate {zahl(plan)} liegt, liefert "
                           f"die nachfragegetriebene Linie weniger als Push mit derselben Nachfrage: der Deckel {C.UE_N_NACHFRAGE} begrenzt den "
                           f"Durchsatz unter die Nachfrage.{offen}")
    return "info", zahlen + offen


def verdict_kanban(lauf):
    """Verdikt Reiter 4 (m = 4, exponentiell, gesättigt, exakt)."""
    p, e = lauf["punkt"], lauf["eins"]
    name = "(" + ", ".join(map(str, p["karten"])) + ")"

    def gegen_conwip(v):
        if abs(v - 1) < 0.005:
            return "etwa so viel Bestand wie CONWIP"
        return f"{zahl(100 * abs(v - 1), 0)} % {'mehr' if v > 1 else 'weniger'} Bestand als CONWIP"

    text = f"{name}: **{gegen_conwip(p['verhaeltnis'])}** bei gleichem Durchsatz ({zahl(p['th'])} je Minute)."
    k1 = p["karten"][0]
    if k1 > 1:
        n1 = "(" + ", ".join(map(str, e["karten"])) + ")"
        wartend = "ein Auftrag wartete" if k1 == 2 else f"{k1 - 1} Aufträge warteten"
        text += f" {n1}: derselbe Durchsatz, {gegen_conwip(e['verhaeltnis'])}, denn {wartend} nur an Station 1."
    alle = lauf["alle"]
    if alle is not None:
        n_b = "(" + ", ".join(map(str, alle["beste"])) + ")"
        if alle["anzahl"] == 1:
            text += f" Mit {lauf['summe']} Karten gibt es nur diese eine Verteilung."
        else:
            text += (f" Kleinstes Verhältnis aller {ganz(alle['anzahl'])} Verteilungen mit {lauf['summe']} Karten: {n_b} mit "
                     f"{gegen_conwip(alle['beste_verh'])} beim eigenen Durchsatz {zahl(alle['beste_th'])}.")
        if alle["th_max"] < alle["th_conwip"]:
            text += (f" Bei gleicher Kartenzahl liefert CONWIP mehr ({zahl(alle['th_conwip'])} gegen höchstens {zahl(alle['th_max'])} je "
                     "Minute mit Kanban).")
    else:
        text += f" Für Kartensummen über {C.KANBAN_SUMME_TABELLE} sind nicht alle Verteilungen gerechnet."
    art = "success" if p["verhaeltnis"] < 0.995 else "warning" if p["verhaeltnis"] > 1.005 else "info"
    return art, text
