"""Plotly-Abbildungen. Alle Achsen sind gesperrt (fixedrange), damit Touch-Geräte beim Scrollen nicht am Diagramm hängen bleiben."""

import numpy as np
import plotly.graph_objects as go

import plp_constants as C
import plp_evaluation as E
import plp_exakt as X


def lock_axes(fig):
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def _base(fig, height=360, legende=True):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="rgba(0,0,0,0)", separators=",.",
                      showlegend=legende, legend=dict(orientation="h", y=-0.25))
    return lock_axes(fig)


def freigabe_kurz(f):
    return "getaktet" if f == 0.0 else "Poisson" if f == 1.0 else f"cv² {E.zahl(f)}"


def bau_vergleich(conwip, push, push_name):
    """Balken: Aufträge in der Linie bei gleichem Durchsatz."""
    namen = ["CONWIP", f"Push {push_name}"]
    werte = [conwip, push]
    fig = go.Figure(go.Bar(x=namen, y=werte, marker_color=[C.FARBE_CONWIP, C.FARBE_PUSH], text=[E.auftraege(v) for v in werte],
                           textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:.2f} Aufträge<extra></extra>"))
    fig.update_yaxes(title_text="Aufträge in der Linie (Zeitmittel)", range=[0, max(werte) * 1.15])
    fig.update_xaxes(type="category")
    return _base(fig, 320, legende=False)


def _verhaeltnis_band(z):
    """Verhältnis und halbe Intervallbreite (gepaarte Differenz durch den Push-Bestand)."""
    return z.verhaeltnis, z.halbbreite / z.mittel_b


def bau_freigabekurve(zusammen, m, exakt):
    """Verhältnis CONWIP / Push über die Streuung der Freigabeabstände."""
    fs = [f for f in C.FREIGABE_WERTE if zusammen.get(f) is not None]
    werte, baender = zip(*[_verhaeltnis_band(zusammen[f]["bestand"]) for f in fs])
    fig = go.Figure(go.Scatter(x=[freigabe_kurz(f) for f in fs], y=list(werte), mode="lines+markers", name="gemessen",
                               line=dict(color=C.FARBE_CONWIP, width=3), error_y=dict(type="data", array=list(baender), visible=True),
                               hovertemplate="%{x}: %{y:.3f}<extra></extra>"))
    fig.add_hline(y=1.0, line=dict(color=C.FARBE_GRAU, dash="dash"), annotation_text="gleich viel Bestand", annotation_position="top left")
    if exakt:
        marke = X.verhaeltnis_poisson(m)
        fig.add_hline(y=marke, line=dict(color=C.FARBE_PUSH2, dash="dot"), annotation_text=f"(m − 1)/m = {E.zahl(marke, 3)} (Poisson)",
                      annotation_position="bottom right")
    unten = min(min(werte), X.verhaeltnis_poisson(m) if exakt else min(werte))
    fig.update_yaxes(title_text="Bestand CONWIP / Push", range=[max(0.0, unten - 0.1), max(1.1, max(werte) + 0.08)])
    fig.update_xaxes(title_text="Abstände zwischen zwei Freigaben", type="category")
    return _base(fig, 340, legende=False)


def bau_histogramm(hist, f):
    """Verteilung der Zeit in der Linie bei CONWIP und bei der gewählten Push-Freigabe."""
    kanten = hist["kanten"]
    mitten = 0.5 * (kanten[1:] + kanten[:-1])
    fig = go.Figure()
    for key, name, farbe in (("conwip", "CONWIP", C.FARBE_CONWIP), (f, f"Push {freigabe_kurz(f)}", C.FARBE_PUSH)):
        fig.add_trace(go.Scatter(x=mitten, y=100 * hist["anteile"][key], mode="lines", name=name, line=dict(color=farbe, width=2.5),
                                 hovertemplate="%{x:.1f} min: %{y:.1f} %<extra></extra>"))
    fig.update_xaxes(title_text="Zeit in der Linie (Minuten)")
    fig.update_yaxes(title_text="Anteil der Aufträge (%)")
    return _base(fig, 320)


def bau_stationen(zellen, cv2, markiert):
    """Verhältnis über die Stationszahl aus den eingefrorenen Tabellen, gegen getaktete und gegen Poisson-Freigabe."""
    ms = sorted(zellen)
    fig = go.Figure()
    for key, name, farbe in (("0.0", "gegen getaktete Freigabe", C.FARBE_PUSH), ("1.0", "gegen Poisson-Freigabe", C.FARBE_PUSH2)):
        xs = [m for m in ms if key in zellen[m]["push"]]
        ys = [zellen[m]["push"][key]["verhaeltnis"] for m in xs]
        err = [zellen[m]["push"][key]["halbbreite"] / zellen[m]["push"][key]["bestand_p"] for m in xs]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines+markers", name=name, line=dict(color=farbe, width=3),
                                 error_y=dict(type="data", array=err, visible=True), hovertemplate="m = %{x}: %{y:.3f}<extra></extra>"))
    if cv2 == 1.0:
        fig.add_trace(go.Scatter(x=ms, y=[X.verhaeltnis_poisson(m) for m in ms], mode="lines", name="(m − 1)/m, exakt für Poisson",
                                 line=dict(color=C.FARBE_GRAU, dash="dot"), hovertemplate="m = %{x}: %{y:.3f}<extra></extra>"))
    fig.add_hline(y=1.0, line=dict(color=C.FARBE_GRAU, dash="dash"))
    if markiert in ms:
        fig.add_vline(x=markiert, line=dict(color=C.FARBE_GRAU, width=1))
    fig.update_xaxes(title_text="Stationen m", tickvals=ms)
    fig.update_yaxes(title_text="Bestand CONWIP / Push")
    return _base(fig, 380)


