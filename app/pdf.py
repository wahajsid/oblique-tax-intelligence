"""Branded PDF working papers.

The server RECOMPUTES the result from the submitted inputs before rendering, so a
PDF can never carry figures that were edited in the browser. One renderer handles
every calculator by reading the common result shape (outputs, trace, flags, rules);
the relocation comparison, GCC comparison and diagnostic have small bespoke sections.
"""
from __future__ import annotations

import contextvars
import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle)

from app import i18n, services
from app.engine import diagnostic, gcc_compare, ksa_wht, ksa_zakat, personal_tax, relocation, uae_ct, vat
from app.engine.core import DISCLAIMER

STATIC = Path(__file__).resolve().parent / "static" / "img"
FONTS = Path(__file__).resolve().parent / "static" / "fonts" / "pdf"
INK = colors.HexColor("#0b0d12")
INK2 = colors.HexColor("#44546a")
MUTED = colors.HexColor("#6b7a90")
LINE = colors.HexColor("#d9dee6")
ACCENT = colors.HexColor("#0f766e")
WARN = colors.HexColor("#8a5a00")
WARN_BG = colors.HexColor("#fff7e0")
DANGER_BG = colors.HexColor("#fff1ef")
INFO_BG = colors.HexColor("#eef6fb")
SUB_BG = colors.HexColor("#f4f6f9")
NAVY = colors.HexColor("#141428")       # brand navy: the first-page band, the headline figure and the call box
AQUA = colors.HexColor("#adebf2")       # brand aqua: accents on navy only (too pale to read on white)
ON_NAVY = colors.HexColor("#c9cde0")    # secondary text on navy
MOTIF = colors.HexColor("#2b2b4a")      # the 11-degree rules inside the band

PAGE_W, PAGE_H = A4
MARGIN = 19.5 * mm                      # leaves exactly 171 mm, the width every table is built to
WIDTH = PAGE_W - 2 * MARGIN
BAND_H = 52 * mm                        # first-page brand band
BOOKING_URL = "https://calendly.com/alina-obliqueconsult/30min"
CONTACT_EMAIL, CONTACT_PHONE, CONTACT_SITE = "info@obliqueconsult.com", "+971 50 687 3135", "www.obliqueconsult.com"
TEAM_FILE = Path(__file__).resolve().parent / "team.json"


def _register_latin() -> tuple[str, str, str, str]:
    """Inter (SIL Open Font License) in four weights. If the files are missing the paper falls back to Helvetica."""
    try:
        for name in ("Inter-Regular", "Inter-Medium", "Inter-SemiBold", "Inter-Bold"):
            pdfmetrics.registerFont(TTFont(name, str(FONTS / f"{name}.ttf")))
        # Tell ReportLab what <b> means for each face (there is no italic cut; italics stay upright).
        for face, bold in (("Inter-Regular", "Inter-SemiBold"), ("Inter-Medium", "Inter-SemiBold"), ("Inter-SemiBold", "Inter-SemiBold"), ("Inter-Bold", "Inter-Bold")):
            pdfmetrics.registerFontFamily(face, normal=face, bold=bold, italic=face, boldItalic=bold)
        return "Inter-Regular", "Inter-Medium", "Inter-SemiBold", "Inter-Bold"
    except Exception:  # noqa: BLE001
        return "Helvetica", "Helvetica", "Helvetica-Bold", "Helvetica-Bold"


F_REG, F_MED, F_SEMI, F_BOLD = _register_latin()

# calculator key -> (input model, compute fn returning a dict)
REGISTRY: dict[str, tuple[Any, Callable[[Any], dict[str, Any]], str]] = {
    "uae_corporate_tax": (uae_ct.UAECorporateTaxInput, lambda i: uae_ct.calculate(i).as_dict(), "UAE Corporate Tax"),
    "vat": (vat.VATInput, lambda i: vat.calculate(i).as_dict(), "VAT"),
    "ksa_zakat_income_tax": (ksa_zakat.KSAZakatInput, lambda i: ksa_zakat.calculate(i).as_dict(), "KSA Zakat and Income Tax"),
    "ksa_withholding_tax": (ksa_wht.KSAWHTInput, lambda i: ksa_wht.calculate(i).as_dict(), "KSA Withholding Tax"),
    "personal_income_tax": (personal_tax.PersonalTaxInput, lambda i: personal_tax.calculate(i).as_dict(), "Personal income tax"),
    "move_to_uae": (relocation.RelocationInput, relocation.compare, "Move to the UAE comparison"),
    "gcc_compare": (gcc_compare.GCCScenario, gcc_compare.compare, "GCC tax comparison"),
    "tax_exposure_diagnostic": (diagnostic.DiagnosticInput, diagnostic.run, "Tax exposure diagnostic"),
}


def compute(calculator: str, inputs: dict[str, Any]) -> dict[str, Any]:
    if calculator not in REGISTRY:
        raise ValueError(f"Unknown calculator '{calculator}'")
    model, fn, _ = REGISTRY[calculator]
    return fn(model(**inputs))


# ---------------------------------------------------------------- Arabic -------
# The calculators that have an Arabic page get an Arabic working paper. Arabic needs two things ReportLab's
# standard fonts and line breaker cannot do: contextual letter shaping and right-to-left ordering. We shape with
# arabic-reshaper, break lines ourselves on the logical text, then order each line with python-bidi.
# Legal source references and rule descriptions stay in English, as on the Arabic pages.
AR_CALCULATORS = {"uae_corporate_tax", "vat", "ksa_zakat_income_tax", "ksa_withholding_tax", "tax_exposure_diagnostic"}
AR_REG, AR_BOLD = "PlexArabic", "PlexArabic-Bold"
_lang: contextvars.ContextVar[str] = contextvars.ContextVar("pdf_lang", default="en")
_missed: contextvars.ContextVar[list | None] = contextvars.ContextVar("pdf_missed", default=None)
_AR_CHARS = re.compile(r"[\u0600-\u06FF]")
_ar_ready: bool | None = None


def arabic_available() -> bool:
    """Fonts registered and shaping libraries importable. Checked once; on failure the PDF falls back to English."""
    global _ar_ready
    if _ar_ready is None:
        try:
            import arabic_reshaper  # noqa: F401
            from bidi import get_display  # noqa: F401
            pdfmetrics.registerFont(TTFont(AR_REG, str(FONTS / "IBMPlexSansArabic-Regular.ttf")))
            pdfmetrics.registerFont(TTFont(AR_BOLD, str(FONTS / "IBMPlexSansArabic-SemiBold.ttf")))
            _ar_ready = True
        except Exception:  # noqa: BLE001
            _ar_ready = False
    return _ar_ready


def _is_ar() -> bool:
    return _lang.get() == "ar"


def _T(text: Any) -> str:
    """Translate through the same catalogue as the Arabic pages; unknown strings pass through unchanged."""
    s = str(text if text is not None else "")
    if not _is_ar() or not s:
        return s
    out = i18n.t(s, "ar")
    miss = _missed.get()
    if miss is not None and out == s and re.search(r"[A-Za-z]{3,}", s) and not re.fullmatch(r"[A-Z]{3} [\d,.\-]+|[\d,.\-% ]+", s):
        miss.append(s)
    return out


_OPEN, _CLOSE = "([{", ")]}"
_LATIN = re.compile(r"[A-Za-z]")


