# -*- coding: utf-8 -*-
"""REPOSITORY — portalul clientului: solicitări și clienți.

[P7 · V1, 13.09.2026] Citirile de aici stăteau în corpul rutelor din `main.py`. Textul canonic
(`PLAN_HARDENING.md:842`) spune că repository-ul e *„singurul care știe SQL și scheme"*, iar ruta nu
conține SQL — deci SQL-ul s-a mutat, nu s-a rescris: aceleași instrucțiuni, aceiași parametri,
aceeași ordine, același `fetchone`/`fetchall`.

FIECARE FUNCȚIE PRIMEȘTE CURSORUL APELANTULUI. Nu deschide conexiuni, nu comite, nu face rollback,
nu construiește `HTTPException` și nu decide niciun cod HTTP. *Așa rămâne întreagă tranzacția pe
care o deține apelantul — contractul P4, care nu se redeschide aici.*
"""


def cate_solicitari_necitite(cur, tenant_id):
    cur.execute("SELECT count(*) FROM public.solicitari_client "
                "WHERE tenant_id=%s AND autor_rol='cabinet' AND citit=false",
                (tenant_id,))
    return cur.fetchone()


def solicitarile_firmei(cur, tenant_id):
    cur.execute("SELECT id, mesaj, autor_rol, creat_la FROM public.solicitari_client "
                "WHERE tenant_id=%s ORDER BY id",
                (tenant_id,))
    return cur.fetchall()


def solicitarile_pentru_cabinet(cur, tenant_id):
    cur.execute("SELECT id, mesaj, autor_rol, creat_la, citit FROM public.solicitari_client "
                "WHERE tenant_id=%s ORDER BY id",
                (tenant_id,))
    return cur.fetchall()


def clientul_exista(cur, client_id):
    cur.execute("SELECT 1 FROM clienti WHERE id=%s",
                (client_id,))
    return cur.fetchone()


# ── P7 · V2: scrierile, mutate din rute ──────────────────────────────

def adauga_solicitare(cur, tenant_id, mesaj, autor_rol):
    cur.execute("INSERT INTO public.solicitari_client (tenant_id, mesaj, autor_rol, autor_id) "
                "VALUES (%s,%s,'client',%s)",
                (tenant_id, mesaj, autor_rol))


def adauga_solicitare_2(cur, tenant_id, mesaj, autor_rol):
    cur.execute("INSERT INTO public.solicitari_client (tenant_id, mesaj, autor_rol, autor_id) "
                "VALUES (%s,%s,'cabinet',%s)",
                (tenant_id, mesaj, autor_rol))


# ── [lotul 13, comanda Costin 13.1] cifrele portalului pe aceeași bază ─────────────────────────────────────────────────────────────

#: [559] „Portalul folosește aceeași bază peste tot.” Fragmentul SQL (pe `f`, tabela `facturi` a firmei) al facturilor care intră în cifrele
#: clientului: cele cu nota contabilă VALIDATĂ de contabil (aceeași bază ca balanța — „evidența = ce a validat un om”, decizia Costin
#: 08.10.2026 §6 pct.7) și facturile deschise preluate (soldul lor stă în balanța de deschidere). O factură cu nota încă ciornă nu intră nici
#: în „De încasat”, nici în Scadențar, nici în previziune.
CONDITIE_NOTA_VALIDATA = (" AND (f.tip = 'preluata' OR EXISTS (SELECT 1 FROM inregistrari i WHERE i.factura_id = f.id AND i.sursa = 'facturi'"
                          " AND i.status = 'validata'))")   # 'preluata' = `nomenclator_status_factura.TIP_SOLD_PRELUAT` (gard în test_lot13)


#: [17.5-L, AC169] complementul exact al lui `CONDITIE_NOTA_VALIDATA`: facturile deschise a căror notă nu e (încă) validată de contabil
CONDITIE_NOTA_NEVALIDATA = " AND NOT (" + CONDITIE_NOTA_VALIDATA[len(" AND "):] + ")"


def facturi_deschise_nevalidate(cur, directie):
    """Facturile `directie` care mai au ceva de încasat / de plătit și NU sunt în `CONDITIE_NOTA_VALIDATA` (nota în ciornă sau lipsă): cu
    `facturi_deschise_validate` alcătuiesc, disjunct, toate facturile deschise relevante. Cursorul e pe schema firmei."""
    from core import repo_facturi as _rf
    return _rf.de_incasat(cur, directie, CONDITIE_NOTA_NEVALIDATA)


def facturi_deschise_validate(cur, directie):
    """Facturile `directie` (emisa / primita) care mai au ceva de încasat / de plătit (`repo_facturi.de_incasat`, starea de încasare
    unică), numai cele din `CONDITIE_NOTA_VALIDATA`. Cursorul e pe schema firmei."""
    from core import repo_facturi as _rf
    return _rf.de_incasat(cur, directie, CONDITIE_NOTA_VALIDATA)



def miscari_obligatii(cur, schema, de_la, pana_la, conturi):
    """Note validate după perioada declarației, cu ambele conturi pentru a distinge mutările de plăți."""
    prefixe = [c + "%" for c in conturi]
    cur.execute(f"""SELECT l.cont_debit, l.cont_credit, l.suma
                      FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                     WHERE i.status = 'validata' AND i.data BETWEEN %s AND %s
                       AND (l.cont_debit LIKE ANY(%s) OR l.cont_credit LIKE ANY(%s))
                     ORDER BY i.data, i.id, l.id""", (de_la, pana_la, prefixe, prefixe))
    return cur.fetchall()
