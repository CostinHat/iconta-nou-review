import sys,types,datetime,contextlib,importlib
from datetime import date
from decimal import Decimal as D
import psycopg2.extras as X,pytest
from core.test_facturare_cabinete import c,q,cab,doc,fact,dsn,IAN,FEB   # noqa: F401
from core.test_facturare_emitere import m,pregatit   # noqa: F401
from core import facturare_cabinete as F
@pytest.fixture
def u(m,c,monkeypatch):
    import core
    e=types.ModuleType("core.erori")
    class Ero(Exception):
        def __init__(s,d=""): super().__init__(d); s.detaliu=d
    # [17.5-T] stabilizat: modulul de erori de probă are și clasele pe care le importă acum lanțul uc_abonament / uc_facturare_admin (Conflict,
    # FaraDrept, CerereGresita); fără ele fixture-ul pica la import, pe E ca pe C (17.5-Z28, P18)
    for n in ("DateInvalide","Inexistent","ServiciuStrainCazut","Conflict","FaraDrept","CerereGresita"): setattr(e,n,type(n,(Ero,),{}))
    class Form:
        def __init__(s,t): s.c={}
        def camp(s,k,v): s.c[k]=v
        def refuza(s):
            if s.c: raise e.DateInvalide(s.c)
    e.ErorileFormularului=Form
    def pune(n,mod): monkeypatch.setitem(sys.modules,"core."+n,mod); monkeypatch.setattr(core,n,mod,raising=False)
    pune("erori",e); i=types.ModuleType("core.identitate"); i.motiv_cod_romanesc=lambda k,t=None: None if str(k).replace("RO","").isdigit() and len(str(k))>2 else "cod greșit"; pune("identitate",i)
    m.azi=IAN; core.common.azi_ro=lambda:m.azi; core.uc_comun._email_valid=lambda s:"@" in s
    core.firma_profil_api.citeste_profil=lambda conn:{"nume":"FISCALOS","iban":"RO49","banca":"BT"}
    c.commit()
    for n in ("uc_abonament","uc_facturare_admin"): monkeypatch.delitem(sys.modules,"core."+n,raising=False)
    m.U=importlib.import_module("core.uc_abonament"); m.AD=importlib.import_module("core.uc_facturare_admin"); m.er=e; return m
SA={"uid":999,"rol":"superadmin"}
def sef(c,i): return {"uid":q(c,"SELECT id FROM users WHERE accounting_firm_id=%s AND rol='admin_firma'",i)[0]["id"],"rol":"admin_firma"}
DATE=dict(denumire="Cab  SRL",cui="ro 123",adresa="Str. 1",oras="Buc",judet="B",email_facturi="")

def test_pagina_abonament(u,c):
    i,f=pregatit(c,25); s=sef(c,i); c.commit(); r=u.U.abonament(s)
    assert r["consum"] == {"luna":"2027-01-01","documente":0} and r["urmatoarea"]["firme"]==25
    assert r["urmatoarea"]["luna"]=="2027-02-01" and r["urmatoarea"]["total"]=="240.00" and r["facturi"]==[] and r["plata"]["iban"]=="RO49" and r["email_sef"]=="sef@x.ro"
    u.E.emite(f,1,IAN); r=u.U.abonament(s); assert [(x["stare"],x["rest"]) for x in r["facturi"]]==[("De plătit","240.00")]
    u.azi=date(2027,1,17); assert u.U.abonament(s)["facturi"][0]["stare"]=="Restantă"
def test_alt_cabinet_nu_vede_factura(u,c):
    i,f=pregatit(c,3); u.E.emite(f,1,IAN); j=cab(c,firme=1); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','j@x.ro')",j); c.commit()
    assert u.U.abonament(sef(c,j))["facturi"]==[]
    with pytest.raises(u.er.Inexistent): u.U.pdf(sef(c,j),f)
    assert u.U.pdf(sef(c,i),f)[0]==b"%PDF" and u.U.pdf(SA,f)[0]==b"%PDF"
