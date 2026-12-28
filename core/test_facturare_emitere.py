import sys,types,contextlib,datetime
from datetime import date
from decimal import Decimal as D
import psycopg2,pytest
from core.test_facturare_cabinete import c,q,cab,doc,fact,dsn,IAN,FEB   # noqa: F401
from core import facturare_cabinete as F
class Lume: pass
@pytest.fixture
def m(monkeypatch,c):
    """Aplicația din jur, înlocuită: ce ar scrie emiterea obișnuită, SPV-ul și poșta. Regulile facturării rulează pe Postgres."""
    w=Lume(); w.emailuri=[]; w.spv=[]; w.emiteri=[]; w.platitor=False; w.email_ok=lambda a:True; w.spv_stare={"stare":"incarcat"}; w.diferenta=0; w.cheama=[]
    @contextlib.contextmanager
    def get_conn(schema=None):
        k=psycopg2.connect(dsn())
        try: yield k; k.commit()
        except BaseException: k.rollback(); raise
        finally: k.close()
    def mod(nume,**a):
        x=types.ModuleType("core."+nume); x.__dict__.update(a); monkeypatch.setitem(sys.modules,"core."+nume,x); import core; monkeypatch.setattr(core,nume,x,raising=False)
    cfg={"FACTURARE_CUI_EMITENT":"RO999"}; w.cfg=cfg
    from core.common import cate
    mod("common",cate=cate,cfg=lambda k,d="",cast=str:cfg.get(k,d),esc=str,azi_ro=lambda:IAN)
    mod("db",get_conn=get_conn)
    def emite_factura(conn,linii,**k):
        w.emiteri.append((linii,k)); cur=conn.cursor(); cur.execute("INSERT INTO emise(cab) VALUES (0) RETURNING id"); n=cur.fetchone()[0]
        return {"factura_id":n,"serie":"FI","numar":"FI%d"%n,"total":sum(D(l["cantitate"])*D(l["pret_unitar"]) for l in linii)+w.diferenta}
    mod("facturi_api",emite_factura=emite_factura,detalii_factura=lambda conn,i:{"serie":"FI","numar":"FI%d"%i})
    mod("jurnal_actiuni",actiune=lambda cabinet_id,descriere:w.cheama.append({"cabinet_id":cabinet_id,"descriere":descriere}))
    mod("uc_comun",_platitor_tva_firma=lambda c:w.platitor,_platitor_tva_tert=lambda cui:True)
    mod("uc_coada",inceputul_scrierii=lambda:None,note_interne_schema=lambda *a:None)
    mod("observare",esec_secundar=lambda *a:w.cheama.append(a),trimite_email_html=lambda a,s,h,attachments,cerere:(w.emailuri.append((a,s,h,cerere)),w.email_ok(a))[1])
    def trimite(schema,fid,p,mediu):
        w.spv.append(fid)
        if isinstance(w.spv_stare,Exception): raise w.spv_stare
        return w.spv_stare
    mod("efactura_trimitere",trimite=trimite); mod("spv_conector",principal_pentru_schema=lambda c,s:1)
    w.notif=[]
    def adauga_multi(conn,uids,tip,text,link=None):
        for x in uids: conn.cursor().execute("INSERT INTO notificari(user_id,tip,text) VALUES (%s,%s,%s)",(x,tip,text))
        w.notif.append((list(uids),tip,text,link)); return {"trimise":len(uids)}
    mod("notificari_api",adauga_multi=adauga_multi); q(c,"CREATE TABLE notificari(id serial primary key,user_id int,tip text,text text,creat_la timestamptz default now())")
    mod("facturi_recurente",STARI_SPV_PLECATA=("incarcat","in_prelucrare","ok","deja_trimisa"))
    mod("factura_pdf",genereaza_pdf=lambda p,d:b"%PDF"); mod("firma_profil_api",citeste_profil=lambda c:{})
    mod("pdf_util",bani=lambda x,m:("%.2f %s"%(x,m)).replace(".",","),data_ro=lambda s:".".join(reversed(s.split("-"))),serie_nr=lambda s,n:"%s nr. %s"%(s,n[2:]))
    monkeypatch.delitem(sys.modules,"core.facturare_emitere",raising=False)
    import importlib; w.E=importlib.import_module("core.facturare_emitere")
    q(c,"INSERT INTO tenants(nume,cui,schema_name) VALUES ('FISCALOS','999','t1')"); c.commit(); return w