def _mirror_brackets(text: str) -> str:
    """python-bidi reorders characters but does not mirror brackets. Swap each pair that resolves right-to-left
    (Unicode rule N0, simplified): Arabic inside, or nothing strong inside, or Latin inside but Arabic before it."""
    chars = list(text)
    stack: list[int] = []

    def prev_strong(i: int) -> str:
        for c in reversed(chars[:i]):
            if _AR_CHARS.match(c):
                return "R"
            if _LATIN.match(c):
                return "L"
        return "R"   # start of an Arabic paragraph

    def rtl(i: int, j: int) -> bool:
        inner = text[i + 1:j]
        if _AR_CHARS.search(inner):
            return True
        if _LATIN.search(inner):
            return prev_strong(i) == "R" and not _LATIN.search(text[max(0, i - 1):i])
        return prev_strong(i) == "R"

    for i, c in enumerate(text):
        if c in _OPEN:
            stack.append(i)
        elif c in _CLOSE:
            if stack and _OPEN.index(text[stack[-1]]) == _CLOSE.index(c):
                o = stack.pop()
                if rtl(o, i):
                    chars[o], chars[i] = c, text[o]
            elif prev_strong(i) == "R":          # unpaired closer
                chars[i] = _OPEN[_CLOSE.index(c)]
    for o in stack:                              # unpaired openers
        if prev_strong(o) == "R":
            chars[o] = _CLOSE[_OPEN.index(text[o])]
    return "".join(chars)


def _shape(line: str) -> str:
    import arabic_reshaper
    from bidi import get_display
    return get_display(arabic_reshaper.reshape(_mirror_brackets(line)), base_dir="R")


def _wrap_ar(text: str, font: str, size: float, width: float) -> list[str]:
    """Break logical text into lines that fit, then shape and order each line for display."""
    import arabic_reshaper
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if not cur or stringWidth(arabic_reshaper.reshape(trial), font, size) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return [_shape(l) for l in lines]


def _seg(text: Any, bold: bool = False, size: float | None = None, color: str | None = None) -> tuple:
    return (str(text if text is not None else ""), bold, size, color)


def _ar_para(segs: list[tuple], style_key: str, width_mm: float = 171, pad: float = 12) -> Paragraph:
    """Arabic paragraph: each segment starts a new line; Arabic text is pre-wrapped, Latin text is left to ReportLab."""
    st = AR_S[style_key]
    avail = width_mm * mm - pad - 2
    out = []
    for text, bold, size, color in segs:
        if not text:
            continue
        font = AR_BOLD if (bold or st.fontName == AR_BOLD) else AR_REG
        fs = size or st.fontSize
        body = "<br/>".join(_esc(l) for l in _wrap_ar(text, font, fs, avail)) if _AR_CHARS.search(text) else _esc(text)
        attrs = f"name='{font}'" + (f" size='{size}'" if size else "") + (f" color='{color}'" if color else "")
        out.append(f"<font {attrs}>{body}</font>")
    return Paragraph("<br/>".join(out) or "&nbsp;", st)


def _rtl(row: list) -> list:
    """Mirror a table row (or a list of column widths) for right-to-left reading."""
    return list(reversed(row)) if _is_ar() else row


# ---------------------------------------------------------------- styles -------
_ss = getSampleStyleSheet()
S = {
    "h1": ParagraphStyle("h1", parent=_ss["Title"], fontName=F_SEMI, fontSize=18, leading=22, textColor=INK, alignment=0, spaceAfter=2),
    "h2": ParagraphStyle("h2", parent=_ss["Heading2"], fontName=F_SEMI, fontSize=11.5, leading=15, textColor=NAVY, spaceBefore=12, spaceAfter=5, keepWithNext=1),
    "body": ParagraphStyle("body", parent=_ss["BodyText"], fontName=F_REG, fontSize=9, leading=13, textColor=INK),
    "small": ParagraphStyle("small", parent=_ss["BodyText"], fontName=F_REG, fontSize=7.5, leading=10.5, textColor=MUTED),
    "cell": ParagraphStyle("cell", parent=_ss["BodyText"], fontName=F_REG, fontSize=8.5, leading=11.5, textColor=INK),
    "cellb": ParagraphStyle("cellb", parent=_ss["BodyText"], fontName=F_SEMI, fontSize=8.5, leading=11.5, textColor=INK),
    "cellm": ParagraphStyle("cellm", parent=_ss["BodyText"], fontName=F_REG, fontSize=7, leading=9.5, textColor=MUTED),
    "num": ParagraphStyle("num", parent=_ss["BodyText"], fontName=F_REG, fontSize=8.5, leading=11.5, textColor=INK, alignment=TA_RIGHT),
    "numb": ParagraphStyle("numb", parent=_ss["BodyText"], fontName=F_SEMI, fontSize=8.5, leading=11.5, textColor=INK, alignment=TA_RIGHT),
    "eyebrow": ParagraphStyle("eyebrow", parent=_ss["BodyText"], fontName=F_SEMI, fontSize=7.5, leading=10, textColor=ACCENT),
    "big": ParagraphStyle("big", parent=_ss["BodyText"], fontName=F_SEMI, fontSize=13, leading=16, textColor=INK),
    "k": ParagraphStyle("k", parent=_ss["BodyText"], fontName=F_MED, fontSize=7, leading=9.5, textColor=MUTED),
    # The headline figure, on navy.
    "hero_k": ParagraphStyle("hero_k", parent=_ss["BodyText"], fontName=F_MED, fontSize=8, leading=11, textColor=AQUA),
    "hero_v": ParagraphStyle("hero_v", parent=_ss["BodyText"], fontName=F_BOLD, fontSize=22, leading=27, textColor=colors.white),
    "hero_n": ParagraphStyle("hero_n", parent=_ss["BodyText"], fontName=F_REG, fontSize=7.5, leading=10.5, textColor=ON_NAVY),
    # Bulleted explanation lines.
    "li": ParagraphStyle("li", parent=_ss["BodyText"], fontName=F_REG, fontSize=8.5, leading=12, textColor=INK, leftIndent=9, firstLineIndent=-9, spaceAfter=2),
    # Track-record figures and the call box.
    "proof": ParagraphStyle("proof", parent=_ss["BodyText"], fontName=F_BOLD, fontSize=15, leading=18, textColor=NAVY),
    "cta_h": ParagraphStyle("cta_h", parent=_ss["BodyText"], fontName=F_SEMI, fontSize=11, leading=14, textColor=colors.white),
    "cta": ParagraphStyle("cta", parent=_ss["BodyText"], fontName=F_REG, fontSize=8, leading=11.5, textColor=ON_NAVY),
}
# Arabic twins: Plex Sans Arabic, right-aligned (amount columns mirror to the left), a little more leading.
AR_S = {k: ParagraphStyle("ar_" + k, parent=v, fontName=AR_BOLD if "Bold" in v.fontName else AR_REG,
                          alignment=TA_LEFT if k in ("num", "numb") else TA_RIGHT, leading=v.leading + (3 if v.fontSize >= 12 else 2.5), wordWrap=None)
        for k, v in S.items()}


def _esc(s: Any) -> str:
    return str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _money(v: Any, cur: str = "", dec: int = 2) -> str:
    if v is None or v == "":
        return "—"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return _esc(v)
    s = f"{f:,.{dec}f}"
    return f"{cur} {s}".strip()


def _pct(v: Any) -> str:
    return "—" if v is None else f"{float(v) * 100:.2f}%"


