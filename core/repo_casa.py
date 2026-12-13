# -*- coding: utf-8 -*-
"""REPOSITORY — casa: bonuri și chitanțe.

[P7 · V1, 13.09.2026] Citirile de aici stăteau în corpul rutelor din `main.py`. Textul canonic
(`PLAN_HARDENING.md:842`) spune că repository-ul e *„singurul care știe SQL și scheme"*, iar ruta nu
conține SQL — deci SQL-ul s-a mutat, nu s-a rescris: aceleași instrucțiuni, aceiași parametri,
aceeași ordine, același `fetchone`/`fetchall`.

FIECARE FUNCȚIE PRIMEȘTE CURSORUL APELANTULUI. Nu deschide conexiuni, nu comite, nu face rollback,
nu construiește `HTTPException` și nu decide niciun cod HTTP. *Așa rămâne întreagă tranzacția pe
care o deține apelantul — contractul P4, care nu se redeschide aici.*
"""


def urmatorul_numar_chitanta(cur, schema, serie):
    cur.execute(f"SELECT COALESCE(max(numar), 0) + 1 FROM {schema}.chitante WHERE serie=%s",
                (serie,))
    return cur.fetchone()


def chitanta_pentru_pdf(cur, schema, chitanta_id):
    cur.execute(f"SELECT serie, numar, data, client_nume, client_cui, suma, reprezentand FROM {schema}.chitante WHERE id=%s",
                (chitanta_id,))
    return cur.fetchone()


def tipul_bonului(cur, schema, bon_id):
    cur.execute(f"SELECT tip FROM {schema}.bonuri WHERE id=%s",
                (bon_id,))
    return cur.fetchone()


def cui_si_total_bon(cur, schema, bon_id):
    cur.execute(f"SELECT cui, total FROM {schema}.bonuri WHERE id=%s",
                (bon_id,))
    return cur.fetchone()


def tip_si_status_bon(cur, schema, bon_id):
    cur.execute(f"SELECT tip, status FROM {schema}.bonuri WHERE id=%s",
                (bon_id,))
    return cur.fetchone()


def chitante_ale_facturii(cur, schema, factura_id):
    cur.execute(f"SELECT id, serie, numar, data, suma, client_nume FROM {schema}.chitante WHERE factura_id=%s AND NOT anulata ORDER BY id DESC",
                (factura_id,))
    return cur.fetchall()


def chitante_toate(cur, schema):
    cur.execute(f"SELECT id, serie, numar, data, suma, client_nume FROM {schema}.chitante WHERE NOT anulata ORDER BY id DESC LIMIT 100")
    return cur.fetchall()


def bonuri_de_verificat(cur, schema):
    cur.execute(f"""
                SELECT id, comerciant, cui, data, total, tva_11, tva_21, articole, status, nr_imagini, tip, numar_document, mentiuni, tva, creat_la, orientare, cui_cumparator
                FROM {schema}.bonuri WHERE status = 'de_verificat' ORDER BY creat_la DESC
            """)
    return cur.fetchall()


def cui_cumparator_bon(cur, schema, bon_id):
    """[17.5-P, AC153] Codul cumpărătorului stocat pe bon: rândul (valoare,) sau None dacă bonul nu există (NULL = necitit, «» = citit și absent)."""
    cur.execute(f"SELECT cui_cumparator FROM {schema}.bonuri WHERE id=%s",
                (bon_id,))
    return cur.fetchone()


# ── P7 · V2: scrierile, mutate din rute ──────────────────────────────

def aproba_bonul(cur, schema, comerciant, data_, total, inregistrare_id, id_):
    cur.execute(f"""
                UPDATE {schema}.bonuri SET status='aprobat',
                       comerciant=%s, data=%s, total=%s, inregistrare_id=%s
                WHERE id=%s
            """,
                (comerciant, data_, total, inregistrare_id, id_))


def scoate_bonul(cur, schema, id_):
    """[17.5-K54, AC542] Scoate din lista de lucru un bon necontat (dublură refuzată, decupaj greșit): fără notă, fără atingerea altor
    bonuri. Întoarce rândul scos sau None dacă bonul nu mai e de verificat (contat ori scos deja)."""
    cur.execute(f"""UPDATE {schema}.bonuri SET status='scos'
                    WHERE id=%s AND status='de_verificat' AND inregistrare_id IS NULL RETURNING id""", (id_,))
    return cur.fetchone()


def sterge_bonurile_extrase_vechi(cur, schema):
    cur.execute(f"""DELETE FROM {schema}.bonuri
                            WHERE status='extras' AND creat_la < now() - interval '24 hours'
                            RETURNING id""")
    return cur.fetchall()


def adauga_bon(cur, schema, comerciant, cui, data_, total, tva_11, tva_21, articole, tva, nr_imagini, bon_complet, status, tip, numar_document, mentiuni, cui_cumparator=None):
    # [17.5-P, AC153] `cui_cumparator` (ultimul, nou) intră în coloana lui; ordinea pozițională veche rămâne (status → tip, tip → numar_document, …).
    cur.execute(f"""
                INSERT INTO {schema}.bonuri (comerciant, cui, data, total, tva_11, tva_21, articole, tva, nr_imagini, bon_complet, status, tip, numar_document, mentiuni, orientare, cui_cumparator)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'extras', %s, %s, %s, %s, %s) RETURNING id
            """,
                (comerciant, cui, data_, total, tva_11, tva_21, articole, tva, nr_imagini, bon_complet, status, tip, numar_document, mentiuni, cui_cumparator))
    return cur.fetchone()


