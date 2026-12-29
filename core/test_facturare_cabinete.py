import datetime,threading,uuid,json
from datetime import date
from decimal import Decimal as D
import psycopg2,psycopg2.extras as E,pytest
from core import facturare_cabinete as F, migrare_facturare_cabinete as M
import sys,types
try:
    from core import pdf_util  # noqa: F401
except ImportError:      # în afara aplicației
    _p=types.ModuleType("core.pdf_util"); _p.serie_nr=lambda s,n:"%s nr. %s"%(s,n); sys.modules["core.pdf_util"]=_p; import core; core.pdf_util=_p
from core.test_pg_de_unica_folosinta import dsn
BAZA="""DROP SCHEMA public CASCADE; CREATE SCHEMA public;
CREATE TABLE accounting_firms(id serial primary key,nume text,cui text,activ boolean default true,de_test boolean default false,creat_la timestamptz default now());
CREATE TABLE tenants(id serial primary key,nume text,cui text,schema_name text,accounting_firm_id int,activ boolean default true,creat_la timestamptz default now());
CREATE TABLE consum_ai(apel text primary key,tenant_id int,document uuid,operatie text,moment timestamptz);
CREATE TABLE users(id serial primary key,accounting_firm_id int,rol text,activ boolean default true,email text);
CREATE TABLE livrari_tranzactionale(id serial primary key,furnizor text,stare text,cerere text unique,creat_la timestamptz default now());
CREATE TABLE notificari_jurnal(id serial primary key,user_id int,tip text,canal text,stare text);
CREATE TABLE emise(id serial primary key,cab int);"""
@pytest.fixture
def c():
    k=psycopg2.connect(dsn()); cur=k.cursor(); cur.execute(BAZA); M.aplica(k); M.aplica(k); assert M.verifica(k); k.commit(); yield k; k.rollback(); k.close()
def q(c,s,*a):
    cur=c.cursor(cursor_factory=E.RealDictCursor); cur.execute(s,a); return cur.fetchall() if cur.description else None
def cab(c,firme=10,creat="2026-12-08 10:00+02",test=False,date_ok=True):
    i=q(c,"INSERT INTO accounting_firms(nume,cui,de_test,creat_la) VALUES ('Cab','123',%s,%s) RETURNING id",test,creat)[0]["id"]
    for _ in range(firme): q(c,"INSERT INTO tenants(accounting_firm_id,creat_la) VALUES (%s,%s)",i,creat)
    cur=c.cursor(cursor_factory=E.RealDictCursor); F.asigura_abonament(cur,i)
    if date_ok: q(c,"UPDATE abonament_cabinet SET adresa='Str. 1',oras='Buc',judet='B' WHERE cabinet_id=%s",i)
    c.commit(); return i
def doc(c,t,n,la,op="document_portal",acelasi=False):
    u=str(uuid.uuid4())
    for _ in range(n): q(c,"INSERT INTO consum_ai VALUES (%s,%s,%s,%s,%s)",str(uuid.uuid4()),t,u if acelasi else str(uuid.uuid4()),op,la)
def emitent(conn,f,ab,sc):
    cur=conn.cursor(); cur.execute("INSERT INTO emise(cab) VALUES (%s) RETURNING id",(f["cabinet_id"],)); n=cur.fetchone()[0]; return dict(tenant_id=1,factura_id=n,serie="FI",numar=n)
IAN,FEB=date(2027,1,1),date(2027,2,1); Z=date(2027,1,1)
def fact(c,i): return q(c,"SELECT * FROM facturi_cabinet WHERE cabinet_id=%s ORDER BY luna,id",i)
def emisa(c,i,luna=IAN):
    F.pregateste(c,luna); f=[x for x in fact(c,i) if x["luna"]==luna][-1]; F.emite(c,f["id"],1,emitent,luna); c.commit(); return f["id"]

def test_pregatire_o_singura_data(c):
    i=cab(c); cab(c,test=True); cab(c,firme=0)
    assert [F.pregateste(c,IAN),F.pregateste(c,IAN)]==[1,0]
    f=fact(c,i); assert len(f)==1 and f[0]["total"]==100 and f[0]["stare"]=="pregatita"
def test_firma_adaugata_pe_1_si_in_cursul_lunii(c):
    i=cab(c); q(c,"INSERT INTO tenants(accounting_firm_id,creat_la) VALUES (%s,'2027-01-01 00:00+02'),(%s,'2026-12-31 23:59+02')",i,i)
    q(c,"UPDATE tenants SET activ=false WHERE id=(SELECT min(id) FROM tenants)")
    F.pregateste(c,IAN); assert fact(c,i)[0]["firme"]==10