def _svg(name: str, height: float):
    """A logo from app/static/img, scaled to the given height. Returns None if it cannot be drawn."""
    try:
        from svglib.svglib import svg2rlg
        d = svg2rlg(str(STATIC / name))
        scale = height / d.height
        d.width, d.height = d.width * scale, d.height * scale
        d.scale(scale, scale)
        return d
    except Exception:  # noqa: BLE001  pragma: no cover - the paper still renders without the logo
        return None


HERO_NOTE = "Desktop estimate from the figures you entered. Each step is shown in the working paper below."


def _hero(label: str, value: str, note: str = HERO_NOTE) -> Table:
    """The one figure the reader came for, on brand navy. `note` is the short line beside it ("" for none)."""
    if _is_ar():
        left = [_ar_para([_seg(_T(label))], "hero_k", 106, pad=28), _ar_para([_seg(_T(value))], "hero_v", 106, pad=28)]
        right = _ar_para([_seg(_T(note))], "hero_n", 65, pad=28) if note else ""
    else:
        left = [Paragraph(_esc(label), S["hero_k"]), Paragraph(_esc(value), S["hero_v"])]
        right = Paragraph(_esc(note), S["hero_n"]) if note else ""
    t = Table([_rtl([left, right])], colWidths=_rtl([106 * mm, 65 * mm]))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                           ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                           ("LINEAFTER", (-1, 0), (-1, -1), 3, AQUA) if _is_ar() else ("LINEBEFORE", (0, 0), (0, -1), 3, AQUA)]))
    return t


