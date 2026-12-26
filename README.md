# Pull gegen Push: Wohin geht der Bestand? – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-pull-push-demo.streamlit.app/)**

Fall-Demo: eine kleine, erfundene Fertigungslinie mit m Stationen hintereinander. **Push** gibt Aufträge nach Plan frei, unabhängig davon, was in
der Linie liegt. **CONWIP** (constant work in process) hält höchstens N Aufträge gleichzeitig in der Linie. **Kanban** begrenzt den Bestand je
Station. Anwendungsbeispiel, keine Beratung; alle Daten sind erfunden.

## Warum dieses Problem

„Pull spart Bestand“ ist ohne zwei Angaben keine Aussage: **gegen welche Freigabe** verglichen wird und **was gezählt wird**, nur die Aufträge in
der Linie (Work in Progress) oder auch die, die davor warten. In diesem Modell hängt der Vergleich gegen eine getaktete Freigabe zusätzlich an der
**Stationszahl**, an der Streuung und an Störungen. Die Demo zeigt jede dieser Angaben mit ihren Zahlen.

## Modell

* **Linie:** m Stationen (2 bis 8) hintereinander, je eine Maschine, Reihenfolge FIFO, gleichartige Aufträge, unbegrenzte Puffer (außer Kanban),
  Übergabe ohne Zeit. Zeiteinheit Minute, mittlere Bearbeitungszeit 1 Minute je Station.
* **Dauern:** Gamma-verteilt mit quadriertem Variationskoeffizienten cv² (0 = fest, 0,25, 1 = exponentiell, 4).
* **Störung an Station 3** (bei zwei Stationen an Station 2): keine, Engpass (mittlere Dauer 1,10 oder 1,25), betriebsabhängige Ausfälle
  (Verfügbarkeit 90 %, mittlere Reparatur 10 oder 100 Minuten) oder 1 Minute Rüstzeit bei der Hälfte der Aufträge.
* **Push:** Freigabe nach Plan, getaktet oder mit Gamma-verteilten Abständen (Streuung 0,25 bis 2; Streuung 1 ist der Poisson-Strom).
* **CONWIP gesättigt:** Aufträge stehen immer bereit, höchstens N in der Linie. **Nachfragegetrieben:** Poisson-Nachfrage, Freigabe
  R_j = max(A_j, D_{j−N,m}), wer nicht freigegeben ist, wartet im Warteraum davor.
* **Kanban:** Station i hält höchstens K_i Aufträge (wartend, in Arbeit, fertig und blockiert); Blockieren nach der Bedienung; Station 1 gesättigt.
* **Bestand in der Linie:** Zeitmittel der Aufträge zwischen Freigabe und Fertigstellung, die vor Station 1 wartenden eingeschlossen.
  **Durchlaufzeit** = Freigabe bis fertig, **Lieferzeit** = Nachfrage bis fertig.
* **Gleicher Durchsatz:** Push gibt mit genau dem Durchsatz frei, den CONWIP mit Deckel N gemessen erreicht, bei denselben Bearbeitungszeiten.

Vollständig mit Symbolen und Formeln im Expander **📐 Mathematische Formulierung** der App.

## Methodik

* **Rekursion** D_{j,i} = max(D_{j,i−1}, D_{j−1,i}) + S_{j,i} für Push und CONWIP, viele Wiederholungen gemeinsam (`plp_linie.py`).
* **Exakt** für exponentielle Dauern: Mean Value Analysis (CONWIP als geschlossenes Netz), offenes Jackson-Netz (Push mit Poisson-Freigabe),
  Markov-Kette (Kanban, `plp_kanban.py`).
* **Live:** 12 gepaarte Wiederholungen zu je 20 000 Aufträgen, die ersten 10 % zählen nicht. „weniger“ oder „mehr“ nur, wenn das 95-%-Intervall der
  gepaarten Differenz die Null ausschließt, sonst „nicht unterscheidbar“. Kleine Unterschiede löst dieser kurze Lauf nicht auf. Gibt es für
  genau die gewählte Linie, den Deckel und die Freigabe eine vorgerechnete Messung (getaktet oder Poisson), zeigen die großen Kennzahlen
  diese, sonst den Live-Lauf; die Überschrift darüber nennt die Quelle.