def test_documente_hotar_ora_romaniei_si_recitire(c):
    i=cab(c); t=q(c,"SELECT min(id) m FROM tenants")[0]["m"]
    doc(c,t,30,"2026-12-10 10:00+02"); doc(c,t,1,"2026-12-31 23:59+02"); doc(c,t,1,"2026-12-01 00:00+02"); doc(c,t,5,"2027-01-01 00:00+02"); doc(c,t,5,"2026-11-30 23:59+02")
    doc(c,t,9,"2026-12-10 10:00+02","factura"); doc(c,t,7,"2026-12-10 10:00+02",acelasi=True)
    F.pregateste(c,IAN); assert fact(c,i)[0]["total"]==D("100.60")
def test_date_lipsa_apoi_refacere(c):
    i=cab(c,date_ok=False); F.pregateste(c,IAN); f=fact(c,i)[0]; assert f["stare"]=="de_completat" and "adresa" in f["motiv"]
    with pytest.raises(F.Refuz): F.emite(c,f["id"],1,emitent,Z)
    q(c,"UPDATE abonament_cabinet SET adresa='x',oras='y',judet='z'"); assert F.refa(c,f["id"])=="pregatita"; F.emite(c,f["id"],1,emitent,Z)
def test_emitere_dubla_simultana(c):
    i=cab(c); F.pregateste(c,IAN); c.commit(); fid=fact(c,i)[0]["id"]; c.commit(); rez=[]
    def lucru():
        k=psycopg2.connect(dsn())
        try: F.emite(k,fid,1,emitent,Z); k.commit(); rez.append("ok")
        except F.Refuz: k.rollback(); rez.append("refuz")
        finally: k.close()
    th=[threading.Thread(target=lucru) for _ in range(6)]; [t.start() for t in th]; [t.join() for t in th]
    assert sorted(rez)==["ok"]+["refuz"]*5 and q(c,"SELECT count(*) n FROM emise")[0]["n"]==1
def test_pregatire_simultana(c):
    i=cab(c); 
    def lucru():
        k=psycopg2.connect(dsn()); F.pregateste(k,IAN); k.commit(); k.close()
    th=[threading.Thread(target=lucru) for _ in range(5)]; [t.start() for t in th]; [t.join() for t in th]
    assert len(fact(c,i))==1
def test_esec_la_emitere_nu_lasa_jumatate(c):
    i=cab(c); F.pregateste(c,IAN); c.commit(); fid=fact(c,i)[0]["id"]
    def rau(conn,*a): emitent(conn,*a); raise RuntimeError("cade")
    with pytest.raises(RuntimeError): F.emite(c,fid,1,rau,Z)
    c.rollback(); assert fact(c,i)[0]["stare"]=="pregatita" and q(c,"SELECT count(*) n FROM emise")[0]["n"]==0
def test_gratuitate_acordata_dupa_pregatire(c):
    i=cab(c); F.pregateste(c,IAN); g=F.acorda_gratuitate(c,i,date(2026,12,27),date(2027,3,15),True,"probă",1)
    assert fact(c,i)[0]["stare"]=="anulata"
    assert [F.pregateste(c,date(2027,m,1)) for m in (1,2,3,4)]==[0,0,0,1]
    with pytest.raises(F.Refuz): F.acorda_gratuitate(c,i,date(2027,3,1),None,True,"x",1)
    F.retrage_gratuitate(c,g,1); assert F.pregateste(c,FEB)==1
    with pytest.raises(F.Refuz): F.retrage_gratuitate(c,g,1)
    for m in ("","  "):
        with pytest.raises(F.Refuz): F.acorda_gratuitate(c,i,date(2028,3,1),None,True,m,1)
def test_gratuitatea_nu_atinge_factura_emisa(c):
    i=cab(c); emisa(c,i); F.acorda_gratuitate(c,i,date(2026,12,27),None,True,"x",1); assert fact(c,i)[0]["stare"]=="emisa"
def test_tarif_propriu(c):
    i=cab(c); F.pregateste(c,IAN); F.tarif_propriu(c,i,[[5,"4"],[None,"2.50"]],IAN,1); assert fact(c,i)[0]["total"]==D("32.50")
    F.tarif_propriu(c,i,None,None,1); assert fact(c,i)[0]["total"]==100
    for t,d in (([[5,"4"]],IAN),([[9,"4"],[5,"3"],[None,"1"]],IAN),([[None,"-1"]],IAN),([[None,"1"]],date(2027,1,2)),([],IAN)):
        with pytest.raises(F.Refuz): F.tarif_propriu(c,i,t,d,1)
def test_cod_de_plata(c):
    assert len({F.cod_plata(i) for i in range(1,3000)})==2999
    k=F.cod_plata(27); assert F.coduri_din_text("plata "+k.lower())==[k]==F.coduri_din_text(k[:2]+" "+k[2:]+"/ian")
    gresit=k[:-2]+str((int(k[-2])+1)%10)+k[-1]; assert F.coduri_din_text(gresit)==[] and F.coduri_din_text("MIC000273 "+"IC0002731")==[]
