# -*- coding: utf-8 -*-
"""core/uc_jurnal_actiuni.py — consultarea jurnalului acțiunilor pe document, pe firmă și pe cabinet (17.5-L2, J1 pct.4).

Drepturile vin din contul cititorului, nu din cerere:
  - firma (și documentul ei): cine are acces la firmă (`auth_api.schema_tenant_citire`: administratorul cabinetului pe firmele cabinetului,
    asistentul și clientul numai pe firmele repartizate) vede evenimentele cu `tenant_id` = firma;
  - cabinetul: administratorul vede toate evenimentele cabinetului (și pe cele fără firmă); asistentul vede numai firmele repartizate lui;
    clientul din portal nu are vederea cabinetului; [AC457] administratorul platformei consultă din Panou Admin evenimentele tuturor
    cabinetelor (numai citire), cu filtrul pe firmă.
Filtrele (perioadă, operator, felul acțiunii, firmă — în limitele contextului) și numărul rezultatelor respectă aceleași limite; PDF-ul
reflectă selecția fixată la începutul descărcării."""
from io import BytesIO

from core import auth_api, db, erori as _erori
from core import jurnal_actiuni as J
from core.common import cate

FARA_DREPT_CABINET = "Jurnalul cabinetului îl consultă administratorul cabinetului și asistenții, pe firmele repartizate lor."


def _filtre(q):
    return {k: (q.get(k) or "").strip() for k in ("de_la", "pana_la", "operator", "fel", "document_tip", "document_ref")}


def _perimetru_firma(conn, ctx, tenant_id):
    if ctx.get("rol") == "superadmin" or not auth_api.schema_tenant_citire(conn, ctx["uid"], tenant_id):
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")
    return ["j.firma_id = %s"], [int(tenant_id)]


def _perimetru_cabinet(conn, ctx, tenant_id=None, cabinet_id=None):
    rol = ctx.get("rol")
    if rol == "admin_firma":
        cond, val = ["j.cabinet_id = %s"], [ctx.get("firm")]
    elif rol == "angajat":
        with conn.cursor() as cur:
            cur.execute("SELECT tenant_id FROM public.user_tenants WHERE user_id = %s", (ctx["uid"],))
            permise = [r[0] for r in cur.fetchall()]
        cond, val = ["j.cabinet_id = %s", "j.firma_id = ANY(%s)"], [ctx.get("firm"), permise]
    elif rol == "superadmin":
        # [AC457] jurnalul în Panou Admin: administratorul platformei vede evenimentele tuturor cabinetelor (numai citire), filtrabile pe firmă
        cond, val = (["j.cabinet_id = %s"], [int(cabinet_id)]) if str(cabinet_id or "").isdigit() else (["TRUE"], [])   # [AC1049] filtrul pe cabinet
    else:
        raise _erori.FaraDrept(FARA_DREPT_CABINET)
    if tenant_id:
        cond.append("j.firma_id = %s")
        val.append(int(tenant_id))
    return cond, val


def lista_firma(tenant_id, q, ctx):
    """GET /tenants/{tenant_id}/jurnal-actiuni — firma (cu `document_tip` + `document_ref`: documentul)."""
    with db.get_conn() as conn, conn.cursor() as cur:
        per = _perimetru_firma(conn, ctx, tenant_id)
        return dict(J.lista(cur, per, _filtre(q), dupa=q.get("dupa") or None), coduri=_coduri(cur, per))


def lista_cabinet(q, ctx):
    """GET /jurnal-actiuni — cabinetul (filtrul `tenant_id` în limitele drepturilor)."""
    with db.get_conn() as conn, conn.cursor() as cur:
        per = _perimetru_cabinet(conn, ctx, q.get("tenant_id") or None, q.get("cabinet_id"))
        d = J.lista(cur, per, _filtre(q), dupa=q.get("dupa") or None)
        _numai_coduri(ctx, d["randuri"])
        return dict(d, coduri=_coduri(cur, per), firme=_firme(cur, ctx, per, q.get("cabinet_id")), cabinete=_cabinete(cur, ctx))


def _numai_coduri(ctx, randuri):
    """[AC1049, Costin 27.12.2026: „da numai codul”] Administratorul platformei vede operatorii numai cu codul; cabinetul nu se vede pe el însuși ca
    o coloană. Numele rămân la șeful de cabinet."""
    for r in randuri:
        r["nume_operator" if ctx.get("rol") == "superadmin" else "cabinet"] = None


def _cabinete(cur, ctx):
    if ctx.get("rol") != "superadmin":
        return []
    cur.execute("SELECT id, nume FROM public.accounting_firms ORDER BY nume")
    return [{"id": r[0], "nume": r[1]} for r in cur.fetchall()]


def _coduri(cur, per):
    """Operatorii care apar în selecția permisă (opțiunile filtrului): niciun cod din afara drepturilor."""
    cond, val = per
    cur.execute("SELECT DISTINCT j.cod_operator FROM public.jurnal_actiuni j WHERE j.cod_operator IS NOT NULL AND " + " AND ".join(cond)
                + " ORDER BY 1", val)
    return [J.cod_afisat(r[0]) for r in cur.fetchall()]


