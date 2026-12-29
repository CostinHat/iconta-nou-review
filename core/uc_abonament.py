# -*- coding: utf-8 -*-
"""core/uc_abonament.py — ce vede și ce scrie cabinetul despre abonamentul lui. [17.5-Z25, AC1031] Cabinetul vine din cont, niciodată din cerere."""
import datetime

import psycopg2.extras as _E

from core import abonament as A
from core import db, erori as _erori, facturare_cabinete as F

CAMPURI = ("denumire", "cui", "adresa", "oras", "judet", "email_facturi")


def _cabinet(cur, ctx):
    cur.execute("SELECT accounting_firm_id AS id, email FROM public.users WHERE id = %s AND activ", (ctx["uid"],))
    r = cur.fetchone()
    if not r or not r["id"]:
        raise _erori.Inexistent("Contul nu este legat de un cabinet.")
    return r["id"]


def _luna_curenta(cur):
    cur.execute("SELECT date_trunc('month', now() AT TIME ZONE %s)::date AS luna", (F.FUS,))
    return cur.fetchone()["luna"]


def randuri_iesire(randuri):
    return [{**r, "luna": r["luna"] if isinstance(r["luna"], str) else r["luna"].isoformat(), "suma": str(r["suma"])} for r in randuri]


def contor_ai(ctx, an=None, luna=None):
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        curenta = _luna_curenta(cur)
        if an is None and luna is None:
            ceruta = curenta
        else:
            try:
                ceruta = datetime.date(int(an), int(luna), 1)
            except (TypeError, ValueError):
                raise _erori.DateInvalide("Luna aleasă nu este validă.")
        if ceruta > curenta:
            raise _erori.DateInvalide("Luna aleasă nu a început încă.")
        d = F.contor(cur, _cabinet(cur, ctx), ceruta)
    return {**d, "luna": d["luna"].isoformat(), "lei": str(d["lei"]), "pret": str(d["pret"]), "firme": [{**f, "lei": str(f["lei"])} for f in d["firme"]]}


def factura_iesire(f, azi):
    """Forma comună, la cabinet și în Admin. Starea o spune un singur loc."""
    rest = f["total"] - f["incasat"]
    if f["stare"] != "emisa":
        stare, ton = {"pregatita": ("De emis", "info"), "de_completat": ("Date lipsă", "avertisment"), "anulata": ("Anulată", "info")}[f["stare"]]
    elif rest <= 0:
        stare, ton = "Plătită", "ok"
    elif f["scadenta"] < azi:
        stare, ton = "Restantă", "eroare"
    else:
        stare, ton = "De plătit", "avertisment"
    return {"id": f["id"], "luna": f["luna"].isoformat(), "firme": f["firme"], "total": str(f["total"]), "rest": str(rest), "stare": stare, "ton": ton,
            "emisa": f["stare"] == "emisa", "motiv": f["motiv"], "serie": f["serie"], "numar": f["numar"], "randuri": f["randuri"],
            "scadenta": f["scadenta"].isoformat() if f["scadenta"] else None}


def _cont_plata():
    """Beneficiarul și contul din fișa firmei emitente: aceleași ca pe factură."""
    from core import facturare_emitere, firma_profil_api
    try:
        with db.get_conn() as conn, conn.cursor() as cur:
            _tid, schema = facturare_emitere.firma_emitenta(cur)
    except F.Refuz:
        return None
    with db.get_conn(schema) as conn:
        p = firma_profil_api.citeste_profil(conn)
    return {"beneficiar": p.get("nume"), "iban": p.get("iban"), "banca": p.get("banca")} if p.get("iban") else None


def abonament(ctx):
    from core.common import azi_ro
    azi = azi_ro()
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cid = _cabinet(cur, ctx)
        F.asigura_abonament(cur, cid)
        cab = F._cabinete(cur, cid)          # gol = cabinet de test: nu se facturează
        cur.execute("SELECT * FROM public.abonament_cabinet WHERE cabinet_id = %s", (cid,))
        ab = cur.fetchone()
        luna = A.plus_luni(A.prima_zi(azi), 1)
        consum = F.contor(cur, cid, A.prima_zi(azi))
        urm, firme = [], F.firme_la(cur, cid, luna)
        if cab:
            _ab, firme, urm = F.calcul(cur, cab[0], luna)
        g = A.gratuitatea(luna, F.gratuitati(cur, cid))
        cur.execute("SELECT * FROM public.facturi_cabinet WHERE cabinet_id = %s AND stare = 'emisa' ORDER BY luna DESC, id DESC", (cid,))
        facturi = [factura_iesire(f, azi) for f in cur.fetchall()]
        from core import facturare_emitere
        with conn.cursor() as simplu:
            catre = facturare_emitere.destinatari(simplu, cid)
    return {"date": {k: ab[k] or "" for k in CAMPURI}, "lipsuri": F.lipsuri(ab), "email_sef": catre[0] if catre else None,
            "confirmate_la": ab["date_confirmate_la"].isoformat() if ab["date_confirmate_la"] else None, "cod_plata": ab["cod_plata"], "plata": _cont_plata(),
            "se_factureaza": bool(cab), "gratuit": {"pana_la": g.pana_la.isoformat() if g.pana_la else None} if g else None,
            "consum": {"luna": consum["luna"].isoformat(), "documente": consum["documente"]},
            "urmatoarea": {"luna": luna.isoformat(), "firme": firme, "randuri": randuri_iesire(urm), "total": str(A.total(urm))}, "facturi": facturi}


