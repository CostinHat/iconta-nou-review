# -*- coding: utf-8 -*-
"""core/uc_asistent_ai.py — [17.5-Z6, AC927] corpurile rutelor asistentului AI (stratul use-case: tranzacția e aici, refuzul pleacă ca
`EroareDeDomeniu`, HTTP-ul îl traduce în `main.py`). Fiecare rută nouă are excepția AC927 în `core/test_fara_functii_noi.py`."""
import datetime

from core import asistent_ai as AI
from core import db
from core import erori as _erori


def _cabinet(ctx):
    if not ctx.get("firm"):
        raise _erori.FaraDrept("Numai șeful cabinetului gestionează asistentul AI.")
    return ctx["firm"]


def _luna(luna):
    if not luna:
        return AI.luna_ro(datetime.datetime.now(datetime.timezone.utc))
    try:
        d = datetime.date.fromisoformat(str(luna)[:10])
    except ValueError:
        raise _erori.CerereGresita("Luna se scrie AAAA-LL-01.")
    return d.replace(day=1)


def stare(ctx):
    cab = _cabinet(ctx)
    with db.get_conn() as conn, AI._cur(conn) as cur:
        AI._cere_sef(cur, cab, ctx["uid"])
        return AI.json_sigur(AI.stare_cabinet(cur, cab))


def _scrie(fn, ctx, *a):
    cab = _cabinet(ctx)
    with db.get_conn() as conn:
        rez = fn(conn, cab, ctx["uid"], *a)
        conn.commit()
    return dict(rez, ok=True)


def creeaza(ctx):
    return _scrie(AI.creeaza, ctx)


def opreste(ctx):
    return _scrie(AI.opreste, ctx)


def reactiveaza(ctx):
    return _scrie(AI.reactiveaza, ctx)


def aloca(tenant_id, ctx):
    return _scrie(AI.aloca, ctx, tenant_id)


def dezaloca(tenant_id, ctx):
    return _scrie(AI.dezaloca, ctx, tenant_id)


def accepta_acord(tenant_id, date, ctx):
    return _scrie(AI.accepta_acord, ctx, tenant_id, (date or {}).get("versiune"), (date or {}).get("text_sha256"))


def retrage_acord(tenant_id, ctx):
    return _scrie(AI.retrage_acord, ctx, tenant_id)


def plafon(tenant_id, date, ctx):
    """Plafonul suplimentului AI al firmei pe lună, în lei (implicit luna curentă, ora României)."""
    cab, d = _cabinet(ctx), date or {}
    try:
        with db.get_conn() as conn:
            bani = AI.seteaza_plafon(conn, cab, ctx["uid"], tenant_id, _luna(d.get("luna")), d.get("lei", "0"))
            conn.commit()
    except ValueError as e:
        raise _erori.CerereGresita(str(e))
    return {"ok": True, "plafon_bani": bani}


def cere(tenant_id, date, ctx):
    """Cererea șefului: un document anume, «peste noapte» ori «imediat» (cu prețul și plafonul verificate înainte)."""
    cab = _cabinet(ctx)
    d = date or {}
    with db.get_conn() as conn:
        rez = AI.primeste(conn, cab, tenant_id, d.get("tip"), int(d.get("document_id") or 0), d.get("nivel") or "noapte", ceruta_de=ctx["uid"])
        conn.commit()
    if rez.get("refuz"):
        raise AI.Refuz(rez["refuz"])
    return {"ok": True, "lucrare_id": rez["id"], "stare": rez["stare"], "termen": rez["termen"].isoformat(), "motiv": rez.get("motiv")}


def _firma_accesibila(conn, tenant_id, ctx):
    """Documentul lăsat omului e accesibil numai celor care au acces la firma lui (aceeași regulă ca restul rutelor firmei)."""
    from core import auth_api
    if not auth_api.schema_tenant(conn, ctx["uid"], tenant_id):
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")


def la_om(tenant_id, ctx):
    with db.get_conn() as conn, AI._cur(conn) as cur:
        _firma_accesibila(conn, tenant_id, ctx)
        return {"ok": True, "lucrari": AI.json_sigur(AI.coada_om(cur, tenant_id))}


def rezolva(tenant_id, lucrare_id, ctx):
    with db.get_conn() as conn:
        _firma_accesibila(conn, tenant_id, ctx)
        rez = AI.rezolva_om(conn, lucrare_id, ctx["uid"], tenant_id)
        conn.commit()
    return dict(rez, ok=True)


def comutator(date, ctx):
    with db.get_conn() as conn:
        cid = AI.seteaza_comutator(conn, ctx["uid"], bool((date or {}).get("pornit")), (date or {}).get("motiv") or "")
        conn.commit()
    return {"ok": True, "id": cid}
