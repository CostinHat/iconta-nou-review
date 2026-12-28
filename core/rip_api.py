# -*- coding: utf-8 -*-
"""Registru-jurnal de încasări și plăți (OMFP 170/2015) + Fișa calcul D212.

Convenție: funcții (conn, schema, ...). Tot ce e generat automat = ciorna."""
# [E2b, 15.09.2026] Tranzactia e a APELANTULUI: `db.get_conn` comite la iesirea din bloc, iar un
# `commit` aici ar taia tranzactia lui in doua (P4). Depozitul primeste conexiunea si scrie; nu
# deschide, nu comite.
from decimal import Decimal
from psycopg2.extras import RealDictCursor
from core import d212_engine as _e
from core.common import cate as _cate

CATEGORII_INCASARE = {"activitate", "aport", "credit", "subventie", "alte_incasari"}
CATEGORII_PLATA = {"cheltuiala_deductibila", "cheltuiala_limitata",
                   "cheltuiala_nedeductibila", "aport_retragere", "rambursare_credit"}


def _fara_decimal(x):
    if isinstance(x, list):
        return [_fara_decimal(i) for i in x]
    if isinstance(x, dict):
        return {k: _fara_decimal(v) for k, v in x.items()}
    return str(x) if isinstance(x, Decimal) or hasattr(x, "isoformat") else x


# [R140, 04.09.2026] CELE OPT REFUZURI ALE REGISTRULUI, REscrise pentru cine le citeste.
#
# CUM S-AU GASIT: deschizand, pentru prima oara, ecranul «Incasari/plati». Cardul `#fa-rip` se
# randeaza numai la `regim_contabil == "simpla"`, iar masurat pe 04.09 **toate cele 19 firme din
# baza erau `srl`** — deci singura cale de refuz a partidei simple n-o citise niciodata nimeni.
#
# CE ERA GRESIT, si nu e o chestiune de stil: mesajele vorbeau limba codului, nu a contabilului —
# `suma trebuie sa fie > 0`, `metoda invalida (numerar/banca)`, `pentru valuta != RON: suma_valuta
# si curs_valutar obligatorii`. Un `!=` si doua nume de coloana intr-o propozitie catre un om.
# Sapte din opt erau si fara diacritice. Comanda campaniei cere trei lucruri de la un refuz — CARE
# camp, CE e gresit, IN TERMENII CONTABILULUI —; acestea il dadeau pe primul, pe jumatate pe al
# doilea, si pe al treilea deloc.
#
# CE S-A PASTRAT: temeiul de la explicatie (OMFP 170/2015) e singurul care era acolo si e singurul
# care ramane. **Nu s-a adaugat niciun temei nou** — un temei citat din memorie intra in corpus ca
# fapt, iar clichetul 77 se misca pe temeiuri, nu pe cuvinte. Unde regula e a produsului si nu a
# legii, mesajul spune ce cere REGISTRUL, fara sa invoce un articol.
#
# Categoriile se ENUMERA in mesaj, ca la `casa_api`: un refuz care spune „categorie invalida" il
# lasa pe om sa ghiceasca ce e valid.
_CAT_RO = {
    "activitate": "încasare din activitate", "aport": "aport numerar/bancă",
    "credit": "credit sau împrumut primit", "subventie": "subvenție sau fonduri",
    "alte_incasari": "alte încasări",
    "cheltuiala_deductibila": "cheltuială deductibilă",
    "cheltuiala_limitata": "cheltuială cu deductibilitate limitată",
    "cheltuiala_nedeductibila": "cheltuială nedeductibilă",
    "aport_retragere": "retragere de aport", "rambursare_credit": "rambursare de credit",
}


def _lista_cat(cats):
    """Categoriile, scrise cum apar pe ecran, nu cum se numesc coloanele."""
    return ", ".join(sorted(_CAT_RO.get(c, c) for c in cats))


def _valideaza(op):
    tip, cat = op.get("tip"), op.get("categorie")
    if tip not in ("incasare", "plata"):
        return "Spune dacă operațiunea e o încasare sau o plată."
    if op.get("metoda") not in ("numerar", "banca"):
        return "Spune cum s-a făcut operațiunea: în numerar sau prin bancă."
    if Decimal(str(op.get("suma", 0))) <= 0:
        return ("Suma trebuie să fie mai mare decât zero. O corecție se face printr-o operațiune "
                "de sens contrar, nu printr-o sumă negativă.")
    if not (op.get("data_operatiune") or "").strip():
        return "Data operațiunii e obligatorie: registrul se ține în ordinea zilelor."
    if not (op.get("explicatie") or "").strip():
        return ("Explicația e obligatorie: fără ea operațiunea nu se poate justifica în registru "
                "(OMFP 170/2015).")
    cats = CATEGORII_INCASARE if tip == "incasare" else CATEGORII_PLATA
    if cat not in cats:
        return ("Categoria aleasă nu e una dintre cele pe care le are o %s. Alege dintre: %s."
                % ("încasare" if tip == "incasare" else "plată", _lista_cat(cats)))
    if tip == "plata" and cat.startswith("cheltuiala") and not op.get("deductibilitate"):
        return ("La o cheltuială trebuie spus cât se deduce. Fără asta, cheltuiala nu poate intra "
                "în calculul venitului net.")
    if op.get("valuta", "RON") != "RON" and (not op.get("suma_valuta") or not op.get("curs_valutar")):
        return ("La o operațiune în altă monedă decât leul sunt obligatorii și suma în valută, și "
                "cursul la care s-a transformat în lei.")
    return None