* **Vorgerechnet** (Zufalls-Seed 2026, 600 Wiederholungen zu je 100 000 Aufträgen, dieselbe Rechnung in Blöcken): Stationszahl, Störungen,
  Streuung (`plp_tab_stationen.json`, `plp_tab_stoerung.json`). Dazu alle Kanban-Verteilungen mit höchstens 20 Karten (`plp_tab_kanban.json`,
  exakt). Erzeugt und geprüft mit `python tools/plp_make_tabellen.py [--check]`. Weitere Messungen: `plp_messung.json`
  (`python tools/plp_messung.py [--check]`).
* **Zufall:** eigener, vektorisierter SplitMix64-Generator (`plp_rng.py`), je Zweck, Wiederholung und Station ein eigener Strom; so bekommen
  CONWIP und Push dieselben Bearbeitungszeiten.

Alle Zahlen unten gelten für dieses Modell. Wo nichts anderes steht: ausgeglichene Linie ohne Störung, exponentielle Dauern.

## Befunde (gemessen, keine Behauptungen)

### Gegen welche Freigabe, bei wie vielen Stationen? (Zufalls-Seed 2026, 600 Wiederholungen zu je 100 000 Aufträgen, `plp_tab_stationen.json`)

| Frage | Befund |
|---|---|
| gegen Poisson-Freigabe | CONWIP hält weniger in allen 42 Zellen (m = 2 bis 8, cv² 1 und 0,25, N = 3, 9, 19 · (m − 1)). Exponentiell: Verhältnis 0,499 bis 0,500 bei m = 2, 0,749 bis 0,751 bei m = 4, 0,875 bis 0,876 bei m = 8; exakt (m − 1)/m |
| gegen getaktete Freigabe, m = 2 | CONWIP hält weniger in 6 von 6 Zellen, Verhältnis 0,78 bis 0,86 |
| gegen getaktete Freigabe, m = 3 | weniger in 6 von 6 Zellen, Verhältnis 0,95 bis 0,97 |
| gegen getaktete Freigabe, m = 4 | mehr in 6 von 6 Zellen, Verhältnis 1,012 bis 1,015 |
| gegen getaktete Freigabe, m = 5 bis 8 | mehr in 24 von 24 Zellen, Verhältnis 1,031 bis 1,064 |
| Streuung der Durchlaufzeit in der Linie | bei CONWIP kleiner in allen 42 Zellen gegen getaktete und in allen 42 gegen Poisson-Freigabe |

Die Ursache der Abhängigkeit von der Stationszahl ist nicht untersucht. Bei exponentiellen Dauern und N = 9 · (m − 1) (90 % der Kapazität)
liegt das Verhältnis gegen die getaktete Freigabe bei 0,958 (m = 3), 1,015 (m = 4) und 1,041 (m = 5).

**Wie genau ist das?** Die halbe Breite des 95-%-Intervalls liegt bei vier Stationen zwischen 0,07 % und 0,7 % des Push-Bestands. Gegen die
Poisson-Freigabe ist (m − 1)/m exakt bekannt: Die 21 exponentiellen Zellen weichen um weniger als 0,3 % davon ab, jeweils innerhalb ihres
Intervalls. Bei cv² = 0,25 liegen die Deckel 9 · (m − 1) und 19 · (m − 1) bei rund 97 bis 99 % der Kapazität; Werte so nahe an der Kapazität
hängen stärker an der Lauflänge.

Bei **cv² = 4** (`plp_messung.json`, `hohe_streuung`; m = 2, 3, 4, 6, 8, dieselben Deckel, dieselbe Datenmenge): weniger bei m = 2 und 3 (0,54 bis
0,95), bei m = 4 weniger bei N = 9 (0,959), aber mehr bei N = 27 und 57 (1,007 und 1,016), mehr bei m = 6 und 8 (1,05 bis 1,07).

### Was die kurze Messung nicht auflöst

**Ein einzelner Lauf entscheidet den Vergleich nicht** (`einzellaeufe`, 40 Zufalls-Seeds, 1 × 20 000 Aufträge): gegen getaktete Freigabe liegt das
Verhältnis bei m = 4, N = 27 zwischen 0,97 und 1,06 (12 von 40 unter 1), bei m = 2, N = 9 zwischen 0,73 und 0,86 (40 von 40 unter 1).