def _tiles(items: list[tuple[str, str]], hero: bool = True, note: str = HERO_NOTE) -> list[Any]:
    """Headline figures: the first as the hero, the rest in evenly filled rows of up to three."""
    out: list[Any] = []
    items = list(items)
    if hero and items:
        out += [_hero(*items[0], note=note), Spacer(1, 3)]
        items = items[1:]
    n_rows = -(-len(items) // 3)
    rows: list[list[tuple[str, str]]] = []
    rest = items
    for r in range(n_rows):
        take = -(-len(rest) // (n_rows - r))      # ceiling division: 5 items become 3 + 2, 4 become 2 + 2
        rows.append(rest[:take]); rest = rest[take:]
    for row in rows:
        w = 171 / len(row)
        if _is_ar():
            cells = [[_ar_para([_seg(_T(k))], "k", w, pad=18), _ar_para([_seg(_T(v))], "big", w, pad=18)] for k, v in row]
        else:
            cells = [[Paragraph(_esc(k), S["k"]), Paragraph(_esc(v), S["big"])] for k, v in row]
        t = Table([_rtl(cells)], colWidths=[w * mm] * len(row))
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SUB_BG), ("INNERGRID", (0, 0), (-1, -1), 3, colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                               ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        out += [t, Spacer(1, 3)]
    return out


def _kv_table(rows: list[tuple[str, str]], widths=(60 * mm, 111 * mm)) -> Table:
    if _is_ar():
        w_k, w_v = widths[0] / mm, widths[1] / mm
        t = Table([_rtl([_ar_para([_seg(k)], "cellm", w_k), _ar_para([_seg(v)], "cell", w_v)]) for k, v in rows], colWidths=_rtl(list(widths)))
    else:
        t = Table([[Paragraph(_esc(k), S["cellm"]), Paragraph(_esc(v), S["cell"])] for k, v in rows], colWidths=list(widths))
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def _trace_table(trace: list[dict[str, Any]], cur: str, dec: int) -> Table:
    ar = _is_ar()
    data = [_rtl([_ar_para([_seg(_T("Step"))], "cellb", 104), _ar_para([_seg(_T("Rule"))], "cellb", 37), _ar_para([_seg(_T("Amount"))], "numb", 30)])] if ar else \
           [[Paragraph("Step", S["cellb"]), Paragraph("Rule", S["cellb"]), Paragraph("Amount", S["numb"])]]
    styles = [("LINEBELOW", (0, 0), (-1, 0), 0.6, INK), ("LINEBELOW", (0, 1), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    for i, s in enumerate(trace, start=1):
        label = _esc(s.get("label"))
        extra = " ".join(x for x in [s.get("formula"), s.get("note")] if x)
        if extra:
            label += f"<br/><font size='7' color='#6b7a90'>{_esc(extra)}</font>"
        amt = s.get("amount")
        kind = s.get("kind", "")
        if amt is None:
            amt_s = ""
        elif kind == "info" and isinstance(amt, (int, float)) and abs(amt) <= 1 and not float(amt).is_integer():
            amt_s = _pct(amt)
        else:
            amt_s = _money(amt, "", dec)
        bold = kind in ("subtotal", "tax")
        if ar:
            segs = [_seg(_T(s.get("label")), bold)] + ([_seg(i18n.t(s["formula"], "ar"), False, 7, "#6b7a90")] if s.get("formula") else []) + ([_seg(_T(s["note"]), False, 7, "#6b7a90")] if s.get("note") else [])
            data.append(_rtl([_ar_para(segs, "cellb" if bold else "cell", 104), Paragraph(_esc(s.get("rule_id", "")), S["cellm"]), _ar_para([_seg(amt_s)], "numb" if bold else "num", 30)]))
        else:
            data.append([Paragraph(label, S["cellb"] if bold else S["cell"]), Paragraph(_esc(s.get("rule_id", "")), S["cellm"]), Paragraph(amt_s, S["numb"] if bold else S["num"])])
        if kind == "subtotal":
            styles.append(("BACKGROUND", (0, i), (-1, i), SUB_BG))
    t = Table(data, colWidths=_rtl([104 * mm, 37 * mm, 30 * mm]), repeatRows=1)
    t.setStyle(TableStyle(styles))
    return t


def _flags(flags: list[dict[str, Any]]) -> list[Any]:
    out: list[Any] = []
    for f in flags:
        bg = DANGER_BG if f.get("severity") == "high" else WARN_BG if f.get("severity") == "attention" else INFO_BG
        txt = f"<b>{_esc(f.get('title'))}</b><br/>{_esc(f.get('detail'))}"
        if f.get("advisory_hook"):
            txt += f"<br/><font color='#0f766e'>{_esc(f['advisory_hook'])}</font>"
        if _is_ar():
            segs = [_seg(_T(f.get("title")), True), _seg(_T(f.get("detail")))] + ([_seg(_T(f["advisory_hook"]), False, None, "#0f766e")] if f.get("advisory_hook") else [])
            cell = _ar_para(segs, "cell", 171, pad=16)
        else:
            cell = Paragraph(txt, S["cell"])
        t = Table([[cell]], colWidths=[171 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        out += [t, Spacer(1, 3)]
    return out


def _rules(rules: list[dict[str, Any]]) -> list[Any]:
    labels = {"verified": "Verified", "verified_secondary": "Verified (secondary sources)", "pending_verification": "Pending verification", "draft_law": "Draft law"}
    rows = []
    for r in rules:
        txt = f"<b>{_esc(r.get('rule_id'))}</b> — {_esc(r.get('description'))}<br/><font size='7' color='#6b7a90'>Status: {labels.get(r.get('review_status'), r.get('review_status'))} · Source: {_esc(r.get('source_reference'))}"
        if r.get("effective_from"):
            txt += f" · Effective {_esc(r['effective_from'])}" + (f" to {_esc(r['effective_to'])}" if r.get("effective_to") else "")
        if r.get("verification_note"):
            txt += f"<br/><i>{_esc(r['verification_note'])}</i>"
        txt += "</font>"
        if _is_ar():
            # Rule text and sources stay in English (the legal reference); the status line is translated.
            status = _T("Status") + ": " + _T(labels.get(r.get("review_status"), r.get("review_status")))
            if r.get("effective_from"):
                status += " · " + _T("Effective") + " " + str(r["effective_from"])
            rows.append([[_ar_para([_seg(status, False, 7.5, "#6b7a90")], "cell", 171),
                          Paragraph(f"<b>{_esc(r.get('rule_id'))}</b> — {_esc(r.get('description'))}<br/><font size='7' color='#6b7a90'>Source: {_esc(r.get('source_reference'))}</font>", S["cell"])]])
            continue
        rows.append([Paragraph(txt, S["cell"])])
    if not rows:
        return []
    t = Table(rows, colWidths=[171 * mm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return [t]


def _page_chrome(title: str, band_lines: list[str], running: str):
    """Returns (first_page, later_pages) canvas callbacks: the brand band, the slim running header and the footer."""
    import math

    def footer(canvas, doc):
        if _is_ar():
            canvas.setFont(AR_REG, 7); canvas.setFillColor(MUTED)
            canvas.drawRightString(PAGE_W - MARGIN, 10 * mm, _shape(_T("Desktop estimate, not tax advice. For precise figures for your circumstances, contact Oblique Consult") + " · obliqueconsult.com"))
            canvas.drawString(MARGIN, 10 * mm, _shape(_T("Page") + f" {doc.page}"))
        else:
            canvas.setFont(F_REG, 7); canvas.setFillColor(MUTED)
            canvas.drawString(MARGIN, 10 * mm, "Desktop estimate, not tax advice. For precise figures for your circumstances, contact Oblique Consult · obliqueconsult.com")
            canvas.drawRightString(PAGE_W - MARGIN, 10 * mm, f"Page {doc.page}")
        canvas.setStrokeColor(LINE); canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)

    def draw_logo(canvas, name, height, y):
        logo = _svg(name, height)
        if logo is None:
            return 0
        from reportlab.graphics import renderPDF
        renderPDF.draw(logo, canvas, (PAGE_W - MARGIN - logo.width) if _is_ar() else MARGIN, y)
        return logo.width

    def text(canvas, y, value, font, size, color, char_space=0):
        canvas.setFont(font, size); canvas.setFillColor(color)
        if _is_ar():
            canvas.drawRightString(PAGE_W - MARGIN, y, _shape(value))
        else:
            canvas.drawString(MARGIN, y, value, charSpace=char_space)

    def first(canvas, doc):
        canvas.saveState()
        ar, h = _is_ar(), PAGE_H
        canvas.setFillColor(NAVY); canvas.rect(0, h - BAND_H, PAGE_W, BAND_H, stroke=0, fill=1)
        # Oblique motif: thin rules at 11 degrees in the far corner, matching the website hero.
        dx = math.tan(math.radians(11)) * BAND_H
        canvas.setStrokeColor(MOTIF); canvas.setLineWidth(0.5)
        for i in range(9):
            x = (14 * mm + i * 7 * mm) if ar else (PAGE_W - 10 * mm - i * 7 * mm)
            canvas.line(x, h, x - dx, h - BAND_H)
        canvas.setFillColor(AQUA); canvas.rect(0, h - BAND_H - 1 * mm, PAGE_W, 1 * mm, stroke=0, fill=1)
        draw_logo(canvas, "logo-wordmark.svg", 5.2 * mm, h - 17 * mm)
        eyebrow = _T("Tax Intelligence · Working paper")
        text(canvas, h - 28.5 * mm, eyebrow if ar else eyebrow.upper(), AR_BOLD if ar else F_SEMI, 7.5, AQUA, 0.7)
        text(canvas, h - 37.5 * mm, _T(title), AR_BOLD if ar else F_SEMI, 20, colors.white)
        for line, y, size in zip(band_lines, (h - 43.8 * mm, h - 48 * mm), (8.5, 7.5)):
            if line:
                text(canvas, y, line, AR_REG if ar else F_REG, size, ON_NAVY)
        footer(canvas, doc)
        canvas.restoreState()

    def later(canvas, doc):
        canvas.saveState()
        ar, h = _is_ar(), PAGE_H
        lw = draw_logo(canvas, "logo-mark.svg", 5.5 * mm, h - 15 * mm)
        label = _T("Oblique Tax Intelligence") + " · " + _T(title)
        canvas.setFont(AR_BOLD if ar else F_SEMI, 8); canvas.setFillColor(INK)
        if ar:
            canvas.drawRightString(PAGE_W - MARGIN - lw - 4 * mm, h - 13 * mm, _shape(label))
            canvas.setFont(AR_REG, 7.5); canvas.setFillColor(MUTED)
            canvas.drawString(MARGIN, h - 13 * mm, _shape(running))
        else:
            canvas.drawString(MARGIN + lw + 4 * mm, h - 13 * mm, label)
            canvas.setFont(F_REG, 7.5); canvas.setFillColor(MUTED)
            canvas.drawRightString(PAGE_W - MARGIN, h - 13 * mm, running)
        canvas.setStrokeColor(LINE); canvas.setLineWidth(0.5)
        canvas.line(MARGIN, h - 18 * mm, PAGE_W - MARGIN, h - 18 * mm)
        footer(canvas, doc)
        canvas.restoreState()

    return first, later


_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def long_date(iso: str, lang: str = "en") -> str:
    """2027-09-30 -> 30 September 2027 (or the Arabic month name)."""
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {(_MONTHS_AR if lang == 'ar' else _MONTHS)[m - 1]} {y}"


def _H(text: str, key: str = "h2") -> Paragraph:
    return _ar_para([_seg(_T(text))], key, 171, pad=0) if _is_ar() else Paragraph(_esc(text), S[key])


def _B(text: str, key: str = "body") -> Paragraph:
    return _ar_para([_seg(text)], key, 171, pad=0) if _is_ar() else Paragraph(_esc(text), S[key])


# Field name -> the label used on the form, so the Arabic "inputs as entered" table reads like the page.
FIELD_LABELS = {
    "accounting_profit": "Accounting profit before tax", "revenue": "Revenue for the period", "period_end": "Tax period end",
    "non_deductible_expenses": "Non-deductible expenses", "entertainment_expenses": "Entertainment costs", "exempt_income": "Exempt income",
    "unrealised_gains_capital": "Unrealised gains", "elect_realisation_basis": "Realisation basis elected for unrealised gains and losses", "other_adjustments": "Other net adjustment (+ add back / − deduct)",
    "brought_forward_losses": "Brought-forward tax losses", "foreign_tax_credit": "Foreign tax credit", "net_interest_expense": "Net interest expense",
    "tax_ebitda": "EBITDA", "elect_small_business_relief": "Elect Small Business Relief (revenue ≤ AED 3m, periods ending by 31 Dec 2029)",
    "prior_periods_within_threshold": "Was revenue AED 3m or less in every previous tax period?", "is_free_zone_person": "Free Zone Person",
    "elect_qfzp": "Meets Qualifying Free Zone Person conditions", "qualifying_income": "Qualifying income", "non_qualifying_revenue": "Non-qualifying revenue", "de_minimis_excluded_revenue": "Revenue left out of the de minimis test",
    "is_mne_constituent": "Part of a multinational group", "mne_group_revenue_at_least_aed_3_15bn": "Was the group's consolidated revenue AED 3.15 billion or more in the previous financial year?", "mne_group_revenue_eur": "Group consolidated revenue (EUR)",
    "scope_confirmed": "My facts fit this calculator.", "special_regime": "Any special regime, exemption or relief not covered above?",
    "jurisdiction": "Jurisdiction", "mode": "Mode", "amount": "Amount", "rate_type": "Supply type", "standard_rated_sales": "Standard-rated sales",
    "zero_rated_sales": "Zero-rated sales", "exempt_sales": "Exempt sales", "standard_rated_purchases": "Standard-rated purchases",
    "reverse_charge_imports": "Reverse-charge imports", "blocked_input_vat": "Blocked input VAT", "annual_taxable_supplies": "Annual taxable supplies",
    "year_basis": "Financial year basis", "saudi_gcc_ownership_pct": "Saudi / GCC ownership %", "share_capital": "Share capital",
    "retained_earnings_opening": "Opening retained earnings", "reserves_and_provisions": "Reserves and provisions", "long_term_liabilities": "Long-term liabilities",
    "book_net_profit": "Book net profit for the year", "exempt_or_deductible_income": "Less: exempt / deductible income", "net_fixed_assets": "Net fixed assets",
    "long_term_investments": "Long-term investments", "capital_work_in_progress": "Capital work in progress", "intangible_assets": "Intangible assets",
    "other_deductible_assets": "Other deductible assets", "brought_forward_tax_losses": "Brought-forward tax losses", "equity_year_end": "Equity and equivalents at year end",
    "total_assets": "Total assets at year end", "current_liabilities": "Current liabilities", "total_current_assets": "Total current assets",
    "deducted_current_assets": "Deductible current assets", "total_non_current_assets": "Total non-current assets", "payments": "Payments to non-residents (SAR)",
    "year_end": "Financial year end", "payment_date": "Payment date",
    "country": "Country", "gross_income": "Annual gross employment income", "us_person": "US citizen or green-card holder",
    "state_tax_rate_pct": "State income tax rate %", "cpf_member": "Citizen or permanent resident making CPF contributions",
    "childless": "Childless care-insurance surcharge applies",
}
VALUE_LABELS = {"True": "Yes", "unknown": "Not sure", "yes": "Yes", "no": "No", "gregorian": "Gregorian", "hijri": "Hijri", "add_vat": "Add VAT to a net amount",
                "extract_vat": "Extract VAT from a gross amount", "return": "Prepare a period return", "standard": "Standard-rated", "zero": "Zero-rated", "exempt": "Exempt",
                "AE": "United Arab Emirates", "SA": "Saudi Arabia"}


# Personal-tax options that only apply to one country are left out of the table for every other country.
_COUNTRY_ONLY = {"us_person": "US", "state_tax_rate_pct": "US", "cpf_member": "SG", "childless": "DE"}
_HIDDEN_INPUTS = {"foreign_resident_after_move"}
_DATE_KEYS = {"period_end", "year_end", "payment_date"}
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _input_rows(inputs: dict[str, Any]) -> list[tuple[str, str]]:
    """The figures as entered, labelled as on the form: thousands separators, long dates, Yes / No / Not sure."""
    lang = "ar" if _is_ar() else "en"
    country = str((inputs or {}).get("country", ""))
    rows = []
    for k, v in (inputs or {}).items():
        if v in (None, "", 0, False, [], {}) or v == "0" or k in _HIDDEN_INPUTS:
            continue
        if country and _COUNTRY_ONLY.get(k, country) != country:
            continue
        if k == "payments" and isinstance(v, list):
            cats = ksa_wht.categories()
            for pay in v:
                label = _T(cats.get(pay.get("category"), {}).get("label", pay.get("category")))
                extra = (" · " + _T("Treaty rate %") + f" {float(pay['treaty_rate']) * 100:g}" if pay.get("treaty_rate") not in (None, "") else "") + (" · " + _T("Payer bears the tax (gross-up)") if pay.get("grossed_up") else "")
                rows.append((label, f"{float(pay.get('amount', 0)):,.2f}" + extra))
            continue
        label = _T(FIELD_LABELS.get(k, k.replace("_", " ").capitalize()))
        if v is True:
            val = _T(VALUE_LABELS["True"])
        elif k in _DATE_KEYS and _ISO_DATE.fullmatch(str(v)):
            val = long_date(str(v), lang)
        elif k == "country":
            val = personal_tax.rules().get("countries", {}).get(str(v), {}).get("name", str(v))
        else:
            try:
                val = f"{float(v):,.2f}".rstrip("0").rstrip(".")
            except (TypeError, ValueError):
                val = _T(VALUE_LABELS.get(str(v), str(v)))
        rows.append((label, val))
    return rows


# ------------------------------------------------------- explanations ----------
# Short plain-language notes on how each tax works. Every figure here is also a rule parameter; a test compares the two.
EXPLAINER_NOTE = "A short summary. The rules applied to your figures, with their sources, are listed in this paper."
_VAT_COMMON = ["VAT is a tax on the supply of goods and services. Registered businesses charge it on their sales and pay it over to the tax authority.",
               "Each period you pay the VAT charged on your sales (output VAT) less the VAT you can recover on your purchases (input VAT)."]
EXPLAINERS: dict[str, tuple[str, list[str]]] = {
    "uae_corporate_tax": ("How this tax works", [
        "UAE Corporate Tax applies to business profits for financial years starting on or after 1 June 2023.",
        "The rate is 0% on taxable income up to AED 375,000 and 9% on the amount above that.",
        "Taxable income starts from the accounting profit, then adjusts for items the law treats differently, such as non-deductible expenses, exempt income and losses brought forward.",
        "A resident business with revenue of AED 3 million or less may be able to elect Small Business Relief and be treated as having no taxable income for the period.",
        "A Qualifying Free Zone Person pays 0% on qualifying income and 9% on other taxable income.",
        "The return and the payment are due within 9 months of the end of the tax period."]),
    "vat_AE": ("How this tax works", [
        _VAT_COMMON[0],
        "The standard rate in the UAE is 5%. Some supplies are zero-rated and some are exempt.",
        "Registration is mandatory once taxable supplies and imports exceed AED 375,000 in the previous 12 months, or are expected to in the next 30 days. Voluntary registration is open above AED 187,500.",
        _VAT_COMMON[1],
        "The return and the payment are due by the 28th day after the end of the tax period."]),
    "vat_SA": ("How this tax works", [
        _VAT_COMMON[0],
        "The standard rate in Saudi Arabia is 15%. Some supplies are zero-rated and some are exempt.",
        "Registration is mandatory above SAR 375,000 of annual taxable supplies, and voluntary above SAR 187,500.",
        _VAT_COMMON[1],
        "The return and the payment are due by the last day of the month after the end of the tax period."]),
    "ksa_zakat_income_tax": ("How these taxes work", [
        "A Saudi company pays zakat on the share owned by Saudi and GCC nationals, and income tax on the share owned by other shareholders.",
        "Zakat is 2.5% of the zakat base for a Hijri year. For a Gregorian financial year the rate is prorated by days to 2.577683%.",
        "The zakat base is built from equity, provisions and certain liabilities, less the assets the regulations allow as deductions. The regulations also set a minimum and a maximum base.",
        "Income tax is 20% of the adjusted net profit attributable to the non-Saudi share.",
        "The return and the payment are due within 120 days of the end of the year."]),
    "ksa_withholding_tax": ("How this tax works", [
        "Saudi Arabia taxes certain payments made from the Kingdom to non-residents. The Saudi payer withholds the tax and pays it to ZATCA.",
        "The rate depends on the type of payment: 5% on dividends, interest and rent, 15% on royalties and 20% on management fees, for example.",
        "A tax treaty between Saudi Arabia and the recipient's country can reduce the rate, provided the supporting documents are held.",
        "The tax is paid and the monthly form filed within the first 10 days of the month after the payment."]),
    "personal_income_tax": ("How this estimate works", [
        "The estimate applies the national income tax bands and the mandatory employee contributions for the country and tax year shown.",
        "It covers employment income only. Other income, allowances, reliefs and regional taxes can change the result. The assumptions are listed at the end of this paper.",
        "It is a planning figure, not a tax return."]),
    "move_to_uae": ("How this comparison works", [
        "The UAE does not charge personal income tax on employment income.",
        "Moving does not end home-country tax automatically. Your home country's rules decide when you stop being tax resident, and some income can stay taxable there.",
        "The comparison sets your tax and contributions today against the UAE position, after the extra living costs and one-off costs you entered."]),
    "gcc_compare": ("How to read this comparison", [
        "Each GCC country taxes business profits differently. Corporate income tax, zakat, withholding tax and VAT vary by country and by who owns the company.",
        "The table applies each country's headline rules to the same profit, revenue and ownership, so the countries can be compared on one basis.",
        "Scope, exemptions, substance, treaty access and foreign tax credits are not modelled and must be assessed before any structuring decision."]),
}


def _explainer(calculator: str, inputs: dict[str, Any]) -> list[Any]:
    key = calculator
    if calculator == "vat":
        key = "vat_SA" if str((inputs or {}).get("jurisdiction", "AE")).upper() == "SA" else "vat_AE"
    if key not in EXPLAINERS:
        return []
    heading, points = EXPLAINERS[key]
    out: list[Any] = [_H(heading)]
    for pt in points:
        out.append(_ar_para([_seg("• " + _T(pt))], "cell", 171, pad=0) if _is_ar() else Paragraph("• " + _esc(pt), S["li"]))
    out += [Spacer(1, 2), _B(_T(EXPLAINER_NOTE), "small")]
    return out


# ------------------------------------------------------- about Oblique ----------
ABOUT = ["Oblique Consult advises businesses and individuals on tax in the UAE and Saudi Arabia: Corporate Tax, VAT, zakat and income tax, withholding tax, transfer pricing and relocation.",
         "The calculators are free. Our work starts where a calculator stops: applying the rules to your facts and giving you a reviewed, written position."]


def _team() -> dict[str, Any]:
    try:
        import json
        return json.loads(TEAM_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _about(calculator: str, res: dict[str, Any]) -> tuple[list[Any], Table]:
    """Who Oblique Consult is, the track record and the services that fit this result; then the call box, returned
    separately so the caller can keep it on the same page as the closing note."""
    ar, team = _is_ar(), _team()
    out: list[Any] = [_H("About Oblique Consult"), _B(_T(ABOUT[0])), Spacer(1, 3), _B(_T(ABOUT[1])), Spacer(1, 6)]
    proof = [x for x in (team.get("proof") or []) if x.get("figure")]
    if proof:
        w = 171 / len(proof)
        if ar:
            cells = [[_ar_para([_seg(_T(x["figure"]))], "proof", w, pad=18), _ar_para([_seg(_T(x.get("label", "")))], "small", w, pad=18)] for x in proof]
        else:
            cells = [[Paragraph(_esc(x["figure"]), S["proof"]), Paragraph(_esc(x.get("label", "")), S["small"])] for x in proof]
        t = Table([_rtl(cells)], colWidths=[w * mm] * len(proof))
        t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.5, LINE), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0 if not ar else 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9 if not ar else 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        out += [t, Spacer(1, 5)]
    who = team.get("reviewer") or {}
    if who.get("name"):
        if ar:
            out.append(_ar_para([_seg(f"{who['name']}، {_T(who.get('role', ''))}. {_T(who.get('credential', ''))}")], "small", 171, pad=0))
        else:
            out.append(Paragraph(f"<b>{_esc(who['name'])}</b>, {_esc(who.get('role', ''))}. {_esc(who.get('credential', ''))}", S["small"]))
    recs = services.recommend(calculator, [f.get("code", "") for f in (res.get("flags") or []) if isinstance(f, dict)])
    if recs:
        out.append(_H("How we can help with this result"))
        if ar:
            rows = [_rtl([_ar_para([_seg(_T(r["title"]), True)], "cellb", 62), _ar_para([_seg(_T(r["for"]))], "cell", 109)]) for r in recs]
        else:
            rows = [[Paragraph(_esc(r["title"]), S["cellb"]), Paragraph(_esc(r["for"]), S["cell"])] for r in recs]
        t = Table(rows, colWidths=_rtl([62 * mm, 109 * mm]))
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        out.append(t)
    # The call box.
    links = (f'<a href="{BOOKING_URL}" color="#adebf2">{BOOKING_URL.replace("https://", "")}</a><br/>'
             f'<a href="mailto:{CONTACT_EMAIL}" color="#ffffff">{CONTACT_EMAIL}</a><br/>{CONTACT_PHONE}<br/>'
             f'<a href="https://{CONTACT_SITE}" color="#ffffff">{CONTACT_SITE}</a>')
    if ar:
        left = [_ar_para([_seg(_T("Book a free 30-minute call"))], "cta_h", 100, pad=28), Spacer(1, 2), _ar_para([_seg(_T(services.START))], "cta", 100, pad=28)]
        right = Paragraph(links, AR_S["cta"])
    else:
        left = [Paragraph("Book a free 30-minute call", S["cta_h"]), Spacer(1, 2), Paragraph(_esc(services.START), S["cta"])]
        right = Paragraph(links, S["cta"])
    box = Table([_rtl([left, right])], colWidths=_rtl([100 * mm, 71 * mm]))
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                             ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                             ("LINEAFTER", (-1, 0), (-1, -1), 3, AQUA) if ar else ("LINEBEFORE", (0, 0), (0, -1), 3, AQUA)]))
    return out + [Spacer(1, 8)], box


# ------------------------------------------------------------- renderers -------
def _common_sections(calculator: str, res: dict[str, Any], headline: list[tuple[str, str]], story: list[Any]) -> None:
    cur, dec = res.get("currency", ""), res.get("currency_decimals", 2)
    if res.get("outcome") == "REVIEW_REQUIRED":
        if _is_ar():
            cell = _ar_para([_seg(_T("Review required before relying on this figure."), True)] + [_seg("• " + _T(r)) for r in res.get("review_reasons", [])], "cell", 171, pad=18)
        else:
            cell = Paragraph("<b>Review required before relying on this figure.</b><br/>" + "<br/>".join("• " + _esc(r) for r in res.get("review_reasons", [])), S["cell"])
        t = Table([[cell]], colWidths=[171 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), WARN_BG), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                               ("LINEAFTER", (-1, 0), (-1, -1), 3, WARN) if _is_ar() else ("LINEBEFORE", (0, 0), (0, -1), 3, WARN)]))
        story += [t, Spacer(1, 6)]
    story += _tiles(headline)
    story += _explainer(calculator, res.get("inputs") or {})
    dated = [d for d in res.get("deadlines", []) if d.get("due_date")]
    if dated:
        rows = [(_T(d["title"]), f"{long_date(d['due_date'], 'ar' if _is_ar() else 'en')} · {_T(d['rule'])}" + (f" · {_T(d['basis'])}" if d.get("basis") else "")) for d in dated]
        story += [_H("Filing deadline"), _kv_table(rows), _B(_T(dated[0].get("note", "")), "small"), Spacer(1, 4)]
    points = [f for f in res.get("flags") or [] if f.get("code") != "review_required"]
    if points:
        story += [_H("Points for review")] + _flags(points)
    story += [_H("Working paper"), _trace_table(res.get("trace", []), cur, dec)]
    inputs = _input_rows(res.get("inputs") or {})
    if inputs:
        story += [_H("Inputs as entered"), _kv_table(inputs)]
    story += [_H("Rules applied, review status and sources (in English)" if _is_ar() else "Rules applied, review status and sources")] + _rules(res.get("rules", []))
    if res.get("assumptions"):
        story += [_H("Assumptions"), _B(" ".join(_T(a) for a in res["assumptions"]), "small")]


def _headline_for(calc: str, o: dict[str, Any], cur: str, dec: int) -> list[tuple[str, str]]:
    if calc == "uae_corporate_tax":
        return [("Corporate Tax payable", _money(o.get("corporate_tax_payable"), cur, dec)), ("Taxable income", _money(o.get("taxable_income"), cur, dec)),
                ("Effective rate on accounting profit", _pct(o.get("effective_tax_rate_on_accounting_profit"))), ("Regime", {"standard": "Standard 0% / 9%", "small_business_relief": "Small Business Relief", "qfzp": "Qualifying Free Zone Person"}.get(str(o.get("regime", "")), str(o.get("regime", "")).replace("_", " "))),
                ("Post-tax profit", _money(o.get("post_tax_profit"), cur, dec)), ("Losses carried forward", _money(o.get("losses_carried_forward"), cur, dec))]
    if calc == "vat":
        if "net_vat_payable" in o:
            return [(("Net VAT payable" if o.get("position") == "payable" else "Net VAT refundable") if _is_ar() else "Net VAT " + o.get("position", ""), _money(abs(float(o["net_vat_payable"])), cur, dec)), ("Output VAT", _money(o.get("output_vat"), cur, dec)),
                    ("Recoverable input VAT", _money(o.get("recoverable_input_vat"), cur, dec)), ("Recovery ratio", _pct(o.get("recovery_ratio")))]
        return [("VAT", _money(o.get("vat"), cur, dec)), ("Net", _money(o.get("net"), cur, dec)), ("Gross", _money(o.get("gross"), cur, dec))]
    if calc == "ksa_zakat_income_tax":
        return [("Total zakat and tax", _money(o.get("total_due"), cur, dec)), ("Zakat base", _money(o.get("zakat_base"), cur, dec)), ("Zakat due", _money(o.get("zakat_due"), cur, dec)),
                ("Income tax due", _money(o.get("income_tax_due"), cur, dec)), ("Adjusted net profit", _money(o.get("adjusted_net_profit"), cur, dec)), ("Effective rate on book profit", _pct(o.get("effective_rate_on_book_profit")))]
    if calc == "ksa_withholding_tax":
        return [("Total withholding tax", _money(o.get("total_wht"), cur, dec)), ("Total cost to payer", _money(o.get("total_cost_to_payer"), cur, dec))] + \
               [(f"{_T(l['label'])} @ {_pct(l['applied_rate'])}", _money(l["wht"], cur, dec)) for l in o.get("lines", [])][:4]
    if calc == "personal_income_tax":
        return [("Net take-home per year", _money(o.get("net_income"), cur, dec)), ("Income tax", _money(o.get("income_tax"), cur, dec)), ("Mandatory contributions", _money(o.get("total_contributions"), cur, dec)),
                ("Effective rate", _pct(o.get("effective_rate"))), ("Marginal income tax rate", _pct(o.get("marginal_income_tax_rate"))), ("Net per month", _money(o.get("monthly_net"), cur, dec))]
    return [(k.replace("_", " ").capitalize(), str(v)) for k, v in list(o.items())[:6] if not isinstance(v, (list, dict))]


def render_pdf(calculator: str, inputs: dict[str, Any], *, source_url: str = "", prepared_for: str | None = None, lang: str = "en",
               missed: list | None = None) -> tuple[bytes, dict[str, Any]]:
    """Recompute and render. Returns (pdf_bytes, result_dict).

    lang="ar" gives an Arabic, right-to-left paper for the calculators that have an Arabic page; anything else,
    or a missing font or shaping library, gives the English paper. `missed` collects untranslated strings (tests).
    """
    if calculator not in REGISTRY:
        raise ValueError(f"Unknown calculator '{calculator}'")
    use_ar = lang == "ar" and calculator in AR_CALCULATORS and arabic_available()
    tok, tok2 = _lang.set("ar" if use_ar else "en"), _missed.set(missed)
    try:
        return _render(calculator, inputs, source_url, prepared_for)
    finally:
        _lang.reset(tok); _missed.reset(tok2)


_JURISDICTIONS = {"AE": "United Arab Emirates", "SA": "Saudi Arabia"}


def _render(calculator: str, inputs: dict[str, Any], source_url: str, prepared_for: str | None) -> tuple[bytes, dict[str, Any]]:
    _, _, title = REGISTRY[calculator]
    res = compute(calculator, inputs)
    ar = _is_ar()
    if ar and calculator == "vat":
        title = "KSA VAT Calculator" if str(inputs.get("jurisdiction", "AE")).upper() == "SA" else "UAE VAT Calculator"
    now = datetime.now(timezone.utc)
    ruleset = res.get("ruleset_version") or res.get("origin", {}).get("tax_year", "")
    o = res.get("outputs", {}) if isinstance(res.get("outputs"), dict) else {}

    # First-page band: where the figures apply, then who the paper is for and when it was produced.
    if calculator == "move_to_uae":
        where = f"{res['origin']['name']} to the United Arab Emirates · {res['origin']['tax_year']}"
    elif calculator == "personal_income_tax":
        where = f"{o.get('country_name', '')} · {o.get('tax_year', '')}"
    else:
        place = _JURISDICTIONS.get(str(res.get("jurisdiction", "")), "")
        where = " · ".join(x for x in [_T(place) if place else "", (f"{_T('Ruleset')} {ruleset}" if ruleset else "")] if x)
    stamp = f"{long_date(now.strftime('%Y-%m-%d'), 'ar' if ar else 'en')}, {now.strftime('%H:%M')} UTC"
    whom = f"{_T('Prepared for')} {prepared_for}" if prepared_for else ""
    made = " · ".join(x for x in [whom, f"{_T('Generated')} {stamp}"] if x)
    running = whom or (f"{_T('Ruleset')} {ruleset}" if ruleset else "")

    buf = io.BytesIO()
    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=24 * mm, bottomMargin=18 * mm,
                          title=f"Oblique Tax Intelligence · {title}", author="Oblique Consult", subject="Working paper (desktop estimate)", lang="ar" if ar else "en")
    first, later = _page_chrome(title, [where, made], running)
    pad = dict(leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([
        PageTemplate(id="first", frames=[Frame(MARGIN, 18 * mm, WIDTH, PAGE_H - 18 * mm - BAND_H - 8 * mm, id="f1", **pad)], onPage=first, autoNextPageTemplate="later"),
        PageTemplate(id="later", frames=[Frame(MARGIN, 18 * mm, WIDTH, PAGE_H - 18 * mm - 24 * mm, id="f2", **pad)], onPage=later)])
    story: list[Any] = []

    if calculator == "move_to_uae":
        og, u, c = res["origin"], res["uae"], res["comparison"]
        gain = float(c["annual_net_gain_aed"])
        story += _tiles([("Estimated annual net gain from moving" if gain >= 0 else "Estimated annual net cost of moving", _money(abs(gain), "AED")),
                         ("Tax saved per year", _money(c["annual_tax_saved_aed"], "AED")), ("First year after one-off costs", _money(c["first_year_gain_aed"], "AED")),
                         (f"{c['years']}-year total (undiscounted)", _money(c["horizon_gain_aed"], "AED")), ("Payback on one-off costs", f"{c['payback_months']} months" if c["payback_months"] is not None else "—"),
                         ("FX used (AED per " + og["currency"] + ")", f"{c['fx_aed_per_unit']} ({'your rate' if c['fx_overridden'] else 'indicative ' + c['fx_as_of']})")])
        story += _explainer(calculator, inputs) + [Spacer(1, 6)]
        side = [[Paragraph(f"<b>{_esc(og['name'])} today</b>", S["cellb"]), Paragraph("<b>United Arab Emirates</b>", S["cellb"])],
                [Paragraph(f"Gross income {_money(og['gross_local'], og['currency'])}<br/>Income tax + contributions − {_money(og['tax_local'], og['currency'])}<br/>Effective rate {_pct(og['effective_rate'])} · marginal {_pct(og['marginal_income_tax_rate'])}<br/><b>Net per year {_money(og['net_local'], og['currency'])}</b> ({_money(og['net_aed'], 'AED')})<br/>Net per month {_money(og['monthly_net_local'], og['currency'])}", S["cell"]),
                 Paragraph(f"Gross package {_money(u['gross_aed'], 'AED')}<br/>{'Residual US tax after FEIE' if u.get('residual_us') else 'Personal income tax'} − {_money(u['tax_aed'], 'AED')}<br/>Extra annual living costs − {_money(u['additional_costs_aed'], 'AED')}<br/><b>Net per year {_money(u['net_aed'], 'AED')}</b><br/>Net per month {_money(u['monthly_net_aed'], 'AED')}<br/><font size='7' color='#6b7a90'>{_esc(' '.join(u['notes']))}</font>", S["cell"])]]
        t = Table(side, colWidths=[85.5 * mm, 85.5 * mm])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.25, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), SUB_BG), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [t, Paragraph("What to settle before the saving is real", S["h2"])] + _flags(res["flags"])
        story += [Paragraph(f"Working paper: {_esc(og['name'])} tax computation", S["h2"]), _trace_table(og["result"]["trace"], og["currency"], 2)]
        if u.get("residual_us"):
            story += [Paragraph("Working paper: residual US tax after moving", S["h2"]), _trace_table(u["residual_us"]["trace"], "USD", 2)]
        story += [Paragraph("Rules applied, review status and sources", S["h2"])] + _rules(res["rules"])
        story += [Paragraph("Assumptions", S["h2"]), Paragraph(" ".join(_esc(a) for a in res["assumptions"]), S["small"])]
    elif calculator == "gcc_compare":
        sc = res["scenario"]
        story.append(Paragraph(f"Scenario: profit {_money(sc['taxable_profit'], res['currency'])}, revenue {_money(sc['revenue'], res['currency'])}, non-GCC ownership {sc['foreign_ownership_pct']}%", S["body"]))
        data = [[Paragraph(h, S["cellb"]) for h in ["Jurisdiction", "CIT / income tax", "Zakat", "WHT", "DMTT top-up", "Total", "Effective", "VAT"]]]
        for r in res["rows"]:
            data.append([Paragraph(_esc(r["name"]), S["cell"]), Paragraph(_money(r["corporate_tax"]), S["num"]), Paragraph(_money(r["zakat"]), S["num"]), Paragraph(_money(r["withholding_tax"]), S["num"]),
                         Paragraph(_money(r["dmtt_top_up"]) if r["dmtt_in_scope"] else "n/a", S["num"]), Paragraph(_money(r["total_direct_tax"]), S["numb"]), Paragraph(_pct(r["effective_rate_on_profit"]), S["num"]),
                         Paragraph(f"{r['vat_rate']*100:.0f}%" if r["vat_implemented"] else "None", S["cell"])])
        t = Table(data, colWidths=[34 * mm, 22 * mm, 20 * mm, 20 * mm, 21 * mm, 22 * mm, 19 * mm, 13 * mm], repeatRows=1)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.6, NAVY), ("LINEBELOW", (0, 1), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), SUB_BG),
                               ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
        story += [Spacer(1, 6), t, Spacer(1, 6), Paragraph(_esc(res["caveat"]), S["small"])]
        story += _explainer(calculator, inputs)
        for r in res["rows"]:
            story += [Paragraph(_esc(r["name"]) + f" · {_esc(r['cit_scope'])}", S["h2"]), _trace_table(r["trace"], "", 2)]
    elif calculator == "tax_exposure_diagnostic":
        prof = {"business": "A business", "gcc": "A business trading across the GCC", "personal": "An individual"}.get(res["profile"], res["profile"])
        ans = {"yes": "Yes", "no": "No", "unknown": "Not sure"}
        if ar:
            story += [_B(f"{_T(prof)} · {_T(res['priority'])} · " + _T("{} open items from your answers.").replace("{}", str(res["open_items"]))), Spacer(1, 6)]
            for i, a in enumerate(res["actions"], start=1):
                story += [KeepTogether([_ar_para([_seg(f"{i}. {_T(a['label'])} ({_T(ans.get(a['answer'], a['answer']))})", True)], "cellb", 171, pad=0), _ar_para([_seg(_T(a["action"]))], "cell", 171, pad=0),
                                        _ar_para([_seg(_T(a["advisory_hook"]))], "small", 171, pad=0), Spacer(1, 5)])]
            story += [_B(_T(res["methodology"]) + " " + " ".join(_T(x) for x in res["warnings"]), "small")]
        else:
            story += _tiles([("Priority", str(res["priority"])), ("Open items from your answers", str(res["open_items"])), ("Profile", prof)], note="") + [Spacer(1, 4)]
            for i, a in enumerate(res["actions"], start=1):
                story += [KeepTogether([Paragraph(f"{i}. {_esc(a['label'])} <font size='7' color='#6b7a90'>({_esc(ans.get(a['answer'], a['answer']))})</font>", S["cellb"]), Paragraph(_esc(a["action"]), S["cell"]), Paragraph(_esc(a["advisory_hook"]), S["small"]), Spacer(1, 5)])]
            story += [Paragraph(_esc(res["methodology"] + " " + " ".join(res["warnings"])), S["small"])]
    else:
        cur, dec = res.get("currency", ""), res.get("currency_decimals", 2)
        _common_sections(calculator, res, _headline_for(calculator, o, cur, dec), story)

    # Closing pages: who we are and how to start, then the standing disclaimer. Each block stays on one page.
    about, call_box = _about(calculator, res)
    story += [Spacer(1, 6)] + about
    closing: list[Any] = [call_box, Spacer(1, 10), _H("Desktop calculator"), _B(_T(DISCLAIMER), "small")]
    if source_url:
        closing += [_B(_T("Reproduce this calculation:"), "small"), Paragraph(_esc(source_url), AR_S["small"] if ar else S["small"])]
    story.append(KeepTogether(closing))
    doc.build(story)
    return buf.getvalue(), res
