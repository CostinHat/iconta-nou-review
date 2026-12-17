#!/usr/bin/env python3
"""Seed REPRODUCTIBIL (R2) — C-4 Tranșa 2: coerență + TVA.

Provizionează cabinet Prisma + cele 11 tenant-uri din C-2 (M1,M2,P1,P2,N1,S1,S2,S3,
NR1,T1,T2 — S4=tenant_001 e provizionat de tranșa 1) și populează tranzacțiile de
COERENȚĂ R3 (T-1…T-7): fiecare factură apare la EMITENT (directie='emisa') și la
PRIMITOR (directie='primita') cu numar/serie/dată/total/tva IDENTICE → D394
vânzări↔cumpărări + control încrucișat se verifică din DATE.

Rulare:  venv/bin/python3 date_test/seed/transa2_coerenta_tva.py [--only-provision]
Idempotent: re-rulabil (nu dublează firme, nu dublează facturi).

Parametri 2026 (C-1): cotă TVA standard 21% (Legea 141/2025 art.291, valabil 01.08.2025).
CUI-uri fictive verificate ANAF v9 05.08 (lot 95–96M, gasit=False) — C-2 secțiunea A.
"""
import os
from decimal import Decimal, ROUND_HALF_UP
import sys
sys.path.insert(0, ".")
from core import db, auth_api, tenant_provisioning as tp

CAB_NUME = "Cabinet Contabil Prisma SRL"
CAB_EMAIL = "patron@prisma-cont.test"
# [comanda Costin 05.10.2026] parola cabinetului de probă NU stă în cod (oglinda e publică): din mediu, `~/.iconta/test.env`
CAB_PAROLA = os.environ.get("SEED_CABINET_PAROLA")

# ---- FIRME (C-2 sect. B) : (cheie, nume, cui, caen, regim_fiscal, platitor_tva, tip_decont, operatiuni_ic) ----
# cui = 8 cifre fără prefix RO (DB stochează fără RO; RO e doar afișare pt plătitori). tip_decont: L=lunar T=trim.
FIRME = [
    ("M1",  "Coafor Micro Neplatitor SRL",     "95138914", "9602", "micro",  False, "T", False),
    ("M2",  "Comert Micro TVA SRL",            "95141537", "4711", "micro",  True,  "T", False),
    ("P1",  "Distributie Profit IC SRL",       "95275466", "4669", "profit", True,  "L", True),
    ("P2",  "Constructii Profit Trim SRL",     "95363126", "4321", "profit", True,  "T", False),
    ("N1",  "Achizitii IC Neplatitor SRL",     "95451848", "4791", "micro",  False, "T", True),
    ("S1",  "Agentie Turism Marja SRL",        "95687300", "7911", "profit", True,  "L", False),
    ("S2",  "Second Hand Marja SRL",           "95775518", "4779", "profit", True,  "L", False),
    ("S3",  "Ferma Agricultor Forfetar SRL",   "95873249", "0111", "micro",  False, "T", False),
    ("NR1", "IT Servicii Nerezidenti SRL",     "95904434", "6201", "profit", True,  "L", False),
    ("T1",  "Startup Partial 2026 SRL",        "96385785", "6201", "micro",  False, "T", False),
    ("T2",  "Trecere Micro Profit SRL",        "96516171", "4652", "micro",  True,  "T", False),
]
# S4 (tranșa 1) — deja provizionat ca tenant_001; îl folosim pt T-7.
S4_CUI = "96653616"

# ---- COERENȚA R3 (C-4 sect. C) : T-1…T-7 ----
# (cheie, emitent, primitor, data, net, tva, cota_tva_linie, taxare_inversa, categ_331, emitent_platitor, nota)
# net/tva/total IDENTICE pe ambele laturi. cota 21% pt standard; T-3 neplătitor (tva 0, cota 0);
# T-5 forfetar agricol (tva=forfait 8%, cota linie 0 — exceptia numită D394); T-6 taxare inversă (tva 0 pe factură).
TRANZACTII = [
    ("T1", "P1",  "M2", "2026-03-15", 50000, 10500, 21, False, None,          True,  "marfa; TVA lunar(P1) <-> trim(M2)"),
    ("T2", "P1",  "P2", "2026-04-10", 80000, 16800, 21, False, None,          True,  "marfa profit<->profit"),
    ("T3", "M1",  "P1", "2026-02-20",  8000,     0,  0, False, None,          False, "furnizor NEPLATITOR -> P1 fara drept deducere"),
    ("T4", "NR1", "P1", "2026-05-05", 30000,  6300, 21, False, None,          True,  "servicii IT intern"),
    ("T5", "S3",  "P1", "2026-06-12", 25000,  2000,  0, False, None,          False, "agricultor forfetar 8% (art.315^1); D394 achizitie de la agricultor"),
    ("T6", "P2",  "S1", "2026-07-08", 40000,     0, 21, True,  "cladiri_terenuri", True,  "taxare inversa art.331 lit.g (livrare cladire/teren); S1 autolichideaza. NB: constructii-LUCRARI nu mai e taxare inversa (abrogat); cladiri_terenuri (lit.g) e categoria valida -> codPR 27 in D394"),
    ("T7", "P1",  "S4", "2026-03-20", 60000, 12600, 21, False, None,          True,  "materii prime/utilaje; S4 cumparator TVA deductibila"),
]
SERIE = "COER"

