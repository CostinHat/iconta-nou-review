# -*- coding: utf-8 -*-
"""USE_CASE — corpurile rutelor `/firme`.

[P7 · valul use-case, 13.09.2026] Corpurile au plecat din `main.py` VERBATIM, cu tranzactiile lor
cu tot: `with db.get_conn()` se deschide aici, in stratul care detine unitatea de lucru, nu in
stratul HTTP. `HTTPException(cod, mesaj)` a devenit `_erori.<Clasa>(mesaj)`; codul se pune la loc
in invelisul din `main.py`, dintr-o harta fixa. Mesajul si ordinea efectelor sunt neatinse.
"""
from core import db, auth_api
from core import erori as _erori
from core import uc_comun as _uc_comun


def firma_verificari(tenant_id, an, luna, ctx):
    """[P7 · use-case] Corpul rutei `/firme/{tenant_id}/verificari`; docstringul ei a ramas in stratul HTTP."""
    _uc_comun._cere_perioada(an, luna)
    with db.get_conn() as conn:
        schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")
    return _uc_comun._verificari_contabile(schema, an, luna)  # cf_verificari_v1


# ── [17.5-Z14, AC378] cardul «Audit» al firmei (core/audit_statutar.py) ──────────────────────────────────────────────────────────────────
def _schema_audit(conn, ctx, tenant_id):
    schema = auth_api.schema_tenant(conn, ctx["uid"], tenant_id)
    if not schema:
        raise _erori.Inexistent("Firma nu există sau nu ai acces la ea.")
    return schema


def _exercitiu_audit(v):
    import datetime
    try:
        an = int(str(v if v is not None else "").strip())
    except ValueError:
        raise _erori.DateInvalide("Alege exercițiul (anul).")
    if not 2000 <= an <= datetime.date.today().year:
        raise _erori.DateInvalide("Exercițiul %s nu e un exercițiu încheiat ori în curs." % an)
    return an


def audit_citeste(tenant_id, exercitiu, categorie, ctx):
    """[AC378] Încadrarea exercițiului, termenul situațiilor financiare cu raportul de audit, fișa auditorului și cererile. Citește."""
    import datetime
    from core import audit_statutar as _au
    an = _exercitiu_audit(exercitiu)
    with db.get_conn() as conn:
        schema = _schema_audit(conn, ctx, tenant_id)
    with db.get_conn(schema) as conn:
        rez = _au.incadrare(conn, schema, an, categorie or "")
        with conn.cursor() as cur:
            activ, fisa, cereri = _au.fisa_si_cereri(cur, tenant_id, an)
    termen, mutat = _au.termen_situatii(an)
    azi = datetime.date.today().year
    rez.update({"activ": activ, "neactiv": None if activ else _au.NEACTIV, "fisa": fisa, "cereri": cereri, "stari": list(_au.STARI),
                "termen_situatii": termen.isoformat(), "termen_mutat": mutat,
                "categorii": [{"cod": k, "eticheta": v[0], "temei": v[1]} for k, v in _au.CATEGORII.items()],
                "exercitii": list(range(azi, azi - 11, -1))})
    return rez


def _scrie_audit(tenant_id, ctx, fn):
    from core import audit_statutar as _au
    with db.get_conn() as conn:
        _schema_audit(conn, ctx, tenant_id)
        with conn.cursor() as cur:
            try:
                return fn(_au, cur)
            except LookupError as e:
                if isinstance(e, KeyError):
                    raise _erori.Inexistent(e.args[0])
                raise _erori.Conflict(str(e))
            except ValueError as e:
                raise _erori.DateInvalide(str(e))


def audit_salveaza_fisa(tenant_id, exercitiu, corp, ctx):
    """[AC378] Fișa auditorului pe exercițiu (nume, nr. ASPAAS, contract); evenimentul îl scrie jurnalul acțiunilor (ruta fișei)."""
    an = _exercitiu_audit(exercitiu)
    return _scrie_audit(tenant_id, ctx, lambda au, cur: au.salveaza_fisa(cur, tenant_id, an, corp or {}))


def audit_adauga_cerere(tenant_id, corp, ctx):
    """[AC378] O cerere a auditorului (obiect, termen), în starea «de trimis»; documentul evenimentului = cererea."""
    from core import jurnal_actiuni
    an = _exercitiu_audit((corp or {}).get("exercitiu"))

    def fa(au, cur):
        r = au.adauga_cerere(cur, tenant_id, an, corp or {})
        jurnal_actiuni.document("cereri", r["id"])
        return r
    return _scrie_audit(tenant_id, ctx, fa)


def audit_stare_cerere(tenant_id, cerere_id, corp, ctx):
    """[AC378] Starea cererii: «de trimis», «trimis», «închis» (aceeași stare = nimic scris, niciun eveniment)."""
    return {"schimbat": _scrie_audit(tenant_id, ctx, lambda au, cur: au.schimba_starea(cur, tenant_id, cerere_id, (corp or {}).get("stare")))}


def audit_dosar(tenant_id, exercitiu, ctx):
    """[AC378] Dosarul de audit al exercițiului (ZIP): (nume, octeți). Citește."""
    from core import audit_statutar as _au
    an = _exercitiu_audit(exercitiu)
    with db.get_conn() as conn:
        schema = _schema_audit(conn, ctx, tenant_id)
    with db.get_conn(schema) as conn:
        return _au.dosar(conn, schema, tenant_id, an)