def test_plati(c):
    i=cab(c); k=F.cod_plata(i); a=emisa(c,i); b=emisa(c,i,FEB); P=lambda n,s,d: F.inregistreaza_plata(c,1,n,Z,D(s),"X",d)
    assert P(1,"50",k)=="de_lamurit" and P(2,"100","fara cod")=="de_lamurit" and P(3,"100",F.cod_plata(9999))=="de_lamurit"
    assert P(4,"100","ct "+k)=="repartizata" and P(4,"100","ct "+k) is None
    assert [f["incasat"] for f in fact(c,i)]==[100,0]
    assert P(5,"130",k)=="de_lamurit" and "30.00" in q(c,"SELECT motiv FROM plati_cabinet WHERE extras_linie_id=5")[0]["motiv"]
    assert P(6,"100",k)=="repartizata" and P(7,"100",k)=="de_lamurit"
def test_lamurire(c):
    i=cab(c); j=cab(c); a=emisa(c,i); F.inregistreaza_plata(c,1,1,Z,D(60),"X","")
    pid=q(c,"SELECT id FROM plati_cabinet")[0]["id"]
    for cabinet,r in ((i,{a:61}),(j,{a:60}),(i,{}),(i,{a:0})):
        with pytest.raises(F.Refuz): F.lamureste_plata(c,pid,cabinet,r,1)
    F.lamureste_plata(c,pid,i,{a:60},1); assert fact(c,i)[0]["incasat"]==60
    with pytest.raises(F.Refuz): F.lamureste_plata(c,pid,i,{a:10},1)
def test_neplata(c):
    i=cab(c); f=emisa(c,i); sc=date(2027,1,16); M_=lambda d:[(x["prag"],x["rest"]) for x in F.mesaje_neplata(c,d)]
    assert M_(date(2027,1,15))==[] and M_(sc)==[(0,100)] and M_(sc)==[] and M_(date(2027,1,31))==[(15,100)] and M_(date(2027,2,15))==[(30,100)] and M_(date(2027,5,1))==[]
    assert q(c,"SELECT activ FROM accounting_firms WHERE id=%s",i)[0]["activ"]
    F.amana_scadenta(c,f,date(2027,6,1),date(2027,5,1)); assert M_(date(2027,5,20))==[] and M_(date(2027,6,1))==[(0,100)]
    with pytest.raises(F.Refuz): F.amana_scadenta(c,f,date(2027,6,1),date(2027,5,1))
def test_anuntul_sfarsitului(c):
    i=cab(c); F.acorda_gratuitate(c,i,date(2026,12,27),date(2027,3,31),True,"x",1); n=lambda d:len(F.anunturi_gratuitate(c,d))
    assert [n(date(2027,2,28)),n(date(2027,3,1)),n(date(2027,3,2)),n(date(2027,3,24)),n(date(2027,3,25)),n(date(2027,4,1))]==[0,1,0,1,0,0]
def test_anuala_si_firme_in_plus(c):
    # [17.5-T] actualizat la decizia arhitectului B.3 din 28.12.2026 (comanda 17.5-Z28, P1: «Acoperirea anuală pornește numai după încasarea
    # integrală»; core/facturare_cabinete.py:_anual): factura anuală emisă și neîncasată nu acoperă luna; încasată integral, o acoperă
    i=cab(c,firme=10); q(c,"INSERT INTO facturi_cabinet(cabinet_id,fel,luna,firme,randuri,total,stare,factura_id,scadenta,emisa_la) VALUES (%s,'anuala','2027-01-01',10,'[]',1020,'emisa',1,'2027-01-16',now())",i)
    assert F._anual(c.cursor(cursor_factory=E.RealDictCursor),i,FEB) is None
    q(c,"UPDATE facturi_cabinet SET incasat=total WHERE cabinet_id=%s AND fel='anuala'",i)
    assert F.pregateste(c,FEB)==0
    for _ in range(15): q(c,"INSERT INTO tenants(accounting_firm_id,creat_la) VALUES (%s,'2027-02-10')",i)
    assert F.pregateste(c,date(2027,3,1))==1 and fact(c,i)[-1]["total"]==140
def test_locul_la_inscriere(c):
    t=cab(c,test=True,creat="2026-11-01"); a=cab(c,creat="2026-12-01"); b=cab(c,creat="2026-12-02"); cur=c.cursor(cursor_factory=E.RealDictCursor)
    assert [(x["id"],x["loc"]) for x in F._cabinete(cur)]==[(a,1),(b,2)] and F._cabinete(cur,b)[0]["loc"]==2


def test_codul_de_plata_peste_99999_de_cabinete():
    for i in (7, 99999, 100000, 1234567):
        c = F.cod_plata(i)
        assert F.coduri_din_text("plata abonament %s ian" % c) == [c] and M.DDL.count("{6,9}") == 1
        gresit = c[:-1] + str((int(c[-1]) + 1) % 10)
        assert F.coduri_din_text(gresit) == []
