"""Pull gegen Push: Wohin geht der Bestand? - interaktive Fall-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Eine kleine, erfundene Fertigungslinie. Vergleich von Push (Freigabe nach Plan), CONWIP (Deckel für die ganze Linie) und Kanban (Deckel je
Station): bei gleichem Durchsatz, mit Zähleinheit (in der Linie oder mit den davor wartenden Aufträgen), bei falsch geschätzter Kapazität
und für die Verteilung der Kanban-Karten. Anwendungsbeispiel, keine Beratung; alle Daten sind erfunden.

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)
import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import plp_constants as C
import plp_evaluation as E
import plp_exakt as X
import plp_frozen as F
import plp_pdf_export as PDF
import plp_presets as P
import plp_texts as T
import plp_visualization as V
from plp_layout import dunkles_design, kopf_css

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Pull gegen Push – Sebastian Hanisch", layout="wide")


@st.cache_data(show_spinner=False, max_entries=24)
def _durchsatz(m, N, cv2, stoerung, seed):
    return E.durchsatz_lauf(m, N, cv2, stoerung, seed, C.FREIGABE_WERTE, histogramm=True, pruefen=True)


@st.cache_data(show_spinner=False, max_entries=48)
def _stationen_live(m, N, cv2, seed):
    return E.durchsatz_lauf(m, N, cv2, "keine", seed, (0.0, 1.0))


@st.cache_data(show_spinner=False, max_entries=24)
def _wartezeit(m, N, cv2, r, seed):
    return E.wartezeit_lauf(m, N, cv2, r, seed)


@st.cache_data(show_spinner=False, max_entries=24)
def _kapazitaet(kappa, cv2, seed):
    return E.kapazitaet_lauf(kappa, cv2, seed)


@st.cache_data(show_spinner=False, max_entries=64)
def _kanban(karten):
    return E.kanban_lauf(karten, F.kanban())


@st.cache_data(show_spinner=False, max_entries=8)
def _kanban_simulation(karten, seed):
    return E.kanban_simulation(karten, seed)


def kasten(verdikt):
    art, text = verdikt
    getattr(st, art)(text)


def delta(x, stellen=1):
    """Differenz mit Dezimalkomma; was gerundet null ist, ohne Vorzeichen."""
    return E.zahl(x if round(x, stellen) else 0.0, stellen)


def karten_text(karten):
    return "(" + ", ".join(str(k) for k in karten) + ")"


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in plp_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🏭 Pull gegen Push: Wohin geht der Bestand?")
st.markdown(T.EINLEITUNG)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/pull-gegen-push-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
In einer erfundenen Fertigungslinie durchlaufen Aufträge mehrere Stationen nacheinander. Eine Regel gibt sie nach Plan frei, ganz gleich, wie voll die Linie ist (Push). Eine andere hält höchstens eine feste Zahl von Aufträgen gleichzeitig in der Linie (CONWIP). Ob die zweite Regel Bestand spart, hängt daran, womit man sie vergleicht und was man zählt: nur die Aufträge in der Linie oder auch die, die davor warten. Gegen eine Freigabe in festen Abständen spielt außerdem die Zahl der Stationen eine Rolle, und warum, ist nicht untersucht. Alle Daten sind erfunden, Kosten werden nicht bewertet.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/pull-gegen-push-erklaert.html)
        """
    )
# erklaerseite:einfach:end
st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

P.load_permalink_settings()
P.werte_sichern()
S = st.session_state

