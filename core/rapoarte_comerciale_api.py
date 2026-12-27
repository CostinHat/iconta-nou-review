# -*- coding: utf-8 -*-
"""core/rapoarte_comerciale_api.py — F144 v1: rapoarte comerciale READ-ONLY.

Perimetru v1 (agreat 17.07.2026): doar ce se poate construi corect pe schema
actuala, citind exclusiv din `facturi`. Trei rapoarte:
  - vanzari pe PARTENER (net, pe perioada);
  - durata medie de incasare (din data reala a decontarii, nu platita_la);
  - fisa client/furnizor (facturi + decontat + sold, pe un partener).

NU livreaza profit-pe-produs / vanzari-pe-articol / vanzari-pe-agent: vanzarea
si descarcarea gestiunii sunt acte deconectate prin design (miscari_stoc fara
factura_id; factura_linii fara articol_id). Vezi DECIZII.md 17.07 "F144 profit-
pe-produs RAMAS DESCHIS" + DE_FACUT.md CARENTE pct.4.

Conventia de sold/storno e IDENTICA cu core/reconciliere_api.py (sursa unica):
  sold = COALESCE(total_lei,total) - decontat + storno.
  storno = facturi cu storno_din_id setat, cu totaluri NEGATIVE (linii negate);
  se exclud din randul principal si se aduna inapoi (negative -> reduc valoarea).
  decontat emise = SUM linii cu cont_credit=4111; primite = cont_debit=401.
"""
import json
from decimal import Decimal
from psycopg2.extras import RealDictCursor
from core import chei_unice as _chei   # [lotul 10, C73 / U2] numele dublat -> NUME_EXISTA și la cursă, nu 500

CONT_CLIENTI, CONT_FURNIZORI = "4111", "401"

# F145: vocabular FIX de tipuri de raport salvabile (mirror al CHECK-ului din
# migrare_rapoarte_salvate.DDL). O litera gresita ar face varianta orfana -> se
# verifica la scriere, nu se accepta text liber.
TIPURI_RAPORT = {"comercial"}


def _f(v):
    """Decimal/None -> float rotunjit la 2 zecimale (afisare prin bani() in UI)."""
    return round(float(v or 0), 2)  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5


def vanzari_pe_partener(conn, schema, de, pana):
    """Vanzari NETE (fara TVA) grupate pe partener, pe perioada [de, pana].
    Doar facturi EMISE tip='factura', fara anulate/storno; storno-ul aferent
    se scade (net negativ). Sortare descrescatoare dupa net."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""
            SELECT f.tert_cui AS cui,
                   MAX(f.tert_nume) AS nume,
                   COUNT(*) AS nr,
                   SUM(
                     (COALESCE(f.total_lei, f.total) - COALESCE(f.tva_lei, f.tva))
                     + COALESCE((SELECT SUM(COALESCE(st.total_lei, st.total)
                                          - COALESCE(st.tva_lei, st.tva))
                                 FROM {schema}.facturi st
                                 WHERE st.storno_din_id = f.id), 0)
                   ) AS net
            FROM {schema}.facturi f
            WHERE f.directie = 'emisa' AND f.tip = 'factura'
              AND f.status NOT IN ('anulata', 'storno')
              AND f.storno_din_id IS NULL
              AND f.data_emitere BETWEEN %s AND %s
            GROUP BY f.tert_cui
            ORDER BY net DESC NULLS LAST
        """, (de, pana))
        randuri = [{"cui": r["cui"], "nume": r["nume"] or "(fara nume)",
                    "nr": r["nr"], "net": _f(r["net"])} for r in cur.fetchall()]
    total = _f(sum(Decimal(str(r["net"])) for r in randuri))
    return {"parteneri": randuri, "total_net": total}


