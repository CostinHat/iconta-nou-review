"""Regresii de serviciu și martori pe date sintetice."""
from contextlib import closing
import os
import uuid
from unittest.mock import patch

import pytest
from core import db
from core.mediu_test import verifica


@pytest.fixture
def firma():
    verifica(os.environ)
    db.init_pool()
    with db.get_conn() as cn, cn.cursor() as cur:
        cur.execute("SELECT id, schema_name FROM public.tenants WHERE nume=%s", ("F1 Comert Stoc SRL",))
        randuri = cur.fetchall()
        assert len(randuri) == 1, randuri
        return randuri[0]


@pytest.mark.parametrize("aceeasi_identitate", [True,False])
def test_AC581_identitate_in_compensare(aceeasi_identitate):
    from core import compensari_api
    def factura(i, nume, directie):
        return dict(id=i,document="CZ"+str(i),data="2026-11-01",partener=nume,cui="14399840",
                    directie=directie,afirmatie=None,rest="100.00",total="100.00")
    date=[factura(1,"ALFA SRL","emisa"),factura(2,"ALFA SRL" if aceeasi_identitate else "BETA SRL","primita")]
    with patch.object(compensari_api,"facturi_deschise",return_value=date):
        r=compensari_api.propunere(None,"")
    perechi=[p for partener in r["parteneri"] for p in partener["perechi"]]
    if aceeasi_identitate:
        assert len(perechi)==1
    else:
        assert not perechi or all(p.get("necesita_confirmare") or p.get("blocata") for p in perechi), r


