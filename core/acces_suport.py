# -*- coding: utf-8 -*-
"""core/acces_suport.py — vederea de suport: administratorul platformei vede aplicația cabinetului, numai în citire. [17.5-Z25, AC1034 pct.6]

Drumul: administratorul cere, cu motiv → șeful de cabinet acceptă (24 de ore) sau refuză → administratorul deschide vederea. Șeful o poate opri
oricând. Tokenul vederii e de previzualizare (scrierile sunt refuzate pe server) și e verificat la FIECARE cerere: oprit sau expirat = afară pe loc.
Cererea, acordul, deschiderea și oprirea rămân în jurnalul cabinetului."""
import psycopg2.extras as _E

from core import db, erori as _erori
from core.common import cate

ORE = 24
SESIUNE_SEC = 3600
MOTIV_MAX = 300
DDL = """
CREATE TABLE IF NOT EXISTS public.acces_suport (
    id serial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    motiv text NOT NULL CHECK (btrim(motiv) <> ''),
    cerut_de integer NOT NULL, cerut_la timestamptz NOT NULL DEFAULT now(),
    aprobat_de integer, aprobat_la timestamptz, expira_la timestamptz,
    inchis_de integer, inchis_la timestamptz,
    CHECK ((aprobat_la IS NULL) = (expira_la IS NULL) AND (aprobat_la IS NULL) = (aprobat_de IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS acces_suport_unul_deschis ON public.acces_suport (cabinet_id) WHERE inchis_la IS NULL;
"""
_VIU = "inchis_la IS NULL AND (expira_la IS NULL OR expira_la > now())"


def _iso(v):
    return v.isoformat() if v else None


def starea(cur, cabinet_id):
    """Cererea sau acordul în curs al cabinetului; None = nimic deschis."""
    cur.execute("SELECT id, motiv, cerut_la, aprobat_la, expira_la FROM public.acces_suport WHERE cabinet_id = %s AND " + _VIU, (cabinet_id,))
    r = cur.fetchone()
    if not r:
        return None
    return {"id": r["id"], "motiv": r["motiv"], "cerut_la": _iso(r["cerut_la"]), "aprobat_la": _iso(r["aprobat_la"]), "expira_la": _iso(r["expira_la"]),
            "stare": "aprobat" if r["aprobat_la"] else "asteapta"}


def valabil(acces_id, cabinet_id):
    """Uid-ul administratorului care are vederea, dacă acordul e în vigoare acum; altfel None. Cerut de `auth_api` la fiecare cerere."""
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT s.cerut_de FROM public.acces_suport s JOIN public.users u ON u.id = s.cerut_de AND u.activ AND u.rol = 'superadmin' "
                    "WHERE s.id = %s AND s.cabinet_id = %s AND s.aprobat_la IS NOT NULL AND s.inchis_la IS NULL AND s.expira_la > now()", (acces_id, cabinet_id))
        r = cur.fetchone()
    return r[0] if r else None


def cere(ctx, firm_id, motiv):
    from core import facturare_job, jurnal_actiuni
    motiv = " ".join((motiv or "").split())
    if not motiv or len(motiv) > MOTIV_MAX:
        m = "Scrie motivul: îl vede șeful de cabinet." if not motiv else "Motivul are cel mult %s." % cate(MOTIV_MAX, "caracter", "caractere")
        raise _erori.DateInvalide({"mesaj": m, "erori_campuri": [{"camp": "motiv", "mesaj": m}]})
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT activ FROM public.accounting_firms WHERE id = %s FOR UPDATE", (firm_id,))
        c = cur.fetchone()
        if not c:
            raise _erori.Inexistent("Cabinetul nu există.")
        cur.execute("UPDATE public.acces_suport SET inchis_la = expira_la WHERE cabinet_id = %s AND inchis_la IS NULL AND expira_la <= now()", (firm_id,))
        if starea(cur, firm_id):
            raise _erori.Conflict("Există deja o cerere sau un acord în curs pentru acest cabinet.")
        if not facturare_job.sefii(cur, firm_id):
            raise _erori.DateInvalide("Cabinetul nu are un șef activ care să-și dea acordul.")
        cur.execute("INSERT INTO public.acces_suport (cabinet_id, motiv, cerut_de) VALUES (%s, %s, %s)", (firm_id, motiv, ctx["uid"]))
        facturare_job.anunta(conn, firm_id, "acces_suport", "iConta.eu cere să vadă aplicația cabinetului, numai în citire, pentru suport. Motivul: %s" % motiv, "deschide:suport")
        jurnal_actiuni.actiune(firm_id, "a cerut vederea de suport: %s" % motiv)
    return {"ok": True}


