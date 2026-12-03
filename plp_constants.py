"""Konstanten: Modellgrößen, Regler-Grenzen, Messlänge, Farben und Presets.

Alle Dauern, Raten und Störungen sind erfunden; die Zeiteinheit ist die Minute, die mittlere Bearbeitungszeit je Station ist 1 Minute."""

# --- Linie -----------------------------------------------------------------------------------------------------------------------------------
M_MIN, M_MAX, DEFAULT_M = 2, 8, 4
CV2_WERTE = (0.0, 0.25, 1.0, 4.0)          # quadrierter Variationskoeffizient der Bearbeitungszeiten (Gamma; 0 = fest)
DEFAULT_CV2 = 1.0
N_MIN = 1
N_FAKTOR_MAX = 19                          # Deckel höchstens 19 * (m - 1); bei exponentiellen, ausgeglichenen Linien sind das 95 % der Kapazität
DEFAULT_N = 27
STOERUNGEN = ("keine", "engpass110", "engpass125", "ausfall10", "ausfall100", "ruest")
DEFAULT_STOERUNG = "keine"
STOERUNG_NAMEN = {
    "keine": "keine",
    "engpass110": "Engpass: mittlere Dauer 1,10",
    "engpass125": "Engpass: mittlere Dauer 1,25",
    "ausfall10": "Ausfälle, mittlere Reparatur 10 min",
    "ausfall100": "Ausfälle, mittlere Reparatur 100 min",
    "ruest": "Rüstzeit 1 min bei der Hälfte der Aufträge",
}
VERFUEGBARKEIT = 0.9                       # betriebsabhängige Ausfälle: Anteil der Bearbeitungszeit an Bearbeitung plus Reparatur
REPARATUR = {"ausfall10": 10.0, "ausfall100": 100.0}
ENGPASS = {"engpass110": 1.10, "engpass125": 1.25}
RUEST_ZEIT, RUEST_ANTEIL = 1.0, 0.5

# Push-Freigabe: quadrierter Variationskoeffizient der Abstände zwischen zwei Freigaben
FREIGABE_WERTE = (0.0, 0.25, 0.5, 1.0, 2.0)
DEFAULT_FREIGABE = 0.0
FREIGABE_NAMEN = {
    0.0: "getaktet (Streuung 0)",
    0.25: "Abstände mit Streuung 0,25",
    0.5: "Abstände mit Streuung 0,5",
    1.0: "Poisson (Streuung 1)",
    2.0: "Abstände mit Streuung 2",
}

# --- Messung -----------------------------------------------------------------------------------------------------------------------------------
WIEDERHOLUNGEN = 12                        # gepaarte Wiederholungen je Live-Rechnung
AUFTRAEGE = 20000                          # Aufträge je Wiederholung
EINSCHWING_ANTEIL = 0.10                   # so viele erste Aufträge zählen nicht
KAPAZITAETSGRENZE = 0.995                  # Push-Rate ab diesem Anteil der Kapazität: die Demo vergleicht nicht (kein verlässlicher Mittelwert)
KAPAZITAET_WARNUNG = 0.97                  # darüber: Hinweis, dass die Mittelwerte an der Lauflänge hängen
DECKEL_HINWEIS = 0.95                      # Nachfrage ab diesem Anteil am Durchsatz mit Deckel: Mittelwerte hängen am Seed
LAST_HINWEIS = 0.93                        # ab dieser Auslastung: Hinweis, dass kurze Läufe die Push-Mittelwerte schlecht treffen

# --- nachfragegetriebenes CONWIP ---------------------------------------------------------------------------------------------------------------
R_MIN, R_MAX, DEFAULT_R = 0.50, 0.95, 0.90
ND_MIN, ND_MAX, DEFAULT_ND = 1, 200, 40

# --- falsche Kapazität -------------------------------------------------------------------------------------------------------------------------
KAPPA_WERTE = (0.80, 0.85, 0.90, 0.95, 1.00, 1.10, 1.25)
DEFAULT_KAPPA = 0.80
CV2_KAPPA_WERTE = (0.25, 1.0)
UE_M = 4
UE_PLAN_RATE = 0.9
UE_N_GESAETTIGT = 27
UE_N_NACHFRAGE = 40
UE_HORIZONT = 20000.0
UE_AUFTRAEGE = 26000                       # genug, damit auch gesättigtes CONWIP bei kappa = 1,25 bis zum Horizont Aufträge hat
UE_FENSTER = 0.8                           # gemessen wird im letzten Fünftel [0,8 T; T]

# --- Kanban ------------------------------------------------------------------------------------------------------------------------------------
K_MIN, K_MAX = 1, 10
KANBAN_M = 4
KANBAN_SUMME_TABELLE = 20                  # bis zu dieser Kartensumme sind alle Verteilungen exakt gerechnet und eingefroren

