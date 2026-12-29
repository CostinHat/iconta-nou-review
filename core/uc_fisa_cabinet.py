# -*- coding: utf-8 -*-
"""core/uc_fisa_cabinet.py — Admin › Cabinete: fișa unui cabinet și starea ANAF a tuturor. [17.5-Z25, AC1034]

Numai administratorul platformei. Nimic contabil al firmelor: numai conturi, folosire, abonament, legături și sesizări. Operatorii apar cu codul; numele
și adresele apar numai la «Date de înregistrare» (cererea cabinetului însuși)."""
import psycopg2.extras as _E

from core import abonament as A
from core import acces_suport, db, erori as _erori, facturare_cabinete as F
from core import audit_automat as _aa
from core.common import cate
from core.jurnal_actiuni import cod_afisat

NOTA_MAX = 1000


def _iso(v):
    return v.isoformat() if v is not None and hasattr(v, "isoformat") else v


def _cabinet(cur, firm_id):
    cur.execute("SELECT id, nume, cui, activ, de_test, creat_la FROM public.accounting_firms WHERE id = %s", (firm_id,))
    r = cur.fetchone()
    if not r:
        raise _erori.Inexistent("Cabinetul nu există.")
    return r


def _inregistrarea(cur, cab):
    """Ce s-a scris la înscriere, neschimbat, lângă valorile de acum. Un câmp care nu se cerea atunci spune asta, nu rămâne gol."""
    cur.execute("SELECT email, nume_cabinet, cui, nume, prenume, telefon, ip, creat_la, confirmata_la, termeni_versiune FROM public.inregistrari_in_asteptare "
                "WHERE firm_id = %s ORDER BY id DESC LIMIT 1", (cab["id"],))
    c = cur.fetchone()
    cur.execute("SELECT email, creat_la, folosita_la FROM public.invitatii_cabinet WHERE firm_id = %s ORDER BY id DESC LIMIT 1", (cab["id"],))
    inv = cur.fetchone()
    cur.execute("SELECT versiune, acceptat_la FROM public.acord_termeni WHERE cabinet_id = %s ORDER BY acceptat_la LIMIT 1", (cab["id"],))
    t = cur.fetchone()
    cur.execute("SELECT nume, prenume, email, telefon FROM public.users WHERE accounting_firm_id = %s AND rol = 'admin_firma' ORDER BY id LIMIT 1", (cab["id"],))
    u = cur.fetchone() or {}
    acum = {"nume_cabinet": cab["nume"], "cui": cab["cui"], "nume": u.get("nume"), "prenume": u.get("prenume"), "email": u.get("email"), "telefon": u.get("telefon")}
    campuri = [("nume_cabinet", "Numele cabinetului"), ("cui", "CUI"), ("nume", "Numele"), ("prenume", "Prenumele"), ("email", "Email"), ("telefon", "Telefon")]
    necerut = "nu s-a cerut la înscriere"
    randuri = []
    for k, et in campuri:
        scris = (c or {}).get(k) or (inv["email"] if inv and k == "email" else None)
        randuri.append({"eticheta": et, "atunci": scris or (necerut if not c else "necompletat"), "acum": acum[k] if acum[k] and acum[k] != scris else None})
    cale = "invitație" if inv else "înregistrare liberă" if c else "creat de iConta.eu"
    fapte = [("Calea", cale), ("Cererea", _iso((c or inv or {}).get("creat_la")) or _iso(cab["creat_la"])),
             ("Confirmarea emailului", _iso((c or {}).get("confirmata_la") or (inv or {}).get("folosita_la")) or necerut),
             ("Termenii acceptați", t["versiune"] if t else (c or {}).get("termeni_versiune") or necerut), ("Acceptați la", _iso(t["acceptat_la"]) if t else necerut),
             ("Adresa IP", (c or {}).get("ip") or necerut)]
    from core import dpa as _dpa   # [17.5-Z28, P8, AC1057] acordul de prelucrare, cu exemplarul de descărcat
    dpa_text, dpa_acceptat = _dpa.fapt_fisa(cur, cab["id"])
    fapte.append(("Acordul de prelucrare (DPA)", dpa_text))
    return {"campuri": randuri, "fapte": [{"eticheta": e, "valoare": v} for e, v in fapte], "dpa_acceptat": dpa_acceptat}


