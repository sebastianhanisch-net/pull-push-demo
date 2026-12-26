"""Feste Texte der App: Einleitung, Erklärtabelle der Freigaberegeln, Annahmen und Grenzen, mathematische Formulierung."""

ORG = "https://github.com/sebastianhanisch-net"
ALT = "https://github.com/sebastian-hanisch"

EINLEITUNG = """
„Pull spart Bestand“: gegen **welche Freigabe**, bei **wie vielen Stationen**, und **wohin gezählt**? Eine kleine, erfundene Fertigungslinie
mit m Stationen hintereinander. **Push** gibt Aufträge nach Plan frei, **CONWIP** hält höchstens N Aufträge gleichzeitig in der Linie,
**Kanban** begrenzt den Bestand je Station. Gezählt werden entweder nur die Aufträge **in der Linie** (Work in Progress, WIP) oder auch die,
die **davor warten**. Anwendungsbeispiel, keine Beratung; alle Daten sind erfunden.

Weiter unten: die **Kernfragen** und die Expander **🔧 Wie wir das erreichen – vollständiger Methodenvergleich**,
**⚠️ Annahmen, Grenzen und bekannte Probleme** und **📐 Mathematische Formulierung**.
"""

REGELN = """
| Regel | Wann wird ein Auftrag freigegeben? | Was begrenzt den Bestand? | Ansichten |
|---|---|---|---|
| Push, getaktet | in festem Abstand, unabhängig vom Stand der Linie | nichts | Gleicher Durchsatz, Falsche Kapazität |
| Push, Poisson | in zufälligen, exponentiell verteilten Abständen (Poisson-Strom) | nichts | Gleicher Durchsatz, Wartezeit, Falsche Kapazität |
| Push, andere Streuung | Gamma-verteilte Abstände mit quadriertem Variationskoeffizienten 0,25, 0,5 oder 2 | nichts | Gleicher Durchsatz |
| CONWIP, gesättigt | sobald ein Auftrag die letzte Station verlässt; Aufträge stehen immer bereit | höchstens N Aufträge in der Linie | Gleicher Durchsatz, Falsche Kapazität |
| CONWIP, nachfragegetrieben | wenn ein Auftrag vorliegt und weniger als N in der Linie sind; sonst wartet er davor | höchstens N Aufträge in der Linie | Wartezeit, Falsche Kapazität |
| Kanban | Station 1 hat immer Arbeit; ist die Folgestation voll, bleibt der fertige Auftrag liegen und blockiert | höchstens Kᵢ Aufträge an Station i | Kanban-Karten |

**CONWIP** (constant work in process) ist eine Pull-Regel mit **einem** Deckel für die ganze Linie. **Kanban** gibt jeder Station einen eigenen
Deckel (ihre Karten).
"""

SIMULATION = """
**Rekursion statt Ereignisliste.** Bei einer Linie mit FIFO und einer Maschine je Station ergibt sich der Zeitpunkt, zu dem Auftrag j die
Station i verlässt, aus zwei früheren Zeitpunkten. Damit rechnet die Demo viele Wiederholungen gleichzeitig mit numpy.

**Gemeinsame Zufallszahlen.** CONWIP und Push bekommen für jeden Auftrag und jede Station dieselbe Bearbeitungszeit; der Vergleich ist
gepaart. Live sind es 12 Wiederholungen zu je 20 000 Aufträgen (die ersten 10 % zählen nicht), die vorgerechneten Tabellen verwenden
600 Wiederholungen zu je 100 000 Aufträgen und den Zufalls-Seed 2026.

**Urteil.** „weniger“ oder „mehr“ nur, wenn das 95-%-Intervall der gepaarten Differenz die Null ausschließt; sonst „nicht
unterscheidbar“. Das ist eine Aussage über die Datenmenge, nicht darüber, dass beide gleich viel halten: Der kurze Live-Lauf löst kleine
Unterschiede (bei vier Stationen rund 1 bis 2 %) nicht verlässlich auf, die längeren vorgerechneten Messungen schon eher. Ein einzelner
Lauf reicht erst recht nicht: bei vier Stationen und getakteter Freigabe liegt das Verhältnis je nach Zufalls-Seed unter oder über 1.

**Welche Zahl oben steht.** Gibt es für genau diese Linie, diesen Deckel und diese Freigabe eine vorgerechnete Messung, zeigen die großen
Kennzahlen diese; der kurze Live-Lauf steht dann im Text darunter. Sonst zeigen sie den Live-Lauf, und die Überschrift darüber sagt das.

**Gleicher Durchsatz.** Zuerst läuft CONWIP gesättigt mit Deckel N, danach gibt Push mit genau dem gemessenen Durchsatz als Rate frei.
"""