def salveaza_date(ctx, date):
    """Salvarea confirmă datele. Facturile neemise se recalculează, deci una oprită pentru date lipsă devine «De emis»."""
    from core import identitate, uc_comun
    v = {k: " ".join(str(date.get(k) or "").split()) for k in CAMPURI}
    v["cui"] = v["cui"].upper().replace(" ", "")
    er = _erori.ErorileFormularului("Datele de facturare nu s-au salvat")
    for camp, nume in F.CAMPURI_FACTURARE:
        if not v[camp]:
            er.camp(camp, "Completează %s." % nume)
    m = identitate.motiv_cod_romanesc(v["cui"], "RO") if v["cui"] else None
    if m:
        er.camp("cui", m)
    if v["email_facturi"] and not uc_comun._email_valid(v["email_facturi"]):
        er.camp("email_facturi", "Adresa de email nu este validă.")
    er.refuza()
    with db.get_conn() as conn:
        with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
            cid = _cabinet(cur, ctx)
            F.asigura_abonament(cur, cid)
            cur.execute("UPDATE public.abonament_cabinet SET denumire=%(denumire)s, cui=%(cui)s, adresa=%(adresa)s, oras=%(oras)s, judet=%(judet)s, "
                        "email_facturi=nullif(%(email_facturi)s, ''), date_confirmate_la=now(), date_confirmate_de=%(uid)s, modificat_de=%(uid)s, modificat_la=now() "
                        "WHERE cabinet_id=%(cid)s", {**v, "uid": ctx["uid"], "cid": cid})
        F._refa_neemise(conn, cid)
    return {"ok": True}


def din_anaf(ctx, cui):
    """Denumirea și adresa după CUI. Omul le vede și le salvează; aici nu se scrie nimic."""
    from core import anaf_api, identitate
    m = identitate.motiv_cod_romanesc(cui, "RO") if str(cui or "").strip() else "Scrie CUI-ul."
    if m:
        raise _erori.DateInvalide({"mesaj": m, "erori_campuri": [{"camp": "cui", "mesaj": m}]})
    try:
        r = anaf_api.valideaza_cui([cui])
    except Exception:  # noqa: BLE001 — serviciul ANAF căzut: omul completează singur
        raise _erori.ServiciuStrainCazut("ANAF nu răspunde acum. Completează datele sau încearcă din nou peste câteva minute.")
    if not (r and r[0].get("gasit")):
        raise _erori.DateInvalide({"mesaj": "ANAF nu găsește acest CUI.", "erori_campuri": [{"camp": "cui", "mesaj": "ANAF nu găsește acest CUI."}]})
    return {"denumire": r[0]["denumire"], "adresa": r[0]["adresa"], "oras": r[0]["localitate"], "judet": r[0]["judet"]}


def pdf(ctx, fid):
    """PDF-ul facturii cabinetului din cont. Administratorul platformei le vede pe toate; altul primește același «nu există»."""
    from core import factura_pdf, facturi_api, firma_profil_api
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cid = None if ctx["rol"] == "superadmin" else _cabinet(cur, ctx)
        cur.execute("SELECT f.factura_id, f.serie, f.numar, t.schema_name FROM public.facturi_cabinet f JOIN public.tenants t ON t.id = f.tenant_id "
                    "WHERE f.id = %s AND f.stare = 'emisa' AND (%s::integer IS NULL OR f.cabinet_id = %s)", (fid, cid, cid))
        f = cur.fetchone()
    if not f:
        raise _erori.Inexistent("Factura nu există.")
    with db.get_conn(f["schema_name"]) as conn:
        doc, profil = facturi_api.detalii_factura(conn, f["factura_id"]), firma_profil_api.citeste_profil(conn)
    return factura_pdf.genereaza_pdf(profil, doc), "factura_iconta_%s.pdf" % f["factura_id"]