def ciorne_altui(conn, schema, op_ids, uid):
    """[deficiența 246] [(op_id, autorul)] — ciornele dintre `op_ids` care, pentru `uid`, sunt ale ALTUI utilizator (regula unică
    `ciorna_altui` din bază, core/migrare_ciorne_proprii.py)."""
    if not op_ids:
        return []
    with conn.cursor() as cur:
        cur.execute(f"""SELECT id, {schema}.ciorna_altui(creat_de, %s) FROM {schema}.rip_operatiuni
                        WHERE id = ANY(%s) AND status = 'ciorna' AND {schema}.ciorna_altui(creat_de, %s) IS NOT NULL""",
                    (uid, list(op_ids), uid))
        return [(r[0], r[1]) for r in cur.fetchall()]


# [17.5-Z4, AC875] Închiderea registrului de încasări și plăți, lună cu lună: jurnalul aditiv public.rip_inchideri (firma, luna, numărul
# evenimentului, autorul, momentul, motivul) păstrează fiecare închidere și redeschidere; starea lunii = ultimul eveniment. Blocarea se aplică
# în serviciu la adăugare, modificare (data veche și cea nouă), ștergere, validare și import.
MESAJ_INCHIS = ("Registrul de încasări și plăți e închis pentru luna %s: în această lună nu se adaugă, nu se modifică, nu se validează, "
                "nu se importă și nu se șterge nicio operațiune. Dacă trebuie o corectură, redeschide luna din «Închidere lună», apoi reia "
                "operațiunea.")


def _tenant_schemei(cur, schema):
    cur.execute("SELECT id FROM public.tenants WHERE schema_name = %s", (schema,))
    r = cur.fetchone()
    return (r["id"] if isinstance(r, dict) else r[0]) if r else None


def _are_inchideri(cur):
    cur.execute("SELECT to_regclass('public.rip_inchideri') IS NOT NULL")
    r = cur.fetchone()
    return bool(r["?column?"] if isinstance(r, dict) else r[0])


def luni_inchise(conn, schema):
    """{(an, luna)} cu registrul închis (ultimul eveniment al lunii = «inchisa»)."""
    with conn.cursor() as cur:
        if not _are_inchideri(cur):
            return set()
        tid = _tenant_schemei(cur, schema)
        if tid is None:
            return set()
        cur.execute("""SELECT DISTINCT ON (an, luna) an, luna, stare FROM public.rip_inchideri WHERE tenant_id = %s
                       ORDER BY an, luna, nr_eveniment DESC""", (tid,))
        return {(an, luna) for an, luna, stare in cur.fetchall() if stare == "inchisa"}


def _luna_din(data):
    from datetime import date as _d
    zi = data if hasattr(data, "year") else _d.fromisoformat(str(data)[:10])
    return zi.year, zi.month


def refuz_inchis(conn, schema, *date):
    """Mesajul refuzului dacă oricare dintre `date` (zile sau (an, luna)) cade într-o lună închisă; altfel None."""
    inchise = luni_inchise(conn, schema)
    if not inchise:
        return None
    for d in date:
        if d is None or d == "":
            continue
        an, luna = d if isinstance(d, tuple) else _luna_din(d)
        if (an, luna) in inchise:
            return MESAJ_INCHIS % ("%02d/%d" % (luna, an))
    return None


def _refuz(mesaj):
    return {"eroare": mesaj, "inchis": True}


def stare_inchideri(conn, schema):
    """[17.5-Z4, AC875] {luni_inchise: ["AAAA-LL"], istoric: [{an, luna, stare, moment, motiv, autor}]} pentru ecranul «Închidere lună»."""
    with conn.cursor() as cur:
        if not _are_inchideri(cur):
            return {"luni_inchise": [], "istoric": [], "disponibil": False}
        tid = _tenant_schemei(cur, schema)
        cur.execute("""SELECT i.an, i.luna, i.nr_eveniment, i.stare, i.moment, i.motiv, COALESCE(u.nume, '') AS autor
                       FROM public.rip_inchideri i LEFT JOIN public.users u ON u.id = i.utilizator_id
                       WHERE i.tenant_id = %s ORDER BY i.an, i.luna, i.nr_eveniment""", (tid,))
        ist = [{"an": a, "luna": l, "nr": n, "stare": st, "moment": str(m), "motiv": mo, "autor": au} for a, l, n, st, m, mo, au in cur.fetchall()]
    ultim = {}
    for x in ist:
        ultim[(x["an"], x["luna"])] = x["stare"]
    return {"luni_inchise": ["%d-%02d" % k for k, st in sorted(ultim.items()) if st == "inchisa"], "istoric": ist, "disponibil": True}