# --- Zufall ------------------------------------------------------------------------------------------------------------------------------------
SEED_MAX, DEFAULT_SEED = 999999, 7
TABELLEN_SEED = 2026                       # Zufalls-Seed der eingefrorenen Tabellen
TABELLEN_AUFTRAEGE = 100000
TABELLEN_WIEDERHOLUNGEN = 600              # so viele, dass bei vier Stationen auch Unterschiede um 1 % nachweisbar werden
TABELLEN_BLOCK = 20                        # so viele Wiederholungen werden gemeinsam gerechnet (Speicher)

# --- Reiter ------------------------------------------------------------------------------------------------------------------------------------
ANSICHTEN = ("durchsatz", "wartezeit", "kapazitaet", "kanban")
ANSICHT_NAMEN = {
    "durchsatz": "Gleicher Durchsatz",
    "wartezeit": "Wohin geht die Wartezeit?",
    "kapazitaet": "Falsche Kapazität",
    "kanban": "Kanban-Karten",
}

# --- Abschnitt „Wie viele Stationen?“ ----------------------------------------------------------------------------------------------------------
STUFEN = (3, 9, 19)                        # Deckel N = Stufe * (m - 1); exponentiell: 75 %, 90 %, 95 % der Kapazität
STUFEN_NAMEN = {3: "N = 3·(m − 1)", 9: "N = 9·(m − 1)", 19: "N = 19·(m − 1)"}
STATIONEN_CV2 = (1.0, 0.25)

# --- Farben ------------------------------------------------------------------------------------------------------------------------------------
FARBE_CONWIP = "#2F6B65"
FARBE_PUSH = "#C0702F"
FARBE_PUSH2 = "#8C6BB1"
FARBE_WARTERAUM = "rgba(47,107,101,0.40)"
FARBE_GRAU = "rgba(120,120,120,0.55)"
FARBE_LINIE = "#4c78a8"

# --- Presets -----------------------------------------------------------------------------------------------------------------------------------
# Schlüssel eines Presets sind die Kurznamen aus plp_presets.PRESET_KEYS; fehlt ein Schlüssel, gilt der Standardwert.
PRESETS = {
    "Gegen Zufallsfreigabe (4 Stationen)": {"ansicht": "durchsatz", "freigabe": 1.0},
    "Gegen getaktete Freigabe (4 Stationen)": {"ansicht": "durchsatz", "freigabe": 0.0},
    "Zwei Stationen": {"ansicht": "durchsatz", "m": 2, "n": 9},
    "Acht Stationen": {"ansicht": "durchsatz", "m": 8, "n": 63},
    "Ausfälle an Station 3": {"ansicht": "durchsatz", "n": 19, "stoerung": "ausfall10"},
    "Feste Dauern (Gegenfall)": {"ansicht": "durchsatz", "n": 3, "cv2": 0.0},
    "Wartezeit vor der Linie": {"ansicht": "wartezeit", "r": 0.90, "nd": 40},
    "Überlast (κ = 0,8)": {"ansicht": "kapazitaet", "kappa": 0.80},
    "Karten gleich verteilt": {"ansicht": "kanban", "k1": 5, "k2": 5, "k3": 5, "k4": 5},
    "Karten nach hinten verteilt": {"ansicht": "kanban", "k1": 1, "k2": 5, "k3": 5, "k4": 5},
}
PRESET_HELP = {
    "Gegen Zufallsfreigabe (4 Stationen)": "Vier Stationen, exponentielle Dauern, Deckel 27; Push gibt mit Poisson-Abständen frei.",
    "Gegen getaktete Freigabe (4 Stationen)": ("Dieselbe Linie; Push gibt in festem Takt frei. Das ist die Voreinstellung. Der kurze "
                                               "Live-Lauf löst den kleinen Unterschied hier meist nicht auf; die großen Kennzahlen "
                                               "kommen deshalb aus der längeren vorgerechneten Messung."),
    "Zwei Stationen": "Zwei Stationen, Deckel 9, Push in festem Takt.",
    "Acht Stationen": "Acht Stationen, Deckel 63, Push in festem Takt.",
    "Ausfälle an Station 3": "Vier Stationen, Deckel 19, betriebsabhängige Ausfälle an Station 3 (Verfügbarkeit 90 %, Reparatur 10 min), Push in festem Takt.",
    "Feste Dauern (Gegenfall)": "Vier Stationen, jede Bearbeitung dauert genau 1 Minute, Deckel 3, Push in festem Takt.",
    "Wartezeit vor der Linie": "Nachfrage 0,9 Aufträge je Minute, Deckel 40: Wo warten die Aufträge, die nicht in der Linie sind?",
    "Überlast (κ = 0,8)": "Die Linie arbeitet nur mit 80 % der geplanten Geschwindigkeit, freigegeben wird nach Plan.",
    "Karten gleich verteilt": "Kanban mit je 5 Karten an vier Stationen.",
    "Karten nach hinten verteilt": "Eine Karte an Station 1, je 5 an den Stationen 2 bis 4.",
}