def trece_bonul_la_de_verificat(cur, schema, id_):
    cur.execute(f"UPDATE {schema}.bonuri SET status='de_verificat' WHERE id=%s AND status='extras' RETURNING id",
                (id_,))
    return cur.fetchone()


def sterge_bonul_extras(cur, schema, id_):
    cur.execute(f"DELETE FROM {schema}.bonuri WHERE id=%s AND status='extras' RETURNING id",
                (id_,))
    return cur.fetchone()


def aproba_bonul_cu_documente(cur, schema, factura_id, casa_operatiune_id, inregistrare_id, comerciant, data_, total, id_):
    cur.execute(f"""UPDATE {schema}.bonuri SET status='aprobat', factura_id=%s,
                            casa_operatiune_id=%s, inregistrare_id=%s,
                            comerciant=%s, data=%s, total=%s WHERE id=%s""",
                (factura_id, casa_operatiune_id, inregistrare_id, comerciant, data_, total, id_))


def chitanta_de_clasificat(cur, schema, chitanta_id):
    """[D394 Î2] Chitanța + starea notei ei: (id, data, suma, factura_id, cota_tva, anulata, casa_operatiune_id,
    inregistrare_id, status_nota)."""
    cur.execute(f"""SELECT c.id, c.data, c.suma, c.factura_id, c.cota_tva, c.anulata, c.casa_operatiune_id,
                             c.inregistrare_id, i.status
                      FROM {schema}.chitante c LEFT JOIN {schema}.inregistrari i ON i.id = c.inregistrare_id
                      WHERE c.id = %s""", (chitanta_id,))
    return cur.fetchone()


def clasifica_vanzare(cur, schema, chitanta_id, cota, inregistrare_id, casa_operatiune_id, linii):
    """[D394 Î2] Chitanța fără cotă devine vânzare: nota ciornă își schimbă rândurile (5311=4111 -> 5311 = venit +
    5311 = 4427), operațiunea de casă trece la `vanzare_fara_factura`, chitanța primește cota. Aceeași tranzacție."""
    cur.execute(f"DELETE FROM {schema}.inregistrari_linii WHERE inregistrare_id = %s", (inregistrare_id,))
    for debit, credit, suma in linii:
        if suma:
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma)
                            VALUES (%s,%s,%s,%s)""", (inregistrare_id, debit, credit, suma))
    cur.execute(f"UPDATE {schema}.casa_operatiuni SET categorie = 'vanzare_fara_factura' WHERE id = %s",
                (casa_operatiune_id,))
    cur.execute(f"UPDATE {schema}.chitante SET cota_tva = %s WHERE id = %s", (cota, chitanta_id))


def adauga_chitanta(cur, schema, serie, numar, data_, factura_id, client_nume, client_cui, suma, reprezentand, casa_operatiune_id, inregistrare_id, cota_tva=None):
    # [D394 Î2] cota_tva: doar pe chitanța de VÂNZARE fără factură (firmă exceptată de la AMEF); NULL = încasare de creanță
    cur.execute(f"""INSERT INTO {schema}.chitante
                            (serie, numar, data, factura_id, client_nume, client_cui, suma, reprezentand,
                             casa_operatiune_id, inregistrare_id, cota_tva)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (serie, numar, data_, factura_id, client_nume, client_cui, suma, reprezentand, casa_operatiune_id, inregistrare_id, cota_tva))
    return cur.fetchone()


def data_si_documentul_operatiunii(cur, schema, op_id):
    """[lotul 11, 456] (data, document) ale operațiunii de casă — chitanța emisă automat poartă data operațiunii."""
    cur.execute(f"SELECT data, document FROM {schema}.casa_operatiuni WHERE id = %s", (op_id,))
    return cur.fetchone()


def documentul_chitantei(cur, schema, op_id, inregistrare_id, document):
    """[lotul 11, 456] Încasarea facturii din Casă fără document scris de contabil: documentul ei (al operațiunii și al notei) e numărul
    chitanței emise automat — ca la „Emite chitanță” (`SERIE-NR`)."""
    cur.execute(f"UPDATE {schema}.casa_operatiuni SET document = %s WHERE id = %s", (document, op_id))
    cur.execute(f"UPDATE {schema}.inregistrari SET document_ref = %s WHERE id = %s", (document, inregistrare_id))


def anuleaza_chitantele_operatiunii(cur, schema, op_id):
    """Chitanța emisă pe operațiune nu se șterge (`trg_regula_chitanta`, OMFP 2634/2015 anexa 1 pct.15): se anulează și se păstrează.
    Factura pe care o stingea redevine neîncasată dacă nu mai are altă chitanță neanulată. Un singur loc: stornarea operațiunii și
    [lotul 11, 456] ștergerea ei (nota încă ciornă)."""
    cur.execute(f"UPDATE {schema}.chitante SET anulata = true WHERE casa_operatiune_id = %s AND NOT anulata RETURNING factura_id", (op_id,))
    for fid in [r[0] if not isinstance(r, dict) else r["factura_id"] for r in cur.fetchall()]:
        if not fid:
            continue
        cur.execute(f"SELECT 1 FROM {schema}.chitante WHERE factura_id = %s AND NOT anulata", (fid,))
        if not cur.fetchone():
            cur.execute(f"UPDATE {schema}.facturi SET platita_la = NULL WHERE id = %s", (fid,))