# [17.5-U757, AC696 / CONFORMITATE R32] ANTETUL SE DERIVĂ DIN LINII: TVA-ul de pe antet = Σ (net × cota liniei) / 100, rotunjit la leu, pe
# fiecare latură. Excepția e DECLARATĂ, cu identitatea exactă (firma, seria, numărul, sensul) și motivul — divergența intenționată a
# scenariului, nu o cifră scrisă pe lângă linii. Orice altă divergență antet ↔ linii în seria COER e un defect al datelor de test
# (garda: core/test_seed_coerenta_tva_U757.py, care o confruntă cu baza și o numește).
DIVERGENTE_INTENTIONATE = {
    # (cheia tranzacției, sensul): (firma, antet, din linii, motivul)
    ("T5", "emisa"): ("S3", 2000, 0, "agricultor forfetar: compensația de 8 % (art. 315^1 CF) stă pe antet, linia are cota 0 — excepția numită în D394"),
    ("T5", "primita"): ("P1", 2000, 0, "aceeași factură la cumpărător: compensația forfetară pe antet, cota 0 pe linie"),
    ("T6", "primita"): ("S1", 0, 8400, "taxare inversă (art. 331 lit. g): factura vine fără TVA, iar linia poartă cota bunului (21 %) pentru autolichidare"),
}