def durata_medie_incasare(conn, schema, de, pana):
    """Durata medie (zile) de la emitere la incasarea EFECTIVA, pe facturi emise
    din perioada care sunt integral incasate. Data incasarii = ultima decontare
    (nota cu cont_credit=4111), NU `platita_la` (care prinde doar platile online
    prin provider si ar da un numar partinitor).
    [lotul 10, 428, decizia Costin „Construiesc acum”] decontarea = și compensarea (nota 401 = 4111 legată de factură prin `compensari`,
    `compensari_api.nota_de_compensare`): HG 1/2016 pct.26 alin.(7) — încasarea se face și prin „compensarea”."""
    from core import compensari_api as _cz
    stinge = _cz.nota_stinge_factura("i", "f.id", f"{schema}.")   # [lotul 12, C153] și chitanța veche, nu numai nota legată / compensarea
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""
            WITH e AS (
              SELECT f.id, f.data_emitere,
                     COALESCE(f.total_lei, f.total)
                       - COALESCE((SELECT SUM(l.suma)
                                   FROM {schema}.inregistrari i
                                   JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                                   WHERE {stinge} AND l.cont_credit = %s), 0)
                       + COALESCE((SELECT SUM(COALESCE(st.total_lei, st.total))
                                   FROM {schema}.facturi st
                                   WHERE st.storno_din_id = f.id), 0) AS sold,
                     (SELECT MAX(i.data)
                        FROM {schema}.inregistrari i
                        JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                        WHERE {stinge} AND l.cont_credit = %s) AS data_incasare
              FROM {schema}.facturi f
              WHERE f.directie = 'emisa' AND f.tip = 'factura'
                AND f.status NOT IN ('anulata', 'storno')
                AND f.storno_din_id IS NULL
                AND f.data_emitere BETWEEN %s AND %s
            )
            SELECT AVG(data_incasare - data_emitere) AS zile, COUNT(*) AS nr
            FROM e
            WHERE data_incasare IS NOT NULL AND sold <= 0.01
        """, (CONT_CLIENTI, CONT_CLIENTI, de, pana))
        r = cur.fetchone() or {}
    zile = r.get("zile")
    return {"zile_medii": round(float(zile), 1) if zile is not None else None,  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
            "nr_facturi": r.get("nr") or 0}


def lista_parteneri(conn, schema):
    """Partenerii distincti din facturi (ambele directii), pentru selectorul de fisa.
    [lotul 11, decizia 10.3 pct.4] un partener = CUI-ul în forma păstrată (`cui_forma`): „RO14399840” de pe o factură veche și
    „14399840” de pe una nouă sunt același partener, nu două rânduri în selector."""
    from core import cui_forma as _cf, nomenclator_status_factura as _nsf
    k = _cf.SQL.format(c="tert_cui")
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # [lotul 12, 252] ca rapoartele: fără facturile preluate (`clauza_fara_sold_preluat`)
        cur.execute(f"""
            SELECT {k} AS cui, MAX(tert_nume) AS nume
            FROM {schema}.facturi
            WHERE {k} <> '' AND {_nsf.clauza_fara_sold_preluat(None)}
            GROUP BY {k}
            ORDER BY MAX(tert_nume)
        """)
        return [{"cui": r["cui"], "nume": r["nume"] or r["cui"]} for r in cur.fetchall()]


def fisa_partener(conn, schema, cui, de, pana):
    """Fisa unui partener (dupa CUI): facturile lui (ambele directii) din perioada,
    fiecare cu decontat si sold (conventia reconciliere), + sumar. Read-only.
    [lotul 10, 428] decontat = și compensarea (ca `reconciliere_api.facturi_deschise`, `compensari_api.nota_de_compensare`).
    [lotul 12, C181, clasa 443.1] fiecare factură poartă și `serie`: ecranul afișează „F1A nr. 3” (`numarCuSerie(r.serie, r.numar)`)."""
    from core import compensari_api as _cz, cui_forma as _cf   # [lotul 11, 10.3 pct.4] partenerul în forma păstrată a CUI-ului
    from core import facturi as _fc_tp   # [lotul 13, 546] totalul de plată: factura primită cu taxare inversă, fără TVA-ul beneficiarului
    stinge = _cz.nota_stinge_factura("i", "f.id", f"{schema}.")   # [lotul 12, C153] și chitanța veche, nu numai nota legată / compensarea
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""
            SELECT f.id, f.serie, f.numar, f.data_emitere, f.directie, f.tert_nume,
                   {_fc_tp.SQL_TOTAL_DE_PLATA_LEI.format(a='f')} AS total,   -- [lotul 13, 546]
                   COALESCE((SELECT SUM(CASE
                                 WHEN (f.directie='emisa' AND split_part(l.cont_credit,'.',1)=%s)
                                   OR (f.directie='primita' AND split_part(l.cont_debit,'.',1) IN (%s,'404')) THEN l.suma
                                 WHEN (f.directie='emisa' AND split_part(l.cont_debit,'.',1)=%s AND left(l.cont_credit,3) IN ('512','531'))
                                   OR (f.directie='primita' AND split_part(l.cont_credit,'.',1) IN (%s,'404') AND left(l.cont_debit,3) IN ('512','531'))
                                   THEN -l.suma ELSE 0 END)
                             FROM {schema}.inregistrari i
                             JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                             WHERE {stinge}), 0) AS decontat,
                   COALESCE((SELECT SUM(COALESCE(st.total_lei, st.total))
                             FROM {schema}.facturi st
                             WHERE st.storno_din_id = f.id), 0) AS storno
            FROM {schema}.facturi f
            WHERE {_cf.SQL.format(c="f.tert_cui")} = %s AND f.tip = 'factura'
              AND f.status NOT IN ('anulata', 'storno')
              AND f.storno_din_id IS NULL
              AND f.data_emitere BETWEEN %s AND %s
            ORDER BY f.data_emitere, f.id
        """, (CONT_CLIENTI, CONT_FURNIZORI, CONT_CLIENTI, CONT_FURNIZORI, _cf.stocare(cui) or "", de, pana))
        facturi = []
        s_fact = s_dec = s_sold = Decimal("0")
        nume = None
        for r in cur.fetchall():
            nume = nume or r["tert_nume"]
            total = Decimal(r["total"] or 0)
            dec = Decimal(r["decontat"] or 0)
            sold = total - dec + Decimal(r["storno"] or 0)
            s_fact += total; s_dec += dec; s_sold += sold
            facturi.append({
                "id": r["id"], "serie": r["serie"], "numar": r["numar"],
                "data": r["data_emitere"].isoformat() if r["data_emitere"] else None,
                "directie": r["directie"], "total": _f(total),
                "decontat": _f(dec), "sold": _f(sold),
                # [AC993.1] documentul cu minus nestins nu e „achitat”: rămâne de compensat ori de restituit
                "stare": "in_minus" if sold < 0 else "achitata" if sold == 0 else "deschisa",
            })
    return {"partener": {"cui": cui, "nume": nume or cui},
            "facturi": facturi,
            "sumar": {"nr": len(facturi), "facturat": _f(s_fact),
                      "decontat": _f(s_dec), "sold": _f(s_sold)}}