def pregatit(c,firme=25,docs=0):
    i=cab(c,firme=firme); q(c,"INSERT INTO users(accounting_firm_id,rol,email) VALUES (%s,'admin_firma','Sef@x.ro'),(%s,'angajat','a@x.ro')",i,i)
    if docs: doc(c,q(c,"SELECT min(id) m FROM tenants WHERE accounting_firm_id=%s",i)[0]["m"],docs,"2026-12-10 10:00+02")
    F.pregateste(c,IAN); c.commit(); return i,fact(c,i)[0]["id"]

def test_emite_trimite_si_scrie(m,c):
    i,f=pregatit(c,25,37); c.commit(); r=m.E.emite(f,1,IAN)
    assert r["spv"]["plecat"] and r["email"]["plecat"] and len(m.notif)==1 and len(m.notif[0][0])==1 and "FI nr. 1" in m.notif[0][2] and "lei" not in m.notif[0][2]; x=fact(c,i)[0]; assert x["stare"]=="emisa" and x["total"]==D("241.40") and x["scadenta"]==date(2027,1,16)
    l,k=m.emiteri[0]; assert l[0]["descriere"]=="Abonament iConta.eu, ianuarie 2027: 25 de firme. Cod de plată: "+F.cod_plata(i)
    assert l[1]["cantitate"]=="7" and l[1]["pret_unitar"]=="0.20" and "decembrie 2026" in l[1]["descriere"] and k["platitor_tva"] is False
    a,s,h,cer=m.emailuri[0]; assert a=="sef@x.ro" and len(m.emailuri)==1 and "241,40 lei" in h and "16.01.2027" in h and F.cod_plata(i) in h
def test_a_doua_emitere_refuzata(m,c):
    i,f=pregatit(c); m.E.emite(f,1,IAN)
    with pytest.raises(F.Refuz): m.E.emite(f,1,IAN)
    assert len(m.emiteri)==len(m.emailuri)==len(m.spv)==1
def test_a_doua_adresa_si_reluarea_au_aceeasi_cerere(m,c):
    i,f=pregatit(c); q(c,"UPDATE abonament_cabinet SET email_facturi='fact@x.ro'"); c.commit(); m.email_ok=lambda a:a!="fact@x.ro"
    r=m.E.emite(f,1,IAN); assert r["email"]=={"plecat":False,"motiv":"Nu a plecat către: fact@x.ro."} and fact(c,i)[0]["stare"]=="emisa"
    c.commit(); m.E.trimite_email(f); assert [x[3] for x in m.emailuri[:2]]==[x[3] for x in m.emailuri[2:]]
    m.E.trimite_email(f,din_nou=True); assert m.emailuri[4][3]!=m.emailuri[0][3]
@pytest.mark.parametrize("st",[{"stare":"eroare","mesaj":"fără drept"},RuntimeError("cade")])
def test_spv_cazut_nu_desface(m,c,st):
    i,f=pregatit(c); m.spv_stare=st; r=m.E.emite(f,1,IAN); assert not r["spv"]["plecat"] and r["spv"]["motiv"] and r["email"]["plecat"] and fact(c,i)[0]["stare"]=="emisa"
@pytest.mark.parametrize("ce",["platitor","diferenta","fara_cui","dublu","fara_firma"])
def test_refuzuri_fara_urme(m,c,ce):
    i,f=pregatit(c)
    if ce=="platitor": m.platitor=True
    if ce=="diferenta": m.diferenta=1
    if ce=="fara_cui": m.cfg.clear()
    if ce=="dublu": q(c,"INSERT INTO tenants(cui,schema_name) VALUES ('RO 999','t2')")
    if ce=="fara_firma": q(c,"UPDATE tenants SET activ=false WHERE cui='999'")
    c.commit()
    with pytest.raises(F.Refuz): m.E.emite(f,1,IAN)
    assert fact(c,i)[0]["stare"]=="pregatita" and not m.emailuri and not m.spv and q(c,"SELECT count(*) n FROM emise")[0]["n"]==0
