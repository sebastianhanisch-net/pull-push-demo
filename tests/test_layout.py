"""Layout (DEMO-PLAYBOOK §2): fester Kopf, Schnellstart oben in der Seitenleiste, aktives Preset hervorgehoben, Ansichten.

Die Hervorhebung ist zustandslos (`aktives_preset` vergleicht jeden Eintrag aus SETTING_SPECS mit dem Preset). Jede Ansicht zeigt nur ihre
Regler; der Test unten prüft für jeden Regler in seiner Ansicht, dass eine Änderung die Hervorhebung aufhebt."""

import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import plp_constants as C
import plp_presets as P

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))
REGLER_ARTEN = ("slider", "number_input", "select_slider", "selectbox", "radio", "toggle", "checkbox", "text_input")
STANDARD = "Gegen getaktete Freigabe (4 Stationen)"
# Preset, in dessen Ansicht der Regler sichtbar ist
ANSICHT_PRESET = {
    "m_slider": STANDARD, "n_slider": STANDARD, "cv2_select": STANDARD, "stoerung_select": STANDARD, "freigabe_select": STANDARD,
    "seed_input": STANDARD, "r_slider": "Wartezeit vor der Linie", "nd_slider": "Wartezeit vor der Linie",
    "kappa_select": "Überlast (κ = 0,8)", "kcv2_select": "Überlast (κ = 0,8)", "k1_slider": "Karten gleich verteilt",
    "k2_slider": "Karten gleich verteilt", "k3_slider": "Karten gleich verteilt", "k4_slider": "Karten gleich verteilt",
}


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    return at


def _typen(at) -> dict:
    return {b.label: b.proto.type for b in at.sidebar.button if b.label in C.PRESETS}


def _regler(at, key):
    for art in REGLER_ARTEN:
        try:
            return getattr(at.sidebar, art)(key=key)
        except KeyError:
            continue
    raise AssertionError(f"Regler {key} steht nicht in der Seitenleiste")


def _anderer_wert(regler, key):
    spec = P.SETTING_SPECS[key]
    if spec.choices is not None:
        return next(c for c in spec.choices if c != regler.value)
    if key == "n_slider":
        return int(regler.value) - 1
    if key == "seed_input":
        return int(regler.value) + 1
    if key.startswith("k") and key.endswith("_slider"):
        return 2                                            # 1 wäre bei K1 selbst wieder ein Preset
    neu = spec.lo if regler.value != spec.lo else spec.hi
    return float(neu) if spec.caster is float else int(neu)


def test_presets_stehen_in_der_seitenleiste_und_nicht_im_hauptbereich():
    at = _app()
    assert [b.label for b in at.sidebar.button][: len(C.PRESETS)] == list(C.PRESETS)
    assert not [b for b in at.main.button if b.label in C.PRESETS]


def test_titel_steht_im_festen_kopf():
    at = _app()
    assert "st-key-kopf" in " ".join(h.proto.body for h in at.get("html"))
    assert at.title[0].value


def test_beim_start_ist_genau_das_standard_preset_hervorgehoben():
    typen = _typen(_app())
    assert [name for name, typ in typen.items() if typ == "primary"] == [STANDARD]


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_angeklicktes_preset_ist_hervorgehoben_und_bleibt_es(name):
    at = _app()
    at.sidebar.button(key=f"preset_{name}").click().run()
    assert not at.exception, [str(e) for e in at.exception]
    assert [n for n, typ in _typen(at).items() if typ == "primary"] == [name]
    at.run()
    assert [n for n, typ in _typen(at).items() if typ == "primary"] == [name]
    for key, wert in P.preset_werte(name).items():
        assert at.session_state[key] == wert, key


def test_jeder_regler_aller_ansichten_steht_in_setting_specs_und_ist_erreichbar():
    gesehen = set()
    for name in set(ANSICHT_PRESET.values()):
        at = _app()
        at.sidebar.button(key=f"preset_{name}").click().run()
        gesehen |= {w.key for art in REGLER_ARTEN for w in getattr(at.sidebar, art) if w.key}
    assert not gesehen - set(P.SETTING_SPECS), "Regler ohne Eintrag in SETTING_SPECS"
    assert gesehen == set(P.SETTING_SPECS) - {"plp_ansicht"} == set(ANSICHT_PRESET)


@pytest.mark.parametrize("key", list(ANSICHT_PRESET))
def test_jede_aenderung_eines_reglers_hebt_die_hervorhebung_auf(key):
    at = _app()
    name = ANSICHT_PRESET[key]
    at.sidebar.button(key=f"preset_{name}").click().run()
    regler = _regler(at, key)
    regler.set_value(_anderer_wert(regler, key)).run()
    assert not at.exception, [str(e) for e in at.exception]
    assert "primary" not in _typen(at).values(), key
    at.sidebar.button(key=f"preset_{name}").click().run()
    assert _typen(at)[name] == "primary"


def test_ansichtswechsel_hebt_auf_und_behaelt_die_werte():
    at = _app()
    at.slider(key="n_slider").set_value(7).run()
    ansicht = at.get("button_group")[0]
    ansicht.set_value("kanban").run()
    assert not at.exception, [str(e) for e in at.exception]
    assert "primary" not in _typen(at).values()
    assert {s.key for s in at.slider} == {"k1_slider", "k2_slider", "k3_slider", "k4_slider"}
    at.run()
    at.get("button_group")[0].set_value("durchsatz").run()
    assert at.slider(key="n_slider").value == 7


def test_deckel_wird_mit_der_stationszahl_begrenzt():
    at = _app()
    at.slider(key="m_slider").set_value(8).run()
    at.slider(key="n_slider").set_value(133).run()
    at.slider(key="m_slider").set_value(2).run()
    assert not at.exception
    assert at.slider(key="n_slider").value == 19 == int(at.slider(key="n_slider").max)


def test_zufalls_seed_knopf_aendert_den_seed():
    at = _app()
    at.sidebar.button[len(C.PRESETS)].click().run()
    assert not at.exception
    assert "primary" not in _typen(at).values() or at.session_state["seed_input"] == C.DEFAULT_SEED
    assert at.query_params["seed"] == str(at.session_state["seed_input"])


def test_permalink_wird_uebernommen_und_begrenzt():
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.query_params["ansicht"] = "kanban"
    at.query_params["k1"] = "99"
    at.query_params["m"] = "x"
    at.run()
    assert not at.exception
    assert at.session_state["plp_ansicht"] == "kanban" and at.session_state["k1_slider"] == C.K_MAX
    assert at.session_state["m_slider"] == C.DEFAULT_M


def test_expander_und_kernfragen():
    at = _app()
    titel = [e.label for e in at.expander]
    for t in ("🔧 Wie wir das erreichen – vollständiger Methodenvergleich", "⚠️ Annahmen, Grenzen und bekannte Probleme",
              "📐 Mathematische Formulierung"):
        assert t in titel
    assert titel[-1] == "📐 Mathematische Formulierung"
    assert any("Kernfragen" in m.value for m in at.markdown)


def test_exakt_knopf_und_pdf_knopf():
    at = _app()
    vorher = len(at.dataframe)
    at.button(key="exakt_start").click().run()
    assert not at.exception and len(at.dataframe) == vorher + 1
    at.button(key="pdf_start").click().run()
    assert not at.exception and at.get("download_button")
