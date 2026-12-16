"""Contracte pe serviciile contabile K60. O firmă izolată pe test, integral în rollback."""
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from core import conturi_bancare, db, documente_api, jurnal_api, reconciliere_api, tenant_provisioning
from core.mediu_test import verifica

ZI = date(2026, 11, 27)
IBAN_A = "RO65INGB0000000000000001"
IBAN_B = "RO38INGB0000000000000002"
PARTENER = {"nume": "KL Furnizor A", "cui": "14399840"}


@pytest.fixture
def caz(contor_schema_pastrat):
    verifica(os.environ)
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, accounting_firm_id FROM public.users WHERE rol='admin_firma' AND activ AND accounting_firm_id IS NOT NULL ORDER BY id LIMIT 1")
                user, cabinet = cur.fetchone()
            r = tenant_provisioning.provision_tenant(conn, "K60 HDD CORE TEST SRL", "872361219", cabinet, user,
                Path("tenant_template.sql").read_text(encoding="utf-8"))
            s = r["schema_name"]
            # Acces numai la schema tocmai creată. Nicio firmă existentă nu e modificată.
            with conn.cursor() as cur:
                from psycopg2 import sql
                cur.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(s)))
            yield SimpleNamespace(db=conn, s=s, t=r["tenant_id"], user=user)
        finally:
            conn.rollback()


def q(c, stmt, args=()):
    with c.db.cursor() as cur:
        cur.execute(stmt, args)
        return cur.fetchall()


def manuala(c, debit, credit, suma, document, partener=PARTENER, validata=True):
    r = jurnal_api.creeaza(c.db, c.s, document, ZI, [dict(debit=debit, credit=credit, suma=suma,
                    partener_nume=partener["nume"], partener_cui=partener.get("cui"))], document)
    assert "id" in r, r
    if validata:
        assert jurnal_api.valideaza(c.db, c.s, r["id"]).get("ok")
    return r["id"]


def extras(c, suma, iban, eticheta, cont="627", valideaza=False):
    cb, _, _ = conturi_bancare.cont_pentru_import(c.db, c.s, iban, None)
    reconciliere_api.importa_extras(c.db, c.s, [dict(data=ZI.isoformat(), detalii=eticheta, suma=suma, referinta=eticheta)],
                                  fisier=eticheta, cont=iban, cont_confirmat=True, cont_bancar=cb)
    linie, = q(c, "SELECT id FROM extras_linii WHERE descriere=%s", (eticheta,))[0]
    nota, = reconciliere_api.conteaza(c.db, c.s, linie, cont=cont, partener=PARTENER)["inregistrari"]
    if valideaza:
        assert jurnal_api.valideaza(c.db, c.s, nota)["ok"]
    return linie, nota


def scrieri(c):
    return q(c, "SELECT id,status FROM inregistrari ORDER BY id")


def storno(c, original):
    fn = getattr(jurnal_api, "storneaza_manuala", None)
    assert callable(fn), "AC833: lipsește operația stornării manuale validate"
    return fn(c.db, c.s, c.t, original, c.user, motiv="Reclasificare bancară documentată")


def test_AC833_storno_ciorna_legata_idempotenta(caz):
    c = caz
    original = manuala(c, "542", "401", 900, "K60 AVANS")
    inversa = storno(c, original)["storno_id"]
    assert q(c, "SELECT status FROM inregistrari WHERE id=%s", (inversa,)) == [("ciorna",)]
    assert q(c, "SELECT cont_debit,cont_credit,suma,partener_nume FROM inregistrari_linii WHERE inregistrare_id=%s", (inversa,)) == [("542","401",Decimal("-900"),PARTENER["nume"])]
    inainte = scrieri(c)
    storno(c, original)
    assert scrieri(c) == inainte and (original, "validata") in inainte


def test_AC832_martor_fara_storno_refuza(caz):
    c = caz
    linie, _ = extras(c, -900, IBAN_B, "K60 EXTRA", "401")
    manuala(c, "542", "401", 900, "K60 AVANS")
    inainte = scrieri(c)
    r = reconciliere_api.corecteaza(c.db, c.s, c.t, linie, c.user, cont="542", partener=PARTENER)
    assert "eroare" in r and scrieri(c) == inainte