def _utilizatori(cur, firm_id):
    cur.execute("SELECT u.id, o.cod, u.rol, u.activ, u.creat_la, (SELECT max(a.created_at) FROM public.audit_log a WHERE a.user_id = u.id AND a.actiune = 'login') AS intrat "
                "FROM public.users u LEFT JOIN public.operatori o ON o.cont_id = u.id WHERE u.accounting_firm_id = %s AND u.rol IN ('admin_firma', 'angajat') AND u.activ AND NOT u.este_ai ORDER BY o.cod", (firm_id,))   # [17.5-Z6, AC927 C1] oamenii
    return [{"id": r["id"], "cod": cod_afisat(r["cod"]) or "fără cod", "rol": "șef de cabinet" if r["rol"] == "admin_firma" else "asistent", "activ": r["activ"],
             "intrat": _iso(r["intrat"])} for r in cur.fetchall()]


def _anaf(cur, firm_id=None):
    """Conectarea SPV și drepturile pe firme; un rând pe cabinet."""
    cur.execute("""SELECT c.id, c.nume, c.de_test, t.id AS token, t.activ AS conectat, t.refresh_expira,
                          (SELECT count(*) FROM public.spv_cui_acoperit s WHERE s.token_id = t.id AND s.are_drept) AS cu_drept,
                          (SELECT count(*) FROM public.spv_cui_acoperit s WHERE s.token_id = t.id AND s.are_drept IS FALSE) AS fara_drept,
                          (SELECT count(*) FROM public.spv_cui_acoperit s WHERE s.token_id = t.id AND s.are_drept IS NULL AND s.eroare IS NOT NULL) AS erori,
                          (SELECT max(s.ultima_reusita) FROM public.spv_cui_acoperit s WHERE s.token_id = t.id) AS ultima
                   FROM public.accounting_firms c LEFT JOIN LATERAL (SELECT * FROM public.spv_token k WHERE k.accounting_firm_id = c.id ORDER BY k.activ DESC, k.id DESC LIMIT 1) t ON true
                   WHERE %s::integer IS NULL OR c.id = %s ORDER BY c.nume""", (firm_id, firm_id))
    out = []
    for r in cur.fetchall():
        stare = "neconectat" if not r["token"] else "conectat" if r["conectat"] else "deconectat"
        out.append({"id": r["id"], "cabinet": r["nume"], "de_test": r["de_test"], "stare": stare, "expira": _iso(r["refresh_expira"]) if stare == "conectat" else None,
                    "cu_drept": r["cu_drept"], "fara_drept": r["fara_drept"], "erori": r["erori"], "ultima": _iso(r["ultima"])})
    return out


def _efactura(cur, firm_id=None):
    """{cabinet: {trimise, respinse, erori}} în ultimele 30 de zile, din starea trimiterilor fiecărei firme. O firmă fără tabel (în creare) se sare."""
    cur.execute("SELECT t.accounting_firm_id AS cab, t.schema_name AS s FROM public.tenants t WHERE t.activ AND (%s::integer IS NULL OR t.accounting_firm_id = %s) "
                "AND to_regclass(quote_ident(t.schema_name) || '.efactura_trimiteri') IS NOT NULL", (firm_id, firm_id))
    pe = {}
    for r in cur.fetchall():
        cur.execute("SELECT count(*) FILTER (WHERE stare IN ('ok', 'incarcat', 'in_prelucrare')) AS trimise, count(*) FILTER (WHERE stare = 'nok') AS respinse, "
                    "count(*) FILTER (WHERE stare IN ('eroare_upload', 'investigatie')) AS erori FROM \"%s\".efactura_trimiteri "
                    "WHERE mediu = 'prod' AND creat_la > now() - interval '30 days'" % r["s"].replace('"', ""))
        x, y = cur.fetchone(), pe.setdefault(r["cab"], {"trimise": 0, "respinse": 0, "erori": 0})
        for k in y:
            y[k] += x[k]
    return pe


def starea_anaf(ctx):
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        ef = _efactura(cur)
        return {"cabinete": [{**r, "efactura": ef.get(r["id"], {"trimise": 0, "respinse": 0, "erori": 0})} for r in _anaf(cur)]}