with st.sidebar:
    P.sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Einstellungen")
    ansicht = S["plp_ansicht"]
    if ansicht in ("durchsatz", "wartezeit"):
        st.markdown("**Linie**")
        st.slider("Stationen m", *P.bounds("m_slider"), key="m_slider", help="Stationen hintereinander, je eine Maschine.")
        if ansicht == "durchsatz":
            st.slider("Deckel N (CONWIP)", C.N_MIN, P.deckel_maximum(S["m_slider"]), key="n_slider",
                      help="Höchstzahl der Aufträge in der Linie; höchstens 19·(m − 1).")
        st.selectbox("Streuung der Bearbeitungszeiten (cv²)", C.CV2_WERTE, key="cv2_select",
                     format_func=lambda v: {0.0: "0 (feste Dauern)", 1.0: "1 (exponentiell)"}.get(v, E.zahl(v)),
                     help="Quadrierter Variationskoeffizient der Gamma-verteilten Dauern; Mittel 1 Minute je Station.")
        if ansicht == "durchsatz":
            st.selectbox("Störung an Station 3", C.STOERUNGEN, key="stoerung_select", format_func=C.STOERUNG_NAMEN.get,
                         help="Bei zwei Stationen trifft die Störung Station 2.")
            st.markdown("**Freigabe bei Push**")
            st.selectbox("Abstände zwischen zwei Freigaben", C.FREIGABE_WERTE, key="freigabe_select", format_func=C.FREIGABE_NAMEN.get,
                         help="Streuung 0: fester Takt; Streuung 1: Poisson-Strom. Die Rate ist immer der Durchsatz von CONWIP.")
        else:
            st.markdown("**Nachfrage**")
            st.slider("Nachfrage r (Aufträge je Minute)", *P.bounds("r_slider"), step=0.01, key="r_slider",
                      help="Poisson-Strom; eine Station schafft im Mittel einen Auftrag je Minute.")
            st.slider("Deckel N (nachfragegetrieben)", *P.bounds("nd_slider"), key="nd_slider",
                      help="Höchstzahl der Aufträge in der Linie; wer nicht freigegeben ist, wartet davor.")
    elif ansicht == "kapazitaet":
        st.markdown("**Tatsächliche Geschwindigkeit**")
        st.select_slider("Anteil κ der geplanten Geschwindigkeit", C.KAPPA_WERTE, key="kappa_select", format_func=E.zahl,
                         help="Alle Stationen arbeiten mit dem κ-fachen der geplanten Geschwindigkeit. Push und nachfragegetriebenes CONWIP "
                              "rechnen mit 0,9 Aufträgen je Minute nach Plan.")
        st.selectbox("Streuung der Bearbeitungszeiten (cv²)", C.CV2_KAPPA_WERTE, key="kcv2_select", format_func=E.zahl)
    else:
        st.markdown("**Kanban-Karten je Station**")
        for i in range(C.KANBAN_M):
            st.slider(f"K{i + 1} (Station {i + 1})", *P.bounds(f"k{i + 1}_slider"), key=f"k{i + 1}_slider",
                      help="So viele Aufträge hält die Station höchstens (wartend, in Arbeit, fertig und blockiert).")
    if ansicht != "kanban":
        st.markdown("**Zufall**")
        st.number_input("Zufalls-Seed", *P.bounds("seed_input"), key="seed_input", step=1,
                        help="Startwert der Zufallszahlen; gleiche Einstellungen ergeben gleiche Zahlen.")
        st.button("🎲 Neue Zufallszahlen", width="stretch", on_click=P.randomize_seed)

P.sync_query_params()

m, N, cv2, stoerung = int(S["m_slider"]), int(S["n_slider"]), float(S["cv2_select"]), S["stoerung_select"]
freigabe, seed = float(S["freigabe_select"]), int(S["seed_input"])
r, nd = float(S["r_slider"]), int(S["nd_slider"])
kappa, kcv2 = float(S["kappa_select"]), float(S["kcv2_select"])
karten = tuple(int(S[f"k{i + 1}_slider"]) for i in range(C.KANBAN_M))

st.segmented_control("Ansicht", C.ANSICHTEN, key="plp_ansicht", format_func=C.ANSICHT_NAMEN.get, label_visibility="collapsed")


# --- Ansicht 1: gleicher Durchsatz ---------------------------------------------------------------------------------------------------------