def test_cabinet_de_test_si_gratuit(u,c):
    i=cab(c,test=True); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','t@x.ro')",i); c.commit(); r=u.U.abonament(sef(c,i)); assert not r["se_factureaza"] and r["urmatoarea"]["randuri"]==[]
    k,_=pregatit(c,5); u.AD.gratuitate_acorda(SA,k,{"pana_la":"2027-03-15","documente_gratuite":True,"motiv":"probă"}); r=u.U.abonament(sef(c,k)); assert r["gratuit"]["pana_la"]=="2027-03-15" and r["urmatoarea"]["total"]=="0.00"
def test_datele_salvate_deblocheaza_factura(u,c):
    i=cab(c,date_ok=False); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','s@x.ro')",i); F.pregateste(c,IAN); c.commit(); s=sef(c,i)
    with pytest.raises(u.er.DateInvalide) as e: u.U.salveaza_date(s,{**DATE,"cui":"x","adresa":" ","email_facturi":"rau"})
    assert set(e.value.detaliu)=={"cui","adresa","email_facturi"} and fact(c,i)[0]["stare"]=="de_completat"
    c.commit(); u.U.salveaza_date(s,DATE); assert fact(c,i)[0]["stare"]=="pregatita"; r=u.U.abonament(s); assert r["date"]["cui"]=="RO123" and r["date"]["denumire"]=="Cab SRL" and r["confirmate_la"] and r["lipsuri"]==[]
def test_admin_lista_si_email(u,c):
    i,f=pregatit(c,3); assert u.AD.lista(SA)["facturi"][0]["stare"]=="De emis"; c.commit(); u.AD.emite(SA,f)
    def st(*p):
        q(c,"DELETE FROM livrari_tranzactionale"); [q(c,"INSERT INTO livrari_tranzactionale(cerere,stare) VALUES (%s,%s)",k,s) for k,s in p]; c.commit(); return u.AD.lista(SA)["facturi"][0]["email"]
    b="abonament:%d:"%f; assert st() is None and st((b+"a@x","livrat"))=="livrat" and st((b+"a@x","livrat"),(b+"b@x","refuz_destinatar"))=="respins" and st((b+"a@x","refuz_destinatar"),(b+"a@x:zz","livrat"))=="livrat" and st((b+"a@x","acceptat"))=="trimis"
    assert st(("abonament:%d9:a@x"%f,"refuz_destinatar")) is None
    with pytest.raises(u.er.DateInvalide): u.AD.emite(SA,f)
def test_admin_amana_plata_gratuitate_tarif(u,c):
    i,f=pregatit(c,3); u.AD.emite(SA,f)
    with pytest.raises(u.er.DateInvalide): u.AD.amana(SA,f,"2027-01-10")
    u.AD.amana(SA,f,"2027-02-10"); assert u.AD.lista(SA)["facturi"][0]["scadenta"]=="2027-02-10"
    F.inregistreaza_plata(c,1,7,IAN,D("30.00"),"X","fara cod"); c.commit(); p=u.AD.lista(SA)["plati"][0]["id"]
    with pytest.raises(u.er.DateInvalide): u.AD.lamureste(SA,p,i,{str(f):"31"})
    u.AD.lamureste(SA,p,i,{str(f):"30"}); r=u.AD.lista(SA); assert r["plati"]==[] and r["facturi"][0]["stare"]=="Plătită"
    for d in ({"pana_la":"","documente_gratuite":True,"motiv":"x"},{"fara_termen":True,"motiv":"x"},{"fara_termen":True,"documente_gratuite":False,"motiv":" "}):
        with pytest.raises(u.er.DateInvalide): u.AD.gratuitate_acorda(SA,i,d)
    g=u.AD.gratuitate_acorda(SA,i,{"fara_termen":True,"documente_gratuite":False,"motiv":"x"})["id"]
    with pytest.raises(u.er.Inexistent): u.AD.gratuitate_retrage(SA,i+1,g)
    u.AD.gratuitate_retrage(SA,i,g); assert u.AD.gratuitate_citeste(SA,i)["gratuitati"][0]["retrasa"]
    for t in ([[20]],[["a","b"]],[]):
        if t:
            with pytest.raises(u.er.DateInvalide): u.AD.tarif(SA,i,{"trepte":t,"de_la":"2027-02-01"})
    u.AD.tarif(SA,i,{"trepte":[[None,"5"]],"de_la":"2027-02-01"}); assert u.U.abonament(sef(c,i))["urmatoarea"]["total"]=="15.00"