def inchide_luna(conn, schema, an, luna, user_id, motiv=None, redeschide=False):
    """[17.5-Z4, AC875] Închide (sau, cu `redeschide`, redeschide) registrul lunii (an, luna): un eveniment nou în public.rip_inchideri.
    Refuză închiderea unei luni deja închise și redeschiderea unei luni care nu e închisă."""
    with conn.cursor() as cur:
        if not _are_inchideri(cur):
            return {"eroare": "Închiderea registrului nu e încă disponibilă pe această instalare (lipsește jurnalul închiderilor)."}
        tid = _tenant_schemei(cur, schema)
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("rip_inchideri:%s" % tid,))
        inchisa = (an, luna) in luni_inchise(conn, schema)
        per = "%02d/%d" % (luna, an)
        if redeschide and not inchisa:
            return {"eroare": "Registrul lunii %s nu e închis: nu are ce să se redeschidă." % per}
        if not redeschide and inchisa:
            return {"eroare": "Registrul lunii %s e deja închis." % per}
        if not redeschide:      # [17.5-Z25, AC1065] ca la partida dublă (R58): ciorna închisă înăuntru nu se mai poate valida și nu mai intră în sold
            cur.execute("SELECT count(*) FROM %s.rip_operatiuni WHERE status = 'ciorna' AND extract(year FROM data_operatiune) = %%s "
                        "AND extract(month FROM data_operatiune) = %%s" % schema, (an, luna))
            n = cur.fetchone()[0]
            if n:
                from core.common import cate
                return {"eroare": "Registrul lunii %s are %s. Validează sau șterge ciornele, apoi închide luna." % (
                    per, cate(n, "operațiune nevalidată", "operațiuni nevalidate"))}
        motiv = (motiv or "").strip()
        if redeschide and not motiv:   # [AC875.1] ca la partida dublă: redeschiderea are motivul ei
            return {"eroare": "Scrie motivul redeschiderii registrului lunii %s: rămâne în istoric." % per}
        motiv = motiv or "Închiderea lunii din «Închidere lună»"
        cur.execute("""INSERT INTO public.rip_inchideri (tenant_id, an, luna, stare, utilizator_id, motiv)
                       VALUES (%s, %s, %s, %s, %s, %s) RETURNING nr_eveniment""",
                    (tid, an, luna, "redeschisa" if redeschide else "inchisa", user_id, motiv))
        nr = cur.fetchone()[0]
    return {"an": an, "luna": luna, "stare": "redeschisa" if redeschide else "inchisa", "nr_eveniment": nr, "motiv": motiv}


# [17.5-Z4, AC871] Clasificarea ciornei importate din extras, după operație și document: încasare din activitate, aport, credit sau
# subvenție; plată curentă deductibilă, restituirea aportului, amenda (nedeductibilă) ori plata unui mijloc fix (nededusă la plată: se
# amortizează din inventar, CF art.68 alin.(4) lit.d)). Propunerea rămâne ciornă: contabilul o corectează în loc înainte de validare.
_REGULI_INCASARE = (
    (r"\baport", "aport"), (r"\bcredit\b|\bîmprumut|\bimprumut", "credit"), (r"subven[țt]i|fonduri nerambursabile", "subventie"),
)
_REGULI_PLATA = (
    (r"(restituir|retrager|ramburs)\w*\s+(\w+\s+){0,2}aport|\baport", "aport_retragere", None),
    (r"\bamend|contraven[țt]ional|\bpenalit", "cheltuiala_nedeductibila", "nedeductibil"),
    (r"mijloc(ul)? fix|\bcalculator|\blaptop|amortizabil|\bimobiliz|\bechipament", "cheltuiala_nedeductibila", "nedeductibil"),
    (r"rambursare (credit|[îi]mprumut)|\brat[ăa] (credit|[îi]mprumut)", "rambursare_credit", None),
)


def clasifica_miscare(tip, descriere):
    """(categorie, deductibilitate) propuse pentru o mișcare din extras, după textul operației."""
    import re as _re
    text = (descriere or "").lower()
    if tip == "incasare":
        for expr, cat in _REGULI_INCASARE:
            if _re.search(expr, text):
                return cat, None
        return "activitate", None
    for expr, cat, ded in _REGULI_PLATA:
        if _re.search(expr, text):
            return cat, ded
    return "cheltuiala_deductibila", "integral"


def lista(conn, schema, an, luna=None, status=None):
    where, params = ["EXTRACT(YEAR FROM data_operatiune)=%s"], [an]
    if luna:
        where.append("EXTRACT(MONTH FROM data_operatiune)=%s"); params.append(luna)
    if status:
        where.append("status=%s"); params.append(status)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # [17.5-Z2, AC818] proiecție explicită: rândul operațiunii pe care îl întoarce lista (îl citește ecranul RIP)
        cur.execute(f"""SELECT id, data_operatiune, tip, document_tip, document_numar, document_data, explicatie, suma, valuta, suma_valuta,
                               curs_valutar, metoda, banca_linie_id, casa_operatiune_id, categorie, deductibilitate, status, creat_de,
                               validat_de, created_at, updated_at FROM {schema}.rip_operatiuni
                        WHERE {' AND '.join(where)} ORDER BY data_operatiune, id""", params)
        rows = cur.fetchall()
    ti = sum(Decimal(str(r["suma"])) for r in rows if r["tip"] == "incasare")
    tp = sum(Decimal(str(r["suma"])) for r in rows if r["tip"] == "plata")
    rez = {"operatiuni": _fara_decimal(rows), "total_incasari": str(ti), "total_plati": str(tp), "variatie": str(ti - tp)}
    if not luna:
        rez["sold"] = str(ti - tp)
        return rez
    # [17.5-Z4, AC874] disponibilul cu report (OMFP 170/2015, 14-1-1/b): soldul de la sfârșitul lunii anterioare + variația lunii; aceeași
    # mulțime de operațiuni (și ciornele, când lista le cuprinde) ca totalurile lunii. «sold» = disponibilul la sfârșitul lunii.
    cond, par = ["data_operatiune < make_date(%s, %s, 1)"], [an, luna]
    if status:
        cond.append("status=%s"); par.append(status)
    with conn.cursor() as cur:
        cur.execute(f"""SELECT COALESCE(SUM(suma) FILTER (WHERE tip='incasare'),0) - COALESCE(SUM(suma) FILTER (WHERE tip='plata'),0)
                        FROM {schema}.rip_operatiuni WHERE {' AND '.join(cond)}""", par)
        report = Decimal(str(cur.fetchone()[0]))
    rez.update(sold_initial=str(report), sold_final=str(report + ti - tp), sold=str(report + ti - tp))
    motiv = refuz_inchis(conn, schema, (an, luna))   # [17.5-Z4, AC875] luna închisă: ecranul arată motivul și nu oferă scrieri
    rez.update(inchisa=bool(motiv), motiv_inchis=motiv)
    return rez