**Auch die 12 Wiederholungen der App lösen kleine Unterschiede nicht verlässlich auf** (`live_urteile`, 40 Zufalls-Seeds, getaktete Freigabe):

| Linie | Urteile | halbe Intervallbreite (Median) |
|---|---|---|
| m = 4, N = 9 | 21 mehr, 19 nicht unterscheidbar | 1,3 % |
| m = 4, N = 27 | 4 mehr, 36 von 40 nicht unterscheidbar | 3,2 % |
| m = 4, N = 57 | 1 mehr, 39 nicht unterscheidbar | 6,5 % |
| m = 8, N = 63 | 40 mehr | 2,6 % |
| m = 2, N = 9 | 40 weniger | 4,2 % |

„Nicht unterscheidbar“ ist eine Aussage über die Datenmenge, nicht darüber, dass beide gleich viel halten. Das Intervall ist dabei vorsichtig:
Es behandelt die Push-Rate als fest, obwohl sie aus denselben Läufen stammt; über die 40 Zufalls-Seeds streute das Verhältnis nur etwa 0,5- bis
0,7-mal so stark, wie das Intervall eines Laufs unterstellt. Für die vorgerechneten Intervalle ist das nicht gesondert geprüft.

### Wie streut die Freigabe? (N = 9 · (m − 1), 600 Wiederholungen zu je 100 000 Aufträgen, `freigabestreuung`)

| Streuung der Abstände | 0 (Takt) | 0,25 | 0,5 | 1 (Poisson) | 2 |
|---|---|---|---|---|---|
| m = 2 | 0,79 | 0,69 | 0,61 | 0,50 | 0,37 |
| m = 4 | 1,015 | 0,93 | 0,86 | 0,75 | 0,61 |
| m = 8 | 1,062 | 1,004 | 0,96 | 0,88 | 0,76 |

(Verhältnis Bestand CONWIP / Push bei gleichem Durchsatz; Werte über 1: CONWIP hält mehr. Alle 15 Zellen sind von 1 unterscheidbar.)

### Streuung und Störungen (m = 4, 600 Wiederholungen zu je 100 000 Aufträgen, `plp_tab_stoerung.json`)

| Frage | Befund |
|---|---|
| Störung an Station 3, gegen getaktete Freigabe (N = 8, 12, 19, 27) | CONWIP hält weniger in 16 von 18 vergleichbaren Zellen; Ausnahmen mit etwas mehr: Engpass 1,10 bei N = 8 (1,007) und N = 12 (1,002). Verhältnis: Ausfälle mit Reparatur 10 min 0,76 bis 0,84, mit 100 min 0,24 bis 0,28; Engpass 1,25 0,39 bis 0,97; Rüstzeit 0,83 (N = 8) und 0,47 (N = 12), bei N = 19 und 27 kein Vergleich |
| Zellen, die stark an der Lauflänge hängen | Engpass 1,25 mit N = 19 und 27 und Rüstzeit mit N = 12 liegen über 97 % der Kapazität (in der App mit * markiert). Auch bei den Reparaturen von 100 min schwanken kurze Läufe stark, ohne Stern: in der Länge der App (12 × 20 000, 40 Zufalls-Seeds, `ausfall_live`) 0,24 bis 0,34 bei N = 8 und 0,19 bis 0,35 bei N = 27 |
| ohne Störung, Dauern mit cv² 0 bis 4, N von 2 bis 40, gegen Poisson | weniger in allen 29 vergleichbaren der 36 gerechneten Zellen (0,47 bis 0,91) |
| ohne Störung, gegen getaktete Freigabe, 12 Zellen mit Durchsatz ab 0,75 | Verhältnis 1,000 (feste Dauern) bis 1,016 |
| ohne Störung, gegen getaktete Freigabe, nach Streuung | cv² = 1: weniger bei N = 2 und 3 (0,982 und 0,998), mehr ab N = 4 (1,004 bis 1,016); cv² = 4: weniger bei N = 2 bis 19 (0,767 bis 0,998), mehr bei N = 27 und 40 (1,007 und 1,014); cv² = 0,25: mehr bei N = 2 bis 40 (1,011 bis 1,033) |
| feste Dauern (cv² = 0, N = 2 und 3) | kein Unterschied zur getakteten Freigabe (1,000) |
| Standardabweichung der Durchlaufzeit gegen getaktet, in den gerechneten Zellen | bei CONWIP größer nur bei cv² = 0,25 mit N = 2 (1,06 gegen 0,99) und N = 3 (1,13 gegen 1,07), gleich bei festen Dauern, sonst kleiner |