def ansicht_durchsatz():
    with st.spinner("Simuliere 12 Wiederholungen zu je 20 000 Aufträgen…"):
        lauf = _durchsatz(m, N, cv2, stoerung, seed)
    z = E.zusammenfassung(lauf, freigabe)
    exakt = X.verhaeltnis_poisson(m) if cv2 == 1.0 and stoerung == "keine" and freigabe == 1.0 else None
    zelle = F.lange_zelle(m, N, cv2, stoerung)
    verdikt = E.verdict_durchsatz(m, N, cv2, stoerung, freigabe, lauf["rate"], lauf["kapazitaet"], z, exakt_marke=exakt, lang=zelle)
    messung = None if z is None else E.lange_messung(zelle, freigabe)      # große Kennzahlen: lange Messung, wo es sie gibt

    st.markdown("## 🎯 Ergebnis: Bestand bei gleichem Durchsatz")
    if messung is not None:
        st.markdown(f"**Genaue Messung für genau diese Linie** (vorgerechnet: {E.lange_quelle(messung)})")
    elif z is not None:
        st.markdown(f"**Kurzer Live-Lauf mit Ihrem Zufalls-Seed** ({C.WIEDERHOLUNGEN} Wiederholungen zu je {E.ganz(C.AUFTRAEGE)} Aufträgen); "
                    "für diese Einstellung gibt es keine längere Messung.")
    c1, c2, c3, c4 = st.columns(4)
    if z is None:
        c1.metric("CONWIP: Aufträge in der Linie", E.auftraege(float(lauf["conwip"]["linie"].mean())), delta="Deckel", delta_color="off")
        c2.metric("Push", "–", delta="kein Vergleich", delta_color="off")
        c3.metric("Verhältnis CONWIP / Push", "–")
        c4.metric("Durchsatz je Minute", E.zahl(lauf["rate"], 3), delta=f"{E.prozent(lauf['rate'] / lauf['kapazitaet'], 1)} der Kapazität",
                  delta_color="off")
    elif messung is not None:
        c1.metric("CONWIP: Aufträge in der Linie", E.auftraege(messung["conwip"]), delta=f"{delta(messung['differenz'])} gegen Push",
                  delta_color="off" if messung["urteil"] == "gleich" else "inverse")
        c2.metric(f"Push {V.freigabe_kurz(freigabe)}: in der Linie", E.auftraege(messung["push"]), delta="Referenz", delta_color="off")
        c3.metric("Verhältnis CONWIP / Push", E.zahl(messung["verhaeltnis"], 3),
                  delta=E.abstand_text(messung["verhaeltnis"], messung["urteil"], messung["halb"]), delta_color="off")
        c4.metric("Durchsatz je Minute", E.zahl(messung["th"], 3), delta=f"Push: {E.zahl(messung['th_p'], 3)}", delta_color="off")
    else:
        b = z["bestand"]
        c1.metric("CONWIP: Aufträge in der Linie", E.auftraege(b.mittel_a),
                  delta=f"{delta(b.differenz)} gegen Push", delta_color="off" if b.urteil == "gleich" else "inverse")
        c2.metric(f"Push {V.freigabe_kurz(freigabe)}: in der Linie", E.auftraege(b.mittel_b), delta="Referenz", delta_color="off")
        c3.metric("Verhältnis CONWIP / Push", E.zahl(b.verhaeltnis), delta=E.abstand_text(b.verhaeltnis, b.urteil, E.halb_rel(b)),
                  delta_color="off")
        c4.metric("Durchsatz je Minute", E.zahl(lauf["rate"], 3), delta=f"Push: {E.zahl(z['th_p'], 3)}", delta_color="off")
    kasten(verdikt)
    for fehler in lauf["fehler"]:
        st.error(f"Prüfung der Simulation fehlgeschlagen: {fehler}")
    hinweis = E.hinweis_einschwingen(lauf["rate"] / lauf["kapazitaet"])
    if messung is not None and messung["nahe_kapazitaet"]:
        st.caption(f"Die Push-Rate liegt über {E.prozent(C.KAPAZITAET_WARNUNG)} der Kapazität: Auch der Wert der längeren Messung hängt "
                   "an der Lauflänge.")
    if hinweis and z is not None:
        st.caption(hinweis)

    if z is not None:
        links, rechts = ((messung["conwip"], messung["push"]) if messung is not None else (z["bestand"].mittel_a, z["bestand"].mittel_b))
        st.plotly_chart(V.bau_vergleich(links, rechts, V.freigabe_kurz(freigabe)), width="stretch", key="chart_vergleich")
        st.caption("Gezählt werden die Aufträge zwischen Freigabe und Fertigstellung (Zeitmittel), die vor Station 1 wartenden eingeschlossen. "
                   + ("Werte der genauen Messung." if messung is not None else "Werte des kurzen Live-Laufs."))
    if st.button("📄 PDF erstellen", key="pdf_start"):
        S["pdf_fuer"] = (m, N, cv2, stoerung, freigabe, seed)
    if S.get("pdf_fuer") == (m, N, cv2, stoerung, freigabe, seed):
        einstellungen = [("Stationen m", str(m)), ("Deckel N", str(N)), ("cv² der Dauern", E.zahl(cv2)),
                         ("Störung", C.STOERUNG_NAMEN[stoerung]), ("Push-Freigabe", C.FREIGABE_NAMEN[freigabe]), ("Zufalls-Seed", str(seed)),
                         ("Wiederholungen x Aufträge", f"{C.WIEDERHOLUNGEN} x {C.AUFTRAEGE}")]
        zahlen = [("Durchsatz je Minute", E.zahl(lauf["rate"], 3))]
        zahlen.append(("CONWIP: Aufträge in der Linie", E.zahl(float(lauf["conwip"]["linie"].mean()), 2)))
        if z is not None:
            zahlen += [("Push: Aufträge in der Linie", E.zahl(z["bestand"].mittel_b, 2)), ("Verhältnis CONWIP / Push", E.zahl(z["bestand"].verhaeltnis, 3))]
        if messung is not None:                                    # die Zeilen davor stammen aus dem kurzen Live-Lauf
            zahlen = [(f"Live-Lauf, {name}", wert) for name, wert in zahlen]
            zahlen = [("Genaue Messung, CONWIP in der Linie", E.zahl(messung["conwip"], 2)),
                      ("Genaue Messung, Push in der Linie", E.zahl(messung["push"], 2)),
                      ("Genaue Messung, Verhältnis", E.zahl(messung["verhaeltnis"], 3))] + zahlen
        st.download_button("📥 PDF herunterladen", PDF.bericht(einstellungen, zahlen, [verdikt[1]]), file_name="pull_gegen_push.pdf",
                           mime="application/pdf", key="pdf_laden")

    # --- Gegen welche Freigabe? ---
    st.markdown("### Gegen welche Freigabe?")
    zusammen = {f: E.zusammenfassung(lauf, f) for f in C.FREIGABE_WERTE}
    if all(v is None for v in zusammen.values()):
        st.info("Ohne Push-Lauf gibt es keine Kurve: der Durchsatz liegt zu nahe an der Kapazität. Ein kleinerer Deckel hilft.")
    else:
        ausgeglichen_exp = cv2 == 1.0 and stoerung == "keine"
        st.plotly_chart(V.bau_freigabekurve(zusammen, m, ausgeglichen_exp), width="stretch", key="chart_freigabe")
        st.caption(f"Kurzer Live-Lauf mit Ihrem Zufalls-Seed. Verhältnis des Bestands bei gleichem Durchsatz, {E.linie_name(m, cv2, stoerung)}, "
                   f"Deckel {N}; Balken: 95-%-Intervall der gepaarten Differenz, durch den Push-Bestand geteilt. Unter 1 hält CONWIP weniger.")

    # --- Wie viele Stationen? ---
    st.markdown("### Wie viele Stationen?")
    st.markdown("Vorgerechnete Tabelle: ausgeglichene Linien ohne Störung mit 2 bis 8 Stationen, Zufalls-Seed 2026, "
                f"{C.TABELLEN_WIEDERHOLUNGEN} Wiederholungen zu je 100 000 Aufträgen.")
    a1, a2 = st.columns(2)
    stationen_cv2 = a1.radio("Streuung der Dauern", C.STATIONEN_CV2, key="stationen_cv2", horizontal=True,
                      format_func=lambda v: "cv² = 1 (exponentiell)" if v == 1.0 else f"cv² = {E.zahl(v)}")
    stationen_stufe = a2.radio("Deckel", C.STUFEN, key="stationen_stufe", horizontal=True, format_func=C.STUFEN_NAMEN.get)
    zellen = F.stationen_zellen(stationen_cv2, stationen_stufe)
    st.plotly_chart(V.bau_stationen(zellen, stationen_cv2, m), width="stretch", key="chart_stationen")
    zeilen = []
    for mm in sorted(zellen):
        zeile = {"Stationen m": mm, "Deckel N": zellen[mm]["N"], "Durchsatz": E.zahl(zellen[mm]["th"], 3)}
        for key, kurz in (("0.0", "getaktet"), ("1.0", "Poisson")):
            p = zellen[mm]["push"].get(key)
            zeile[f"Verhältnis gegen {kurz}"] = "–" if p is None else verhaeltnis_mit_intervall(p)
            zeile[f"CONWIP niedriger ({kurz})"] = "–" if p is None else f"{p['conwip_weniger']} von {p['anzahl']}"
        zeilen.append(zeile)
    st.dataframe(zeilen, width="stretch", hide_index=True)
    kasten(E.verdict_stationen(zellen, stationen_cv2, stationen_stufe))
    live_n = stationen_stufe * (m - 1)
    with st.spinner("Live-Lauf für die gewählte Stationszahl…"):
        live = _stationen_live(m, live_n, stationen_cv2, seed)
    teile = []
    for f, kurz in ((0.0, "getaktet"), (1.0, "Poisson")):
        lz = E.zusammenfassung(live, f)
        if lz is not None:
            b_live = lz["bestand"]
            teile.append(f"gegen {kurz} {E.zahl(b_live.verhaeltnis, 3)}: "
                         f"{E.abstand_text(b_live.verhaeltnis, b_live.urteil, E.halb_rel(b_live))}")
    if teile:
        st.markdown(f"**Live mit Ihrem Zufalls-Seed** (m = {m}, N = {live_n}, 12 Wiederholungen zu je 20 000 Aufträgen): " + "; ".join(teile) + ".")
    else:
        st.markdown(f"**Live** (m = {m}, N = {live_n}): kein Vergleich, der Durchsatz liegt zu nahe an der Kapazität.")
    st.caption("Der kurze Live-Lauf löst kleine Unterschiede (bei vier Stationen rund 1 bis 2 %) nicht verlässlich auf. „Nicht unterscheidbar“ "
               "sagt etwas über die Datenmenge, nicht über die Linie; für kleine Unterschiede gilt die längere Messung in der Tabelle oben.")

    # --- Streuung und Störungen ---
    st.markdown("### Streuung und Störungen")
    if z is None:
        st.info("Ohne Push-Lauf gibt es hier keinen Vergleich.")
    else:
        s, q = z["ct_std"], z["ct_p95"]
        st.markdown("Aus dem kurzen Live-Lauf mit Ihrem Zufalls-Seed:")
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("CONWIP: Std. der Zeit in der Linie (min)", E.zahl(s.mittel_a, 1), delta=f"{delta(s.differenz)} gegen Push",
                  delta_color="off" if s.urteil == "gleich" else "inverse")
        d2.metric("Push: Std. (min)", E.zahl(s.mittel_b, 1), delta="Referenz", delta_color="off")
        d3.metric("CONWIP: 95-%-Quantil (min)", E.zahl(q.mittel_a, 1), delta=f"{delta(q.differenz)} gegen Push",
                  delta_color="off" if q.urteil == "gleich" else "inverse")
        d4.metric("Push: 95-%-Quantil (min)", E.zahl(q.mittel_b, 1), delta="Referenz", delta_color="off")
        st.plotly_chart(V.bau_histogramm(lauf["hist"], freigabe), width="stretch", key="chart_hist")
        st.caption("Verteilung der Zeit in der Linie über alle Wiederholungen, bis etwas über das 99-%-Quantil.")
        kasten(E.verdict_streuung(z, freigabe))
    st.markdown(f"**Störung an Station 3, vier Stationen, exponentielle Dauern** (vorgerechnet, Zufalls-Seed 2026, "
                f"{C.TABELLEN_WIEDERHOLUNGEN} Wiederholungen zu je 100 000 Aufträgen): Verhältnis CONWIP / getaktete Freigabe, mit der "
                "halben Breite des 95-%-Intervalls.")
    st.dataframe(stoerungstabelle(), width="stretch", hide_index=True)
    st.caption("„–“: Die Push-Rate läge zu nahe an der Kapazität der gestörten Linie, dort gibt es keinen Vergleich. „*“: Die Push-Rate "
               "liegt über 97 % der Kapazität, der Wert hängt an der Lauflänge. Bei Reparaturen von 100 min schwanken kurze Läufe auch ohne "
               "Stern stark.")