def test_AC832_storno_validat_deblocheaza(caz):
    c = caz
    linie, _ = extras(c, -900, IBAN_B, "K60 EXTRA", "401")
    original = manuala(c, "542", "401", 900, "K60 AVANS")
    inversa = storno(c, original)["storno_id"]
    corectie = lambda: reconciliere_api.corecteaza(c.db, c.s, c.t, linie, c.user, cont="542", partener=PARTENER)
    assert "eroare" in corectie(), "Un simplu proiect de storno nu neutralizează reclasificarea validată"
    assert jurnal_api.valideaza(c.db, c.s, inversa)["ok"]
    r = corectie()
    assert r.get("nota","").split("=")[0].strip() == "542", r


def test_AC832_pereche_istorica_confirmata_fara_al_treilea_document(caz):
    c = caz
    linie, _ = extras(c,-900,IBAN_B,"K60 BANCĂ","401")
    original = manuala(c,"542","401",900,"K60 NOTĂ 1")
    inversa = manuala(c,"401","542",900,"K60 NOTĂ 64 – storno NOTĂ 1")
    anterior = scrieri(c)
    confirma = getattr(jurnal_api,"confirma_storno_existent",None)
    assert callable(confirma), "AC832: perechea manuală istorică trebuie să poată fi asociată fără o nouă notă"
    confirma(c.db,c.s,c.t,original,inversa,c.user,motiv="Confirm documentele 1 și 64")
    assert scrieri(c) == anterior
    r = reconciliere_api.corecteaza(c.db,c.s,c.t,linie,c.user,cont="542",partener=PARTENER)
    assert "inregistrari" in r, r


def test_AC831_istoric_validat_selectie_iban(caz):
    c = caz
    linie_a, nota_a = extras(c,-31,IBAN_A,"K60 vechi A",valideaza=True)
    _, nota_b = extras(c,-32,IBAN_B,"K60 vechi B",valideaza=True)
    a = conturi_bancare.salveaza(c.db,c.s,IBAN_A,"5121.01","ING")
    conturi_bancare.salveaza(c.db,c.s,IBAN_B,"5121.02","ING")
    anterior = scrieri(c)
    fn = getattr(reconciliere_api,"reatribuie_iban",None)
    assert callable(fn), "AC831: lipsește cererea de reatribuire a istoricului validat"
    fn(c.db,c.s,c.t,a["id"],[linie_a],c.user,confirma=False)
    assert scrieri(c) == anterior
    fn(c.db,c.s,c.t,a["id"],[linie_a],c.user,confirma=True)
    noi = [x for x in scrieri(c) if x not in anterior]
    assert len(noi)==2 and all(st=="ciorna" for _,st in noi), noi
    linii = q(c,"SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=ANY(%s) ORDER BY suma",([n for n,_ in noi],))
    assert linii==[("627","5121",Decimal("-31")),("627","5121.01",Decimal("31"))]
    assert q(c,"SELECT cont_credit FROM inregistrari_linii WHERE inregistrare_id=ANY(%s)",([nota_a,nota_b],))==[("5121",),("5121",)]
    dupa=scrieri(c)
    fn(c.db,c.s,c.t,a["id"],[linie_a],c.user,confirma=True)
    assert scrieri(c)==dupa


def test_AC831_martor_definirea_nu_rescrie_jurnalul(caz):
    c=caz
    _, nota=extras(c,-31,IBAN_A,"K60 A",valideaza=True)
    inainte=scrieri(c)
    conturi_bancare.salveaza(c.db,c.s,IBAN_A,"5121.01","ING")
    assert scrieri(c)==inainte
    assert q(c,"SELECT cont_credit FROM inregistrari_linii WHERE inregistrare_id=%s",(nota,))==[("5121",)]


@pytest.mark.parametrize("cont,sume", [("401",(310,420)),("4551",(150,200))],ids=["furnizori","asociati"])
def test_AC834_detaliul_reconciliaza(caz,cont,sume):
    c=caz
    terti=[PARTENER,{"nume":"KL Partener B","cui":"401002001"}]
    for suma,tert in zip(sume,terti):
        manuala(c,"5121",cont,suma,"KL validat",tert)
    manuala(c,"5121",cont,75,"KL ciornă",terti[0],validata=False)
    rand, = [r for r in documente_api.balanta(c.db,c.s,2026,11) if r["cont"]==cont]
    assert rand["sf_c"]==sum(sume)
    fn=getattr(documente_api,"balanta_parteneri",None)
    assert callable(fn), "AC834: lipsește defalcarea serviciului pe partener"
    det=fn(c.db,c.s,2026,11,cont)
    assert sorted((r["partener_nume"],r["rul_c"],r["sf_c"]) for r in det)==sorted((x["nume"],s,s) for x,s in zip(terti,sume))


