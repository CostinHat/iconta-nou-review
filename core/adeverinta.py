"""
core/adeverinta.py — F136: adeverinta de salariat (generica), PDF.

Temei legal: art. 34 alin. (5) + art. 40 alin. (2) lit. h) Codul muncii (Legea 53/2003).
Modelul e la latitudinea angajatorului (nu exista format impus, nu se inregistreaza la
ITM). Continut MINIM obligatoriu (art. 34(5)), nu poate lipsi: activitatea desfasurata,
durata activitatii, salariul, vechimea in munca/meserie/specialitate.

Date AUTO (din DB): firma (denumire/CUI/adresa), salariat (nume/CNP/COR/data angajare/
brut), net (calcul_salariu). Date de INTRARE (contabilul, in formular): serie/nr CI,
nr/data CIM, tip contract, departament, vechime, scop, mentiuni, nr. iesire.
[412, 19.10.2026] Tipul contractului si nr./data CIM vin din fisa salariatului (`salariati.tip_contract / nr_cim / data_cim`,
core/migrare_cim_salariat.py): formularul le arata precompletate, modificabile; necompletate in formular = cele din fisa.

NU e "adeverinta pentru banca": bancile au formulare proprii tipizate si din 2026
verifica veniturile direct la ANAF. Ecranul spune asta onest. Cazuri reale: gradinita/
scoala, viza, notar, inchiriere, medic de familie, instanta - niciunul cu format impus.
"""
from io import BytesIO
from datetime import date
from core import salarizare
from core.pdf_fonturi import init_fonturi, font


def _d_ro(d):
    if not d:
        return ""
    if isinstance(d, str):
        try:
            d = date.fromisoformat(d[:10])
        except Exception:
            return d
    return "%02d.%02d.%04d" % (d.day, d.month, d.year)


def date_auto(conn, schema, salariat_id, an, luna):
    """Datele care se completeaza AUTOMAT din DB. None daca salariatul nu exista."""
    from core import salariu_istoric as _si
    _brut = 0.0
    with conn.cursor() as cur:
        cur.execute("SELECT nume, cui, adresa, patron_nume, declarant_nume, "
                    f"declarant_functie FROM {schema}.firma_profil WHERE id = 1")
        f = cur.fetchone() or (None,) * 6
        cur.execute("SELECT nume, prenume, cnp, cor, data_angajare, "
                    "part_time, persoane_intretinere, "
                    "data_nastere, copii_scolarizati, declaratie_copii, "
                    "tip_contract, nr_cim, data_cim, functie_baza, data_incetare "   # [412] CIM-ul de pe fișă
                    f"FROM {schema}.salariati WHERE id = %s", (salariat_id,))
        s = cur.fetchone()
        if s:
            _brut = float(_si.salariu_la(cur, schema, salariat_id, date(an, luna, 1)) or 0)  # [2b] salariul lunii din istoric
            _redus = _si.redus(cur, schema, salariat_id, an, luna, s[4], s[14])   # [AC1042]
    if not s:
        return None
    # [lotul 10] Precondiția firmei se cere DUPA ce se stie ca subiectul exista. Inainte, un
    # salariat inexistent primea *„lipseste numele administratorului. Completeaza-l in Date
    # firma"* — un drum de reparat care nu duce nicaieri: si dupa ce-l completezi, salariatul
    # tot nu exista. Ordinea intrebarilor E raspunsul.
    from core import firma_profil_api as _fpa
    _fpa.cere_administrator(conn, "Adeverința")   # [R66 (c)]
    brut = _brut
    calc = salarizare.calcul_salariu(brut, persoane=s[6] or 0, la_data=date(an, luna, 1),
                                     norma_intreaga=not s[5], venit_brut_total=brut, functie_baza=bool(s[13]),
                                     sub_26=salarizare.sub_26_la(s[7], date(an, luna, 1)),   # [deducere suplimentara]
                                     copii_scoala=(int(s[8] or 0) if s[9] else 0),
                                     declaratie_copii=bool(s[9]),
                                     # [lotul 12, 629] adeverința arată salariul din contract al lunii (`salariu_la`), nu luna realizată
                                     # din statul de plată: fără indemnizație CM, deci nici în treapta deducerii
                                     cm_impozabil=None,
                                     facilitate_prorata=0 if _redus else None)
    return {
        "firma_nume": f[0] or "", "firma_cui": f[1] or "", "firma_adresa": f[2] or "",
        "reprezentant": f[3] or f[4] or "Administrator", "repr_functie": f[5] or "Administrator",
        "sal_nume": ("%s %s" % (s[0] or "", s[1] or "")).strip(), "cnp": s[2] or "",
        "cor": s[3] or "", "data_angajare": s[4], "brut": brut, "net": float(calc["net"]),
        "tip_contract": s[10] or "", "nr_cim": s[11] or "", "data_cim": s[12],   # [412] din fișă; formularul le poate schimba
    }