def verhaeltnis_mit_intervall(p):
    """„1,015 ± 0,002“: Verhältnis einer vorgerechneten Zelle mit der halben Breite des 95-%-Intervalls."""
    return f"{E.zahl(p['verhaeltnis'], 3)} ± {E.zahl(p['halbbreite'] / p['bestand_p'], 3)}"


def stoerungstabelle():
    zellen = F.stoerung()["zellen"]
    zeilen = []
    for st_name in C.STOERUNGEN[1:]:
        zeile = {"Störung": C.STOERUNG_NAMEN[st_name]}
        for zelle in (x for x in zellen if x["stoerung"] == st_name):
            p = zelle["push"].get("0.0")
            stern = " *" if zelle["th"] > C.KAPAZITAET_WARNUNG * zelle["kapazitaet"] else ""
            zeile[f"N = {zelle['N']}"] = "–" if p is None else f"{verhaeltnis_mit_intervall(p)}{stern}"
        zeilen.append(zeile)
    return zeilen


# --- Ansicht 2: wohin geht die Wartezeit? -----------------------------------------------------------------------------------------------------

def ansicht_wartezeit():
    with st.spinner("Simuliere 12 Wiederholungen zu je 20 000 Aufträgen…"):
        lauf = _wartezeit(m, nd, cv2, r, seed)
    st.markdown("## 🎯 Wohin geht die Wartezeit?")
    st.markdown(f"Poisson-Nachfrage mit {E.zahl(r)} Aufträgen je Minute. **Push** gibt jeden Auftrag sofort frei; **CONWIP** hält höchstens "
                f"{nd} Aufträge in der Linie, die übrigen warten davor. Gleiche Bearbeitungszeiten, gleiche Nachfrage.")
    for fehler in lauf["fehler"]:
        st.error(f"Prüfung der Simulation fehlgeschlagen: {fehler}")
    if lauf["instabil"]:
        kasten(E.verdict_wartezeit(lauf))
    else:
        c, p = lauf["conwip"], lauf["push"]
        linie, system, push = float(c["linie"].mean()), float(c["system"].mean()), float(p["system"].mean())
        gleich = lauf["system"].urteil == "gleich"
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("CONWIP: in der Linie", E.auftraege(linie), delta=f"{delta(linie - push)} gegen Push",
                  delta_color="off" if abs(linie - push) < 0.05 else "inverse")
        c2.metric("CONWIP: im Warteraum davor", E.auftraege(max(0.0, system - linie)), delta="Push: 0", delta_color="off")
        c3.metric("CONWIP: zusammen", E.auftraege(system), delta=f"{delta(system - push)} gegen Push",
                  delta_color="off" if gleich else "inverse")
        c4.metric("Früher fertig als unter Push", f"{lauf['frueher']}", delta=f"von {E.ganz(lauf['verglichen'])} Aufträgen", delta_color="off")
        kasten(E.verdict_wartezeit(lauf))
        hinweis = E.hinweis_einschwingen(r)
        if hinweis:
            st.caption(hinweis)
        st.plotly_chart(V.bau_wartezeit_balken(push, linie, system), width="stretch", key="chart_balken")
        st.dataframe([
            {"Größe (Minuten)": "Zeit in der Linie, Mittel", "Push": E.zahl(float(p["ct_mittel"].mean()), 1), "CONWIP": E.zahl(float(c["ct_mittel"].mean()), 1)},
            {"Größe (Minuten)": "Zeit in der Linie, Standardabweichung", "Push": E.zahl(float(p["ct_std"].mean()), 1),
             "CONWIP": E.zahl(float(c["ct_std"].mean()), 1)},
            {"Größe (Minuten)": "Lieferzeit (Nachfrage bis fertig), Mittel", "Push": E.zahl(float(p["lz_mittel"].mean()), 1),
             "CONWIP": E.zahl(float(c["lz_mittel"].mean()), 1)},
            {"Größe (Minuten)": "Lieferzeit, Standardabweichung", "Push": E.zahl(float(p["lz_std"].mean()), 1),
             "CONWIP": E.zahl(float(c["lz_std"].mean()), 1)},
        ], width="stretch", hide_index=True)
    st.plotly_chart(V.bau_wartezeit_verlauf(lauf["reihe"]), width="stretch", key="chart_verlauf")
    st.caption("Zahl der Aufträge über die Zeit in der ersten Wiederholung. „CONWIP mit Warteraum“ liegt nie unter „Push“.")