def _firme(cur, ctx, per, cabinet_id=None):
    if ctx.get("rol") == "superadmin":   # [AC457] Panou Admin: firmele platformei, pentru filtrul vederii
        cab = int(cabinet_id) if str(cabinet_id or "").isdigit() else None   # [AC1049] cabinetul ales restrânge și lista firmelor
        cur.execute("SELECT id, nume FROM public.tenants WHERE %s::integer IS NULL OR accounting_firm_id = %s ORDER BY nume", (cab, cab))
        return [{"id": r[0], "nume": r[1]} for r in cur.fetchall()]
    if ctx.get("rol") == "admin_firma":
        cur.execute("SELECT id, nume FROM public.tenants WHERE accounting_firm_id = %s ORDER BY nume", (ctx.get("firm"),))
    else:
        cur.execute("SELECT t.id, t.nume FROM public.tenants t JOIN public.user_tenants ut ON ut.tenant_id = t.id "
                    "WHERE ut.user_id = %s ORDER BY t.nume", (ctx["uid"],))
    return [{"id": r[0], "nume": r[1]} for r in cur.fetchall()]


def pdf_firma(tenant_id, q, ctx):
    with db.get_conn() as conn, conn.cursor() as cur:
        per = _perimetru_firma(conn, ctx, tenant_id)
        cur.execute("SELECT nume FROM public.tenants WHERE id = %s", (tenant_id,))
        r = cur.fetchone()
        randuri, total = J.toate(cur, per, _filtre(q))
    return _pdf(randuri, total, "Jurnalul acțiunilor — %s" % (r[0] if r else "firma"), _filtre(q))


def pdf_cabinet(q, ctx):
    with db.get_conn() as conn, conn.cursor() as cur:
        per = _perimetru_cabinet(conn, ctx, q.get("tenant_id") or None, q.get("cabinet_id"))
        randuri, total = J.toate(cur, per, _filtre(q))
        _numai_coduri(ctx, randuri)
    platforma = ctx.get("rol") == "superadmin"
    return _pdf(randuri, total, "Jurnalul acțiunilor — %s" % ("platforma" if platforma else "cabinetul"), _filtre(q), platforma)


def _selectia(f):
    parti = []
    if f.get("de_la") or f.get("pana_la"):
        parti.append("perioada %s – %s" % (f.get("de_la") or "început", f.get("pana_la") or "azi"))
    if f.get("operator"):
        parti.append("operatorul %s" % f["operator"])
    if f.get("fel"):
        parti.append("felul „%s”" % f["fel"])
    if f.get("document_tip"):
        parti.append("documentul %s nr. %s" % (f["document_tip"], f.get("document_ref")))
    return "; ".join(parti) or "toate evenimentele permise"


def _pdf(randuri, total, titlu, f, cu_cabinet=False):
    """PDF-ul selecției (aceleași rânduri ca vederea, cu numele operatorului valabil la data evenimentului sau numai codul)."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from core.pdf_fonturi import init_fonturi, font
    from core.pdf_util import data_ro
    init_fonturi()
    fr, fb = font("sans")
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                            title=titlu, author="iConta")
    st = getSampleStyleSheet()
    s_t = ParagraphStyle("t", parent=st["Normal"], fontName=fb, fontSize=13, leading=16)
    s_m = ParagraphStyle("m", parent=st["Normal"], fontName=fr, fontSize=9, textColor=colors.HexColor("#555555"))
    s_c = ParagraphStyle("c", parent=st["Normal"], fontName=fr, fontSize=7.5, leading=9)
    s_h = ParagraphStyle("h", parent=st["Normal"], fontName=fb, fontSize=8, textColor=colors.white)
    el = [Paragraph(titlu, s_t), Paragraph("Selecția: %s · %s" % (_selectia(f), cate(total, "eveniment", "evenimente")), s_m), Spacer(1, 6)]
    date = [[Paragraph(x, s_h) for x in ("Momentul", "Operator", "Rol", *(("Cabinetul",) if cu_cabinet else ()), "Firma", "Acțiunea", "Document")]]
    for r in randuri:
        date.append([Paragraph(data_ro(r["moment"][:10]) + " " + r["moment"][11:19], s_c), Paragraph(J.autor_afisat(r), s_c),
                     Paragraph(r.get("rol") or "", s_c), *([Paragraph(r.get("cabinet") or "", s_c)] if cu_cabinet else []), Paragraph(r.get("firma") or "", s_c), Paragraph(r["descriere"], s_c),
                     Paragraph(("%s %s" % (r["document_tip"], r["document_ref"])) if r.get("document_ref") else "", s_c)])
    t = Table(date, colWidths=[x * mm for x in ((30, 24, 26, 40, 40, 75, 32) if cu_cabinet else (30, 48, 30, 45, 80, 34))], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc"))]))
    el.append(t)
    doc.build(el)
    return buf.getvalue()
