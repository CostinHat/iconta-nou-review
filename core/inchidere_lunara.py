# -*- coding: utf-8 -*-
"""core/inchidere_lunara.py — «Închidere lunară 6xx/7xx pe 121» (17.5-K1, AC530, sesizarea 3578, 15:05).

Opțiunea firmei (`firma_profil.inchidere_lunara_121`, oprită inițial, numai în partidă dublă). Cu ea activă, „Blochează luna” scrie ÎNAINTE
de blocare o singură notă echilibrată, validată, la ultima zi a lunii, din soldurile conturilor 6 / 7 la acea zi (notele validate + soldurile
de preluare, `bilant_api.sold_la`): `121 = 6xx` pentru cheltuieli, `7xx = 121` pentru venituri, iar soldul pe latura cealaltă (609, 709,
711 debitor …) invers — aceeași regulă ca închiderea anului (`motor.inchidere_din_solduri`; OMFP 1802/2014, funcțiunea contului 121).
După notă, clasele 6 / 7 au sold zero, iar 121 crește cu rezultatul lunii (profitul pe credit, pierderea pe debit).

Redeschiderea lunii („Deblochează luna”, cu motiv) scrie stornarea notei (aceleași linii, cu minus), validată, la aceeași dată, legată de
nota închiderii în `perioade_inchideri` (rândul „redeschisa” poartă `nota_inchidere_id` + `nota_storno_id`): soldurile de dinainte se
restabilesc, iar o nouă blocare închide valorile de atunci (cu corecturile făcute între timp).

Fără dublare: nota se calculează din solduri, deci o a doua blocare a aceleiași luni, decembrie urmat de închiderea anului (`inchidere_an`),
sau anul închis înainte de blocarea lui decembrie găsesc clasele 6 / 7 deja la zero și nu scriu nimic. Opțiunea oprită lasă blocarea
exact ca înainte; închiderile istorice rămân fără note (nu se fabrică nimic pentru lunile blocate înainte de opțiune).
"""
import datetime

from core import bilant_api as _ba
from core import motor as _m
from core import repo_contabilitate as _rc

SURSA = "inchidere_luna"
DESCRIERE = "Închiderea lunară a conturilor de venituri și cheltuieli în 121 la %s"
DESCRIERE_STORNO = "Stornarea închiderii lunare în 121 la %s (luna redeschisă)"


def ultima_zi(an, luna):
    return datetime.date(an + (luna == 12), luna % 12 + 1, 1) - datetime.timedelta(days=1)


def activa(cur, schema):
    """Opțiunea e pornită pe firmă, iar firma ține partidă dublă."""
    from core.migrare_api import regim_contabil as _regim
    cur.execute(f"SELECT inchidere_lunara_121, tip_firma FROM {schema}.firma_profil WHERE id = 1")
    r = cur.fetchone()
    if not r:
        return False
    v, tip = (r["inchidere_lunara_121"], r["tip_firma"]) if isinstance(r, dict) else r
    return bool(v) and _regim(tip) == "dubla"


def propunere(cur, schema, an, luna):
    """Liniile notei de închidere a lunii, din soldurile la ultima zi (calcul, nimic scris): [{debit, credit, suma}]. Gol = nimic de
    închis (clasele 6 / 7 la zero) sau lună dinaintea soldurilor de preluare. [AC857] La entitatea fără scop patrimonial (norma «ONG»)
    rezultatul se închide separat: 1211 pentru activitățile fără scop patrimonial, 1213 pentru cele economice (`_propunere_ong`)."""
    s = _ba.sold_la(cur, schema, ultima_zi(an, luna))
    if not s:
        return []
    if _e_ong(cur, schema):
        return _propunere_ong(cur, schema, s, ultima_zi(an, luna))
    return _m.inchidere_din_solduri(s)


CONT_AFSP, CONT_ECONOMIC = "1211", "1213"
TEMEI_ONG = ("OMFP 3103/2017, funcțiunea conturilor 1211 (excedentul sau deficitul activităților fără scop patrimonial) și 1213 (profitul "
             "sau pierderea activităților economice)")


def _e_ong(cur, schema):
    from core import plan_omfp as _po
    cur.execute(f"SELECT baza_contabila FROM {schema}.firma_profil WHERE id = 1")
    r = cur.fetchone()
    return _po.e_ong((r["baza_contabila"] if isinstance(r, dict) else r[0]) if r else None)


