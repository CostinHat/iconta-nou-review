# -*- coding: utf-8 -*-
"""core/uc_facturare_admin.py — Admin › Facturare. [17.5-Z25, AC1031, AC1048] Numai administratorul platformei; fără date contabile ale cabinetelor."""
import datetime

import psycopg2.extras as _E

from core import abonament as A
from core import db, erori as _erori, facturare_cabinete as F, facturare_emitere as EM
from core.uc_abonament import factura_iesire


def _refuz(fn, *a, **k):
    try:
        return fn(*a, **k)
    except F.Refuz as e:
        raise _erori.DateInvalide(str(e))


def _data(v, camp, obligatorie=True):
    if not v:
        if not obligatorie:
            return None
        raise _erori.DateInvalide({"mesaj": "Alege data.", "erori_campuri": [{"camp": camp, "mesaj": "Alege data."}]})
    try:
        return datetime.date.fromisoformat(str(v)[:10])
    except ValueError:
        raise _erori.DateInvalide({"mesaj": "Data nu este validă.", "erori_campuri": [{"camp": camp, "mesaj": "Data nu este validă."}]})


def _jurnal(cabinet_id, descriere):
    """Evenimentul îl scrie jurnalul la COMMIT, o dată pe cerere, cu operatorul contului."""
    from core import jurnal_actiuni
    jurnal_actiuni.actiune(cabinet_id, descriere)


def _livrari(cur, ids):
    """Starea emailului pe factură: ultima trimitere către fiecare adresă; cea mai slabă dintre ele se arată."""
    if not ids:
        return {}
    cur.execute("""SELECT DISTINCT ON (split_part(cerere, ':', 2), split_part(cerere, ':', 3)) split_part(cerere, ':', 2)::integer AS fid, stare
                   FROM public.livrari_tranzactionale WHERE cerere LIKE 'abonament:%%' AND split_part(cerere, ':', 2) = ANY(%s)
                   ORDER BY split_part(cerere, ':', 2), split_part(cerere, ':', 3), id DESC""", ([str(i) for i in ids],))
    pe = {}
    for r in cur.fetchall():
        pe.setdefault(r["fid"], []).append(r["stare"])
    return {k: _cea_mai_slaba(v) for k, v in pe.items()}


def _cea_mai_slaba(stari):
    if any(s in ("refuz_destinatar", "refuz_furnizor", "esec") for s in stari):
        return "respins"
    if any(s in ("incert", "neconfirmat") for s in stari):
        return "fara_raspuns"
    return "livrat" if stari and all(s == "livrat" for s in stari) else "trimis" if stari else None


def _whatsapp(cur, cabinete):
    """{cabinet: starea ultimei notificări de facturare pe WhatsApp a șefului de cabinet}; lipsa = nu are WhatsApp activ ori nimic trimis."""
    cur.execute("""SELECT DISTINCT ON (u.accounting_firm_id) u.accounting_firm_id AS cab, j.stare FROM public.notificari_jurnal j JOIN public.users u ON u.id = j.user_id
                   WHERE j.canal = 'whatsapp' AND j.tip IN ('factura_abonament', 'factura_abonament_noua', 'date_facturare') AND u.accounting_firm_id = ANY(%s)
                   ORDER BY u.accounting_firm_id, j.id DESC""", (list(cabinete),))
    return {r["cab"]: r["stare"] for r in cur.fetchall()}


def _emitent_lipsuri():
    """Ce-i lipsește firmei care emite facturile, spus înainte de «Emite». Listă goală = gata."""
    from core import firma_profil_api
    try:
        with db.get_conn() as conn, conn.cursor() as cur:
            _tid, schema = EM.firma_emitenta(cur)
    except F.Refuz as e:
        return [str(e)]
    with db.get_conn(schema) as conn:
        p = firma_profil_api.citeste_profil(conn)
    cere = [("serie_factura", "seria de facturare"), ("iban", "contul bancar (IBAN)"), ("banca", "banca"), ("oras", "localitatea"), ("judet", "județul")] + ([("capital_subscris", "capitalul social")] if (p.get("forma_juridica") or "").upper().startswith(("SRL", "SA")) else [])
    return [nume for k, nume in cere if p.get(k) in (None, "")]