# ---- F145: variante de raport salvate (ale firmei, partajate) ----

def variante(conn, schema, tip_raport):
    """Variantele salvate ale firmei pentru un tip de raport, cu autorul (creat_de).
    Autorul se afiseaza ca sa nu se calce doi utilizatori pe acelasi nume."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""
            SELECT r.id, r.nume, r.filtru,
                   COALESCE(NULLIF(TRIM(CONCAT_WS(' ', u.prenume, u.nume)), ''), u.email) AS autor
            FROM {schema}.rapoarte_salvate r
            LEFT JOIN public.users u ON u.id = r.creat_de
            WHERE r.tip_raport = %s
            ORDER BY r.nume
        """, (tip_raport,))
        return [{"id": r["id"], "nume": r["nume"], "filtru": r["filtru"] or {},
                 "autor": r["autor"] or "(necunoscut)"} for r in cur.fetchall()]


def salveaza_varianta(conn, schema, tip_raport, nume, filtru, creat_de):
    """Salveaza o varianta. Vocabular FIX (TIPURI_RAPORT) + nume unic per tip.
    Coduri de eroare: TIP_INVALID / NUME_GOL / NUME_EXISTA."""
    if tip_raport not in TIPURI_RAPORT:
        return {"ok": False, "cod": "TIP_INVALID"}
    nume = (nume or "").strip()
    if not nume:
        return {"ok": False, "cod": "NUME_GOL"}
    # [lotul 10, C73 / U2] numele dublat îl refuză baza (`rapoarte_salvate_tip_nume_unic`), prin helperul comun: ACELAȘI cod NUME_EXISTA
    # la a doua salvare și la cursa dintre două salvări simultane (înainte: `SELECT`, apoi `INSERT` — în cursă, a doua cădea cu 500).
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        try:
            with _chei.refuza_dublura(cur, ("rapoarte_salvate_tip_nume_unic",), lambda cur, e: _chei.CheieDublata("NUME_EXISTA", nume)):
                cur.execute(f"""INSERT INTO {schema}.rapoarte_salvate (tip_raport, nume, filtru, creat_de)
                                VALUES (%s,%s,%s,%s) RETURNING id""",
                            (tip_raport, nume, json.dumps(filtru or {}), creat_de))
                vid = cur.fetchone()["id"]
        except _chei.CheieDublata:
            return {"ok": False, "cod": "NUME_EXISTA"}
    return {"ok": True, "id": vid}