def pdf(conn, schema, salariat_id, campuri):
    """Genereaza PDF-ul adeverintei. campuri = dict cu datele de intrare + an/luna.
    Intoarce bytes sau None (salariat inexistent). Design System cap.7 (reportlab)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT

    c = dict(campuri or {})
    an = int(c.get("an") or date.today().year)
    luna = int(c.get("luna") or date.today().month)
    a = date_auto(conn, schema, salariat_id, an, luna)
    if not a:
        return None

    init_fonturi()
    fr, fb = font("sans")
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="Adeverință salariat %s" % salariat_id, author="iConta")   # [05.10.2026] fără titlu: „(anonymous)”
    S = getSampleStyleSheet()
    p = ParagraphStyle("p", parent=S["Normal"], fontName=fr, fontSize=11, leading=17)
    meta = ParagraphStyle("meta", parent=p, fontSize=10, textColor=colors.HexColor("#555555"))
    titlu = ParagraphStyle("t", parent=p, fontName=fb, fontSize=15, alignment=TA_CENTER, leading=20)
    dr = ParagraphStyle("dr", parent=p, alignment=TA_RIGHT)

    nr = c.get("nr_iesire") or ""
    data_ies = c.get("data_iesire") or date.today().isoformat()
    # [412] ce scrie omul în formular are întâietate; necompletat = ce e pe fișa salariatului. Fără niciuna: durata nedeterminată
    # (Legea 53/2003 art.12 alin.(1): „Contractul individual de muncă se încheie pe durată nedeterminată.”)
    for k in ("tip_contract", "nr_cim", "data_cim"):
        if not (str(c.get(k)).strip() if c.get(k) is not None else ""):
            c[k] = a[k]
    tip = "nedeterminată" if (c.get("tip_contract") or "nedeterminata").startswith("nedet") else "determinată"

    # antet firma + nr. iesire
    el = [Paragraph("<b>%s</b>" % a["firma_nume"], p),
          Paragraph("CUI %s%s" % (a["firma_cui"], (" · " + a["firma_adresa"]) if a["firma_adresa"] else ""), meta),
          Paragraph("Nr. %s / %s" % (nr or "____", _d_ro(data_ies)), dr),
          Spacer(1, 10 * mm), Paragraph("ADEVERINȚĂ", titlu), Spacer(1, 8 * mm)]

    ci = ""
    if c.get("serie_ci") or c.get("nr_ci"):
        ci = ", legitimat(ă) cu C.I. seria %s nr. %s" % (c.get("serie_ci") or "—", c.get("nr_ci") or "—")
    dept = (", în cadrul departamentului %s" % c["departament"]) if c.get("departament") else ""
    cim = ""
    if c.get("nr_cim") or c.get("data_cim"):
        cim = " nr. %s din %s" % (c.get("nr_cim") or "—", _d_ro(c.get("data_cim")))
    # [deficiența 412] funcția necompletată = ocupația COR din fișa salariatului (nomenclatorul COR), nu „___”
    if not c.get("functie") and a["cor"]:
        from core import cor_api as _cor
        c["functie"] = _cor.denumire(conn, a["cor"]) or ""
    functie = a["cor"] and ("în funcția de %s (cod COR %s)" % (c.get("functie") or "___", a["cor"])) \
        or ("în funcția de %s" % (c.get("functie") or "___"))

    corp = ("Prin prezenta se adeverește că doamna/domnul <b>%s</b>, CNP <b>%s</b>%s, "
            "este angajat(ă) al/a <b>%s</b> %s%s, în baza contractului individual de muncă%s, "
            "încheiat pe durată <b>%s</b>, începând cu data de <b>%s</b>."
            % (a["sal_nume"], a["cnp"], ci, a["firma_nume"], functie, dept, cim, tip,
               _d_ro(a["data_angajare"])))
    el.append(Paragraph(corp, p)); el.append(Spacer(1, 4 * mm))
    el.append(Paragraph("Salariul de bază brut lunar este de <b>%s lei</b>, iar salariul "
                        "net lunar este de <b>%s lei</b>." % (_bani(a["brut"]), _bani(a["net"])), p))
    el.append(Spacer(1, 4 * mm))
    vm = c.get("vechime_munca") or "—"
    vs = c.get("vechime_specialitate") or "—"
    el.append(Paragraph("Vechimea în muncă: <b>%s</b>. Vechimea în meserie/specialitate: <b>%s</b>." % (vm, vs), p))

    optionale = []
    if c.get("venit_an_precedent"):
        optionale.append("Venitul brut realizat în anul precedent: %s lei." % _bani(c["venit_an_precedent"]))
    if c.get("sporuri"):
        optionale.append("Sporuri: %s." % c["sporuri"])
    if c.get("retineri"):
        optionale.append("Rețineri/popriri: %s." % c["retineri"])
    if optionale:
        el.append(Spacer(1, 4 * mm)); el.append(Paragraph(" ".join(optionale), p))

    el.append(Spacer(1, 4 * mm))
    scop = c.get("scop") or "a-i servi acolo unde este necesar"
    el.append(Paragraph("Prezenta adeverință a fost eliberată pentru a-i servi la <b>%s</b>." % scop, p))
    if c.get("mentiuni"):
        el.append(Spacer(1, 3 * mm)); el.append(Paragraph(c["mentiuni"], p))
    el.append(Spacer(1, 3 * mm))
    el.append(Paragraph("Prezenta produce efecte conform art. 34 alin. (5) din Legea nr. 53/2003 "
                        "(Codul muncii).", meta))
    el.append(Spacer(1, 14 * mm))
    el.append(Paragraph("%s<br/><br/>%s,<br/>%s" % (_d_ro(data_ies), a["repr_functie"], a["reprezentant"]), dr))

    doc.build(el)
    return buf.getvalue()


def _bani(x):
    from core.pdf_util import bani as _b
    return _b(x)