def test_forme_plural(m): assert [m.E._firme(n) for n in (1,2,19,20,101,119,120)]==["1 firmă","2 firme","19 firme","20 de firme","101 firme","119 firme","120 de firme"]

import psycopg2.extras as X
def contor(c,i,l=date(2026,12,1)): return F.contor(c.cursor(cursor_factory=X.RealDictCursor),i,l)
def test_contor_pe_firma_total_pe_cabinet(c):
    i=cab(c,firme=3); a,b,d=[x["id"] for x in q(c,"SELECT id FROM tenants ORDER BY id")]
    doc(c,a,29,"2026-12-10 10:00+02"); doc(c,b,37,"2026-12-10 10:00+02")
    r=contor(c,i); assert (r["documente"],r["lei"])==(66,D("1.40")); assert [f["id"] for f in r["firme"]]==[b,a,d] and r["firme"][0]["peste"]==7 and r["firme"][1]["lei"]==0
    doc(c,a,1,"2026-12-11 10:00+02"); assert contor(c,i)["lei"]==D("1.40"); doc(c,a,1,"2026-12-11 10:00+02"); assert contor(c,i)["lei"]==D("1.60")
def test_contorul_e_egal_cu_factura(c):
    i=cab(c,firme=4); [doc(c,x["id"],n,"2026-12-10 10:00+02") for x,n in zip(q(c,"SELECT id FROM tenants ORDER BY id"),(31,30,64,0))]
    lei=contor(c,i)["lei"]; F.pregateste(c,IAN); assert [D(x["suma"]) for x in fact(c,i)[0]["randuri"]]==[D(40),lei] and lei==D("7.00")
def test_contor_firma_scoasa_ramane_si_alt_cabinet_nu(c):
    i=cab(c,firme=2); j=cab(c,firme=1); t=q(c,"SELECT id FROM tenants WHERE accounting_firm_id=%s ORDER BY id",i)[0]["id"]; doc(c,t,33,"2026-12-10 10:00+02"); q(c,"UPDATE tenants SET activ=false WHERE id=%s",t)
    assert contor(c,i)["lei"]==D("0.60") and contor(c,j)["documente"]==0
def test_contor_documente_gratuite(c):
    i=cab(c,firme=1); doc(c,q(c,"SELECT id FROM tenants")[0]["id"],40,"2026-12-10 10:00+02"); F.acorda_gratuitate(c,i,date(2026,12,1),None,True,"p",1)
    r=contor(c,i); assert r["gratuit"] and r["lei"]==0 and r["documente"]==40


def test_verificarea_datelor_spune_ce_lipseste_si_nu_dubleaza_emailul(monkeypatch):
    """[AC1031 B.7–B.9] Mesajul arată datele pe care se emite; notificarea lui nu mai trimite și ea un email."""
    from core import facturare_emitere as EM, notificari as N, uc_facturare_admin as U
    monkeypatch.delitem(sys.modules, "core.facturare_emitere", raising=False)      # testele de dinainte îl importă cu `common` înlocuit
    import importlib
    EM = importlib.import_module("core.facturare_emitere")
    t = EM.text_verificare("Cabinet <A>", {"denumire": "A & B SRL", "cui": "14399840"})
    assert "A &amp; B SRL" in t and "Cabinet &lt;A&gt;" in t and "Adresa: <strong>lipsește" in t and "/deschide/abonament" in t
    scris = []
    monkeypatch.setattr(N, "_jurnal", lambda *a, **k: scris.append((a, k)))
    monkeypatch.setattr(N._obs, "trimite_email_html_sau_semnaleaza", lambda *a, **k: scris.append("EMAIL") or True)
    for tip in ("date_facturare", "factura_abonament_noua"):
        assert N._pe_email(1, {"uid": 1, "email": "x@y.ro"}, tip) == "netrimis"
    assert "EMAIL" not in scris and N._pe_email(1, {"uid": 1, "email": "x@y.ro"}, "factura_abonament") == "email"
    assert [U._cea_mai_slaba(x) for x in ([], ["livrat"], ["livrat", "acceptat"], ["livrat", "neconfirmat"], ["neconfirmat", "refuz_destinatar"])] == [
        None, "livrat", "trimis", "fara_raspuns", "respins"]