GRENZEN = f"""
**Das Modell** ist klein und erfunden: m Stationen hintereinander, je eine Maschine, Reihenfolge FIFO, gleichartige Aufträge, unbegrenzte
Puffer (außer Kanban), Übergabe ohne Zeit, mittlere Bearbeitungszeit 1 Minute je Station.

**Wofür die Zahlen gelten**

* Der Vergleich gegen die **getaktete** Freigabe hängt an der Stationszahl und kann je nach Deckel, Streuung und Störung in beide
  Richtungen ausfallen. Die Ursache der Abhängigkeit von der Stationszahl ist nicht untersucht.
* (m − 1)/m gilt nur für ausgeglichene Linien mit exponentiellen Dauern gegen Poisson-Freigabe, im Dauerzustand.
* Störungen sitzen immer an Station 3 (bei zwei Stationen an Station 2); gemessene Tabellen dazu nur für vier Stationen.
* Ausfälle sind betriebsabhängig (sie treten nur während der Bearbeitung auf). Zeitabhängige Ausfälle, Losbildung, Reihenfolgetausch und
  warteschlangenabhängige Dauern sind nicht modelliert. Für sie ist der Satz „kein Auftrag ist früher fertig“ hier nicht gezeigt; bei
  Reihenfolgetausch oder warteschlangenabhängigen Dauern kann er verletzt sein.
* „Wohin geht die Wartezeit?“ und „Falsche Kapazität“ sind nur für die ausgeglichene Linie ohne Störung gerechnet.
* Kanban: nur vier Stationen, exponentielle Dauern, Station 1 gesättigt; alle Verteilungen nur bis zu einer Kartensumme von 20.
* Der kurze Live-Lauf (12 Wiederholungen zu je 20 000 Aufträgen) löst kleine Unterschiede nicht verlässlich auf: Bei vier Stationen,
  Deckel 27 und getakteter Freigabe ist die halbe Breite des Intervalls im Mittel über die Zufalls-Seeds (Median) rund 3 %, der Unterschied
  selbst rund 1,5 %.
* Bei einer Auslastung nahe 1 sind 20 000 Aufträge kurz: Bei 95 % Auslastung und Poisson-Freigabe lag der Push-Bestand im Mittel über
  100 Zufalls-Seeds rund 1 % (4 Stationen) bzw. 2 % (8 Stationen) unter dem Dauerzustand; Mittel über 60 Läufe wichen je nach Zufalls-Seed
  um bis zu rund 7 % nach beiden Seiten ab.

**Nicht enthalten:** Produktmischung, Prioritäten, Wiedereintritt, Montage, Transportlose, mehrere Maschinen je Station, Kosten (ob Bestand
in der Linie teurer ist als Aufträge im Warteraum, ist eine Annahme und hier nicht bewertet), Wahl des Deckels, Fertigwarenlager.

**Nachbar-Demos:** [Puffer zur Entkopplung]({ORG}/puffer-entkopplung-demo) (zwei Stationen mit begrenztem Puffer),
[Jackson-Netz]({ALT}/jackson-network-demo) (offene Netze), [M/M/1-Warteschlange]({ALT}/mm1-queue-demo) (Gesetz von Little),
[M/G/1 und Kingman]({ALT}/mg1-kingman-demo) (Streuung und Wartezeit), [Volles Netz]({ALT}/volles-netz-demo) (Instabilität trotz
Auslastung unter 100 %), [Wellenfreigabe]({ALT}/wellenfreigabe-demo) (Obergrenze laufender Aufträge im Job Shop).
"""

LESEHILFE = """
**Lesehilfe.** Gegeben sind die Bearbeitungszeiten S je Auftrag und Station und die Zeitpunkte A, ab denen ein Auftrag vorliegt. Gesucht
sind die Zeitpunkte D, zu denen die Aufträge die Stationen verlassen, und daraus Bestand, Durchsatz und Durchlaufzeit.

| Symbol | Bedeutung |
|---|---|
| i = 1, …, m | Station |
| j = 1, 2, … | Auftrag (in der Reihenfolge der Freigabe) |
| Sⱼ,ᵢ | Bearbeitungszeit von Auftrag j an Station i (Minuten), unabhängig vom Freigabezeitpunkt |
| Aⱼ | Zeitpunkt, ab dem Auftrag j vorliegt (Nachfrage bzw. Plan) |
| Rⱼ | Freigabe von Auftrag j in die Linie |
| Dⱼ,ᵢ | Zeitpunkt, zu dem Auftrag j die Station i verlässt |
| N | Deckel von CONWIP |
| TH | Durchsatz (Aufträge je Minute) |
| WIP | mittlerer Bestand in der Linie (Zeitmittel der Aufträge zwischen R und D) |
| Kᵢ | Kanban-Karten an Station i |
"""

