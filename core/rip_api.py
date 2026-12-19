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
    return {"operatiuni": _fara_decimal(rows), "total_incasari": str(ti),
            "total_plati": str(tp), "sold": str(ti - tp)}


def adauga(conn, schema, op, user_id=None):
    err = _valideaza(op)
    if err:
        return {"eroare": err}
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


def valideaza(conn, schema, op_id, user_id=None):
    with conn.cursor() as cur:
        cur.execute(f"""UPDATE {schema}.rip_operatiuni
                        SET status='validata', validat_de=%s, updated_at=now()
                        WHERE id=%s AND status='ciorna' RETURNING id""", (user_id, op_id))
        if not cur.fetchone():
            return {"eroare": "operațiune inexistentă sau deja validată"}
    return {"id": op_id, "status": "validata"}


def sterge(conn, schema, op_id):
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {schema}.rip_operatiuni WHERE id=%s AND status='ciorna' RETURNING id", (op_id,))
        if not cur.fetchone():
            return {"eroare": "doar ciornele se pot șterge"}
    return {"sters": op_id}


def import_banca(conn, schema, an, luna, user_id=None):
    """Ciorne din extras_linii. sens: 'credit'=incasare, 'debit'=plata (core/banca.py).
    Idempotent pe banca_linie_id."""
    with conn.cursor() as cur:
        cur.execute(f"""INSERT INTO {schema}.rip_operatiuni
            (data_operatiune, tip, document_tip, explicatie, suma, metoda, categorie,
             deductibilitate, status, creat_de, banca_linie_id)
            SELECT el.data,
                   CASE WHEN el.tip='incasare' THEN 'incasare' ELSE 'plata' END,
                   'extras cont', COALESCE(NULLIF(el.descriere,''), 'operatiune bancara'),
                   ABS(el.suma), 'banca',
                   CASE WHEN el.tip='incasare' THEN 'activitate' ELSE 'cheltuiala_deductibila' END,
                   CASE WHEN el.tip='incasare' THEN NULL ELSE 'integral' END,
                   'ciorna', %s, el.id
            FROM {schema}.extras_linii el
            WHERE EXTRACT(YEAR FROM el.data)=%s AND EXTRACT(MONTH FROM el.data)=%s
              AND NOT EXISTS (SELECT 1 FROM {schema}.rip_operatiuni r WHERE r.banca_linie_id=el.id)
            RETURNING id""", (user_id, an, luna))
        n = len(cur.fetchall())
    return {"importate": n, "status": "ciorna",
            "nota": "categoriile/deductibilitatea propuse - de verificat de contabil"}


def import_casa(conn, schema, an, luna, user_id=None):
    """Ciorne din casa_operatiuni (coloane: data,tip,categorie,document,partener,suma).
    Idempotent pe casa_operatiune_id."""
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
    p = _e.plafoane_an(an)
    r = _e.calculeaza_d212(float(vb), float(cd), p, optiune_cas, optiune_cass)
    # anul si reperul PLEACA de la server: ecranul nu are de unde sa le stie (P3).
    r["an"] = an
    r["salariu_minim"] = p.salariu_minim
    r["cheltuieli_limitate_de_analizat"] = float(cl)
    r["ciorne_nevalidate"] = ciorne
    if cl or ciorne:
        r["avertisment"] = ("Cheltuielile limitate NU sunt in calcul - contabilul stabileste "
                            f"partea deductibila. {_cate(ciorne, 'ciornă neinclusă', 'ciorne neincluse')}.")
    return r


def registru_inventar(conn, schema, an):
    """Registrul-inventar (14-1-2/b): elemente de activ la 31.12.an.
    MF la valoare ramasa (liniar), disponibilitati = sold RIP validat cumulat pana la 31.12."""
    from datetime import date as _d
    ref = _d(an, 12, 31)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""SELECT id, cod, denumire, valoare, rezidual, dnf_luni, data_pif
                        FROM {schema}.mijloace_fixe WHERE activ AND data_pif <= %s""", (ref,))
        mf = []
        for r in cur.fetchall():
            luni = (ref.year - r["data_pif"].year) * 12 + (ref.month - r["data_pif"].month)
            luni = max(0, min(luni, r["dnf_luni"]))
            amortizabil = float(r["valoare"]) - float(r["rezidual"] or 0)
            # [280] amortizarea cumulată e o sumă nouă: rotunjire aritmetică (`common._q`), nu `round()` la par
            from core.common import _q as _q_rip, _dec as _dec_rip
            amort = float(_q_rip(_dec_rip(amortizabil) * luni / _dec_rip(r["dnf_luni"]))) if r["dnf_luni"] else 0.0
            mf.append({"denumire": r["denumire"], "cod": r["cod"],
                       "valoare_intrare": float(r["valoare"]), "amortizare_cumulata": amort,
                       "valoare_ramasa": round(float(r["valoare"]) - amort, 2)})  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
        cur.execute(f"""SELECT
              COALESCE(SUM(suma) FILTER (WHERE tip='incasare'),0)
            - COALESCE(SUM(suma) FILTER (WHERE tip='plata'),0) AS sold
            FROM {schema}.rip_operatiuni
            WHERE status='validata' AND data_operatiune <= %s""", (ref,))
        disponibil = float(cur.fetchone()["sold"])
    total_mf = round(sum(m["valoare_ramasa"] for m in mf), 2)  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
    return {"an": an, "data_referinta": str(ref), "mijloace_fixe": mf,
            "total_mijloace_fixe": total_mf, "disponibilitati": round(disponibil, 2),  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
            "total_activ": round(total_mf + disponibil, 2)}  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