def _serializeaza_scrierea(conn, schema):
    """AC1065. Același lacăt ca închiderea, înainte de citirea datei sau a stării lunii."""
    with conn.cursor() as cur:
        if _are_inchideri(cur):
            tid = _tenant_schemei(cur, schema)
            if tid is not None:
                cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("rip_inchideri:%s" % tid,))


def adauga(conn, schema, op, user_id=None):
    _serializeaza_scrierea(conn, schema)
    err = _valideaza(op)
    if err:
        return {"eroare": err}
    inchis = refuz_inchis(conn, schema, op["data_operatiune"])
    if inchis:
        return _refuz(inchis)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""INSERT INTO {schema}.rip_operatiuni
            (data_operatiune, tip, document_tip, document_numar, document_data, explicatie,
             suma, valuta, suma_valuta, curs_valutar, metoda, categorie, deductibilitate,
             status, creat_de)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'ciorna',%s) RETURNING id""",
            (op["data_operatiune"], op["tip"], op.get("document_tip"), op.get("document_numar"),
             op.get("document_data"), op["explicatie"].strip(), op["suma"],
             op.get("valuta", "RON"), op.get("suma_valuta"), op.get("curs_valutar"),
             op["metoda"], op["categorie"], op.get("deductibilitate"), user_id))
        rid = cur.fetchone()["id"]
    return {"id": rid, "status": "ciorna"}


def _data_op(conn, schema, op_id):
    with conn.cursor() as cur:
        cur.execute(f"SELECT data_operatiune FROM {schema}.rip_operatiuni WHERE id=%s", (op_id,))
        r = cur.fetchone()
    return (r["data_operatiune"] if isinstance(r, dict) else r[0]) if r else None


def valideaza(conn, schema, op_id, user_id=None):
    _serializeaza_scrierea(conn, schema)
    inchis = refuz_inchis(conn, schema, _data_op(conn, schema, op_id))
    if inchis:
        return _refuz(inchis)
    with conn.cursor() as cur:
        cur.execute(f"""UPDATE {schema}.rip_operatiuni
                        SET status='validata', validat_de=%s, updated_at=now()
                        WHERE id=%s AND status='ciorna' RETURNING id""", (user_id, op_id))
        if not cur.fetchone():
            return {"eroare": "operațiune inexistentă sau deja validată"}
    return {"id": op_id, "status": "validata"}


def sterge(conn, schema, op_id):
    _serializeaza_scrierea(conn, schema)
    inchis = refuz_inchis(conn, schema, _data_op(conn, schema, op_id))
    if inchis:
        return _refuz(inchis)
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {schema}.rip_operatiuni WHERE id=%s AND status='ciorna' RETURNING id", (op_id,))
        if not cur.fetchone():
            return {"eroare": "doar ciornele se pot șterge"}
    return {"sters": op_id}


def modifica(conn, schema, op_id, op):
    """[17.5-Z4, AC871] Corectarea în loc a unei ciorne, înainte de validare: același rând (id), aceeași legătură cu linia extrasului
    (banca_linie_id) sau cu documentul de casă (casa_operatiune_id). La o ciornă importată, data, sensul, suma și metoda rămân ale sursei;
    se corectează categoria, deductibilitatea, explicația și documentul. [AC875] Refuzată când data veche ori cea nouă cade într-o lună
    închisă."""
    _serializeaza_scrierea(conn, schema)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""SELECT id, data_operatiune, tip, suma, metoda, status, banca_linie_id, casa_operatiune_id, categorie,
                               deductibilitate, explicatie, document_numar, document_tip, document_data, valuta, suma_valuta, curs_valutar
                        FROM {schema}.rip_operatiuni WHERE id=%s FOR UPDATE""", (op_id,))
        v = cur.fetchone()
    if not v:
        return {"eroare": "Operațiunea nu mai există în registru."}
    nou = dict(v)
    for k in ("data_operatiune", "tip", "suma", "metoda", "categorie", "deductibilitate", "explicatie", "document_numar"):
        if k in op:
            nou[k] = op[k]
    nou["data_operatiune"] = str(nou["data_operatiune"])
    inchis = refuz_inchis(conn, schema, v["data_operatiune"], nou["data_operatiune"])
    if inchis:
        return _refuz(inchis)
    if v["status"] != "ciorna":
        return {"eroare": "Numai o ciornă se corectează în loc; o operațiune validată se corectează printr-o operațiune de sens contrar."}
    if v["banca_linie_id"] or v["casa_operatiune_id"]:
        sursa = "extrasul de cont" if v["banca_linie_id"] else "registrul de casă"
        if (str(nou["data_operatiune"])[:10] != str(v["data_operatiune"])[:10] or nou["tip"] != v["tip"] or nou["metoda"] != v["metoda"]
                or Decimal(str(nou["suma"])) != Decimal(str(v["suma"]))):
            return {"eroare": "Operațiunea vine din %s: data, sensul, suma și metoda rămân ale documentului-sursă. Corectează categoria, "
                              "explicația sau documentul." % sursa}
    elif nou["tip"] != v["tip"]:
        return {"eroare": "Sensul operațiunii (încasare sau plată) nu se schimbă la corectare: șterge ciorna și adaug-o din nou."}
    if not (nou["tip"] == "plata" and str(nou.get("categorie") or "").startswith("cheltuiala")):
        nou["deductibilitate"] = None
    err = _valideaza(nou)
    if err:
        return {"eroare": err}
    with conn.cursor() as cur:
        cur.execute(f"""UPDATE {schema}.rip_operatiuni SET data_operatiune=%s, suma=%s, categorie=%s, deductibilitate=%s, explicatie=%s,
                               document_numar=%s, updated_at=now() WHERE id=%s AND status='ciorna' RETURNING id""",
                    (nou["data_operatiune"], nou["suma"], nou["categorie"], nou.get("deductibilitate"), str(nou["explicatie"]).strip(),
                     (str(nou.get("document_numar") or "").strip() or None), op_id))
        if not cur.fetchone():
            return {"eroare": "Ciorna a fost validată între timp; corectura nu s-a aplicat."}
    return {"id": op_id, "status": "ciorna"}


