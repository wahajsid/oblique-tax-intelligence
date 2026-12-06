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
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

from app import i18n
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
    "h1": ParagraphStyle("h1", parent=_ss["Title"], fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=INK, alignment=0, spaceAfter=2),
    "h2": ParagraphStyle("h2", parent=_ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=INK, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", parent=_ss["BodyText"], fontName="Helvetica", fontSize=9, leading=12, textColor=INK),
    "small": ParagraphStyle("small", parent=_ss["BodyText"], fontName="Helvetica", fontSize=7.5, leading=10, textColor=MUTED),
    "cell": ParagraphStyle("cell", parent=_ss["BodyText"], fontName="Helvetica", fontSize=8.5, leading=11, textColor=INK),
    "cellb": ParagraphStyle("cellb", parent=_ss["BodyText"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=INK),
    "cellm": ParagraphStyle("cellm", parent=_ss["BodyText"], fontName="Helvetica", fontSize=7, leading=9, textColor=MUTED),
    "num": ParagraphStyle("num", parent=_ss["BodyText"], fontName="Helvetica", fontSize=8.5, leading=11, textColor=INK, alignment=TA_RIGHT),
    "numb": ParagraphStyle("numb", parent=_ss["BodyText"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=INK, alignment=TA_RIGHT),
    "eyebrow": ParagraphStyle("eyebrow", parent=_ss["BodyText"], fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=ACCENT),
    "big": ParagraphStyle("big", parent=_ss["BodyText"], fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=INK),
    "k": ParagraphStyle("k", parent=_ss["BodyText"], fontName="Helvetica", fontSize=7, leading=9, textColor=MUTED),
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


def _logo():
    try:
        from svglib.svglib import svg2rlg
        d = svg2rlg(str(STATIC / "logo-mark.svg"))
        scale = (8 * mm) / d.height
        d.width, d.height = d.width * scale, d.height * scale
        d.scale(scale, scale)
        return d
    except Exception:  # pragma: no cover - fallback if svglib missing
        return Paragraph("<b>ob/co</b>", S["h1"])


def _tiles(items: list[tuple[str, str]]) -> Table:
    if _is_ar():
        cells = [[_ar_para([_seg(_T(k))], "k", 57), _ar_para([_seg(_T(v))], "big", 57)] for k, v in items]
    else:
        cells = [[Paragraph(_esc(k), S["k"]), Paragraph(_esc(v), S["big"])] for k, v in items]
    rows, row = [], []
    for c in cells:
        row.append([c[0], c[1]])
        if len(row) == 3:
            rows.append(_rtl(row)); row = []
    if row:
        row += [""] * (3 - len(row)); rows.append(_rtl(row))
    t = Table(rows, colWidths=[57 * mm] * 3)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SUB_BG), ("BOX", (0, 0), (-1, -1), 0.25, LINE),
                           ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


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


def _header_footer(title: str, meta: str):
    def draw(canvas, doc):
        canvas.saveState()
        w, h = A4
        logo = _logo()
        ar = _is_ar()
        try:
            from reportlab.graphics import renderPDF
            renderPDF.draw(logo, canvas, (w - 18 * mm - getattr(logo, "width", 21 * mm)) if ar else 18 * mm, h - 16 * mm)
        except Exception:
            pass
        if ar:
            canvas.setFont(AR_BOLD, 8.5); canvas.setFillColor(INK)
            canvas.drawRightString(w - 45 * mm, h - 11 * mm, _shape(_T("Tax Intelligence · Working paper")))
            canvas.setFont(AR_REG, 7.5); canvas.setFillColor(MUTED)
            canvas.drawRightString(w - 45 * mm, h - 15.5 * mm, _shape(meta))
        else:
            canvas.setFont("Helvetica-Bold", 8); canvas.setFillColor(INK)
            canvas.drawString(45 * mm, h - 11 * mm, "Tax Intelligence · Working paper")
            canvas.setFont("Helvetica", 7.5); canvas.setFillColor(MUTED)
            canvas.drawString(45 * mm, h - 15 * mm, meta)
        # Oblique motif: thin rules at 11 degrees in the top-right corner, matching the website hero.
        if doc.page == 1:
            import math
            dx = math.tan(math.radians(11)) * 24 * mm
            canvas.setStrokeColor(LINE); canvas.setLineWidth(0.4)
            for i in range(7):
                x = (14 * mm + i * 7 * mm) if ar else (w - 10 * mm - i * 7 * mm)
                canvas.line(x, h, x - dx, h - 24 * mm)
            canvas.setLineWidth(1)
        canvas.setStrokeColor(LINE); canvas.line(18 * mm, h - 19 * mm, w - 18 * mm, h - 19 * mm)
        if ar:
            canvas.setFont(AR_REG, 7); canvas.setFillColor(MUTED)
            canvas.drawRightString(w - 18 * mm, 10 * mm, _shape(_T("Desktop estimate, not tax advice. For precise figures for your circumstances, contact Oblique Consult") + " · obliqueconsult.com"))
            canvas.drawString(18 * mm, 10 * mm, _shape(_T("Page") + f" {doc.page}"))
        else:
            canvas.setFont("Helvetica", 7); canvas.setFillColor(MUTED)
            canvas.drawString(18 * mm, 10 * mm, "Desktop estimate, not tax advice. For precise figures for your circumstances, contact Oblique Consult · obliqueconsult.com")
            canvas.drawRightString(w - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()
    return draw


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
    "unrealised_gains_capital": "Unrealised capital gains", "other_adjustments": "Other net adjustment (+ add back / − deduct)",
    "brought_forward_losses": "Brought-forward tax losses", "foreign_tax_credit": "Foreign tax credit", "net_interest_expense": "Net interest expense",
    "tax_ebitda": "Tax-EBITDA", "elect_small_business_relief": "Elect Small Business Relief (revenue ≤ AED 3m, periods ending by 31 Dec 2029)",
    "prior_periods_within_threshold": "Was revenue AED 3m or less in every previous tax period?", "is_free_zone_person": "Free Zone Person",
    "elect_qfzp": "Meets Qualifying Free Zone Person conditions", "qualifying_income": "Qualifying income", "non_qualifying_revenue": "Non-qualifying revenue",
    "is_mne_constituent": "Part of a multinational group", "mne_group_revenue_eur": "Group consolidated revenue (EUR)",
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
}
VALUE_LABELS = {"True": "Yes", "unknown": "Not sure", "yes": "Yes", "no": "No", "gregorian": "Gregorian", "hijri": "Hijri", "add_vat": "Add VAT to a net amount",
                "extract_vat": "Extract VAT from a gross amount", "return": "Prepare a period return", "standard": "Standard-rated", "zero": "Zero-rated", "exempt": "Exempt",
                "AE": "United Arab Emirates", "SA": "Saudi Arabia"}


def _input_rows(inputs: dict[str, Any]) -> list[tuple[str, str]]:
    rows = []
    for k, v in (inputs or {}).items():
        if v in (None, "", 0, False, [], {}) or v == "0":
            continue
        if not _is_ar():
            rows.append((k.replace("_", " ").capitalize(), str(v)))
        elif k == "payments" and isinstance(v, list):
            cats = ksa_wht.categories()
            for pay in v:
                label = _T(cats.get(pay.get("category"), {}).get("label", pay.get("category")))
                extra = (" · " + _T("Treaty rate %") + f" {float(pay['treaty_rate']) * 100:g}" if pay.get("treaty_rate") not in (None, "") else "") + (" · " + _T("Payer bears the tax (gross-up)") if pay.get("grossed_up") else "")
                rows.append((label, f"{float(pay.get('amount', 0)):,.2f}" + extra))
        else:
            val = str(v)
            try:
                if not isinstance(v, bool) and k not in ("period_end", "year_end", "payment_date"):
                    val = f"{float(v):,.2f}".rstrip("0").rstrip(".")
            except (TypeError, ValueError):
                val = _T(VALUE_LABELS.get(str(v), str(v)))
            rows.append((_T(FIELD_LABELS.get(k, k.replace("_", " ").capitalize())), _T(VALUE_LABELS["True"]) if v is True else val))
    return rows


# ------------------------------------------------------------- renderers -------
def _common_sections(res: dict[str, Any], headline: list[tuple[str, str]], story: list[Any]) -> None:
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
    story += [_tiles(headline), Spacer(1, 8)]
    dated = [d for d in res.get("deadlines", []) if d.get("due_date")]
    if dated:
        rows = [(_T(d["title"]), f"{long_date(d['due_date'], 'ar' if _is_ar() else 'en')} · {_T(d['rule'])}" + (f" · {_T(d['basis'])}" if d.get("basis") else "")) for d in dated]
        story += [_H("Filing deadline"), _kv_table(rows), _B(_T(dated[0].get("note", "")), "small"), Spacer(1, 4)]
    if res.get("flags"):
        story += [_H("Points for review")] + _flags([f for f in res["flags"] if f.get("code") != "review_required"])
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
                ("Effective rate on accounting profit", _pct(o.get("effective_tax_rate_on_accounting_profit"))), ("Regime", {"standard": "Standard 0% / 9%", "small_business_relief": "Small Business Relief", "qfzp": "Qualifying Free Zone Person"}.get(str(o.get("regime", "")), str(o.get("regime", "")).replace("_", " ")) if _is_ar() else str(o.get("regime", "")).replace("_", " ")),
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


def _render(calculator: str, inputs: dict[str, Any], source_url: str, prepared_for: str | None) -> tuple[bytes, dict[str, Any]]:
    _, _, title = REGISTRY[calculator]
    res = compute(calculator, inputs)
    ar = _is_ar()
    if ar and calculator == "vat":
        title = "KSA VAT Calculator" if str(inputs.get("jurisdiction", "AE")).upper() == "SA" else "UAE VAT Calculator"
    now = datetime.now(timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    ruleset = res.get("ruleset_version") or res.get("origin", {}).get("tax_year", "")
    if ar:
        meta = f"{_T('Generated')} {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC" + (f" · {_T('Ruleset')} {ruleset}" if ruleset else "") + (f" · {_T('Prepared for')} {prepared_for}" if prepared_for else "")
    else:
        meta = f"Generated {now} · Ruleset {ruleset} · Deterministic rules engine" + (f" · Prepared for {prepared_for}" if prepared_for else "")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm, bottomMargin=18 * mm,
                            title=f"Oblique Tax Intelligence · {title}", author="Oblique Consult", subject="Working paper (desktop estimate)", lang="ar" if ar else "en")
    story: list[Any] = [_H("Oblique Tax Intelligence" if ar else "OBLIQUE TAX INTELLIGENCE", "eyebrow"), _H(title, "h1")]

    if calculator == "move_to_uae":
        o, u, c = res["origin"], res["uae"], res["comparison"]
        story.append(Paragraph(f"{_esc(o['name'])} to the United Arab Emirates · {_esc(o['tax_year'])}", S["body"]))
        gain = float(c["annual_net_gain_aed"])
        story += [Spacer(1, 6), _tiles([("Estimated annual net gain from moving" if gain >= 0 else "Estimated annual net cost of moving", _money(abs(gain), "AED")),
                                        ("Tax saved per year", _money(c["annual_tax_saved_aed"], "AED")), ("First year after one-off costs", _money(c["first_year_gain_aed"], "AED")),
                                        (f"{c['years']}-year total (undiscounted)", _money(c["horizon_gain_aed"], "AED")), ("Payback on one-off costs", f"{c['payback_months']} months" if c["payback_months"] is not None else "—"),
                                        ("FX used (AED per " + o["currency"] + ")", f"{c['fx_aed_per_unit']} ({'your rate' if c['fx_overridden'] else 'indicative ' + c['fx_as_of']})")]), Spacer(1, 8)]
        side = [[Paragraph(f"<b>{_esc(o['name'])} today</b>", S["cellb"]), Paragraph("<b>United Arab Emirates</b>", S["cellb"])],
                [Paragraph(f"Gross income {_money(o['gross_local'], o['currency'])}<br/>Income tax + contributions − {_money(o['tax_local'], o['currency'])}<br/>Effective rate {_pct(o['effective_rate'])} · marginal {_pct(o['marginal_income_tax_rate'])}<br/><b>Net per year {_money(o['net_local'], o['currency'])}</b> ({_money(o['net_aed'], 'AED')})<br/>Net per month {_money(o['monthly_net_local'], o['currency'])}", S["cell"]),
                 Paragraph(f"Gross package {_money(u['gross_aed'], 'AED')}<br/>{'Residual US tax after FEIE' if u.get('residual_us') else 'Personal income tax'} − {_money(u['tax_aed'], 'AED')}<br/>Extra annual living costs − {_money(u['additional_costs_aed'], 'AED')}<br/><b>Net per year {_money(u['net_aed'], 'AED')}</b><br/>Net per month {_money(u['monthly_net_aed'], 'AED')}<br/><font size='7' color='#6b7a90'>{_esc(' '.join(u['notes']))}</font>", S["cell"])]]
        t = Table(side, colWidths=[85.5 * mm, 85.5 * mm])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.25, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), SUB_BG), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [t, Paragraph("What to settle before the saving is real", S["h2"])] + _flags(res["flags"])
        story += [Paragraph(f"Working paper: {_esc(o['name'])} tax computation", S["h2"]), _trace_table(o["result"]["trace"], o["currency"], 2)]
        if u.get("residual_us"):
            story += [Paragraph("Working paper: residual US tax after moving", S["h2"]), _trace_table(u["residual_us"]["trace"], "USD", 2)]
        story += [Paragraph("Rules applied, review status and sources", S["h2"])] + _rules(res["rules"])
        story += [Paragraph("Assumptions", S["h2"]), Paragraph(" ".join(_esc(a) for a in res["assumptions"]), S["small"])]
    elif calculator == "gcc_compare":
        s = res["scenario"]
        story.append(Paragraph(f"Scenario: profit {_money(s['taxable_profit'], res['currency'])}, revenue {_money(s['revenue'], res['currency'])}, non-GCC ownership {s['foreign_ownership_pct']}%", S["body"]))
        data = [[Paragraph(h, S["cellb"]) for h in ["Jurisdiction", "CIT / income tax", "Zakat", "WHT", "DMTT top-up", "Total", "Effective", "VAT"]]]
        for r in res["rows"]:
            data.append([Paragraph(_esc(r["name"]), S["cell"]), Paragraph(_money(r["corporate_tax"]), S["num"]), Paragraph(_money(r["zakat"]), S["num"]), Paragraph(_money(r["withholding_tax"]), S["num"]),
                         Paragraph(_money(r["dmtt_top_up"]) if r["dmtt_in_scope"] else "n/a", S["num"]), Paragraph(_money(r["total_direct_tax"]), S["numb"]), Paragraph(_pct(r["effective_rate_on_profit"]), S["num"]),
                         Paragraph(f"{r['vat_rate']*100:.0f}%" if r["vat_implemented"] else "None", S["cell"])])
        t = Table(data, colWidths=[36 * mm, 22 * mm, 20 * mm, 20 * mm, 22 * mm, 22 * mm, 16 * mm, 13 * mm], repeatRows=1)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.6, INK), ("LINEBELOW", (0, 1), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [Spacer(1, 6), t, Spacer(1, 6), Paragraph(_esc(res["caveat"]), S["small"])]
        for r in res["rows"]:
            story += [Paragraph(_esc(r["name"]) + f" · {_esc(r['cit_scope'])}", S["h2"]), _trace_table(r["trace"], "", 2)]
    elif calculator == "tax_exposure_diagnostic":
        if ar:
            prof = {"business": "A business", "gcc": "A business trading across the GCC", "personal": "An individual"}.get(res["profile"], res["profile"])
            story += [_B(f"{_T(prof)} · {_T(res['priority'])} · " + _T("{} open items from your answers.").replace("{}", str(res["open_items"]))), Spacer(1, 6)]
            ans = {"yes": "Yes", "no": "No", "unknown": "Not sure"}
            for i, a in enumerate(res["actions"], start=1):
                story += [KeepTogether([_ar_para([_seg(f"{i}. {_T(a['label'])} ({_T(ans.get(a['answer'], a['answer']))})", True)], "cellb", 171, pad=0), _ar_para([_seg(_T(a["action"]))], "cell", 171, pad=0),
                                        _ar_para([_seg(_T(a["advisory_hook"]))], "small", 171, pad=0), Spacer(1, 5)])]
            story += [_B(_T(res["methodology"]) + " " + " ".join(_T(x) for x in res["warnings"]), "small")]
        else:
            story += [Paragraph(f"Profile: {res['profile']} · Priority: <b>{_esc(res['priority'])}</b> · {res['open_items']} open items", S["body"]), Spacer(1, 6)]
            for i, a in enumerate(res["actions"], start=1):
                story += [KeepTogether([Paragraph(f"{i}. {_esc(a['label'])} <font size='7' color='#6b7a90'>({_esc(a['answer'])})</font>", S["cellb"]), Paragraph(_esc(a["action"]), S["cell"]), Paragraph(_esc(a["advisory_hook"]), S["small"]), Spacer(1, 4)])]
            story += [Paragraph(_esc(res["methodology"] + " " + " ".join(res["warnings"])), S["small"])]
    else:
        o = res.get("outputs", {})
        cur, dec = res.get("currency", ""), res.get("currency_decimals", 2)
        sub = f"{_esc(res.get('jurisdiction', ''))} · ruleset {_esc(ruleset)}"
        if ar:
            sub = f"{_T({'AE': 'United Arab Emirates', 'SA': 'Saudi Arabia'}.get(res.get('jurisdiction', ''), res.get('jurisdiction', '')))} · {_T('Ruleset')} {ruleset}"
        if calculator == "personal_income_tax":
            sub = f"{_esc(o.get('country_name'))} · {_esc(o.get('tax_year'))}"
        story += [_B(sub) if ar else Paragraph(sub, S["body"]), Spacer(1, 6)]
        _common_sections(res, _headline_for(calculator, o, cur, dec), story)

    if ar:
        story += [Spacer(1, 10), _H("Desktop calculator"), _B(_T(DISCLAIMER), "small"),
                  _B(_T("For a reviewed position based on your facts, contact Oblique Consult:"), "small"), Paragraph("obliqueconsult.com · info@obliqueconsult.com · +971 50 687 3135", AR_S["small"])]
        if source_url:
            story += [_B(_T("Reproduce this calculation:"), "small"), Paragraph(_esc(source_url), AR_S["small"])]
    else:
        story += [Spacer(1, 10), Paragraph("Desktop calculator", S["h2"]), Paragraph(_esc(DISCLAIMER), S["small"]),
                  Paragraph("For a reviewed position based on your facts, contact Oblique Consult: obliqueconsult.com · info@obliqueconsult.com · +971 50 687 3135", S["small"])]
        if source_url:
            story.append(Paragraph(f"Reproduce this calculation: {_esc(source_url)}", S["small"]))
    hf = _header_footer(title, meta)
    doc.build(story, onFirstPage=hf, onLaterPages=hf)
    return buf.getvalue(), res