def sterge_varianta(conn, schema, vid):
    """Sterge o varianta dupa id. {ok: False} daca nu exista."""
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {schema}.rapoarte_salvate WHERE id=%s", (vid,))
        return {"ok": cur.rowcount > 0}


def profit_pe_produs(conn, schema, de, pana):
    """F144 (LIVE la CV prin puntea F172): profit pe articol = venit - cost, pe perioada.
    Venit = factura_linii.articol_id (cantitate x pret_unitar net) pe facturi emise. Cost = miscari_stoc
    legate prin factura_id (iesire la CMP). Join-ul devenit posibil dupa puntea factura->stoc.
    Doar CV (articole cu descarcare legata). GV nu apare (cost pe articol inexistent prin constructie)."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""
            SELECT a.id, a.denumire,
                   COALESCE(v.venit, 0) AS venit, COALESCE(c.cost, 0) AS cost, COALESCE(v.cant, 0) AS cant
            FROM {schema}.articole a
            LEFT JOIN (SELECT fl.articol_id, SUM(fl.cantitate * fl.pret_unitar) AS venit,
                              SUM(fl.cantitate) AS cant
                       FROM {schema}.factura_linii fl JOIN {schema}.facturi f ON f.id = fl.factura_id
                       WHERE fl.articol_id IS NOT NULL AND f.directie='emisa'
                         AND f.data_emitere BETWEEN %s AND %s
                       GROUP BY fl.articol_id) v ON v.articol_id = a.id
            LEFT JOIN (SELECT m.articol_id, SUM(m.valoare) AS cost
                       FROM {schema}.miscari_stoc m JOIN {schema}.facturi f ON f.id = m.factura_id
                       WHERE m.factura_id IS NOT NULL AND m.tip='iesire' AND f.directie='emisa'
                         AND f.data_emitere BETWEEN %s AND %s
                       GROUP BY m.articol_id) c ON c.articol_id = a.id
            WHERE v.venit IS NOT NULL OR c.cost IS NOT NULL
            ORDER BY (COALESCE(v.venit,0) - COALESCE(c.cost,0)) DESC
        """, (de, pana, de, pana))
        randuri = []
        for r in cur.fetchall():
            venit = Decimal(str(r["venit"] or 0)); cost = Decimal(str(r["cost"] or 0))
            randuri.append({"articol": r["denumire"], "cant": _f(r["cant"]),
                            "venit": _f(venit), "cost": _f(cost), "profit": _f(venit - cost)})
    return randuri