def lista(ctx):
    from core.common import azi_ro
    azi = azi_ro()
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("""SELECT f.*, c.nume AS cabinet, a.date_confirmate_la, a.email_facturi FROM public.facturi_cabinet f JOIN public.accounting_firms c ON c.id = f.cabinet_id
                       LEFT JOIN public.abonament_cabinet a ON a.cabinet_id = f.cabinet_id WHERE f.stare <> 'anulata' ORDER BY f.luna DESC, c.nume, f.id""")
        r = cur.fetchall()
        mail = _livrari(cur, [f["id"] for f in r if f["stare"] == "emisa"])
        cab = {f["cabinet_id"]: f["email_facturi"] for f in r}
        wa = _whatsapp(cur, cab)
        verif = {c: _cea_mai_slaba([s for s, _m in EM.stari_email(cur, c, _adrese(cur, c, e)).values()]) for c, e in cab.items()}
        cur.execute("SELECT p.*, p.suma - coalesce((SELECT sum(x.suma) FROM public.plati_cabinet_facturi x WHERE x.plata_id = p.id), 0) AS liber, c.nume AS cabinet FROM public.plati_cabinet p LEFT JOIN public.accounting_firms c ON c.id = p.cabinet_id "
                    "WHERE p.stare = 'de_lamurit' ORDER BY p.data, p.id")
        plati = [{"id": p["id"], "data": p["data"].isoformat(), "suma": str(p["liber"]), "platitor": p["platitor"], "detalii": p["detalii"], "motiv": p["motiv"],
                  "cabinet_id": p["cabinet_id"], "cabinet": p["cabinet"]} for p in cur.fetchall()]
        cur.execute("SELECT id, nume FROM public.accounting_firms WHERE NOT de_test ORDER BY nume")
        cabinete = [dict(x) for x in cur.fetchall()]
    return {"facturi": [{**factura_iesire(f, azi), "cabinet_id": f["cabinet_id"], "cabinet": f["cabinet"], "email": mail.get(f["id"]),
                         "date_confirmate": bool(f["date_confirmate_la"]),
                         "confirmate_la": f["date_confirmate_la"].isoformat() if f["date_confirmate_la"] else None, "adresa": verif.get(f["cabinet_id"]),
                         "whatsapp": wa.get(f["cabinet_id"])} for f in r],
            "plati": plati, "emitent_lipsuri": _emitent_lipsuri(), "cabinete": cabinete, "luna_urmatoare": A.plus_luni(A.prima_zi(azi), 1).isoformat()}


def _adrese(cur, cabinet_id, email):
    """`destinatari` citește rândul pe poziție: cursor simplu pe aceeași conexiune."""
    with cur.connection.cursor() as simplu:
        return EM.destinatari(simplu, cabinet_id, email)


def cere_date(ctx, cabinet_id):
    r = _refuz(EM.cere_date, cabinet_id)
    _jurnal(cabinet_id, "a cerut confirmarea datelor de facturare")
    return r


def emite(ctx, fid):
    from core.common import azi_ro
    return _refuz(EM.emite, fid, ctx["uid"], azi_ro())


def refa(ctx, fid):
    with db.get_conn() as conn:
        return {"stare": _refuz(F.refa, conn, fid)}


def retrimite(ctx, fid, unde):
    if unde not in ("email", "spv"):
        raise _erori.DateInvalide("Alege ce se retrimite: emailul sau e-Factura.")
    return _refuz(EM.trimite_email, fid, din_nou=True) if unde == "email" else _refuz(EM.trimite_spv, fid)


def _cabinetul_facturii(conn, fid):
    with conn.cursor() as cur:
        cur.execute("SELECT cabinet_id FROM public.facturi_cabinet WHERE id = %s", (fid,))
        r = cur.fetchone()
    if not r:
        raise _erori.Inexistent("Factura nu există.")
    return r[0]


