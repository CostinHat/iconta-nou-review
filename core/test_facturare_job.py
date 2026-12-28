import importlib,sys
from datetime import date
from decimal import Decimal as D
import pytest
from core.test_facturare_cabinete import c,q,cab,doc,fact,IAN,FEB   # noqa: F401
from core.test_facturare_emitere import m,pregatit   # noqa: F401
from core import facturare_cabinete as F
@pytest.fixture
def j(m,c):
    q(c,"CREATE SCHEMA IF NOT EXISTS t1"); q(c,"DROP TABLE IF EXISTS t1.extras_linii"); q(c,"CREATE TABLE t1.extras_linii(id serial primary key,data date,suma numeric,descriere text,tip text,valuta bool,status text default 'nou')"); c.commit()
    m.J=importlib.import_module("core.facturare_job"); return m
def linie(c,suma,desc,tip="incasare",val=False,st="nou",d=None): q(c,"INSERT INTO t1.extras_linii(data,suma,descriere,tip,valuta,status) VALUES (coalesce(%s,(now()+interval '1 day')::date),%s,%s,%s,%s,%s)",d,suma,desc,tip,val,st); c.commit()
def test_ziua_unu_si_reluarea(j,c):
    i=cab(c,firme=4); c.commit(); assert j.J.ruleaza(date(2027,1,3))["pregătirea facturilor"]==1; assert j.J.ruleaza(date(2027,1,3))["pregătirea facturilor"]==0; assert fact(c,i)[0]["stare"]=="pregatita" and not j.emiteri
def test_platile_din_extras(j,c):
    i,f=pregatit(c,3); j.E.emite(f,1,IAN); cod=F.cod_plata(i)
    linie(c,30,"abonament "+cod); linie(c,30,cod,tip="plata"); linie(c,30,cod,val=True); linie(c,30,cod,st="ignorat"); linie(c,5,"vechi",d="2020-01-01"); linie(c,7,"client oarecare")
    r=j.J.ruleaza(IAN); assert r["citirea plăților"]==2; assert fact(c,i)[0]["incasat"]==30; c.commit(); assert j.J.ruleaza(IAN)["citirea plăților"]==0
    assert [x["motiv"] for x in q(c,"SELECT motiv FROM plati_cabinet WHERE stare='de_lamurit'")]==["Fără cod de plată."]
def test_mesajele_de_scadenta(j,c):
    i,f=pregatit(c,3); j.E.emite(f,1,IAN); j.notif.clear(); vazut=[]
    for d in (date(2027,1,15),date(2027,1,16),date(2027,1,17),date(2027,1,31),date(2027,2,15),date(2027,3,15)): vazut.append(j.J.ruleaza(d)["mesajele de scadență"])
    assert vazut==[0,1,0,1,1,0] and "scadentă azi" in j.notif[0][2] and "depășit" in j.notif[1][2] and j.notif[0][3]=="deschide:abonament"
def test_pasul_cazut_nu_opreste(j,c):
    i,f=pregatit(c,3); j.E.emite(f,1,IAN); j.cfg.clear(); r=j.J.ruleaza(date(2027,1,16)); assert str(r["citirea plăților"]).startswith("eroare") and r["mesajele de scadență"]==1
def test_limita_un_singur_anunt(j,c):
    i=cab(c,firme=2); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','s@x.ro'),(%s,'angajat','a@x.ro')",i,i); q(c,"UPDATE tenants SET nume='Alfa SRL'"); t=q(c,"SELECT min(id) m FROM tenants WHERE accounting_firm_id=%s",i)[0]["m"]
    doc(c,t,29,"now"); assert not j.J.anunta_limita(c,t); doc(c,t,1,"now"); assert j.J.anunta_limita(c,t) and not j.J.anunta_limita(c,t); doc(c,t,3,"now"); assert not j.J.anunta_limita(c,t)
    assert len(j.notif)==1 and "Alfa SRL" in j.notif[0][2] and "0,20 lei" in j.notif[0][2] and len(j.notif[0][0])==1
def test_limita_gratuita_nu_anunta(j,c):
    i=cab(c,firme=1); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','s@x.ro')",i); t=q(c,"SELECT min(id) m FROM tenants WHERE accounting_firm_id=%s",i)[0]["m"]; doc(c,t,31,"now")
    F.acorda_gratuitate(c,i,date(2026,12,1),None,True,"p",1); assert not j.J.anunta_limita(c,t)
def test_sfarsitul_gratuitatii(j,c):
    i=cab(c); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','s@x.ro')",i); F.acorda_gratuitate(c,i,IAN,date(2027,3,15),True,"p",1); c.commit()
    assert [j.J.ruleaza(d)["sfârșitul gratuităților"] for d in (date(2027,2,12),date(2027,2,13),date(2027,2,14),date(2027,3,8),date(2027,3,9))]==[0,1,0,1,0] and "01.04.2027" in j.notif[-1][2]