### Wohin geht die Wartezeit? (m = 4, exponentiell)

* **Nie früher fertig** (`pfadvergleich`): In 400 Zufallsszenarien (m = 1 bis 8, mit Störungen) verließ unter nachfragegetriebenem CONWIP in
  5 385 000 verglichenen Abgangszeiten kein Auftrag eine Station früher als unter Push; in 110 Szenarien band der Deckel nie. Das folgt aus der
  Rekursion (Begründung in der App), unter den Voraussetzungen: dieselbe Bearbeitungszeit je Auftrag und Station, FIFO, Dauern unabhängig vom
  Freigabezeitpunkt. Für zeitabhängige Ausfälle, Losbildung oder Reihenfolgetausch ist der Satz hier nicht gezeigt; bei Reihenfolgetausch oder
  warteschlangenabhängigen Dauern kann er verletzt sein.
* **Größe** (`nachfrage_anker`, Nachfrage 0,9, Deckel 40, Zufalls-Seed 2026, 300 Wiederholungen zu je 200 000 Aufträgen): in der Linie 31,6
  statt 36,1 Aufträge, mit dem Warteraum davor 42,0 (1,16-fach). Lieferzeit im Mittel 46,6 statt 40,1 Minuten, Standardabweichung 26,6 statt
  20,0; nur die Zeit in der Linie streut weniger (11,3). Bei Deckel 60 sind es noch 1,2 % mehr, bei Deckel 100 ist der Unterschied
  verschwindend klein (0,01 %).
* **Live** (`live_nachfrage`, 40 Zufalls-Seeds, 12 × 20 000 Aufträge): das Verhältnis „zusammen“ liegt zwischen 1,08 und 1,24 (Median 1,14), immer
  über 1. Der Deckel liegt hier nahe an der Nachfrage (Durchsatz mit Deckel 40 exakt 0,930), deshalb schwanken die Mittelwerte stark.

### Falsch geschätzte Kapazität (m = 4, Freigabe 0,9 je Minute, Horizont 20 000 Minuten, letztes Fünftel, `ueberlast`)

| κ = 0,8, cv² = 1 | Durchsatz je Minute | in der Linie | offen mit Warteraum |
|---|---|---|---|
| Push getaktet | 0,791 | 2088 | 2088 |
| Push mit Poisson-Nachfrage | 0,791 | 2035 | 2035 |
| CONWIP gesättigt (N = 27) | 0,722 | 27 | – |
| CONWIP nachfragegetrieben (N = 40) | 0,746 | 40 | 2776 |

Pull liefert hier weniger, und zusammen mit dem Warteraum sind mehr Aufträge offen. Bei cv² = 0,25 sind die Durchsätze 0,798 (Push getaktet),
0,778 (gesättigt) und 0,784 (nachfragegetrieben), offen 2042 gegen 1910 (nachfragegetrieben gegen Push mit derselben Nachfrage).
Gesättigtes CONWIP hat bei exponentiellen Dauern exakt den Durchsatz κ · N / (N + 3), bei κ = 0,8 also 0,72. Bei κ ≥ 1,1 liefert es mehr als geplant, weil es keine
Nachfrage kennt: ein anderer Vergleich, kein Vorteil. Bei κ = 0,95 und cv² = 1 liegt die Kapazität (0,95 je Minute) über der Plan-Rate,
trotzdem liefert die nachfragegetriebene Linie weniger als Push (0,884 gegen 0,894) und hält mehr offene Aufträge (301 gegen 59): der Deckel 40 begrenzt den Durchsatz auf
exakt 0,95 · 40/43 = 0,884, unter die Nachfrage.

