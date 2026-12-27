# -*- coding: utf-8 -*-
"""REPOSITORY — extrasul de cont și liniile lui.

[P7 · V2, 13.09.2026] Scrierile de aici stăteau în corpul rutelor din `main.py`. SQL-ul s-a mutat,
nu s-a rescris: aceleași instrucțiuni, aceiași parametri, aceeași ordine, același `RETURNING`.

FIECARE FUNCȚIE PRIMEȘTE CURSORUL APELANTULUI și nu face nici `commit`, nici `rollback`: hotarele
tranzacției rămân exact unde erau — la cel care le deținea deja (contractul P4).
"""


def ignora_linia_de_extras(cur, schema, id_):
    cur.execute(f"UPDATE {schema}.extras_linii SET status='ignorat' WHERE id=%s AND status != 'contat' RETURNING id",
                (id_,))
    return cur.fetchone()


def readuce_linia_de_extras(cur, schema, id_):
    # [lotul 12, 479] o notă propusă pe același cont la debit și la credit (5121=5121, de dinainte de reparație) nu se readuce cu linia
    cur.execute(f"""UPDATE {schema}.extras_linii SET status='nou',
                            nota_propusa = CASE WHEN split_part(nota_propusa->>'debit', '.', 1) = split_part(nota_propusa->>'credit', '.', 1)
                                                THEN NULL ELSE nota_propusa END
                            WHERE id=%s AND status='ignorat' RETURNING id""",
                (id_,))
    return cur.fetchone()


def inregistreaza_import(cur, schema, fisier_hash, fisier_nume, nr_linii):
    """[C5] Registrul fișierelor de extras importate: un rând per conținut (UNIQUE pe `fisier_hash`; același fișier a doua oară nu
    adaugă rând). Întoarce id-ul rândului nou sau None. [16.10.2026, lotul 6 pct.1, 277] NU mai decide duplicatul — îl decide
    mișcarea (`reconciliere_api.cheie_miscare`); un fișier cu aceiași octeți ca unul vechi nu mai respinge liniile.
    """
    cur.execute(f"""INSERT INTO {schema}.extras_import (fisier_hash, fisier_nume, nr_linii)
                    VALUES (%s,%s,%s) ON CONFLICT (fisier_hash) DO NOTHING RETURNING id""",
                (fisier_hash, (fisier_nume or "")[:255], nr_linii))
    r = cur.fetchone()
    return r[0] if r else None


#: [AC852] datoriile ale căror solduri decid contul unei plăți ambigue (TVA de plată / TVA specială)
CONTURI_DATORII = ("4423", "446", "444", "4315", "4316", "436", "4418", "421", "4411")


def context_regula(cur, schema):
    """[AC852] Profilul și soldurile creditoare ale datoriilor, pentru `banca.regula_cont`: {platitor_tva, art317, solduri{cont: sold}}.
    Numai citire; soldul = credit − debit din liniile notelor firmei (ciorne incluse: o datorie înregistrată e o datorie de plătit)."""
    cur.execute(f"SELECT platitor_tva, inreg_art317, baza_contabila FROM {schema}.firma_profil WHERE id = 1")
    r = cur.fetchone()
    plat, art317, baza = (r["platitor_tva"], r["inreg_art317"], r["baza_contabila"]) if isinstance(r, dict) else (r or (None, None, None))
    cur.execute(f"""SELECT cont, sum(s) FROM (
                        SELECT split_part(cont_credit, '.', 1) AS cont, suma AS s FROM {schema}.inregistrari_linii
                        UNION ALL SELECT split_part(cont_debit, '.', 1), -suma FROM {schema}.inregistrari_linii) x
                    WHERE cont = ANY(%s) GROUP BY cont""", (list(CONTURI_DATORII),))
    solduri = {}
    for rand in cur.fetchall():
        cont, sold = (rand["cont"], rand["sum"]) if isinstance(rand, dict) else rand
        solduri[cont] = sold
    # Datoriile salariale la sfârșitul lunii precedente se calculează numai din mișcări validate după preluare.
    from core.banca import CONTURI_TAXE_SALARII
    cur.execute(f"""WITH preluare AS (SELECT max(data_referinta) AS zi FROM {schema}.solduri_initiale)
                    SELECT cont, data, sum(c) AS credit, sum(d) AS debit FROM (
                        SELECT split_part(l.cont_credit, '.', 1) AS cont, i.data, l.suma AS c, 0 AS d
                          FROM {schema}.inregistrari_linii l JOIN {schema}.inregistrari i ON i.id = l.inregistrare_id
                          CROSS JOIN preluare p WHERE i.status='validata' AND (p.zi IS NULL OR i.data > p.zi)
                        UNION ALL SELECT split_part(l.cont_debit, '.', 1), i.data, 0, l.suma
                          FROM {schema}.inregistrari_linii l JOIN {schema}.inregistrari i ON i.id = l.inregistrare_id
                          CROSS JOIN preluare p WHERE i.status='validata' AND (p.zi IS NULL OR i.data > p.zi)
                        UNION ALL SELECT split_part(s.cont, '.', 1), (SELECT zi FROM preluare), s.sold_creditor, s.sold_debitor FROM {schema}.solduri_initiale s) x
                    WHERE cont = ANY(%s) GROUP BY cont, data""", (list(CONTURI_TAXE_SALARII),))
    miscari = [tuple(r[k] for k in ("cont", "data", "credit", "debit")) if isinstance(r, dict) else tuple(r) for r in cur.fetchall()]
    from core.plan_omfp import e_ong
    return {"platitor_tva": plat, "art317": art317, "solduri": solduri, "ong": e_ong(baza),
            "miscari_taxe": miscari}