def test_AC834_martor_cinci_egalitati(caz):
    c=caz
    manuala(c,"628","401",310,"KL cheltuială")
    manuala(c,"5121","4551",150,"KL aport")
    randuri=documente_api.balanta(c.db,c.s,2026,11)
    for grup in ("si","prec","rul","tot","sf"):
        assert sum(r[grup+"_d"] for r in randuri)==sum(r[grup+"_c"] for r in randuri)


def test_AC832_martor_inversa_altui_partener_nu_stinge_originalul(caz):
    c=caz
    linie,_=extras(c,-900,IBAN_B,"Extras martor","401")
    manuala(c,"542","401",900,"Avans K60",PARTENER)
    manuala(c,"401","542",900,"Alt document",{"nume":"KL Alt furnizor","cui":"401002001"})
    inainte=scrieri(c)
    r=reconciliere_api.corecteaza(c.db,c.s,c.t,linie,c.user,cont="542",partener=PARTENER)
    assert "eroare" in r and scrieri(c)==inainte


def test_AC833_martor_nota_validata_ramane_intacta(caz):
    c=caz
    nota=manuala(c,"542","401",900,"Nota originală")
    r=jurnal_api.editeaza(c.db,c.s,nota,descriere="schimbare")
    assert "eroare" in r
    assert q(c,"SELECT descriere,status FROM inregistrari WHERE id=%s",(nota,))==[("Nota originală","validata")]


@pytest.mark.parametrize("platitor,destinatie,inceput,data_facturii,deduce", [
    (False, "taxabil", None, "2026-10-18", False),
    (False, "scutit", None, "2026-10-18", False),
    (True, "taxabil", "2026-11-12", "2026-11-11", False),
    (True, "scutit", "2026-11-12", "2026-11-11", False),
    (True, "taxabil", "2026-11-12", "2026-11-12", True),
], ids=["neplatitor_implicit", "neplatitor_scutit", "inainte_implicit",
        "inainte_scutit", "din_ziua_inregistrarii"])
def test_AC858_TVA_factura_interna(monkeypatch,platitor,destinatie,inceput,data_facturii,deduce):
    from core import uc_factura_primita as primita
    from core.test_lot13_ops_schema import SCH, schema_ops, _FaraCommit
    from core.test_lot13_ops_productie import _firma
    with schema_ops(monkeypatch) as (conn,cur,uc):
        _firma(cur)
        cur.execute("UPDATE firma_profil SET platitor_tva=%s, platitor_tva_anaf_inceput=%s WHERE id=1",(platitor,inceput))
        corp=dict(tert_nume="Furnizor de probă",tert_cui="14399840",tert_tara="RO",tert_oras="Cluj",
                  tert_adresa="Strada Probe",numar="858",serie="K60",data_emitere=data_facturii,moneda="RON",
                  cont="628",conturi=["628"],destinatii=[destinatie],tert_platitor_tva=True,
                  linii=[dict(descriere="Servicii",cantitate=1,pret_unitar=2000,cota_tva=21,um="serv")])
        f=primita.factura_din_formular(corp)
        rezultat=primita.valideaza(_FaraCommit(conn),SCH,f,corp,dict(platitor_tva=True,tva_la_incasare=False))
        nota=rezultat["contare"]["inregistrare_id"]
        cur.execute("SELECT cont_debit,SUM(suma) FROM inregistrari_linii WHERE inregistrare_id=%s AND cont_credit='401' GROUP BY cont_debit",(nota,))
        valori=dict(cur.fetchall())
        assert valori.get("4426",0)==(420 if deduce else 0),valori
        assert valori.get("628")== (2000 if deduce else 2420),valori