def deschide(ctx, firm_id):
    """Tokenul vederii, pentru o filă separată. Nu dă și nu schimbă nicio parolă."""
    from core import auth_api, jurnal_actiuni
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        s = starea(cur, firm_id)
        if not s or s["stare"] != "aprobat":
            raise _erori.Conflict("Cabinetul nu și-a dat acordul sau acordul a expirat.")
        cur.execute("SELECT cerut_de, aprobat_de, extract(epoch FROM expira_la - now())::integer AS ramas FROM public.acces_suport WHERE id = %s", (s["id"],))
        a = cur.fetchone()
        if a["cerut_de"] != ctx["uid"]:
            raise _erori.Conflict("Acordul a fost dat altui administrator al platformei.")
        cur.execute("SELECT u.id, u.rol, u.nume, u.accounting_firm_id, c.nume AS cabinet, f.generatie FROM public.users u JOIN public.accounting_firms c "
                    "ON c.id = u.accounting_firm_id LEFT JOIN public.factor_cabinet f ON f.user_id = u.id "
                    "WHERE u.id = %s AND u.activ AND u.rol = 'admin_firma' AND u.accounting_firm_id = %s", (a["aprobat_de"], firm_id))
        u = cur.fetchone()
        if not u:
            raise _erori.Conflict("Șeful care a dat acordul nu mai este activ. Cere acordul din nou.")
        # urma deschiderii: rândul acordului se atinge, ca evenimentul cererii să se scrie odată cu el
        cur.execute("UPDATE public.acces_suport SET motiv = motiv WHERE id = %s", (s["id"],))
        jurnal_actiuni.actiune(firm_id, "a deschis vederea de suport, numai în citire")
    tok = auth_api.emite_token({**u, "preview": True, "suport": s["id"]}, durata=max(1, min(SESIUNE_SEC, a["ramas"])))
    return {"token": tok, "user": {"rol": "admin_firma", "nume": "Suport iConta.eu", "nume_firma": u["cabinet"], "suport": True}}


def _inchide(cur, acces_id, uid):
    cur.execute("UPDATE public.acces_suport SET inchis_la = now(), inchis_de = %s WHERE id = %s AND inchis_la IS NULL", (uid, acces_id))


def renunta(ctx, firm_id):
    from core import jurnal_actiuni
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        s = starea(cur, firm_id)
        if not s:
            raise _erori.Conflict("Nu există o vedere de suport în curs.")
        _inchide(cur, s["id"], ctx["uid"])
        jurnal_actiuni.actiune(firm_id, "a închis vederea de suport")
    return {"ok": True}


# ── șeful de cabinet: cabinetul vine din cont, niciodată din cerere ──
def _al_meu(cur, ctx):
    from core.uc_abonament import _cabinet
    return _cabinet(cur, ctx)


def citeste(ctx):
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cab = _al_meu(cur, ctx)
        cur.execute("SELECT motiv, cerut_la, aprobat_la, expira_la, inchis_la FROM public.acces_suport WHERE cabinet_id = %s ORDER BY id DESC LIMIT 20", (cab,))
        ist = [{k: (_iso(v) if k != "motiv" else v) for k, v in r.items()} for r in cur.fetchall()]
        return {"curent": starea(cur, cab), "istoric": ist, "ore": ORE}


def raspunde(ctx, acces_id, acord):
    """Acordul (24 de ore), refuzul sau oprirea unui acord dat."""
    from core import jurnal_actiuni
    if not isinstance(acord, bool):
        raise _erori.DateInvalide("Alege dacă îți dai acordul.")
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cab = _al_meu(cur, ctx)
        cur.execute("SELECT id FROM public.accounting_firms WHERE id = %s FOR UPDATE", (cab,))
        s = starea(cur, cab)
        if not s or s["id"] != acces_id:
            raise _erori.Conflict("Cererea nu mai este în curs.")
        if acord and s["stare"] == "aprobat":
            raise _erori.Conflict("Acordul este deja dat.")
        if acord:
            cur.execute("UPDATE public.acces_suport SET aprobat_de = %s, aprobat_la = now(), expira_la = now() + make_interval(hours => %s) WHERE id = %s",
                        (ctx["uid"], ORE, acces_id))
            jurnal_actiuni.actiune(cab, "a dat acordul pentru vederea de suport, %s" % cate(ORE, "oră", "ore"))
        else:
            _inchide(cur, acces_id, ctx["uid"])
            jurnal_actiuni.actiune(cab, "a oprit vederea de suport" if s["stare"] == "aprobat" else "a refuzat vederea de suport")
    return {"ok": True}