def import_banca(conn, schema, an, luna, user_id=None):
    """Ciorne din extras_linii. sens: 'credit'=incasare, 'debit'=plata (core/banca.py).
    Idempotent pe banca_linie_id. [17.5-Z4, AC871] categoria propusă din textul operației (`clasifica_miscare`), iar documentul ciornei e
    referința liniei din extras (identitatea sursei); o ciornă ștearsă se reface la reimport, tot o singură dată pe linie. [AC875] Refuzat
    pe o lună închisă."""
    _serializeaza_scrierea(conn, schema)
    inchis = refuz_inchis(conn, schema, (int(an), int(luna)))
    if inchis:
        return _refuz(inchis)
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("rip_import_banca:" + schema,))
        cur.execute(f"""SELECT el.id, el.data, el.tip, ABS(el.suma), COALESCE(NULLIF(el.descriere,''), 'operatiune bancara'), el.referinta
            FROM {schema}.extras_linii el
            WHERE EXTRACT(YEAR FROM el.data)=%s AND EXTRACT(MONTH FROM el.data)=%s
              AND NOT EXISTS (SELECT 1 FROM {schema}.rip_operatiuni r WHERE r.banca_linie_id=el.id)
            ORDER BY el.data, el.id""", (an, luna))
        linii = cur.fetchall()
        n = 0
        for lid, data, tip_el, suma, descriere, referinta in linii:
            tip = "incasare" if tip_el == "incasare" else "plata"
            cat, ded = clasifica_miscare(tip, descriere)
            if tip == "plata" and cat == "cheltuiala_deductibila":
                ded = "integral"
            cur.execute(f"""INSERT INTO {schema}.rip_operatiuni
                (data_operatiune, tip, document_tip, document_numar, explicatie, suma, metoda, categorie, deductibilitate, status, creat_de,
                 banca_linie_id)
                VALUES (%s,%s,'extras cont',%s,%s,%s,'banca',%s,%s,'ciorna',%s,%s)""",
                        (data, tip, (referinta or None), descriere, suma, cat, ded, user_id, lid))
            n += 1
    return {"importate": n, "status": "ciorna",
            "nota": "categoriile/deductibilitatea propuse - de verificat de contabil"}


def import_casa(conn, schema, an, luna, user_id=None):
    """Ciorne din casa_operatiuni (coloane: data,tip,categorie,document,partener,suma).
    Idempotent pe casa_operatiune_id. [17.5-Z4, AC875] Refuzat pe o lună închisă."""
    _serializeaza_scrierea(conn, schema)
    inchis = refuz_inchis(conn, schema, (int(an), int(luna)))
    if inchis:
        return _refuz(inchis)
    with conn.cursor() as cur:
        cur.execute(f"""INSERT INTO {schema}.rip_operatiuni
            (data_operatiune, tip, document_tip, document_numar, explicatie, suma,
             metoda, categorie, deductibilitate, status, creat_de, casa_operatiune_id)
            SELECT co.data, co.tip, 'document casa', co.document,
                   COALESCE(NULLIF(co.partener,''), REPLACE(co.categorie,'_',' ')),
                   co.suma, 'numerar',
                   CASE WHEN co.tip='incasare' THEN 'activitate' ELSE 'cheltuiala_deductibila' END,
                   CASE WHEN co.tip='incasare' THEN NULL ELSE 'integral' END,
                   'ciorna', %s, co.id
            FROM {schema}.casa_operatiuni co
            WHERE EXTRACT(YEAR FROM co.data)=%s AND EXTRACT(MONTH FROM co.data)=%s
              AND NOT EXISTS (SELECT 1 FROM {schema}.rip_operatiuni r WHERE r.casa_operatiune_id=co.id)
            RETURNING id""", (user_id, an, luna))
        n = len(cur.fetchall())
    return {"importate": n, "status": "ciorna"}