# [17.5-K61, AC856] nod nou (impact_17_5_K61.tsv): alegerea contabilului pentru CIM-ul din 30.11 fără zile lucrătoare rămase schimbă numai
# lista asiguraților din D112 a lunii (d112._aplica_alegerile); statul, contractul (data CIM), salariul și pontajul rămân identice înainte
# și după ambele alegeri, iar o confirmare identică nu scrie al doilea eveniment. Cele cinci cazuri AC858 de mai sus rămân neschimbate.
def test_AC856_alegerea_nu_modifica_statul(caz):
    import xml.etree.ElementTree as ET
    from core import d112, stat_plata_api
    from core.common import Perioada
    q(caz, "UPDATE firma_profil SET caen='6202', declarant_nume='Test', declarant_prenume='KL', declarant_functie='administrator' "
           "WHERE id=1 RETURNING id")
    ids = {}
    for i, zi in enumerate((23, 24, 25, 26, 27, 30), 1):
        baza = "190010141" + str(i).zfill(3)
        cifra = sum(int(a) * int(b) for a, b in zip(baza, "279146358279")) % 11
        (sid,), = q(caz, """INSERT INTO salariati(cnp,nume,prenume,data_angajare,data_nastere,part_time,ore_zi,judet_casa,functie_baza,
                scutit_contrib_minim,persoane_intretinere,copii_scolarizati,declaratie_copii)
                VALUES(%s,%s,'Test',%s,'1990-01-01',false,8,'B',true,false,0,0,false) RETURNING id""",
                    (baza + str(1 if cifra == 10 else cifra), "KL" + str(i), date(2026, 11, zi)))
        q(caz, "INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES(%s,%s,4325) RETURNING salariat_id", (sid, date(2026, 11, zi)))
        ids[zi] = sid
    sid30 = ids[30]

    def stare():
        return (stat_plata_api.stat_plata(caz.db, caz.s, 2026, 11),
                q(caz, "SELECT * FROM salariati ORDER BY id"), q(caz, "SELECT * FROM salariu_istoric ORDER BY salariat_id, valabil_din"),
                q(caz, "SELECT * FROM pontaj ORDER BY salariat_id, zi"), q(caz, "SELECT * FROM suspendari_contract ORDER BY id"))

    def asigurati(luna):
        xml, res = d112.genereaza(caz.db, caz.s, Perioada(2026, luna=luna))
        doc = ET.fromstring(xml)
        return [p.get("dataAng") for p in doc.findall("{*}asigurat")], int(doc.find(".//{*}angajatorB").get("B_pensie")), res

    inainte = stare()
    _, sal = d112.pull(caz.db, caz.s, Perioada(2026, luna=11))
    assert [x["id"] for x in d112.cim_fara_zile(sal, 2026, 11)] == [sid30]
    assert str(next(x for x in sal if x["id"] == sid30)["data_angajare"]) == "2026-11-30"
    _, sal12 = d112.pull(caz.db, caz.s, Perioada(2026, luna=12))
    assert d112.cim_fara_zile(sal12, 2026, 12) == []
    _, _, res0 = asigurati(11)
    assert [(x["id"], x["alegere"]) for x in res0.cim_fara_zile] == [(sid30, None)]
    for alegere, numar in (("exclude", 5), ("include", 6)):
        assert d112.confirma_alegeri(caz.db, caz.s, caz.t, 2026, 11, {str(sid30): alegere}, {"uid": caz.user, "rol": "admin_firma"}) == 1
        assert d112.confirma_alegeri(caz.db, caz.s, caz.t, 2026, 11, {str(sid30): alegere}, {"uid": caz.user, "rol": "admin_firma"}) == 0
        date_ang, b_pensie, res = asigurati(11)
        assert len(date_ang) == numar and b_pensie == 5 and ("30.11.2026" in date_ang) == (alegere == "include")
        assert [(x["id"], x["alegere"]) for x in res.cim_fara_zile] == [(sid30, alegere)]
        date12, b12, _ = asigurati(12)
        assert len(date12) == 6 and b12 == 6 and "30.11.2026" in date12
        assert stare() == inainte, "alegerea D112 a schimbat statul, contractul, salariul sau pontajul"
    evenimente = q(caz, "SELECT felul FROM public.jurnal_actiuni WHERE firma_id=%s AND document_tip='d112_alegere' AND document_ref=%s ORDER BY id",
                   (caz.t, "2026-11/%d" % sid30))
    assert [e[0] for e in evenimente] == ["d112_exclude", "d112_include"]