def bau_wartezeit_balken(push, linie, system):
    """Gestapelt: Aufträge in der Linie und im Warteraum davor, Push gegen CONWIP."""
    namen = ["Push", "CONWIP"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=namen, y=[push, linie], name="in der Linie", marker_color=[C.FARBE_PUSH, C.FARBE_CONWIP],
                         hovertemplate="%{x}, in der Linie: %{y:.1f}<extra></extra>"))
    fig.add_trace(go.Bar(x=namen, y=[0.0, max(0.0, system - linie)], name="im Warteraum davor", marker_color=C.FARBE_WARTERAUM,
                         hovertemplate="%{x}, im Warteraum: %{y:.1f}<extra></extra>"))
    oben = max(push, system)
    for name, wert in zip(namen, (push, system)):
        fig.add_annotation(x=name, y=wert, text=E.auftraege(wert), showarrow=False, yshift=10)
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title_text="Aufträge (Zeitmittel)", range=[0, oben * 1.18])
    fig.update_xaxes(type="category")
    return _base(fig, 340)


def _gruppen(zeit, y, punkte=600):
    """Reihe auf höchstens `punkte` Stützstellen ausdünnen."""
    schritt = max(1, len(zeit) // punkte)
    return np.asarray(zeit)[::schritt], np.asarray(y)[::schritt]


def bau_wartezeit_verlauf(reihe):
    fig = go.Figure()
    for key, name, farbe, strich in (("push", "Push (alle in der Linie)", C.FARBE_PUSH, "solid"),
                                     ("conwip_system", "CONWIP mit Warteraum", C.FARBE_CONWIP, "solid"),
                                     ("conwip_linie", "CONWIP nur Linie", C.FARBE_CONWIP, "dot")):
        x, y = _gruppen(reihe["zeit"], reihe[key])
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=name, line=dict(color=farbe, width=1.5, dash=strich),
                                 hovertemplate="Minute %{x:.0f}: %{y}<extra></extra>"))
    fig.update_xaxes(title_text="Zeit (Minuten, erste Wiederholung)")
    fig.update_yaxes(title_text="Aufträge")
    return _base(fig, 340)


_UE_STIL = {
    "push_takt": (C.FARBE_PUSH, "solid"),
    "push_poisson": (C.FARBE_PUSH2, "solid"),
    "conwip_satt": (C.FARBE_LINIE, "solid"),
    "conwip_nachfrage": (C.FARBE_CONWIP, "dash"),
}


def bau_ueberlast(lauf, groesse, titel):
    """Verlauf über den Horizont: groesse = "linie" oder "offen" (mit Warteraum)."""
    fig = go.Figure()
    for name, text in E.UE_SYSTEME.items():
        if groesse == "offen" and name == "conwip_satt":
            continue                                            # gesättigt gibt es keine Nachfrage und damit keinen Warteraum
        farbe, strich = _UE_STIL[name]
        fig.add_trace(go.Scatter(x=lauf["zeit"], y=lauf["reihe"][name][groesse], mode="lines", name=text,
                                 line=dict(color=farbe, width=2.5, dash=strich), hovertemplate="Minute %{x:.0f}: %{y:.0f}<extra></extra>"))
    fig.update_xaxes(title_text="Zeit (Minuten)")
    fig.update_yaxes(title_text=titel)
    return _base(fig, 340)


def bau_kanban(lauf, punkte):
    """Alle Verteilungen mit gleicher Kartensumme (falls eingefroren), CONWIP-Kurve, gewählte Verteilung und dieselbe mit K1 = 1."""
    p, e = lauf["punkt"], lauf["eins"]
    xs = [z[4] for z in punkte] + [p["th"]]
    unten, oben = max(0.05, min(xs) - 0.02), min(0.985, max(xs) + 0.03)
    th = np.linspace(unten, oben, 120)
    fig = go.Figure()
    if punkte:
        fig.add_trace(go.Scatter(x=[z[4] for z in punkte], y=[z[5] for z in punkte], mode="markers", name=f"alle Verteilungen mit {lauf['summe']} Karten",
                                 marker=dict(color=C.FARBE_GRAU, size=6), customdata=[f"({z[0]}, {z[1]}, {z[2]}, {z[3]})" for z in punkte],
                                 hovertemplate="%{customdata}: Durchsatz %{x:.3f}, Bestand %{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=th, y=[X.conwip_bei_durchsatz(t, C.KANBAN_M) for t in th], mode="lines", name="CONWIP",
                             line=dict(color=C.FARBE_CONWIP, width=3), hovertemplate="Durchsatz %{x:.3f}: Bestand %{y:.2f}<extra></extra>"))
    for punkt, name, symbol, farbe in ((p, "gewählt", "diamond", C.FARBE_PUSH), (e, "mit einer Karte an Station 1", "circle-open", C.FARBE_PUSH2)):
        if name != "gewählt" and punkt["karten"] == p["karten"]:
            continue
        karten = "(" + ", ".join(map(str, punkt["karten"])) + ")"
        fig.add_trace(go.Scatter(x=[punkt["th"]], y=[punkt["bestand"]], mode="markers", name=f"{name} {karten}",
                                 marker=dict(color=farbe, size=13, symbol=symbol, line=dict(width=2, color=farbe)),
                                 hovertemplate=karten + ": Durchsatz %{x:.3f}, Bestand %{y:.2f}<extra></extra>"))
    fig.update_xaxes(title_text="Durchsatz (Aufträge je Minute)")
    fig.update_yaxes(title_text="Aufträge in der Linie (Zeitmittel)", rangemode="tozero")
    return _base(fig, 420)