def fisa_d212(conn, schema, an, optiune_cas=False, optiune_cass=False):
    """Fisa calcul D212 din operatiunile VALIDATE, pe anul de venit `an`.

    [an_derivat 24.08.2026 — PRAG 1] Inainte: `if an != 2025: eroare`, iar plafoanele veneau din
    constanta `PLAFOANE_VENIT_2025`. Efectul pe o instalare din august 2026: butonul «Fisa D212» nu
    putea produce DECAT fisa anului trecut, pentru orice PFA — iar `PLAFOANE_VENIT_2026`, construit si
    VERIFICAT LA SURSA pe 03.08.2026 (Legea 239/2025 art.XII pct.19, CASS 72 sm in loc de 60), nu era
    chemat de nimeni. Capabilitate verificata si NELEGATA: aceeasi clasa cu R33.

    Refuzul RAMANE, dar pe motivul lui real — anii pentru care plafoanele sunt verificate la sursa
    (`d212_engine.ANI_VERIFICATI`). Nu se largeste dincolo de dovada: 2027 se refuza in continuare.
    """
    if an not in _e.ANI_VERIFICATI:
        return {"eroare": "plafoane verificate doar pentru venituri %s; "
                          "pentru alt an verifică întâi sursele oficiale"
                          % "/".join(str(a) for a in _e.ANI_VERIFICATI)}
    with conn.cursor() as cur:
        cur.execute(f"""SELECT
              COALESCE(SUM(suma) FILTER (WHERE tip='incasare' AND categorie='activitate'),0),
              COALESCE(SUM(suma) FILTER (WHERE tip='plata' AND categorie='cheltuiala_deductibila'),0),
              COALESCE(SUM(suma) FILTER (WHERE tip='plata' AND categorie='cheltuiala_limitata'),0)
            FROM {schema}.rip_operatiuni
            WHERE EXTRACT(YEAR FROM data_operatiune)=%s AND status='validata'""", (an,))
        vb, cd, cl = cur.fetchone()
        cur.execute(f"""SELECT COUNT(*) FROM {schema}.rip_operatiuni
                        WHERE EXTRACT(YEAR FROM data_operatiune)=%s AND status='ciorna'""", (an,))
        ciorne = cur.fetchone()[0]
    # [17.5-Z4, AC870] amortizarea fiscală a anului (CF art.68 alin.(4) lit.d), art.28), din inventarul mijloacelor fixe, citită o singură
    # dată pentru exercițiu: aceeași sumă în fișă, în registrul de evidență fiscală și în D212; plata bunului nu se deduce (D5)
    try:
        amort = amortizare_fiscala_an(conn, schema, an)
    except ValueError as e:
        return {"eroare": str(e)}
    p = _e.plafoane_an(an)
    r = _e.calculeaza_d212(float(vb), float(Decimal(str(cd)) + amort["total"]), p, optiune_cas, optiune_cass)
    r["cheltuieli_platite_deductibile"] = float(cd)
    r["amortizare_fiscala"] = float(amort["total"])
    r["amortizare_pe_mijloace"] = _fara_decimal(amort["mijloace"])
    # anul si reperul PLEACA de la server: ecranul nu are de unde sa le stie (P3).
    r["an"] = an
    r["salariu_minim"] = p.salariu_minim
    r["cheltuieli_limitate_de_analizat"] = float(cl)
    r["ciorne_nevalidate"] = ciorne
    if cl or ciorne:
        r["avertisment"] = ("Cheltuielile limitate NU sunt in calcul - contabilul stabileste "
                            f"partea deductibila. {_cate(ciorne, 'ciornă neinclusă', 'ciorne neincluse')}.")
    return r


def amortizare_fiscala_an(conn, schema, an):
    """[17.5-Z4, AC870] Amortizarea fiscală deductibilă a anului `an`: suma ratelor lunare (d406_active.amortizare_luna — metoda reală,
    începutul în luna de după PIF, activul preluat cu amortizarea lui cumulată) ale fiecărui mijloc fix activ, fără lunile de după scoaterea
    din folosință. {total: Decimal, mijloace: [{cod, denumire, valoare, data_pif, amortizare_an}]}. Ridică ValueError cu fișa de corectat."""
    from core import d406_active as _a, repo_mijloace_fixe
    from core.amortizare_lunii import _scoase_inainte
    total, out = Decimal("0.00"), []
    with conn.cursor() as cur:
        rows = repo_mijloace_fixe.de_amortizat(cur, schema)
        scoase = {luna: _scoase_inainte(cur, schema, an, luna) for luna in range(1, 13)}
    for mid, den, cont_am, val, rez, dnf, pif, cont_imob, met, reev, dcd, prel, dprel in rows:
        if not pif or not dnf or pif.year > an:
            continue
        mf = {"cod": den, "denumire": den, "cont_imobilizare": cont_imob, "cont_amortizare": cont_am, "valoare": val,
              "rezidual": rez, "dnf_luni": dnf, "data_pif": pif, "metoda": met, "reevaluari": reev, "destinatie_cd": dcd,
              "amortizare_preluata": prel, "data_preluare": dprel}
        try:
            suma = sum((_a.amortizare_luna(mf, an, luna) for luna in range(1, 13) if mid not in scoase[luna]), Decimal("0.00"))
        except ValueError as e:
            raise ValueError("Amortizarea fiscală a mijlocului fix %s nu se poate calcula până nu corectezi fișa lui: %s" % (den, e))
        if suma > 0:
            out.append({"id": mid, "denumire": den, "valoare": Decimal(str(val)), "data_pif": pif, "amortizare_an": suma})
            total += suma
    return {"total": total, "mijloace": out}


