# -*- coding: utf-8 -*-
"""core/rapoarte_export.py — [17.5-K62, AC609] Excel și PDF ale unui raport din «Rapoarte» (`rapoarte_firma.calculeaza`), cu aceleași rânduri,
aceleași coloane vizibile și aceleași cifre ca ecranul: un singur calcul, trei forme. Antetul (firma, CUI, data generării) e cel al
rapoartelor existente (`documente_api.antet_raport`); PDF-ul e un tabel reportlab cu lățimi explicite (DS cap.7, ca balanța)."""
from decimal import Decimal
from io import BytesIO


def _coloane(rez):
    return [c for c in rez["coloane"] if c["vizibila"]]


def _perioada(rez):
    from core.pdf_util import data_ro
    return "%s – %s" % (data_ro(rez["de"]), data_ro(rez["pana"]))


def _valoare_text(c, v):
    from core.pdf_util import bani
    return str(int(Decimal(str(v)))) if c.get("numaratoare") else bani(v)


def xlsx(rez, nume_firma="", cui=""):
    """Foaia de calcul: titlul, firma și perioada, apoi antetul (gruparea + coloanele vizibile), rândurile și totalul; sumele ca numere."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = rez["titlu"][:31]
    ws.append(["%s — %s" % (rez["titlu"], _perioada(rez))])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["%s%s" % (nume_firma or "", (" · CUI " + cui) if cui else "")])
    if rez.get("filtru"):
        ws.append(["Filtrul aplicat: " + rez["filtru"]])
    if rez.get("nota"):
        ws.append([rez["nota"]])
    ws.append([])
    cols = _coloane(rez)
    ws.append([rez["grupare_eticheta"]] + [c["eticheta"] for c in cols])
    for cel in ws[ws.max_row]:
        cel.font = Font(bold=True)
    for r in rez["randuri"]:
        ws.append([r["grup"]] + [round(float(r["valori"][c["cheie"]]), 2) for c in cols])
        for cel, c in zip(ws[ws.max_row][1:], cols):
            cel.number_format = "0" if c.get("numaratoare") else "#,##0.00"
    ws.append(["Total"] + [round(float(rez["total"][c["cheie"]]), 2) for c in cols])
    for cel in ws[ws.max_row]:
        cel.font = Font(bold=True)
    ws.column_dimensions["A"].width = 34
    for i in range(len(cols)):
        ws.column_dimensions[chr(ord("B") + i)].width = 18
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def pdf(rez, nume_firma="", cui="", platitor_tva=None):
    """PDF-ul raportului: tabel cu antetul coloanelor vizibile, rândurile grupării și totalul, sumele în forma românească."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.enums import TA_RIGHT
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from core.documente_api import antet_raport
    from core.pdf_fonturi import font, init_fonturi
    init_fonturi()
    fr, fb = font("sans")
    cols = _coloane(rez)
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                            title="%s — %s%s" % (rez["titlu"], _perioada(rez), (" — " + nume_firma) if nume_firma else ""), author="iConta")
    st = getSampleStyleSheet()
    st_t = ParagraphStyle("t", parent=st["Normal"], fontName=fb, fontSize=13, leading=16)
    st_m = ParagraphStyle("m", parent=st["Normal"], fontName=fr, fontSize=9.5, textColor=colors.HexColor("#555555"))
    st_c = ParagraphStyle("c", parent=st["Normal"], fontName=fr, fontSize=9, leading=11)
    st_r = ParagraphStyle("r", parent=st_c, alignment=TA_RIGHT)
    st_h = ParagraphStyle("h", parent=st_c, fontName=fb, textColor=colors.white)
    st_hr = ParagraphStyle("hr", parent=st_h, alignment=TA_RIGHT)
    el = [Paragraph("%s — %s" % (rez["titlu"], _perioada(rez)), st_t), Paragraph(antet_raport(nume_firma, cui, platitor_tva=platitor_tva), st_m)]
    if rez.get("filtru"):
        el.append(Paragraph("Filtrul aplicat: %s · gruparea: %s" % (rez["filtru"], rez["grupare_eticheta"]), st_m))
    if rez.get("nota"):
        el.append(Paragraph(rez["nota"], st_m))
    el.append(Spacer(1, 8))
    tab = [[Paragraph(rez["grupare_eticheta"], st_h)] + [Paragraph(c["eticheta"], st_hr) for c in cols]]
    for r in rez["randuri"]:
        tab.append([Paragraph(r["grup"] or "—", st_c)] + [Paragraph(_valoare_text(c, r["valori"][c["cheie"]]), st_r) for c in cols])
    tab.append([Paragraph("Total", ParagraphStyle("tl", parent=st_c, fontName=fb))]
               + [Paragraph(_valoare_text(c, rez["total"][c["cheie"]]), ParagraphStyle("tv", parent=st_r, fontName=fb)) for c in cols])
    t = Table(tab, colWidths=[90 * mm] + [40 * mm] * len(cols), repeatRows=1)
    ac = colors.HexColor("#1d4ed8")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), ac), ("LINEBELOW", (0, 1), (-1, -2), 0.4, colors.HexColor("#dddddd")),
                           ("LINEABOVE", (0, -1), (-1, -1), 1, ac), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    el.append(t)
    doc.build(el)
    return buf.getvalue()