def amana(ctx, fid, data):
    from core.common import azi_ro
    from core.pdf_util import data_ro
    d = _data(data, "scadenta")
    with db.get_conn() as conn:
        cid = _cabinetul_facturii(conn, fid)
        _refuz(F.amana_scadenta, conn, fid, d, azi_ro())
        _jurnal(cid, "a amânat scadența facturii de abonament la %s" % data_ro(d.isoformat()))
    return {"ok": True}


def lamureste(ctx, pid, cabinet_id, repartizare):
    try:
        rep = {int(k): v for k, v in (repartizare or {}).items()}
        cabinet_id = int(cabinet_id)
    except (TypeError, ValueError, AttributeError):
        raise _erori.DateInvalide("Alege cabinetul și factura plății.")
    with db.get_conn() as conn:
        _refuz(F.lamureste_plata, conn, pid, cabinet_id, rep, ctx["uid"])
        _jurnal(cabinet_id, "a repartizat o plată de abonament")
    return {"ok": True}


def gratuitate_citeste(ctx, cabinet_id):
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT * FROM public.gratuitati_cabinet WHERE cabinet_id = %s ORDER BY id DESC", (cabinet_id,))
        g = [{"id": r["id"], "de_la": r["de_la"].isoformat(), "pana_la": r["pana_la"].isoformat() if r["pana_la"] else None, "motiv": r["motiv"],
              "documente_gratuite": r["documente_gratuite"], "retrasa": bool(r["retras_la"])} for r in cur.fetchall()]
        cur.execute("SELECT trepte_proprii, trepte_de_la FROM public.abonament_cabinet WHERE cabinet_id = %s", (cabinet_id,))
        t = cur.fetchone() or {}
    from core.common import azi_ro
    urm = A.plus_luni(A.prima_zi(azi_ro()), 1)
    publicata = [x for x in A.GRILE if x.de_la <= urm][-1]
    return {"gratuitati": g, "grila": [[lim, str(p)] for lim, p in publicata.trepte], "luna_urmatoare": urm.isoformat(), "trepte": t.get("trepte_proprii"), "trepte_de_la": t["trepte_de_la"].isoformat() if t.get("trepte_de_la") else None}


def gratuitate_acorda(ctx, cabinet_id, date):
    from core.common import azi_ro
    fara_termen, pana = bool(date.get("fara_termen")), _data(date.get("pana_la"), "pana_la", obligatorie=not date.get("fara_termen"))
    if not isinstance(date.get("documente_gratuite"), bool):
        raise _erori.DateInvalide({"mesaj": "Alege dacă și documentele peste limită sunt gratuite.",
                                   "erori_campuri": [{"camp": "documente_gratuite", "mesaj": "Alege dacă și documentele peste limită sunt gratuite."}]})
    with db.get_conn() as conn:
        gid = _refuz(F.acorda_gratuitate, conn, cabinet_id, azi_ro(), None if fara_termen else pana, date["documente_gratuite"], date.get("motiv"), ctx["uid"])
        from core.pdf_util import data_ro
        _jurnal(cabinet_id, "a acordat gratuitate %s" % ("fără termen" if fara_termen else "până la " + data_ro(pana.isoformat())))
    return {"id": gid}


def gratuitate_retrage(ctx, cabinet_id, gid):
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM public.gratuitati_cabinet WHERE id = %s AND cabinet_id = %s", (gid, cabinet_id))
            if not cur.fetchone():
                raise _erori.Inexistent("Gratuitatea nu există.")
        _refuz(F.retrage_gratuitate, conn, gid, ctx["uid"])
        _jurnal(cabinet_id, "a retras gratuitatea")
    return {"ok": True}


def tarif(ctx, cabinet_id, date):
    trepte = date.get("trepte")
    de_la = _data(date.get("de_la"), "de_la") if trepte else None
    with db.get_conn() as conn:
        try:
            _refuz(F.tarif_propriu, conn, cabinet_id, trepte, de_la, ctx["uid"])
        except (ArithmeticError, TypeError, IndexError):
            raise _erori.DateInvalide("Treptele tarifului nu sunt complete.")
        _jurnal(cabinet_id, "a stabilit un tarif propriu" if trepte else "a revenit la tariful publicat")
    return {"ok": True}