def amortizare_cumulata_la(conn, schema, ref):
    """[17.5-Z4, AC874] [{id, cod, denumire, valoare, amortizare}] — fiecare mijloc fix activ pus în funcțiune până la `ref`, cu amortizarea
    cumulată la sfârșitul lunii lui `ref`: amortizarea preluată + ratele lunare (d406_active.amortizare_luna) de la PIF până la `ref`."""
    from core import d406_active as _a, repo_mijloace_fixe
    with conn.cursor() as cur:
        rows = repo_mijloace_fixe.de_amortizat(cur, schema)
        cur.execute(f"SELECT id, cod FROM {schema}.mijloace_fixe")
        coduri = dict(cur.fetchall())
    out = []
    for mid, den, cont_am, val, rez, dnf, pif, cont_imob, met, reev, dcd, prel, dprel in rows:
        if not pif or pif > ref:
            continue
        m = {"cod": den, "denumire": den, "cont_imobilizare": cont_imob, "cont_amortizare": cont_am, "valoare": val, "rezidual": rez,
             "dnf_luni": dnf, "data_pif": pif, "metoda": met, "reevaluari": reev, "destinatie_cd": dcd, "amortizare_preluata": prel,
             "data_preluare": dprel}
        cumul = Decimal(str(prel or 0))
        an, luna = pif.year, pif.month
        while (an, luna) <= (ref.year, ref.month) and dnf:
            try:
                cumul += _a.amortizare_luna(m, an, luna)
            except ValueError as e:
                raise ValueError("Amortizarea mijlocului fix %s nu se poate calcula până nu corectezi fișa lui: %s" % (den, e))
            an, luna = (an + 1, 1) if luna == 12 else (an, luna + 1)
        out.append({"id": mid, "cod": coduri.get(mid), "denumire": den, "valoare": Decimal(str(val)), "amortizare": cumul})
    return out


def _documente_nestinse(cur, schema, directie, ref):
    """Sold la data inventarului. Legătura explicită din Casă sau din extras are întâietate.
    Numărul scris manual identifică o factură numai dacă este unic între documentele eligibile."""
    from core import nomenclator_status_factura as _nsf
    tip = "incasare" if directie == "emisa" else "plata"
    cur.execute(f"""WITH facturi_la_data AS (
                        SELECT f.* FROM {schema}.facturi f
                        WHERE f.directie = %s AND f.data_emitere <= %s AND f.storno_din_id IS NULL
                          AND {_nsf.clauza_tip_cu_incasare("f")} AND COALESCE(f.status, '') NOT IN ('anulata','storno')
                    ), operatiuni AS (
                        SELECT r.*, i.factura_id AS factura_casa, e.data AS data_banca,
                               CASE WHEN e.status = 'contat' AND jsonb_typeof(e.alocari::jsonb->'alocari') = 'array'
                                    THEN e.alocari::jsonb->'alocari' ELSE '[]'::jsonb END AS alocari
                        FROM {schema}.rip_operatiuni r
                        LEFT JOIN {schema}.casa_operatiuni o ON o.id = r.casa_operatiune_id
                        LEFT JOIN {schema}.inregistrari i ON i.id = o.inregistrare_id
                        LEFT JOIN {schema}.extras_linii e ON e.id = r.banca_linie_id
                        WHERE r.status = 'validata' AND r.data_operatiune <= %s AND r.tip = %s
                    ), manuale AS (
                        SELECT r.id, min(f.id) AS fid, r.suma
                        FROM operatiuni r JOIN facturi_la_data f ON btrim(r.document_numar) IN
                            (btrim(f.numar), btrim(COALESCE(f.serie,'') || f.numar), btrim(COALESCE(f.serie,'') || ' ' || f.numar))
                        WHERE r.factura_casa IS NULL AND r.alocari = '[]'::jsonb
                        GROUP BY r.id, r.suma HAVING count(*) = 1
                    ), banci AS (
                        SELECT DISTINCT banca_linie_id, alocari FROM operatiuni
                        WHERE factura_casa IS NULL AND data_banca <= %s AND alocari <> '[]'::jsonb
                    ), plati AS (
                        SELECT fid, suma FROM manuale UNION ALL
                        SELECT factura_casa, suma FROM operatiuni WHERE factura_casa IS NOT NULL UNION ALL
                        SELECT f.id, CASE WHEN (a.v->>'suma') ~ '^[0-9]+([.][0-9]+)?$' THEN (a.v->>'suma')::numeric END
                        FROM banci b CROSS JOIN LATERAL jsonb_array_elements(b.alocari) a(v)
                        JOIN facturi_la_data f ON a.v->>'factura_id' = f.id::text
                    ), totaluri AS (SELECT fid, sum(suma) AS suma FROM plati GROUP BY fid)
                    SELECT f.id, f.serie, f.numar, f.data_emitere, f.tert_nume, COALESCE(f.total_lei, f.total),
                           f.platita_la::date <= %s, COALESCE(t.suma, 0)
                    FROM facturi_la_data f LEFT JOIN totaluri t ON t.fid = f.id
                    ORDER BY f.data_emitere, f.id""", (directie, ref, ref, tip, ref, ref))
    out = []
    for fid, serie, numar, data, tert, total, platita, achitat in cur.fetchall():
        rest = Decimal("0") if platita else Decimal(str(total)) - achitat
        if rest > Decimal("0.005"):
            out.append({"id": fid, "document": numar, "serie": serie, "data": str(data), "tert": tert, "rest": float(rest)})
    # [AC1022] operațiunea scrisă de mână cu alt număr de document nu se poate lega de factură, deci factura rămâne în inventar; dacă suma e
    # exact restul ei, contabilul e întrebat lângă rând. Suma egală nu dovedește plata: restul nu se schimbă singur.
    if out:
        cur.execute(f"""SELECT r.id, r.data_operatiune, COALESCE(r.document_numar, ''), r.suma FROM {schema}.rip_operatiuni r
                        WHERE r.status = 'validata' AND r.tip = %s AND r.data_operatiune <= %s AND r.banca_linie_id IS NULL
                          AND r.casa_operatiune_id IS NULL AND r.categorie NOT IN ('aport', 'aport_retragere')
                          AND NOT EXISTS (SELECT 1 FROM {schema}.facturi f WHERE f.directie = %s AND btrim(r.document_numar) IN
                                (btrim(f.numar), btrim(COALESCE(f.serie,'') || f.numar), btrim(COALESCE(f.serie,'') || ' ' || f.numar)))
                        ORDER BY r.data_operatiune, r.id""", (tip, ref, directie))
        libere = [{"id": i, "data": str(d), "document": n, "suma": s} for i, d, n, s in cur.fetchall()]
        for x in out:
            p = next((o for o in libere if o["data"] >= x["data"] and Decimal(str(o["suma"])) == Decimal(str(x["rest"]))), None)
            if p:
                x["posibila"] = {"data": p["data"], "document": p["document"]}
    return out