def _parte_afsp(cur, schema, zi):
    """[AC857] {cont de cheltuieli: partea AFSP a soldului de închis} din liniile repartizate pe activități (AFSP 100%, economic 0%, comun cu
    procentul cheii), pe fereastra de după ultima închidere lunară încă în vigoare (lunile închise au clasa 6 la zero). O linie de cheltuieli
    fără activitate documentată oprește închiderea: refuz numit, cu liniile, nimic scris."""
    from decimal import Decimal, ROUND_HALF_UP
    from core import jurnal_api as _j
    cur.execute(f"SELECT id FROM public.tenants WHERE schema_name = %s", (schema,))
    r = cur.fetchone()
    tenant_id = (r["id"] if isinstance(r, dict) else r[0]) if r else None
    cur.execute(f"""SELECT max(i.data) AS d FROM {schema}.inregistrari i
                     WHERE i.sursa = 'inchidere_luna' AND i.status = 'validata' AND i.data < %s
                       AND NOT EXISTS (SELECT 1 FROM {schema}.perioade_inchideri q WHERE q.nota_inchidere_id = i.id AND q.nota_storno_id IS NOT NULL)
                       AND i.descriere NOT LIKE 'Stornarea%%'""", (zi,))
    r = cur.fetchone()
    dupa = (r["d"] if isinstance(r, dict) else r[0]) if r else None
    are = _j.tabela_repartizari(cur)
    cur.execute(f"""SELECT l.id, l.cont_debit, l.cont_credit, l.suma, i.data, i.document_ref{", r.procent_afsp" if are else ", NULL"}
                      FROM {schema}.inregistrari_linii l JOIN {schema}.inregistrari i ON i.id = l.inregistrare_id
                      {"LEFT JOIN public.ong_repartizari r ON r.tenant_id = %(t)s AND r.linie_id = l.id" if are else ""}
                     WHERE i.status = 'validata' AND i.data <= %(zi)s AND (%(dupa)s::date IS NULL OR i.data > %(dupa)s::date)
                       AND COALESCE(i.sursa, '') <> 'inchidere_luna'
                       AND (split_part(l.cont_debit, '.', 1) LIKE '6%%' OR split_part(l.cont_credit, '.', 1) LIKE '6%%')
                     ORDER BY i.data, l.id""", {"t": tenant_id, "zi": zi, "dupa": dupa})
    parte, lipsa = {}, []
    for rr in cur.fetchall():
        lid, deb, cre, suma, data, doc, proc = tuple(rr.values()) if isinstance(rr, dict) else tuple(rr)
        if proc is None:
            from core.pdf_util import bani as _bani_ro, data_ro as _data_ro   # DS cap.4 / cap.6: suma și data pentru om, sursa unică
            lipsa.append("%s = %s, %s lei, %s%s" % (deb, cre, _bani_ro(suma), _data_ro(data), (", document " + doc) if doc else ""))
            continue
        afsp = (Decimal(str(suma)) * Decimal(str(proc)) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if str(deb).startswith("6"):
            parte[deb] = parte.get(deb, Decimal("0")) + afsp
        if str(cre).startswith("6"):
            parte[cre] = parte.get(cre, Decimal("0")) - afsp
    if lipsa:
        raise ValueError("Închiderea lunii cere repartizarea cheltuielilor pe activități (AFSP, economic sau comun cu cheia documentată), "
                         "în detaliul notei din Registrul jurnal. Fără activitate: " + "; ".join(lipsa[:10])
                         + ("; și încă %d" % (len(lipsa) - 10) if len(lipsa) > 10 else "") + ".")
    return parte


def _propunere_ong(cur, schema, solduri, zi):
    """[AC857] Închiderea claselor 6 / 7 la entitatea fără scop patrimonial: veniturile grupei 73 în 1211, celelalte venituri în 1213;
    cheltuielile după activitatea fiecărei linii (partea AFSP în 1211, restul în 1213). Soldul pe latura cealaltă se închide invers."""
    from decimal import Decimal
    from core import plan_omfp as _po
    parte = _parte_afsp(cur, schema, zi)
    _po.asigura_plan_ong(cur, schema)   # 1211 / 1213 în planul firmei, înaintea notei care le folosește
    out = []
    def _pune(ct, rezultat, net):   # net > 0 = sold debitor de închis
        if net > 0:
            out.append({"debit": rezultat, "credit": ct, "suma": net, "temei": TEMEI_ONG})
        elif net < 0:
            out.append({"debit": ct, "credit": rezultat, "suma": -net, "temei": TEMEI_ONG})
    for ct in sorted(solduri or {}):
        if str(ct)[:1] not in "67":
            continue
        d, cr = solduri[ct]
        net = Decimal(str(d or 0)) - Decimal(str(cr or 0))
        if str(ct)[:1] == "7":
            _pune(ct, CONT_AFSP if str(ct).startswith("73") else CONT_ECONOMIC, net)
            continue
        afsp = parte.get(ct, Decimal("0"))
        _pune(ct, CONT_AFSP, afsp)
        _pune(ct, CONT_ECONOMIC, net - afsp)
    return out


def _valideaza(conn, schema, nid):
    from core import jurnal_api as _j
    r = _j.valideaza(conn, schema, nid)
    if not r or r.get("eroare"):
        raise ValueError("Nota de închidere lunară nu s-a putut valida: %s" % ((r or {}).get("eroare") or "notă inexistentă"))


def inchide(conn, schema, an, luna):
    """Scrie și validează nota de închidere a lunii, dacă opțiunea e activă și clasele 6 / 7 au sold. Tranzacția apelantului (blocarea lunii).
    -> {"nota_id", "linii", "rezultat"} sau None (opțiunea oprită / nimic de închis)."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        if not activa(cur, schema):
            return None
        linii = propunere(cur, schema, an, luna)
        if not linii:
            return None
        zi = ultima_zi(an, luna)
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status)
                        VALUES (%s, %s, 'inchidere_luna', 'ciorna') RETURNING id""", (zi, DESCRIERE % zi.strftime("%d.%m.%Y")))   # sursa = SURSA
        r = cur.fetchone()
        nid = r["id"]
        _rc._cu_document_intern(cur, schema, "nota_calcul", zi, r)
        for n in linii:
            _rc.adauga_linie(cur, schema, nid, n["debit"], n["credit"], n["suma"])
    _valideaza(conn, schema, nid)
    rez = sum(((n["suma"] if n["credit"] in ("121", CONT_AFSP, CONT_ECONOMIC) else -n["suma"]) for n in linii), 0)
    return {"nota_id": nid, "linii": [{"debit": n["debit"], "credit": n["credit"], "suma": str(n["suma"])} for n in linii], "rezultat": str(rez)}