**Deckel für 90 % der Kapazität** (`deckel_90`, m = 4): exakt 27 bei exponentiellen Dauern und exakt 9 bei cv² = 0,25 (Dauern aus vier
exponentiellen Anteilen, Markov-Kette: Durchsatz 0,885131 mit N = 8 und 0,900253 mit N = 9). Bei cv² = 4 simuliert rund 100: 99 bis 104 je
Zufalls-Seed (sechs Seeds, 12 × 100 000 Aufträge).

### Kanban: wohin mit den Karten? (m = 4, exponentiell, Station 1 gesättigt, exakt, `plp_tab_kanban.json`)

| Frage | Befund |
|---|---|
| kleinstes Verhältnis Bestand Kanban / CONWIP bei gleichem Durchsatz, Kartensumme 8 / 12 / 16 / 20 | 0,841 bei (1,1,2,4), 0,822 bei (1,2,4,5), 0,808 bei (1,3,5,7), 0,795 bei (1,3,6,10) |
| Verteilungen mit weniger Bestand als (rechnerisch fortgesetztes) CONWIP | 7 von 35, 22 von 165, 52 von 455, 101 von 969 (keine näher als 10⁻⁶ an 1) |
| gleich verteilt (K, K, K, K), K = 2 bis 10 | 14 bis 32 % mehr Bestand als CONWIP |
| dieselbe Linie mit einer Karte an Station 1, (1, K, K, K) | 6 bis 13 % weniger als CONWIP, bei exakt demselben Durchsatz |
| Warum | K₁ − 1 zusätzliche Karten an Station 1 ändern den Durchsatz nicht und erhöhen den Bestand um genau K₁ − 1: diese Aufträge warten nur an der ersten Station |
| gleiche Kartenzahl | CONWIP liefert mehr Durchsatz als jede Kanban-Verteilung (Summe 20: 0,870 gegen höchstens 0,815) |