def test_AC815_bon_cu_original_neutralizat(firma):
    from core import facturi_api
    bon="Z"+uuid.uuid4().hex[:8]
    with db.get_conn(firma[1]) as cn, cn.cursor() as cur:
        def adauga(nume,storno=None):
            cur.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,directie,status,tert_nume,tert_cui,
                bon_fiscal_nr,bon_fiscal_data,storno_din_id) VALUES(%s,'2026-10-22',%s,0,'emisa','emisa',
                'Partener proba','14399840',%s,'2026-10-22',%s) RETURNING id""",(nume,-10 if storno else 10,bon,storno))
            return cur.fetchone()[0]
        try:
            a=adauga("ACTIV"); b=adauga("ORIGINAL"); adauga("STORNO",b)
            gasite=facturi_api.lista_facturi(cn,bon_nr=bon,bon_data="2026-10-22")
            assert [r["id"] for r in gasite]==[a], gasite
        finally:
            cn.rollback()


def test_AC826_acord_pentru_capitalul_social():
    from core.capital_social import mesaj_la_deschidere
    text=mesaj_la_deschidere(["capitalul social"],None,None,[])
    assert "capitalul social" in text and "fără ea" not in text, text


def test_AC825_moneda_nu_se_deduce_din_stat():
    from core import d318
    from core.test_d318_formular import _m
    prof={"cui":"14399840","denumire":"F1"}
    erori=d318.erori_generare(prof,_m(refunding_country="DE",currency=""))
    assert any("moneda" in str(e).casefold() for e in erori),erori
    erori=d318.erori_generare(prof,_m(refunding_country="DE",currency="EUR"))
    assert not any("alege moneda" in str(e).casefold() for e in erori),erori


def test_AC447_refuz_fara_d100_depusa(firma):
    from fastapi.testclient import TestClient
    from core import auth_api
    import main
    tid,schema=firma
    with db.get_conn() as cn, cn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.declaratii_depuse WHERE tenant_id=%s AND an=2026 AND luna=9 AND lower(tip)='d100'",(tid,))
        assert not cur.fetchall(), "Profilul cere un trimestru fără inițială."
        cur.execute("SELECT id FROM public.users WHERE email=%s",('dovada.71507@sesiuneab.test',))
        token=auth_api.sesiune_pentru_user(cn,cur.fetchone()[0])["token"]
        cur.execute("SELECT count(*) FROM public.declaratii_coada WHERE tenant_id=%s",(tid,))
        numar=cur.fetchone()[0]
    with closing(TestClient(main.app,headers={"Authorization":"Bearer "+token})) as api:
        r=api.post("/declaratii/d710",json={"tenant_id":tid,"an":2026,"trim":3,
            "obligatii":[{"cod_oblig":"121","suma_dat_i":100,"suma_dat_c":150,"cota":1}]})
    assert r.status_code==422 and "d100" in r.text.lower(), (r.status_code,r.text[:250])
    with db.get_conn() as cn,cn.cursor() as cur:
        cur.execute("SELECT count(*) FROM public.declaratii_coada WHERE tenant_id=%s",(tid,))
        assert cur.fetchone()[0]==numar


def test_AC818_proiectii_explicit_nominale(firma):
    from scripts.audit_cod_schema import audit, TRASEE
    with db.get_conn(firma[1]) as cn:
        rezultat=audit(cn,TRASEE,firma[1])
    assert len(rezultat["trasee"])==5 and all(t["verificate"] for t in rezultat["trasee"])
    assert rezultat["refuzuri"]==[], rezultat["refuzuri"]


def test_AC812_fara_pdf_fara_partener(firma):
    from core import auth_api
    from fastapi.testclient import TestClient
    import main
    tid,schema=firma
    with db.get_conn(schema) as cn,cn.cursor() as cur:
        cur.execute("INSERT INTO contracte_sabloane(nume,continut) VALUES(%s,%s) RETURNING id",
            ("Z2 "+uuid.uuid4().hex,"Contract cu {{partener_nume}}"))
        sablon=cur.fetchone()[0]
    try:
        with db.get_conn() as cn,cn.cursor() as cur:
            cur.execute("SELECT id FROM public.users WHERE email=%s",('dovada.71507@sesiuneab.test',))
            token=auth_api.sesiune_pentru_user(cn,cur.fetchone()[0])["token"]
        with closing(TestClient(main.app,headers={"Authorization":"Bearer "+token})) as api:
            r=api.post(f"/tenants/{tid}/contracte/genereaza",json={"sablon_id":sablon,"client_id":None})
        assert r.status_code in (400,422) and not r.content.startswith(b"%PDF"),(r.status_code,r.headers.get("content-type"))
    finally:
        with db.get_conn(schema) as cn,cn.cursor() as cur:
            cur.execute("DELETE FROM contracte_sabloane WHERE id=%s",(sablon,))


@pytest.mark.parametrize("luna,scadere", [(11,200),(12,0)])
def test_AC597_supervizor_2813_pana_la_luna_evaluata(firma,luna,scadere):
    from decimal import Decimal
    from core import supervizor
    with db.get_conn() as cn,cn.cursor() as cur:
        cur.execute("SELECT schema_name FROM public.tenants WHERE nume=%s",("F2 Profit Amortizare SRL",))
        schema,=cur.fetchone()
    with db.get_conn(schema) as cn:
        rezultate=supervizor.ruleaza_firma(cn,schema,2026,luna)
    assert rezultate["an"]==2026 and rezultate["luna"]==luna
    gasite=[r for r in rezultate["constatari"] if r.get("tip_constatare")=="D406_ASSETS_VS_CONT_28X" and
            (r.get("cont")=="2813" or "2813" in str(r.get("eticheta")))]
    assert len(gasite)==1,gasite
    valoare=Decimal(str(gasite[0]["declarat_registru"]))
    assert valoare==Decimal(4600)-scadere,(luna,valoare,gasite[0])


def test_AC447_depunere_externa_pe_firma_si_trimestru(firma):
    import json
    from core import d710
    from core.common import Perioada

    tid, schema = firma
    perioada = Perioada(2026, trim=3)
    obligatii = {"121": 100, "150": 270}
    detaliu = {"obligatii":[{"cod_oblig":cod, "suma_dat":suma} for cod,suma in obligatii.items()]}
    with db.get_conn() as cn, cn.cursor() as cur:
        try:
            cur.execute("SELECT COUNT(*) FROM public.declaratii_depuse WHERE tenant_id=%s AND tip='d100' AND an=2026 AND luna=9", (tid,))
            assert cur.fetchone()[0] == 0, "Copia calificată cere F1 fără D100 T3 înainte de martor."
            cur.execute("""INSERT INTO public.declaratii_depuse
                (tenant_id,an,luna,tip,sursa,recipisa,randuri)
                VALUES (%s,2026,9,'d100','extern','PROBA-Z2-EXTERN',%s::jsonb)""", (tid,json.dumps(detaliu)))
            cerere = {"obligatii":[{"cod_oblig":cod,"suma_dat_i":suma,"suma_dat_c":suma+20} for cod,suma in obligatii.items()]}
            assert d710.poarta_initiala(cn, schema, perioada, cerere) == obligatii
            for cod,suma in (("999",100), ("121",101)):
                with pytest.raises(ValueError, match="D100"):
                    d710.poarta_initiala(cn, schema, perioada, {"obligatii":[{"cod_oblig":cod,"suma_dat_i":suma}]})
        finally:
            cn.rollback()


def test_AC432_audit3_bic_gol_refuzat_si_bic_valid_acceptat():
    from core import d318
    from core.test_d318_formular import _m
    profil={"cui":"14399840","denumire":"F1"}
    for bic,gresit in [("",True),("DEUTDEFF",False)]:
        erori=d318.erori_generare(profil,_m(refunding_country="DE",currency="EUR",bic=bic))
        assert any("bic" in str(e).casefold() for e in erori)==gresit,(bic,erori)


@pytest.mark.parametrize("tip,rol",[("d104","asociat"),("d208","notar")])
@pytest.mark.parametrize("alegere",[None,"nu","da"])
def test_AC446_audit3_garda_serviciului_la_generare(firma,tip,rol,alegere):
    from core import uc_declaratii as uc
    body={"tenant_id":firma[0],"an":2026,"luna":11,"date_extra":{}}
    if alegere is not None:body["date_extra"]["calitate_confirmata"]=alegere
    with db.get_conn(firma[1]) as cn:
        if alegere=="da":
            assert uc.poarta_cererii(cn,firma[1],tip,body,b"<proba/>",{}) is None
        else:
            with pytest.raises(ValueError) as refuz:
                uc.poarta_cererii(cn,firma[1],tip,body,b"<proba/>",{})
            assert rol in str(refuz.value).casefold() and tip.upper() in str(refuz.value)


def test_AC818_audit3_numar_pe_traseu_id_si_coloana_inexistenta(firma, tmp_path):
    import json
    from pathlib import Path
    from scripts.audit_cod_schema import audit,judeca,TRASEE
    with db.get_conn(firma[1]) as cn,cn.cursor() as c:
        assert judeca(c,"SELECT id FROM facturi") is None
        motiv=judeca(c,"SELECT coloana_inexistenta_ac818 FROM facturi")
        assert motiv and "coloana_inexistenta_ac818" in motiv,motiv
        rezultat=audit(cn,TRASEE,firma[1])
    out = Path(os.environ.get("PROBE") or tmp_path)
    out.mkdir(parents=True, exist_ok=True)
    (out/"AC818_trasee.json").write_text(json.dumps(rezultat,ensure_ascii=False,indent=2))
    assert {t["nume"] for t in rezultat["trasee"]}==set(TRASEE)
    for t in rezultat["trasee"]:
        assert t["verificate"]>0 and t["dinamice"]==sum(d["traseu"]==t["nume"] for d in rezultat["dinamice"])
        assert t["refuzuri"]==sum(d["traseu"]==t["nume"] for d in rezultat["refuzuri"])
    assert rezultat["refuzuri"]==[],rezultat["refuzuri"]


@pytest.mark.parametrize("forma,etichete",[("juridica",["forma juridică a firmei (SRL, SA etc.)"]),("capitaluri",["capitalul social subscris","capitalul social vărsat"])])
def test_AC789_AC826_audit3_acordul_cu_lipsurile(forma,etichete):
    from core.capital_social import mesaj_la_deschidere
    import re
    mesaj=mesaj_la_deschidere(etichete)
    assert all(t in mesaj for t in etichete) and "factura" in mesaj.casefold(),mesaj
    if forma=="juridica":
        assert not re.search(r"fără (?:el|ele)|lipsesc",mesaj,re.I),mesaj
    else:
        assert not re.search(r"fără (?:ea|el)\b|lipsește",mesaj,re.I),mesaj


@pytest.mark.parametrize("caz",["stornate","bon_fara_document","alta_firma"])
def test_AC815_audit3_niciun_document_activ(firma,caz):
    from core import facturi_api
    from psycopg2 import sql
    bon="Z"+uuid.uuid4().hex[:8]
    with db.get_conn(firma[1]) as cn,cn.cursor() as c:
        try:
            if caz=="alta_firma":
                c.execute("SELECT schema_name FROM public.tenants WHERE nume='F3 Intracomunitar SRL'")
                schema=c.fetchone()[0]
            else:schema=firma[1]
            ins=sql.SQL("INSERT INTO {}.facturi(numar,data_emitere,total,tva,directie,status,tert_nume,tert_cui,bon_fiscal_nr,bon_fiscal_data,storno_din_id) VALUES(%s,'2026-10-22',%s,0,'emisa','emisa','Client Z2','14399840',%s,'2026-10-22',%s) RETURNING id").format(sql.Identifier(schema))
            if caz!="bon_fara_document":
                c.execute(ins,("Z2-O-"+bon,10,bon,None)); original=c.fetchone()[0]
                if caz=="stornate":c.execute(ins,("Z2-S-"+bon,-10,bon,original))
            gasite=facturi_api.lista_facturi(cn,bon_nr=bon,bon_data="2026-10-22")
            assert gasite==[],(caz,gasite)
        finally:cn.rollback()


def test_AC812_audit3_sablonul_inexistent_refuzat_cu_partener(firma):
    from core import auth_api
    from fastapi.testclient import TestClient
    import main
    tid,schema=firma
    with db.get_conn(schema) as cn,cn.cursor() as c:
        c.execute("SELECT coalesce(max(id),0)+1 FROM contracte_sabloane");sid=c.fetchone()[0]
        c.execute("SELECT min(id) FROM clienti");cid=c.fetchone()[0]
        assert cid is not None
        c.execute("SELECT id FROM public.users WHERE email=%s",('dovada.71507@sesiuneab.test',))
        token=auth_api.sesiune_pentru_user(cn,c.fetchone()[0])["token"]
    with closing(TestClient(main.app,headers={"Authorization":"Bearer "+token})) as api:
        rasp=api.post(f"/tenants/{tid}/contracte/genereaza",json={"sablon_id":sid,"client_id":cid})
        assert rasp.status_code in (400,404,422) and "sablon" in rasp.text.casefold().replace("ș","s") and not rasp.content.startswith(b"%PDF"), (rasp.status_code,rasp.text[:240])


from core.test_281_amortizare_restanta import firma as firma_ac792_amortizare


def test_AC792_audit3_amortizare_restanta_refuza_inchiderea(firma_ac792_amortizare):
    from core import uc_tenants,erori
    with pytest.raises(erori.DateInvalide) as refuz:
        uc_tenants.perioada_blocheaza(1,2099,5,{"uid":1,"firm":1},confirmare=True)
    lista=refuz.value.detaliu["blocaje"]
    assert [(b["cod"],b.get("luni")) for b in lista]==[("AMORTIZARE_ANTERIOARA_NEINREGISTRATA",["2099-02","2099-03","2099-04"])]
    with db.get_conn(firma_ac792_amortizare) as cn,cn.cursor() as c:
        c.execute("SELECT count(*) FROM perioade_blocate WHERE an=2099 AND luna=5")
        assert c.fetchone()==(0,)


from core.test_lot10b_401_borderou_nota import conn as tranzactie_borderou


def test_AC452_audit3_documentul_comun_la_jurnal_si_stoc(tranzactie_borderou):
    from core import note_derivate,uc_tenants
    from core.test_lot10b_401_borderou_nota import SCH
    r=uc_tenants.achizitie_neinregistrat(1,{"data":"2026-10-19","furnizor_nume":"Ion Popescu","furnizor_adresa":"Str. Florilor 1","furnizor_act":"PH 123456","valoare":100,"cont_cheltuiala":"371","articol":"grâu","articol_nou":True,"cantitate":50,"um":"kg"},{"uid":1})
    with tranzactie_borderou.cursor() as c:
        doc=note_derivate.documentul_sursa(c,SCH,r["inregistrare_id"])
        assert doc[0]=="borderou" and "BA-1" in doc[1],doc
        c.execute(f"SELECT document,cantitate,valoare FROM {SCH}.miscari_stoc WHERE data='2026-10-19' AND valoare=100")
        valori=c.fetchall()
        assert len(valori)==1 and "BA-1" in valori[0][0] and "borderou" in valori[0][0].casefold() and valori[0][1:]==(50,100),valori