def leaga_actul(conn, schema, an, luna, actiune, nota_inchidere_id=None, nota_storno_id=None):
    """Actul de închidere / redeschidere tocmai consemnat (`migrare_inchideri.scrie`, ultimul rând al lunii cu acțiunea lui, aceeași tranzacție)
    primește notele lui: nota închiderii lunare și, la redeschidere, stornarea ei."""
    if nota_inchidere_id is None and nota_storno_id is None:
        return
    with conn.cursor() as cur:
        cur.execute(f"""UPDATE {schema}.perioade_inchideri SET nota_inchidere_id = %s, nota_storno_id = %s
                         WHERE id = (SELECT max(id) FROM {schema}.perioade_inchideri WHERE an = %s AND luna = %s AND actiune = %s)""",
                    (nota_inchidere_id, nota_storno_id, an, luna, actiune))


def nota_de_stornat(cur, schema, an, luna):
    """Nota de închidere a lunii încă nestornată (ultima închidere cu notă, fără redeschiderea ei cu storno), sau None."""
    cur.execute(f"""SELECT p.nota_inchidere_id FROM {schema}.perioade_inchideri p
                     WHERE p.an = %s AND p.luna = %s AND p.actiune = 'inchisa' AND p.nota_inchidere_id IS NOT NULL
                       AND NOT EXISTS (SELECT 1 FROM {schema}.perioade_inchideri q
                                        WHERE q.nota_inchidere_id = p.nota_inchidere_id AND q.nota_storno_id IS NOT NULL)
                     ORDER BY p.cand DESC LIMIT 1""", (an, luna))
    r = cur.fetchone()
    return (r["nota_inchidere_id"] if isinstance(r, dict) else r[0]) if r else None


def storneaza(conn, schema, an, luna):
    """La redeschiderea lunii (după deblocare, în tranzacția apelantului): stornarea notei de închidere, validată, la aceeași dată.
    -> {"nota_inchidere_id", "nota_storno_id"} sau None (luna n-a fost închisă cu notă)."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        nid = nota_de_stornat(cur, schema, an, luna)
        if not nid:
            return None
        cur.execute(f"SELECT data FROM {schema}.inregistrari WHERE id = %s", (nid,))
        zi = cur.fetchone()["data"]
        cur.execute(f"SELECT cont_debit, cont_credit, suma FROM {schema}.inregistrari_linii WHERE inregistrare_id = %s ORDER BY id", (nid,))
        linii = cur.fetchall()
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status)
                        VALUES (%s, %s, 'inchidere_luna', 'ciorna') RETURNING id""", (zi, DESCRIERE_STORNO % zi.strftime("%d.%m.%Y")))   # sursa = SURSA
        r = cur.fetchone()
        sid = r["id"]
        _rc._cu_document_intern(cur, schema, "nota_calcul", zi, r)
        for l in linii:
            _rc.adauga_linie(cur, schema, sid, l["cont_debit"], l["cont_credit"], -l["suma"])
    _valideaza(conn, schema, sid)
    return {"nota_inchidere_id": nid, "nota_storno_id": sid}