„Beste Verteilung“ gilt nur für vier Stationen, exponentielle Dauern, Summe bis 20 und das genannte Verhältnis; CONWIP zwischen ganzen Deckeln
ist rechnerisch fortgesetzt (N = TH · 3 / (1 − TH)). Der Sonderfall zwei Stationen mit K = (1, B + 1) hat den Durchsatz (B + 2)/(B + 3) und ist
Thema der Nachbar-Demo [Puffer zur Entkopplung](https://github.com/sebastianhanisch-net/puffer-entkopplung-demo).

## Befunde und Korrekturen gegenüber der ersten Rechnung

* **Vier Stationen gegen getaktete Freigabe:** Eine frühere Messung ergab „CONWIP hält 1 bis 3 % mehr“. Eine erste Fassung dieser Demo
  (12 Wiederholungen zu je 100 000 Aufträgen) konnte den Unterschied in 4 der 6 Zellen nicht von der Streuung trennen und folgerte daraus
  fälschlich eine Grenze bei fünf Stationen. Das lag an der Datenmenge. Mit 600 Wiederholungen zu je 100 000 Aufträgen: mehr in allen 6 Zellen, 1,2 bis 1,5 %.
  Ebenso bei drei Stationen: weniger auch in den 2 Zellen mit N = 38, die zuvor unentschieden waren.
* **Zellen nahe an der Kapazität** weichen von der früheren Messung ab (Engpass 1,25 mit N = 27: 0,39 statt 0,44; Rüstzeit mit N = 12: 0,47 statt
  0,50). Solche Werte hängen an Lauflänge und Zufalls-Seed und sind in der App markiert.
* **Kurze Läufe bei hoher Last** (`einschwingen`, 95 % Auslastung, Poisson-Freigabe, 20 000 Aufträge, 100 Zufalls-Seeds mit je 60 Läufen): Der
  Push-Bestand liegt im Mittel 0,8 % (m = 4) bzw. 1,9 % (m = 8) unter der exakten Formel. Einzelne Mittel über 60 Läufe liegen zwischen rund 5 %
  darüber und 7 % darunter (m = 4) bzw. 4 % darüber und 7 % darunter (m = 8). Eine erste Fassung nannte 5 % und 7 % als Defizit; das war die
  Gruppe eines einzigen Zufalls-Seeds (2026). Die App weist ab 93 % Auslastung darauf hin.
* **Deckel für 90 % der Kapazität** bei cv² = 0,25: 9 (exakt), nicht 10. Die erste Suche behandelte eine verrauschte Simulationszahl als exakt.
* **Eigener Zufallsgenerator** statt `numpy.random`: vektorisiertes SplitMix64 mit derselben ganzzahligen Folge wie die Referenz; Dauern werden mit
  Logarithmen und Gamma-Quantilen aus numpy/scipy erzeugt, deshalb prüfen die Tests Simulationszahlen als Bänder.

## Ehrliche Grenzen

* Alle Daten sind erfunden; keine Aussage über Betriebe, Lean-Programme oder Kosten. Ob Bestand in der Linie teurer ist als ein Auftrag im
  Warteraum, ist eine Annahme und hier nicht bewertet.
* Die Ursache der Abhängigkeit des Vergleichs von der Stationszahl ist nicht untersucht.
* Der kurze Live-Lauf löst kleine Unterschiede nicht verlässlich auf (siehe oben); die vorgerechneten Messungen gelten für ihren einen
  Zufalls-Seed und ihre Lauflänge.
* Störungen nur an Station 3, vorgerechnet nur für vier Stationen; zeitabhängige Ausfälle (auch im Leerlauf) nicht modelliert.
* „Wohin geht die Wartezeit?“ und „Falsche Kapazität“ nur für ausgeglichene Linien ohne Störung; die genannten Größen nur für vier Stationen.
* Kanban nur vier Stationen, exponentiell, gesättigt; nachfragegetriebenes Kanban nicht gerechnet.
* Kein Zahlenwert aus der Literatur zum Vergleich. Gelesen sind Lazowska u. a. (1984), *Quantitative System Performance*, Kapitel 6
  (Ankunftssatz, Mean Value Analysis; von den Autoren frei bereitgestellt), und Zukerman, arXiv:1307.2968, Abschnitt 20.1 (Jacksons Satz).
  Gordon und Newell (1967), Reiser und Lavenberg (1980) und Buzen (1973) sind nur nach Lazowska u. a. genannt. Die exakten Formeln sind hier
  gegen eigene Rechenwege geprüft.
* Die rechenintensivste Einstellung (m = 8, cv² = 4) braucht beim ersten Rechnen mit neuem Zufalls-Seed einige Sekunden.

## Bewusst nicht umgesetzt

Produktmischung und Prioritäten, Wiedereintritt und Montage, Losgrößen, Instandhaltungsentscheidungen, mehrere Maschinen je Station, Kosten und
Empfehlungen zur Wahl von N, Fertigwarenlager und Bestellpolitik, Hybridsteuerungen, Optimierung der Kanban-Karten außerhalb von vier Stationen und
20 Karten.

Nachbar-Demos: [Puffer zur Entkopplung](https://github.com/sebastianhanisch-net/puffer-entkopplung-demo),
[Jackson-Netz](https://github.com/sebastian-hanisch/jackson-network-demo), [Volles Netz](https://github.com/sebastian-hanisch/volles-netz-demo),
[M/M/1-Warteschlange](https://github.com/sebastian-hanisch/mm1-queue-demo), [M/G/1 und Kingman](https://github.com/sebastian-hanisch/mg1-kingman-demo),
[Wellenfreigabe](https://github.com/sebastian-hanisch/wellenfreigabe-demo).

## Zahl → Test

| Zahl im README | Test (`tests/test_claims.py`) |
|---|---|
| Tabelle Stationszahl (Zählungen, Bänder) | `test_stationen_tabelle` (Datei), `test_stationen_zellen_neu_gerechnet` (Band) |
| cv² = 4 | `test_hohe_streuung` |
| Einzelläufe, Live-Urteile und halbe Intervallbreiten | `test_einzellaeufe_und_urteile` (Datei), `test_einzellaeufe_neu_gerechnet` (Band) |
| Freigabestreuung | `test_freigabestreuung` |
| Störungen und Streuung bei m = 4 | `test_stoerung_tabelle`, `test_streuung_tabelle`, `test_ausfaelle_mit_langer_reparatur_in_kurzen_laeufen` |
| Pfadvergleich, Nachfrage | `test_pfadvergleich_und_nachfrage` |
| Falsche Kapazität, Deckel 90 % | `test_ueberlast_und_deckel` |
| Einschwingen | `test_einschwingen_zahlen` und `test_oracle_pull_push.py` |
| Kanban | `test_kanban_zahlen` (exakt neu gerechnet) |

## Verifikation

* **Handwerte:** sechs gleich wahrscheinliche Zustände (drei Stationen, zwei Aufträge: Durchsatz 1/2, Push 3), Engpass (3/7, 27/4), feste
  Dauern, das Vier-Auftrags-Beispiel (`tests/conftest.py`), ein Deckel von 1 bei Nachfrage (16/5 gegen 4/3), Kanban (2/3, 22/39).
* **Orakel** (`tests/test_oracle_pull_push.py`): Rekursionen gegen eine Ereignissimulation (Push, CONWIP, Kanban, mit Gleichständen), Mean Value
  Analysis gegen volle Markov-Kette und Faltung nach Buzen, getaktete Station gegen D/M/1, Poisson-Push gegen Jackson, nachfragegetriebenes CONWIP
  gegen eine Markov-Kette mit Warteraum, Kanban gegen eine eigene Kette mit Brüchen, gegen die Rekursion und gegen (B + 2)/(B + 3), die
  Phasenkette für cv² = 0,25 gegen die Formel nach Buzen und gegen eine Simulation, Bestand als Fläche, Verweilzeit und Abtastung,
  Einschwingzeit an der größten Last.
* **Eigenschaften:** CONWIP nie früher fertig als Push, größerer Deckel macht keinen Auftrag später, Deckel ab Auftragszahl gleich Push,
  Zeitskalierung, Zusatzkarten an Station 1, Spiegelsymmetrie, Reihenfolge der Stationen.
* **Oberfläche:** AppTest (alle Presets, Regler der Startansicht an beiden Grenzen, übrige am Maximum, Ansichtswechsel, Permalink, exakter
  Knopf, PDF).

282 Tests (`pytest tests/`), rund eine Minute.

## Dateistruktur

| Datei | Zweck |
|---|---|
| `app.py` | Streamlit-App: vier Ansichten, Kernfragen, Methodenvergleich |
| `plp_constants.py` | Grenzen der Regler, feste Annahmen, Farben, Presets |
| `plp_rng.py` | vektorisiertes SplitMix64 |
| `plp_zufall.py` | Bearbeitungszeiten, Störungen, Freigabezeitpunkte |
| `plp_linie.py` | Rekursionen, Kennzahlen im Messfenster, Zulässigkeitsprüfer |
| `plp_exakt.py` | Mean Value Analysis, Jackson-Formel, Durchsatzformel, Phasenkette für Erlang-Dauern |
| `plp_kanban.py` | Markov-Kette der Kanban-Linie |
| `plp_evaluation.py` | Läufe der Ansichten, gepaarter Vergleich, Verdikte |
| `plp_frozen.py`, `plp_tab_*.json` | vorgerechnete Tabellen und ihr Leser |
| `plp_messung.json` | weitere Messwerte dieser README |
| `plp_presets.py` | Permalink, Presets, Zufalls-Seed |
| `plp_texts.py` | feste Texte der App |
| `plp_visualization.py` | Plotly-Abbildungen (Achsen gesperrt) |
| `plp_pdf_export.py` | Kurzbericht als PDF |
| `plp_layout.py` | fester Kopf |
| `modul_frisch.py` | Hilfsmodule nach einem Update neu laden (aus der Schach-Demo `taktik-muster-demo` kopiert) |
| `tools/` | `plp_make_tabellen.py`, `plp_messung.py` (je mit `--check`; beide Läufe dauern deutlich länger als eine Viertelstunde) |
| `tests/` | Einheiten, Orakel, Eigenschaften, Verdikte, Presets, Randfälle, Claims, Layout, AppTest |
| `requirements.txt`, `requirements-dev.txt` | Laufzeit- und Testpakete |

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly, NumPy, SciPy und fpdf2.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html).