FORMEL_REKURSION = r"D_{j,i} = \max\left(D_{j,i-1},\, D_{j-1,i}\right) + S_{j,i}, \qquad D_{j,0} = R_j,\quad D_{0,i} = 0"
FORMEL_FREIGABE = r"\text{Push: } R_j = A_j \qquad \text{CONWIP: } R_j = \max\left(A_j,\, D_{j-N,m}\right),\quad D_{k,m} = 0 \text{ für } k \le 0"
FORMEL_KANBAN = (r"V_{j,i} = \max\left(\max(V_{j,i-1},\, V_{j-1,i}) + S_{j,i},\; V_{j-K_{i+1},\,i+1}\right),"
                 r"\qquad V_{j,0} = \max\left(A_j,\, V_{j-K_1,1}\right)")
FORMEL_BESTAND = r"\mathrm{WIP} = \frac{1}{t_1 - t_0}\int_{t_0}^{t_1} \#\{j : R_j \le t < D_{j,m}\}\,dt"
FORMEL_TH = r"\mathrm{TH}(N) = \frac{N}{N + m - 1}"
FORMEL_PUSH = r"\mathrm{WIP}_{\text{Push}} = \sum_{i=1}^{m} \frac{\rho_i}{1 - \rho_i}, \qquad \rho_i = r \cdot \mathbb{E}[S_{\cdot,i}]"
FORMEL_VERH = r"\frac{\mathrm{WIP}_{\text{CONWIP}}}{\mathrm{WIP}_{\text{Push}}} = \frac{N}{\,m\,\mathrm{TH}/(1-\mathrm{TH})\,} = \frac{m-1}{m}"

VORAUSSETZUNGEN_TH = """
TH(N) gilt für die **gesättigte** CONWIP-Linie mit **ausgeglichenen, exponentiellen** Stationen (mittlere Dauer 1). Dafür liefert die Theorie
geschlossener Warteschlangennetze diesen Durchsatz (Lazowska u. a. 1984, *Quantitative System Performance*, Kapitel 6, Übung 6, über den
Ankunftssatz; das Kapitel nennt für die Produktform Gordon und Newell 1967 und für die exakte Mean Value Analysis Reiser und Lavenberg 1980).
"""

VORAUSSETZUNGEN_VERH = """
Das Verhältnis (m − 1)/m folgt aus den zwei Formeln darüber, wenn Push mit **Poisson-Abständen** und derselben Rate r = TH freigibt
(offenes Jackson-Netz; Zukerman, arXiv:1307.2968, Abschnitt 20.1), im Dauerzustand. Es hängt dann nicht vom Deckel ab. Gegen eine getaktete Freigabe gilt es nicht.
"""

PFADARGUMENT = """
**Warum nachfragegetriebenes CONWIP nie früher fertig ist als Push.** Jedes Dⱼ,ᵢ entsteht aus Maxima und Summen früherer Größen und ist
deshalb in jeder Freigabezeit nicht fallend. CONWIP gibt wegen Rⱼ = max(Aⱼ, Dⱼ₋N,ₘ) nie vor Aⱼ frei. Per Induktion über j und i folgt
Dⱼ,ᵢ(CONWIP) ≥ Dⱼ,ᵢ(Push). Voraussetzungen: dieselbe Bearbeitungszeit je Auftrag und Station in beiden Systemen, FIFO, Dauern unabhängig
vom Freigabezeitpunkt (betriebsabhängige Ausfälle eingeschlossen). Nicht abgedeckt: zeitabhängige Ausfälle, Losbildung, Reihenfolgetausch,
von der Warteschlange abhängige Dauern.
"""

UNTER_FORMELN = """
Nicht in den Formeln: die Verteilungen der Dauern und Abstände (Gamma mit vorgegebenem quadrierten Variationskoeffizienten cv²;
cv² = 0 heißt feste Dauer, cv² = 1 exponentiell), die Störungen (sie verlängern S), das Messfenster (ohne die ersten 10 % der Aufträge;
bei „Falsche Kapazität“ das letzte Fünftel des Horizonts) und die Kanban-Kette: für exponentielle Zeiten rechnet die Demo ihr Gleichgewicht, Zustand = Aufträge je Station und Blockiert-Merkmal.
"""