# --- Ansicht 3: falsch geschätzte Kapazität --------------------------------------------------------------------------------------------------

def ansicht_kapazitaet():
    with st.spinner("Simuliere vier Freigaberegeln über 20 000 Minuten…"):
        lauf = _kapazitaet(kappa, kcv2, seed)
    st.markdown("## 🎯 Falsch geschätzte Kapazität")
    st.markdown(f"Geplant ist eine Freigabe von {E.zahl(C.UE_PLAN_RATE)} Aufträgen je Minute für {C.UE_M} Stationen mit mittlerer Dauer "
                f"1 Minute. Tatsächlich arbeiten alle Stationen {'nur ' if kappa < 1 else ''}mit dem **{E.zahl(kappa)}-fachen** der geplanten "
                "Geschwindigkeit. "
                f"cv² = {E.zahl(kcv2)}, 12 Wiederholungen, Horizont {E.ganz(C.UE_HORIZONT)} Minuten; Zahlen aus dem letzten Fünftel.")
    if not lauf["abgedeckt"]:
        st.error("Nicht jede Regel hatte bis zum Horizont Aufträge: Die Zahlen sind unvollständig.")
    pt, pp, cn = lauf["systeme"]["push_takt"], lauf["systeme"]["push_poisson"], lauf["systeme"]["conwip_nachfrage"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Push getaktet: in der Linie", E.auftraege(pt["linie"]), delta="Referenz", delta_color="off")
    c2.metric("CONWIP nachfragegetrieben: in der Linie", E.auftraege(cn["linie"]), delta=f"{delta(cn['linie'] - pp['linie'], 0)} gegen Push (Poisson)",
              delta_color="inverse" if round(cn["linie"] - pp["linie"]) else "off")
    c3.metric("CONWIP: offen mit Warteraum", E.auftraege(cn["offen"]), delta=f"{delta(cn['offen'] - pp['offen'], 0)} gegen Push (Poisson)",
              delta_color="inverse" if round(cn["offen"] - pp["offen"]) else "off")
    c4.metric("Push mit Poisson-Nachfrage: offen", E.auftraege(pp["offen"]), delta="Referenz", delta_color="off")
    kasten(E.verdict_kapazitaet(lauf))
    zeilen = []
    for name, text in E.UE_SYSTEME.items():
        s = lauf["systeme"][name]
        zeilen.append({"Freigaberegel": text, "Durchsatz je Minute": E.zahl(s["th"], 3), "Aufträge in der Linie": E.auftraege(s["linie"]),
                       "offene Aufträge mit Warteraum": "kein Warteraum (gesättigt)" if name == "conwip_satt" else E.auftraege(s["offen"])})
    st.dataframe(zeilen, width="stretch", hide_index=True)
    st.markdown("**Aufträge in der Linie** (Mittel der Wiederholungen)")
    st.plotly_chart(V.bau_ueberlast(lauf, "linie", "Aufträge in der Linie"), width="stretch", key="chart_ue_linie")
    st.markdown("**Offene Aufträge: Linie und Warteraum davor**")
    st.plotly_chart(V.bau_ueberlast(lauf, "offen", "offene Aufträge"), width="stretch", key="chart_ue_offen")
    st.caption("Gesättigtes CONWIP kennt keine Nachfrage (Aufträge stehen immer bereit); es fehlt deshalb im zweiten Bild.")


# --- Ansicht 4: Kanban -----------------------------------------------------------------------------------------------------------------------

def ansicht_kanban():
    with st.spinner("Löse die Markov-Kette…"):
        lauf = _kanban(karten)
    p = lauf["punkt"]
    st.markdown("## 🎯 Wohin mit den Kanban-Karten?")
    st.markdown(f"Vier Stationen, exponentielle Dauern mit Mittel 1 Minute, Station 1 hat immer Arbeit. Karten {karten_text(karten)}, "
                f"Summe {lauf['summe']}. **Exakt** gerechnet (Markov-Kette mit {E.ganz(p['zustaende'])} Zuständen).")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Durchsatz je Minute", E.zahl(p["th"], 3))
    c2.metric("Aufträge in der Linie", E.zahl(p["bestand"], 2), delta=f"{delta(p['bestand'] - p['conwip'], 2)} gegen CONWIP",
              delta_color="inverse")
    c3.metric("CONWIP beim selben Durchsatz", E.zahl(p["conwip"], 2), delta="Referenz", delta_color="off")
    c4.metric("Nur an Station 1 wartend", f"{karten[0] - 1}", delta="ohne Wirkung auf den Durchsatz", delta_color="off")
    kasten(E.verdict_kanban(lauf))
    punkte = F.kanban_punkte(lauf["summe"]) if lauf["summe"] <= C.KANBAN_SUMME_TABELLE else []
    st.plotly_chart(V.bau_kanban(lauf, punkte), width="stretch", key="chart_kanban")
    st.caption("CONWIP zwischen ganzen Deckeln ist rechnerisch fortgesetzt: N = TH·(m − 1)/(1 − TH). „Aufträge in der Linie“ zählt alle "
               "Aufträge an den Stationen, auch die vor Station 1 wartenden.")
    st.markdown("**Gleich verteilt gegen eine Karte an Station 1** (vorgerechnet, exakt): derselbe Durchsatz, K − 1 Aufträge weniger.")
    gleich = F.kanban()["gleich"]
    st.dataframe([
        {"K": int(k), "Durchsatz": E.zahl(g["th"], 3), "(K, K, K, K): Bestand": E.zahl(g["bestand"], 2),
         "gegen CONWIP": E.zahl(g["verhaeltnis"], 3), "(1, K, K, K): Bestand": E.zahl(g["bestand_eins"], 2),
         "gegen CONWIP ": E.zahl(g["verhaeltnis_eins"], 3)}
        for k, g in gleich.items()
    ], width="stretch", hide_index=True)


{"durchsatz": ansicht_durchsatz, "wartezeit": ansicht_wartezeit, "kapazitaet": ansicht_kapazitaet, "kanban": ansicht_kanban}[ansicht]()

# --- Kernfragen --------------------------------------------------------------------------------------------------------------------------------

st.markdown("## ❓ Kernfragen")
st.markdown("**1. Wie viel Bestand hält die Linie bei Pull und bei Push, und gegen welche Freigabe?** "
            f"Mit Ihren Linien-Einstellungen ({E.linie_name(m, cv2, stoerung)}, Deckel {N}); die längere Messung, wo es sie gibt, sonst der "
            f"Live-Lauf mit Zufalls-Seed {seed}:")
with st.spinner("Rechne den Vergleich bei gleichem Durchsatz…"):
    kern = _durchsatz(m, N, cv2, stoerung, seed)
k1, k2 = st.columns(2)
for spalte, f, titel in ((k1, 0.0, "Gegen die getaktete Freigabe"), (k2, 1.0, "Gegen die Poisson-Freigabe")):
    kz = E.zusammenfassung(kern, f)
    with spalte:
        km = None if kz is None else E.lange_messung(F.lange_zelle(m, N, cv2, stoerung), f)
        if kz is None:
            st.warning(f"**{titel}:** kein Vergleich, der Durchsatz liegt zu nahe an der Kapazität.")
        elif km is not None:
            abstand = E.abstand_text(km["verhaeltnis"], km["urteil"], km["halb"])
            wort = f"CONWIP hält {abstand}" if km["urteil"] != "gleich" else abstand
            getattr(st, {"weniger": "success", "mehr": "warning", "gleich": "info"}[km["urteil"]])(
                f"**{titel}** (längere Messung): {E.auftraege(km['conwip'])} gegen {E.auftraege(km['push'])} Aufträge in der Linie, {wort}.")
        else:
            b = kz["bestand"]
            if b.urteil != "gleich":
                wort = f"CONWIP hält {E.abstand_text(b.verhaeltnis, b.urteil)}"
            elif abs(b.verhaeltnis - 1) <= 1e-6:
                wort = "kein Unterschied"
            else:
                wort = f"mit diesem kurzen Lauf {E.abstand_text(b.verhaeltnis, 'gleich', E.halb_rel(b))}. {E.lang_text(None, f)}"
            getattr(st, {"weniger": "success", "mehr": "warning", "gleich": "info"}[b.urteil])(
                f"**{titel}** (Live-Lauf): {E.auftraege(b.mittel_a)} gegen {E.auftraege(b.mittel_b)} Aufträge in der Linie, {wort.rstrip('.')}.")
st.markdown("**2. Wo warten die Aufträge, die nicht in der Linie sind?** "
            f"Nachfragegetrieben mit Nachfrage {E.zahl(r)}, Deckel {nd}, {m} Stationen, cv² = {E.zahl(cv2)}, ohne Störung:")
with st.spinner("Rechne die nachfragegetriebene Linie…"):
    warten = _wartezeit(m, nd, cv2, r, seed)
kasten(E.verdict_orte(warten))

st.markdown("---")

# --- Methodenvergleich ---------------------------------------------------------------------------------------------------------------------

with st.expander("🔧 Wie wir das erreichen – vollständiger Methodenvergleich"):
    tab_regeln, tab_exakt, tab_sim = st.tabs(["Freigaberegeln", "🧮 Exakt", "Simulation"])
    with tab_regeln:
        st.markdown(T.REGELN)
    with tab_exakt:
        # Der Tab ist selbstständig: eigener Button, Spinner und Ergebnis, gegen das aktuelle Szenario geprüft (DEMO-PLAYBOOK §2).
        st.markdown("Drei exakte Rechnungen für **exponentielle** Dauern: **Mean Value Analysis** (CONWIP als geschlossenes Netz), das offene "
                    "**Jackson-Netz** (Push mit Poisson-Freigabe) und eine **Markov-Kette** (Kanban). Daneben steht dieselbe Größe aus der "
                    "Simulation.")
        szenario = (m, N, cv2, stoerung, seed, karten)
        if st.button("Exakt rechnen und mit der Simulation vergleichen", key="exakt_start"):
            S["exakt_fuer"] = szenario
        if S.get("exakt_fuer") == szenario:
            with st.spinner("Exakte Werte und Kanban-Gegenprobe (100 000 Aufträge)…"):
                zeilen = []
                if X.exakt_anwendbar(cv2, stoerung):
                    netz = E.exakt_netz(m, N, stoerung)
                    sim = _durchsatz(m, N, cv2, stoerung, seed)
                    zeilen.append({"Größe": f"CONWIP-Durchsatz (m = {m}, N = {N})", "exakt": E.zahl(netz["th"], 4),
                                   "Simulation": E.zahl(sim["rate"], 4)})
                    sz = E.zusammenfassung(sim, 1.0)
                    if sz is not None:
                        zeilen.append({"Größe": "Push-Bestand bei Poisson-Freigabe", "exakt": E.zahl(netz["bestand_p"], 2),
                                       "Simulation": E.zahl(sz["bestand"].mittel_b, 2)})
                        zeilen.append({"Größe": "Verhältnis CONWIP / Push (Poisson)", "exakt": E.zahl(netz["verhaeltnis"], 4),
                                       "Simulation": E.zahl(sz["bestand"].verhaeltnis, 4)})
                kette = _kanban(karten)["punkt"]
                gegen = _kanban_simulation(karten, seed)
                zeilen.append({"Größe": f"Kanban {karten_text(karten)}: Durchsatz", "exakt": E.zahl(kette["th"], 4),
                               "Simulation": E.zahl(gegen["th"], 4)})
                zeilen.append({"Größe": f"Kanban {karten_text(karten)}: Bestand", "exakt": E.zahl(kette["bestand"], 3),
                               "Simulation": E.zahl(gegen["bestand"], 3)})
            if not X.exakt_anwendbar(cv2, stoerung):
                st.info("Für diese Linie gibt es keine exakte Netzrechnung (nur exponentielle Dauern, ohne Störung oder mit Engpass). "
                        "Die Kanban-Kette rechnet immer mit vier exponentiellen Stationen.")
            st.dataframe(zeilen, width="stretch", hide_index=True)
            st.caption("Netzrechnung und Kette gelten im Dauerzustand; die Simulation hat eine endliche Länge und beginnt mit leerer Linie. "
                       "Der Netzvergleich nutzt 12 Wiederholungen zu je 20 000 Aufträgen, die Kanban-Gegenprobe eine zu 100 000.")
    with tab_sim:
        st.markdown(T.SIMULATION)

with st.expander("⚠️ Annahmen, Grenzen und bekannte Probleme"):
    st.markdown(T.GRENZEN)

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/pull-gegen-push-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind die Bearbeitungszeiten je Auftrag und Station, die Zeitpunkte, ab denen ein Auftrag vorliegt, und die Freigaberegel. Gesucht sind die Abgangszeiten und daraus Bestand und Durchsatz.

| Symbol | Bedeutung |
|---|---|
| $m$, $i$ | Zahl der Stationen, Nummer einer Station |
| $j$, $k$ | Nummer eines Auftrags in der Reihenfolge der Freigabe |
| $S_{j,i}$ | Bearbeitungszeit von Auftrag $j$ an Station $i$ |
| $A_j$, $R_j$ | ab wann Auftrag $j$ vorliegt, wann er in die Linie freigegeben wird |
| $D_{j,i}$ | wann Auftrag $j$ die Station $i$ verlässt (ohne Kanban) |
| $V_{j,i}$ | dasselbe bei Kanban, einschließlich Blockieren |
| $N$, $K_i$ | Deckel von CONWIP, Kanban-Karten an Station $i$ |
| $t_0$, $t_1$ | Anfang und Ende des Messfensters |
| $\mathrm{WIP}$, $\mathrm{TH}$ | mittlerer Bestand in der Linie, Durchsatz |
| $r$, $\rho_i$ | Rate der Freigabe, Auslastung von Station $i$ |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/pull-gegen-push-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(T.LESEHILFE)
    st.markdown("**Linie** (FIFO, eine Maschine je Station):")
    st.latex(T.FORMEL_REKURSION)
    st.latex(T.FORMEL_FREIGABE)
    st.markdown("**Kanban** mit Blockieren nach der Bedienung (Vⱼ,ᵢ: Auftrag j verlässt Station i):")
    st.latex(T.FORMEL_KANBAN)
    st.markdown("Für i = m entfällt der zweite Term (hinter der letzten Station ist immer Platz); Größen mit j ≤ 0 sind 0.")
    st.markdown("**Bestand in der Linie** im Messfenster [t₀, t₁]:")
    st.latex(T.FORMEL_BESTAND)
    st.markdown("**Durchsatz der gesättigten CONWIP-Linie** (ausgeglichen, exponentiell):")
    st.latex(T.FORMEL_TH)
    st.markdown(T.VORAUSSETZUNGEN_TH)
    st.markdown("**Push mit Poisson-Freigabe** (offenes Jackson-Netz) und **Verhältnis bei gleichem Durchsatz**:")
    st.latex(T.FORMEL_PUSH)
    st.latex(T.FORMEL_VERH)
    st.markdown(T.VORAUSSETZUNGEN_VERH)
    st.markdown(T.PFADARGUMENT)
    st.markdown(T.UNTER_FORMELN)

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html)."
)
