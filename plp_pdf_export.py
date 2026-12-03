"""Kurzbericht als PDF (fpdf2, Kernschriften): Einstellungen, Kennzahlen und Verdikt des Vergleichs bei gleichem Durchsatz."""

from fpdf import FPDF

# Die Kernschriften kennen nur Latin-1: Zeichen außerhalb davon werden ersetzt.
_ERSATZ = {"κ": "kappa", "−": "-", "–": "-", "—": "-", "≥": ">=", "≤": "<=", "„": '"', "“": '"', "”": '"', "’": "'", "₁": "1", "→": "->",
           "ρ": "rho", "…": "...", "ⱼ": "j", "ᵢ": "i", "ₘ": "m", "ₙ": "N", "**": ""}


def latin1(text: str) -> str:
    for alt, neu in _ERSATZ.items():
        text = text.replace(alt, neu)
    return text.encode("latin-1", "replace").decode("latin-1")


def bericht(einstellungen, kennzahlen, verdikte) -> bytes:
    """einstellungen, kennzahlen: Listen von (Bezeichnung, Wert als Text); verdikte: Liste von Texten."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.multi_cell(0, 8, latin1("Pull gegen Push: Bestand bei gleichem Durchsatz"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(0, 5, latin1("Anwendungsbeispiel, keine Beratung; alle Daten sind erfunden."), new_x="LMARGIN", new_y="NEXT")
    for titel, zeilen in (("Einstellungen", einstellungen), ("Ergebnis", kennzahlen)):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(0, 6, latin1(titel), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        for name, wert in zeilen:
            pdf.cell(95, 6, latin1(name))
            pdf.cell(0, 6, latin1(wert), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 11)
    pdf.multi_cell(0, 6, latin1("Verdikt"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for text in verdikte:
        pdf.multi_cell(0, 5, latin1(text), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
    return bytes(pdf.output())