def registru_inventar(conn, schema, an, la_data=None):
    """Registrul-inventar (14-1-2/b): elementele inventariate la `la_data` (implicit 31.12.an).
    [17.5-Z4, AC874] fiecare sursă pe rândul ei: banca și casa (din RIP validat, cu report), fiecare creanță și datorie pe document
    (facturile nestinse la dată), fiecare mijloc fix (valoarea rămasă); activul net = active − datorii."""
    from datetime import date as _d
    ref = _d.fromisoformat(str(la_data)) if la_data else _d(an, 12, 31)
    an = ref.year
    # [17.5-Z4, AC870 / AC874] amortizarea cumulată la dată cu aceeași regulă ca amortizarea fiscală a anului (d406_active.amortizare_luna:
    # metoda reală, luna de după PIF, amortizarea preluată): inventarul și fișa D212 citesc bunul o singură dată, cu aceeași sumă
    mf = []
    for m in amortizare_cumulata_la(conn, schema, ref):
        mf.append({"denumire": m["denumire"], "cod": m["cod"], "valoare_intrare": float(m["valoare"]),
                   "amortizare_cumulata": float(m["amortizare"]), "valoare_ramasa": float(m["valoare"] - m["amortizare"])})
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""SELECT
              COALESCE(SUM(suma) FILTER (WHERE tip='incasare' AND metoda='banca'),0)
            - COALESCE(SUM(suma) FILTER (WHERE tip='plata' AND metoda='banca'),0) AS banca,
              COALESCE(SUM(suma) FILTER (WHERE tip='incasare' AND metoda='numerar'),0)
            - COALESCE(SUM(suma) FILTER (WHERE tip='plata' AND metoda='numerar'),0) AS casa
            FROM {schema}.rip_operatiuni
            WHERE status='validata' AND data_operatiune <= %s""", (ref,))
        r = cur.fetchone()
        banca, casa = float(r["banca"]), float(r["casa"])
    with conn.cursor() as c:
        creante = _documente_nestinse(c, schema, "emisa", ref)
        datorii = _documente_nestinse(c, schema, "primita", ref)
    disponibil = banca + casa
    total_mf = round(sum(m["valoare_ramasa"] for m in mf), 2)  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
    t_cr = round(sum(x["rest"] for x in creante), 2)  # round-ok: sumă de valori care au deja bani
    t_dat = round(sum(x["rest"] for x in datorii), 2)  # round-ok: sumă de valori care au deja bani
    activ = round(total_mf + disponibil + t_cr, 2)  # round-ok: sumă de valori care au deja bani
    return {"an": an, "data_referinta": str(ref), "mijloace_fixe": mf,
            "total_mijloace_fixe": total_mf, "disponibilitati": round(disponibil, 2),  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
            "banca": round(banca, 2), "casa": round(casa, 2),  # round-ok: sumă de valori care au deja bani
            "creante": creante, "total_creante": t_cr, "datorii": datorii, "total_datorii": t_dat,
            "total_activ": activ, "activ_net": round(activ - t_dat, 2)}  # round-ok: diferență de valori care au deja bani