def tva_antet(k, sens, net, tva_scenariu, cota_linie):
    """TVA-ul de pe antetul laturii: valoarea scenariului numai pentru o divergență declarată, altfel derivată din linia ei."""
    if (k, sens) in DIVERGENTE_INTENTIONATE:
        return tva_scenariu
    return int((Decimal(net) * Decimal(cota_linie) / Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _incarca_db_env():
    import os
    cale = os.path.expanduser("~/.iconta/db.env")
    if not os.path.exists(cale):
        return
    for linie in open(cale, encoding="utf-8"):
        linie = linie.strip()
        if linie and not linie.startswith("#") and "=" in linie:
            k, v = linie.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def ensure_cabinet(conn):
    with conn.cursor() as c:
        c.execute("SELECT id FROM public.accounting_firms WHERE nume=%s", (CAB_NUME,))
        r = c.fetchone()
        if r:
            fid = r[0]
            c.execute("SELECT id FROM public.users WHERE accounting_firm_id=%s AND rol='admin_firma' ORDER BY id LIMIT 1", (fid,))
            return fid, c.fetchone()[0]
    if not CAB_PAROLA:
        raise SystemExit("SEED_CABINET_PAROLA lipsește din mediu (~/.iconta/test.env): parola cabinetului de probă nu stă în cod")
    res = auth_api.inregistreaza_cabinet(conn, CAB_EMAIL, CAB_PAROLA, CAB_NUME, "Dobrescu", "Elena")
    assert res.get("ok"), res
    return res["firm_id"], res["user_id"]


def ensure_tenant(conn, fid, uid, tpl, nume, cui, caen, regim, platitor, tip_decont, ic):
    """Idempotent: întoarce (schema, nou?). Setează firma_profil complet."""
    with conn.cursor() as c:
        c.execute("SELECT schema_name FROM public.tenants WHERE cui=%s AND accounting_firm_id=%s", (cui, fid))
        r = c.fetchone()
        if r:
            schema, nou = r[0], False
        else:
            res = tp.provision_tenant(conn, nume, cui, fid, uid, tpl)
            schema, nou = res["schema_name"], True
    with conn.cursor() as c:
        # profil complet: declarațiile TVA (D300/D394/D390) cer identificare + bancă/IBAN
        # (poarta D300 27.07 cere banca+IBAN) + declarant. Valori de test valide structural.
        c.execute(
            'UPDATE "%s".firma_profil SET nume=%%s, cui=%%s, caen=%%s, regim_fiscal=%%s, '
            'platitor_tva=%%s, tip_decont=%%s, operatiuni_ic=%%s, '
            'adresa=%%s, oras=%%s, judet=%%s, cod_postal=%%s, banca=%%s, iban=%%s, '
            'telefon=%%s, email=%%s, declarant_nume=%%s, declarant_prenume=%%s, declarant_functie=%%s '
            'WHERE id=1' % schema,
            (nume, cui, caen, regim, platitor, tip_decont, ic,
             "Str. Testului nr. 1", "Bucuresti", "București", "010101",
             "Banca Test", "RO49AAAA1B31007593840000", "0210000001", "firma@test.ro",
             "Dobrescu", "Elena", "ADMINISTRATOR"))
    return schema, nou


def _schema_for(conn, fid, cui):
    with conn.cursor() as c:
        c.execute("SELECT schema_name FROM public.tenants WHERE cui=%s AND accounting_firm_id=%s", (cui, fid))
        r = c.fetchone()
        return r[0] if r else None


def _factura_exista(conn, schema, numar, directie, data):
    with conn.cursor() as c:
        c.execute('SELECT id FROM "%s".facturi WHERE numar=%%s AND directie=%%s AND data_emitere=%%s'
                  % schema, (numar, directie, data))
        return c.fetchone() is not None


def _insert_factura(conn, schema, *, numar, serie, data, directie, tert_cui, tert_nume,
                    net, tva, cota_linie, taxare_inversa, categ_331, tert_platitor):
    total = net + tva
    import re as _re
    tert_tara = (tert_cui or "")[:2].upper() if _re.match(r"^[A-Za-z]{2}", tert_cui or "") else "RO"  # [B1] prefix VIES = tara
    with conn.cursor() as c:
        c.execute(
            'INSERT INTO "%s".facturi (numar, serie, data_emitere, directie, tert_cui, tert_nume, '
            'total, tva, moneda, tip, taxare_inversa, categorie_331, tert_platitor_tva, tert_tara) '
            'VALUES (%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s) RETURNING id' % schema,
            (numar, serie, data, directie, tert_cui, tert_nume, total, tva, "RON", "factura",
             taxare_inversa, categ_331, tert_platitor, tert_tara))
        fid = c.fetchone()[0]
        c.execute(
            'INSERT INTO "%s".factura_linii (factura_id, descriere, um, cantitate, pret_unitar, cota_tva) '
            'VALUES (%%s,%%s,%%s,%%s,%%s,%%s)' % schema,
            (fid, "coerenta R3", "buc", 1, net, cota_linie))
    return fid


def seed_coerenta(conn, fid, cuimap, numemap):
    """Inserează T-1…T-7 la ambele capete. Idempotent. Întoarce raport per tranzacție."""
    rap = []
    for (k, em, pr, data, net, tva, cota, ti, categ, em_plat, nota) in TRANZACTII:
        numar = "%s-%s" % (SERIE, k)
        em_cui, pr_cui = cuimap[em], cuimap[pr]
        em_nume, pr_nume = numemap[em], numemap[pr]
        em_schema, pr_schema = _schema_for(conn, fid, em_cui), _schema_for(conn, fid, pr_cui)
        assert em_schema and pr_schema, "schema lipsa pt %s (%s->%s)" % (k, em, pr)
        actiuni = []
        # TAXARE INVERSĂ (art.331): furnizorul EMITE fără TVA (cotă 0 pe linie — D394 tip V cere
        # cotă 0, R217.2); cumpărătorul PRIMEȘTE cu cota BUNULUI (21) ca să autolichideze (4426=4427).
        em_cota = 0 if ti else cota
        pr_cota = cota          # pt ti, `cota` din tuplu = cota bunului (21) → autolichidare la primitor
        # latura EMITENT (vanzare / emisa)
        if not _factura_exista(conn, em_schema, numar, "emisa", data):
            _insert_factura(conn, em_schema, numar=numar, serie=SERIE, data=data, directie="emisa",
                            tert_cui=pr_cui, tert_nume=pr_nume, net=net, tva=tva_antet(k, "emisa", net, tva, em_cota), cota_linie=em_cota,
                            taxare_inversa=ti, categ_331=categ, tert_platitor=True)
            actiuni.append("emisa@%s" % em)
        # latura PRIMITOR (cumparare / primita)
        if not _factura_exista(conn, pr_schema, numar, "primita", data):
            _insert_factura(conn, pr_schema, numar=numar, serie=SERIE, data=data, directie="primita",
                            tert_cui=em_cui, tert_nume=em_nume, net=net, tva=tva_antet(k, "primita", net, tva, pr_cota), cota_linie=pr_cota,
                            taxare_inversa=ti, categ_331=categ, tert_platitor=em_plat)
            actiuni.append("primita@%s" % pr)
        rap.append((k, "%s->%s" % (em, pr), net + tva, ", ".join(actiuni) or "deja prezent"))
    return rap


# ---- ACOPERIRE C-4 transa 2 (b): achizitie IC de la furnizor UE EXTERN (D390) ----
# FARA coerenta A<->B (furnizorul e extern setului) - C4_date.md "IC fara coerenta A<->B".
IC_EXTERN = [
    # (firma, numar, data, cui_ue, nume_ue, net) ; CUI UE valid pe DUK (algoritm tara R24.1)
    ("P1", "COER-ICB", "2026-05-08", "DE136695976", "BAUHAUS GMBH", 15000),
]


def seed_ic_extern(conn, fid, cuimap):
    """Achizitii IC de bunuri de la furnizori UE externi (alimenteaza D390 tip A). Idempotent."""
    rap = []
    for (fk, numar, data, cui_ue, nume_ue, net) in IC_EXTERN:
        schema = _schema_for(conn, fid, cuimap[fk])
        assert schema, "schema lipsa pt %s" % fk
        if _factura_exista(conn, schema, numar, "primita", data):
            rap.append((fk, "IC<-%s" % cui_ue, net, "deja prezent")); continue
        _insert_factura(conn, schema, numar=numar, serie=SERIE, data=data, directie="primita",
                        tert_cui=cui_ue, tert_nume=nume_ue, net=net, tva=0, cota_linie=0,
                        taxare_inversa=False, categ_331=None, tert_platitor=False)
        rap.append((fk, "IC<-%s" % cui_ue, net, "inserata"))
    return rap


# ---- ACOPERIRE C-4 transa 2 (c): d301_operatiuni pt N1 (D301, decont special IC) ----
D301_OPS = [
    # (firma, an, luna, tip, nr_doc, data_doc ZZ.LL.AAAA, val_valuta, tip_valuta, curs, tva)
    # N1 (neplatitor cu operatiuni IC) - achizitie IC bunuri peste pragul L10 (10.000 EUR), art.317.
    ("N1", 2026, 6, 1, "INV-DE-77", "15.06.2026", 10500, "EUR", 4.9772, 10975),
]


def seed_d301(conn, fid, cuimap):
    """Randuri d301_operatiuni (D301 citeste tabelul, NU facturi). Idempotent pe (an,luna,nr_doc)."""
    rap = []
    for (fk, an, luna, tip, nr_doc, data_doc, val, valuta, curs, tva) in D301_OPS:
        schema = _schema_for(conn, fid, cuimap[fk])
        assert schema, "schema lipsa pt %s" % fk
        with conn.cursor() as c:
            c.execute('SELECT id FROM "%s".d301_operatiuni WHERE an=%%s AND luna=%%s AND nr_doc=%%s'
                      % schema, (an, luna, nr_doc))
            if c.fetchone():
                rap.append((fk, "d301 %s" % nr_doc, val, "deja prezent")); continue
            c.execute('INSERT INTO "%s".d301_operatiuni (an,luna,tip,nr_doc,data_doc,val_valuta,tip_valuta,curs,tva) '
                      'VALUES (%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s)' % schema,
                      (an, luna, tip, nr_doc, data_doc, val, valuta, curs, tva))
        rap.append((fk, "d301 %s" % nr_doc, val, "inserata"))
    return rap


def main():
    _incarca_db_env()
    db.init_pool()
    tpl = open("tenant_template.sql", encoding="utf-8").read()
    with db.get_conn() as conn:
        fid, uid = ensure_cabinet(conn)
        print("cabinet firm_id=%d user_id=%d" % (fid, uid))
        cuimap = {"S4": S4_CUI}
        numemap = {"S4": "Panificatie Salarii Speciale SRL"}
        for (k, nume, cui, caen, regim, platitor, tipd, ic) in FIRME:
            schema, nou = ensure_tenant(conn, fid, uid, tpl, nume, cui, caen, regim, platitor, tipd, ic)
            cuimap[k], numemap[k] = cui, nume
            print("  %-3s cui=%s schema=%s (nou=%s) regim=%s tva=%s per=%s ic=%s"
                  % (k, cui, schema, nou, regim, platitor, tipd, ic))
        if "--only-provision" not in sys.argv:
            print("coerenta R3:")
            for (k, sens, total, act) in seed_coerenta(conn, fid, cuimap, numemap):
                print("  %-3s %-9s total=%-8d %s" % (k, sens, total, act))
            print("achizitii IC externe (D390):")
            for (k, sens, total, act) in seed_ic_extern(conn, fid, cuimap):
                print("  %-3s %-16s val=%-8d %s" % (k, sens, total, act))
            print("d301_operatiuni (D301):")
            for (k, sens, total, act) in seed_d301(conn, fid, cuimap):
                print("  %-3s %-16s val=%-8d %s" % (k, sens, total, act))
        print("OK.")


if __name__ == "__main__":
    main()