def fisa(ctx, firm_id):
    from core.common import azi_ro
    azi = azi_ro()
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cab = _cabinet(cur, firm_id)
        cur.execute("SELECT count(*) FILTER (WHERE activ) AS active, count(*) FILTER (WHERE NOT activ) AS inactive FROM public.tenants WHERE accounting_firm_id = %s", (firm_id,))
        firme = cur.fetchone()
        cur.execute("SELECT count(*) AS n FROM public.users WHERE accounting_firm_id = %s AND rol IN ('admin_firma', 'angajat') AND NOT activ AND NOT este_ai", (firm_id,))   # [17.5-Z6, AC927 C1]
        dezactivati = cur.fetchone()["n"]
        cur.execute("SELECT max(a.created_at) AS ultima, max(a.created_at) FILTER (WHERE a.actiune = 'login') AS intrare FROM public.audit_log a JOIN public.users u ON u.id = a.user_id "
                    "WHERE u.accounting_firm_id = %s AND " + _aa.sql_actiune_omului("a"), (firm_id, *_aa.PARAM_OMULUI))
        folosire = cur.fetchone()
        luna = A.prima_zi(azi)
        contor = F.contor(cur, firm_id, luna)
        cur.execute("SELECT coalesce(sum(c.usd), 0) AS usd, count(*) FILTER (WHERE c.usd IS NULL) AS necunoscute FROM public.consum_ai c JOIN public.tenants t ON t.id = c.tenant_id "
                    "WHERE t.accounting_firm_id = %s AND c.moment >= (%s::timestamp AT TIME ZONE %s)", (firm_id, luna, F.FUS))
        ai = cur.fetchone()
        real = F._cabinete(cur, firm_id)
        urm = F.calcul(cur, real[0], A.plus_luni(luna, 1))[2] if real else []
        g = A.gratuitatea(A.plus_luni(luna, 1), F.gratuitati(cur, firm_id))
        cur.execute("SELECT count(*) AS n, coalesce(sum(total - incasat), 0) AS rest FROM public.facturi_cabinet WHERE cabinet_id = %s AND stare = 'emisa' AND fel <> 'restituire' "
                    "AND incasat < total AND scadenta < %s", (firm_id, azi))
        rest = cur.fetchone()
        cur.execute("SELECT id, subiect, stare, creat_la FROM public.raportari WHERE cabinet_id = %s AND pentru_admin ORDER BY id DESC LIMIT 20", (firm_id,))
        sesizari = [{**r, "creat_la": _iso(r["creat_la"])} for r in cur.fetchall()]
        cur.execute("SELECT id, text, scrisa_la FROM public.note_cabinet WHERE cabinet_id = %s ORDER BY id DESC", (firm_id,))
        note = [{**r, "scrisa_la": _iso(r["scrisa_la"])} for r in cur.fetchall()]
        ef = _efactura(cur, firm_id).get(firm_id, {"trimise": 0, "respinse": 0, "erori": 0})
        return {"cabinet": {**cab, "creat_la": _iso(cab["creat_la"])}, "inregistrare": _inregistrarea(cur, cab), "utilizatori": _utilizatori(cur, firm_id), "dezactivati": dezactivati,
                "folosire": {"firme_active": firme["active"], "firme_inactive": firme["inactive"], "documente_ai": contor["documente"], "ultima_activitate": _iso(folosire["ultima"]),
                             "ultima_intrare": _iso(folosire["intrare"])},
                "ai": {"cost_usd": str(ai["usd"]), "necunoscute": ai["necunoscute"], "venit_lei": str(contor["lei"])},
                "abonament": {"se_factureaza": bool(real), "urmatoarea": str(A.total(urm)), "gratuit": {"pana_la": _iso(g.pana_la)} if g else None, "restante": rest["n"],
                              "rest_lei": str(rest["rest"])},
                "anaf": {**_anaf(cur, firm_id)[0], "efactura": ef}, "sesizari": sesizari, "note": note, "suport": acces_suport.starea(cur, firm_id)}


def nota_adauga(ctx, firm_id, text):
    text = (text or "").strip()
    if not text or len(text) > NOTA_MAX:
        m = "Scrie nota." if not text else "Nota are cel mult %s." % cate(NOTA_MAX, "caracter", "caractere")
        raise _erori.DateInvalide({"mesaj": m, "erori_campuri": [{"camp": "nota", "mesaj": m}]})
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        _cabinet(cur, firm_id)
        cur.execute("INSERT INTO public.note_cabinet (cabinet_id, text, scrisa_de) VALUES (%s, %s, %s)", (firm_id, text, ctx["uid"]))
    return {"ok": True}


def resetare_acces(ctx, firm_id, uid):
    """Linkul de resetare pleacă la adresa utilizatorului, pe drumul «Am uitat parola». Administratorul nu vede și nu alege parola."""
    from types import SimpleNamespace
    from core import uc_public
    with db.get_conn() as conn, conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT email, activ FROM public.users WHERE id = %s AND accounting_firm_id = %s AND rol IN ('admin_firma', 'angajat')", (uid, firm_id))
        u = cur.fetchone()
    if not u:
        raise _erori.Inexistent("Utilizatorul nu este al acestui cabinet.")
    if not u["activ"]:
        raise _erori.DateInvalide("Contul este dezactivat. Îl reactivează șeful de cabinet, din Asistenți.")
    uc_public.reset_parola_cere(SimpleNamespace(email=u["email"]))
    return {"ok": True}
