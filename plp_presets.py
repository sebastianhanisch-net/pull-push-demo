"""Einstellungen, Permalink, Presets und Zufalls-Seed-Button.

Jede Ansicht zeigt nur ihre eigenen Regler. Streamlit verwirft den Zustand eines nicht gezeichneten Reglers; deshalb stehen alle Werte
zusätzlich unter KEPT und werden vor jedem Lauf von dort zurückgeholt (`werte_sichern`)."""

import random
from dataclasses import dataclass

import streamlit as st

import plp_constants as C

KEPT = "plp_werte"


@dataclass(frozen=True)
class SettingSpec:
    url_param: str
    caster: type
    default: object
    lo: float | None = None
    hi: float | None = None
    choices: tuple | None = None


N_HOECHSTENS = C.N_FAKTOR_MAX * (C.M_MAX - 1)

SETTING_SPECS = {
    "plp_ansicht": SettingSpec("ansicht", str, C.ANSICHTEN[0], choices=C.ANSICHTEN),
    "m_slider": SettingSpec("m", int, C.DEFAULT_M, C.M_MIN, C.M_MAX),
    "n_slider": SettingSpec("n", int, C.DEFAULT_N, C.N_MIN, N_HOECHSTENS),
    "cv2_select": SettingSpec("cv2", float, C.DEFAULT_CV2, choices=C.CV2_WERTE),
    "stoerung_select": SettingSpec("stoerung", str, C.DEFAULT_STOERUNG, choices=C.STOERUNGEN),
    "freigabe_select": SettingSpec("freigabe", float, C.DEFAULT_FREIGABE, choices=C.FREIGABE_WERTE),
    "r_slider": SettingSpec("r", float, C.DEFAULT_R, C.R_MIN, C.R_MAX),
    "nd_slider": SettingSpec("deckel", int, C.DEFAULT_ND, C.ND_MIN, C.ND_MAX),
    "kappa_select": SettingSpec("kappa", float, C.DEFAULT_KAPPA, choices=C.KAPPA_WERTE),
    "kcv2_select": SettingSpec("kcv2", float, 1.0, choices=C.CV2_KAPPA_WERTE),
    "k1_slider": SettingSpec("k1", int, 5, C.K_MIN, C.K_MAX),
    "k2_slider": SettingSpec("k2", int, 5, C.K_MIN, C.K_MAX),
    "k3_slider": SettingSpec("k3", int, 5, C.K_MIN, C.K_MAX),
    "k4_slider": SettingSpec("k4", int, 5, C.K_MIN, C.K_MAX),
    "seed_input": SettingSpec("seed", int, C.DEFAULT_SEED, 0, C.SEED_MAX),
}
PRESET_KEYS = {
    "ansicht": "plp_ansicht", "m": "m_slider", "n": "n_slider", "cv2": "cv2_select", "stoerung": "stoerung_select",
    "freigabe": "freigabe_select", "r": "r_slider", "nd": "nd_slider", "kappa": "kappa_select", "kcv2": "kcv2_select",
    "k1": "k1_slider", "k2": "k2_slider", "k3": "k3_slider", "k4": "k4_slider", "seed": "seed_input",
}
# Auswahlen in der Hauptfläche: sie bleiben beim Wechsel der Ansicht erhalten, gehören aber nicht zum Szenario eines Presets.
LOKAL = {"stationen_cv2": 1.0, "stationen_stufe": 9}


def preset_werte(name) -> dict:
    """Vollständige Einstellungen eines Presets: {state_key: Wert}; fehlende Angaben sind die Standardwerte."""
    angaben = {PRESET_KEYS[k]: v for k, v in C.PRESETS[name].items()}
    return {state_key: angaben.get(state_key, spec.default) for state_key, spec in SETTING_SPECS.items()}


