# -*- coding: utf-8 -*-
"""Retetar - strat DB. Consum pe reteta -> iesiri miscari_stoc la CMP + nota ciorna

(cont_cheltuiala per articol = cont_stoc, ex. 371=371 la marfa; tipic 601/607=3xx)."""
# [E2b, 15.09.2026] Tranzactia e a APELANTULUI: `db.get_conn` comite la iesirea din bloc, iar un
# `commit` aici ar taia tranzactia lui in doua (P4). Depozitul primeste conexiunea si scrie; nu
# deschide, nu comite.
from decimal import Decimal
from psycopg2.extras import RealDictCursor
from core import retete as _r
from core import stocuri_cv as _m


def _fara_decimal(x):
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, dict):
        return {k: _fara_decimal(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_fara_decimal(v) for v in x]
    return x


def _miscari(cur, schema, articol_id):
    from core import repo_stocuri   # [retest 07.10 R1] o singură citire a fișei (cu stornările)
    return [dict(r) for r in repo_stocuri.miscari_ale_articolului(cur, schema, articol_id)]


def _cmp_si_stoc(cur, schema, articol_id):
    fisa = _m.fisa_magazie(_miscari(cur, schema, articol_id))
    if not fisa:
        return Decimal("0"), Decimal("0")
    u = fisa[-1]
    return Decimal(str(u["cmp"] or 0)), Decimal(str(u["sold_cantitate"] or 0))
def _cmp_la_data(cur, schema, articol_id, data_iso):
    """CMP la o data: fisa pe miscarile pana la data inclusiv. [gv_crono]"""
    pana = [m for m in _miscari(cur, schema, articol_id) if str(m["data"]) <= data_iso]
    fisa = _m.fisa_magazie(pana)
    if not fisa or not fisa[-1]["sold_cantitate"]:
        return Decimal("0")
    return Decimal(str(fisa[-1]["cmp"] or 0))
def _valideaza_iesire_la_data(cur, schema, articol_id, data_iso, cantitate, um=""):
    """Replay complet cu iesirea noua inserata cronologic - prinde si spargerea
    miscarilor ULTERIOARE de o iesire antedatata. [gv_crono] `um` numai pentru refuz („Ieșire de 2 kg peste stocul de 1 kg”)."""
    miscari = _miscari(cur, schema, articol_id)
    pana = [m for m in miscari if str(m["data"]) <= data_iso]
    dupa = [m for m in miscari if str(m["data"]) > data_iso]
    noua = {"data": data_iso, "tip": "iesire", "cantitate": cantitate, "pret_unitar": None}
    _m.fisa_magazie(pana + [noua] + dupa, None, um)


def lista(conn, schema):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""SELECT r.*, COALESCE(json_agg(json_build_object(
                            'id', l.id, 'articol_id', l.articol_id, 'cantitate', l.cantitate,
                            'denumire', a.denumire, 'um', a.um)
                          ORDER BY l.id) FILTER (WHERE l.id IS NOT NULL), '[]') AS linii
                        FROM {schema}.retete r
                        LEFT JOIN {schema}.retete_linii l ON l.reteta_id = r.id
                        LEFT JOIN {schema}.articole a ON a.id = l.articol_id
                        GROUP BY r.id ORDER BY r.id""")
        ret = [dict(r) for r in cur.fetchall()]
        for r in ret:
            linii = []
            for l in (r["linii"] or []):
                cmp, _ = _cmp_si_stoc(cur, schema, l["articol_id"])
                l["cmp"] = str(cmp)
                linii.append(l)
            fc = _r.food_cost([{"articol_id": l["articol_id"], "cantitate": l["cantitate"],
                                "cmp": l["cmp"]} for l in linii], r.get("pret_fara_tva"))
            r["food_cost"] = fc
    return _fara_decimal({"retete": ret})


def _ingrediente_campuri_lipsa(linii):
    """Ingrediente goale -> [{camp, eticheta}]. Obligatorii: articol ales + cantitate>0 (aceleasi criterii pe
    care frontendul le filtra tacit inainte). id camp = rt-l{i}-{camp}, i = pozitia in lista (cap.24)."""
    lipsa = []
    for i, l in enumerate(linii):
        n = i + 1
        if not l.get("articol_id"):
            lipsa.append({"camp": "rt-l%d-articol" % i, "eticheta": "Ingredient %d: articol" % n})
        try:
            ok = float(l.get("cantitate") or 0) > 0
        except (TypeError, ValueError):
            ok = False
        if not ok:
            lipsa.append({"camp": "rt-l%d-cantitate" % i, "eticheta": "Ingredient %d: cantitate" % n})
    return lipsa


def salveaza(conn, schema, corp):
    """corp: {id?, denumire, pret_fara_tva, linii:[{articol_id, cantitate}]}. Upsert.
    [cap.24 regula 2] validare per-linie AUTORITARA inainte de scriere: un ingredient inceput incomplet se
    raporteaza langa campul lui (rt-l{i}-..), nu il filtreaza tacit frontendul."""
    # [440, comanda Costin 11.1 pct.16] denumirea, prețul și ingredientele se judecă toate deodată (`ErorileFormularului`), fiecare
    # lângă câmpul ei din ecran (`rt-den`, `rt-pret`, `rt-l{i}-…`); înainte, denumirea lipsă oprea tot, iar ingredientele se vedeau abia
    # după ce era scrisă
    import math
    from core.erori import ErorileFormularului as _Erori
    er = _Erori("Rețeta nu s-a salvat")
    linii = corp.get("linii") or []
    if not (corp.get("denumire") or "").strip():
        er.camp("rt-den", "Scrie denumirea rețetei.")
    _p = corp.get("pret_fara_tva")
    if _p not in (None, ""):
        try:
            _pf = float(_p)
        except (TypeError, ValueError):
            _pf = None
        if _pf is None or not math.isfinite(_pf):
            er.camp("rt-pret", "Prețul fără TVA %r nu e un număr." % (_p,))
        elif abs(_pf) >= 10 ** 10:   # `retete.pret_fara_tva numeric(12,2)`: altfel cădea în INSERT (500)
            er.camp("rt-pret", "Prețul are cel mult 10 cifre înaintea virgulei.")
    if not linii:
        er.fara_camp("Adaugă cel puțin un ingredient (butonul „+ ingredient”).")
    for x in _ingrediente_campuri_lipsa(linii):
        er.camp(x["camp"], "Completează: " + x["eticheta"] + ".")
    if er:
        d = er.detaliu()
        return {"eroare": d["mesaj"], "erori_campuri": d["erori_campuri"]}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if corp.get("id"):
            cur.execute(f"""UPDATE {schema}.retete SET denumire=%s, pret_fara_tva=%s
                            WHERE id=%s RETURNING id""",
                        (corp["denumire"], corp.get("pret_fara_tva") or 0, corp["id"]))
            rid = cur.fetchone()["id"]
            cur.execute(f"DELETE FROM {schema}.retete_linii WHERE reteta_id=%s", (rid,))
        else:
            cur.execute(f"""INSERT INTO {schema}.retete (denumire, pret_fara_tva)
                            VALUES (%s,%s) RETURNING id""",
                        (corp["denumire"], corp.get("pret_fara_tva") or 0))
            rid = cur.fetchone()["id"]
        for l in corp.get("linii", []):
            cur.execute(f"""INSERT INTO {schema}.retete_linii (reteta_id, articol_id, cantitate)
                            VALUES (%s,%s,%s)""", (rid, l["articol_id"], l["cantitate"]))
    return {"id": rid}


def sterge(conn, schema, reteta_id):
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {schema}.retete WHERE id=%s", (reteta_id,))
    return {"ok": True}


def descarca(conn, schema, corp):
    """corp: {reteta_id, portii, data}. Iesiri la CMP per ingredient + nota ciorna cumulata
    (per cont: cont_cheltuiala = cont_stoc al articolului)."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # [06.10.2026, comanda Costin §6.3] consumul pe rețetă e ieșire pe articol: numai la firma CANTITATIV-VALORICĂ. Acolo
        # raportul Z nu mai intră în descărcarea globală (refuzată), deci vânzarea HoReCa se descarcă o singură dată.
        from core import metoda_stoc as _ms
        _ms.cere(cur, schema, _ms.CV, "Consumul pe rețetă")
        from core import z_descarcare as _zd   # [decizii 07.10 pct.3] consumul care descarcă un raport Z se leagă de el
        z_id = _zd.cere_z(cur, schema, corp["z_id"]) if corp.get("z_id") not in (None, "") else None
        cur.execute(f"SELECT * FROM {schema}.retete WHERE id=%s", (corp["reteta_id"],))
        ret = cur.fetchone()
        if not ret:
            raise ValueError("Rețeta aleasă nu există.")
        cur.execute(f"""SELECT l.*, a.denumire, a.um, a.cont_stoc, a.cont_cheltuiala
                        FROM {schema}.retete_linii l
                        JOIN {schema}.articole a ON a.id = l.articol_id
                        WHERE l.reteta_id=%s ORDER BY l.id""", (corp["reteta_id"],))
        linii_r = [dict(r) for r in cur.fetchall()]
        if not linii_r:
            raise ValueError("Rețeta aleasă nu are ingrediente: adaug-o pe ecranul Rețete, apoi descarcă.")
        import datetime as _dt
        d = corp.get("data") or _dt.date.today().isoformat()  # [gv_fix] fara data -> azi
        pentru_motor = []
        for l in linii_r:
            l["cmp"] = _cmp_la_data(cur, schema, l["articol_id"], d)
            pentru_motor.append({"articol_id": l["articol_id"],
                                 "cantitate": l["cantitate"], "cmp": l["cmp"]})
        cons = _r.consum_pe_portii(pentru_motor, corp["portii"])
        pe_art = {c["articol_id"]: c for c in cons["linii"]}
        for l in linii_r:
            c = pe_art[l["articol_id"]]
            try:  # [gv_crono] iesirea la data ei nu are voie sa sparga fisa
                _valideaza_iesire_la_data(cur, schema, l["articol_id"], d, c["cantitate"], l["um"])
            except ValueError as e:
                # [lotul 10, comanda 10.2 pct.8d, clasa] cu diacritice, iar cantitatea în formatul românesc, cu unitatea de măsură
                raise ValueError("Stoc insuficient la %s. %s" % (l["denumire"], e))
        # [lotul 10, deficiența 438, clasa] consumul pe rețetă care descarcă un raport Z e vânzarea de pe Z: documentul lui e raportul Z
        # („Bonul de consum e pentru consum intern; la vânzarea pe Z documentul e raportul Z”), pe notă și în fișa de magazie
        doc_z = _zd.document_z(cur, schema, z_id) if z_id else None
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'stocuri','ciorna',%s) RETURNING id""",
                    (d, f"Consum reteta {ret['denumire']} x{corp['portii']}"[:200], doc_z))
        iid = cur.fetchone()["id"]
        pe_cont = {}
        from core import centre_cost_api as _cc
        for l in linii_r:
            c = pe_art[l["articol_id"]]
            # [lotul 13, 536 / NIR, decizia Costin (a)] consumul fiecărui articol pe centrul lui: rândul notei se împarte pe centre
            cheie = (l["cont_cheltuiala"], l["cont_stoc"], _cc.centrul_articolului(cur, schema, l["articol_id"], l["cont_cheltuiala"], l["cont_stoc"]))
            pe_cont[cheie] = pe_cont.get(cheie, Decimal("0")) + c["valoare"]
            cur.execute(f"""INSERT INTO {schema}.miscari_stoc
                            (articol_id, data, tip, cantitate, valoare, document, inregistrare_id, z_inregistrare_id)
                            VALUES (%s,%s,'iesire',%s,%s,%s,%s,%s)""",
                        (l["articol_id"], d, c["cantitate"], c["valoare"], (doc_z or "reteta")[:100], iid, z_id))
            from core import stocuri_lant as _sl   # [17.5-F8 pct. 2 c] ieșirea pe rețetă, antedatată, reevaluează ieșirile în ciornă de după ea
            _sl.dupa_scriere(cur, schema, [l["articol_id"]], d, "rețetă")
        for (deb, cred, centru), suma in pe_cont.items():
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii
                            (inregistrare_id, cont_debit, cont_credit, suma, centru_cost_id)
                            VALUES (%s,%s,%s,%s,%s)""", (iid, deb, cred, suma, centru))
        # [06.10.2026, comanda Costin §6.2] consumul pe rețetă se justifică printr-un bon de consum (Legea 82/1991 art.6 alin.(1))
        if not doc_z:
            from core import documente_interne as _di
            _di.genereaza(cur, schema, "bon_consum", d, [iid])
        if z_id:
            _zd.deblocat(z_id)   # [368] Z-ul descărcat: la PFA nota lui se reîncearcă la validarea internă
    return _fara_decimal({"inregistrare_id": iid, "cost_total": cons["cost_total"],
                          "linii": cons["linii"]})