def werte_sichern():
    """Vor dem Zeichnen: Werte gezeichneter Regler merken, Werte verworfener Regler zurückholen."""
    gemerkt = st.session_state.setdefault(KEPT, {})
    alle = {k: s.default for k, s in SETTING_SPECS.items()} | LOKAL
    for key, standard in alle.items():
        wert = st.session_state.get(key)
        if wert is not None:
            gemerkt[key] = wert
        st.session_state[key] = gemerkt.get(key, standard)
    # Der Deckel hängt an der Stationszahl: größere Werte werden auf das Maximum 19 (m - 1) begrenzt.
    grenze = deckel_maximum(st.session_state["m_slider"])
    if st.session_state["n_slider"] > grenze:
        st.session_state["n_slider"] = gemerkt["n_slider"] = grenze


def deckel_maximum(m: int) -> int:
    return C.N_FAKTOR_MAX * (m - 1)


def bounds(state_key):
    spec = SETTING_SPECS[state_key]
    return spec.lo, spec.hi


def aus_adresse(spec: SettingSpec, text: str):
    """Wert eines Adressparameters, auf Grenzen bzw. Auswahl beschränkt; None, wenn er unbrauchbar ist."""
    try:
        wert = spec.caster(text)
    except (ValueError, TypeError):
        return None
    if spec.choices is not None:
        return next((c for c in spec.choices if c == wert), None)
    if wert != wert:                                            # "nan"
        return None
    if spec.lo is not None:
        wert = max(spec.lo, wert)
    if spec.hi is not None:
        wert = min(spec.hi, wert)
    return spec.caster(wert)


def load_permalink_settings():
    """Einmal je Sitzung: Werte aus der Adresszeile übernehmen."""
    if "permalink_loaded" in st.session_state:
        return
    qp = st.query_params
    for state_key, spec in SETTING_SPECS.items():
        if spec.url_param in qp:
            wert = aus_adresse(spec, qp[spec.url_param])
            if wert is not None:
                if state_key == "r_slider":
                    wert = round(wert * 100) / 100              # Rasterweite des Reglers
                st.session_state[state_key] = wert
    st.session_state["permalink_loaded"] = True


def sync_query_params():
    """Die Adresszeile spiegelt die Konfiguration (nur Werte, die vom Standard abweichen, dazu die Ansicht und der Zufalls-Seed)."""
    try:
        neu = {}
        for state_key, spec in SETTING_SPECS.items():
            wert = st.session_state[state_key]
            if wert != spec.default or state_key in ("plp_ansicht", "seed_input"):
                neu[spec.url_param] = str(wert)
        if dict(st.query_params) != neu:
            st.query_params.from_dict(neu)
    except Exception:
        pass


def apply_preset(name):
    gemerkt = st.session_state.setdefault(KEPT, {})
    for state_key, wert in preset_werte(name).items():
        st.session_state[state_key] = gemerkt[state_key] = wert


def aktives_preset():
    """Name des Presets, dessen Werte GENAU den aktuellen Einstellungen entsprechen, sonst None (jeder Eintrag in SETTING_SPECS zählt)."""
    for name in C.PRESETS:
        soll = preset_werte(name)
        if all(st.session_state.get(state_key, spec.default) == soll[state_key] for state_key, spec in SETTING_SPECS.items()):
            return name
    return None


def sidebar_presets():
    """Schnellstart oben in der Seitenleiste; das aktive Preset ist hervorgehoben (`type="primary"`)."""
    if not C.PRESETS:
        return
    st.header("🎯 Schnellstart")
    st.caption("Ein Beispielszenario laden:")
    aktiv = aktives_preset()
    for name in C.PRESETS:
        st.button(
            name, width="stretch", on_click=apply_preset, args=(name,), help=C.PRESET_HELP.get(name, ""), key=f"preset_{name}",
            type="primary" if aktiv == name else "secondary",
        )


def randomize_seed():
    gemerkt = st.session_state.setdefault(KEPT, {})
    st.session_state["seed_input"] = gemerkt["seed_input"] = random.randint(0, C.SEED_MAX)
