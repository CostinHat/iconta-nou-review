"""S8. Furnizori simulați, tranzacții reale în PostgreSQL de probă, anulate integral."""
from contextlib import contextmanager
from types import SimpleNamespace
import secrets
import time
import pytest
from cryptography.fernet import Fernet
from core import auth_api, canal_intern, db, erori, factor_cabinet as f, livrare_email as m
from core import migrari_registru as reg, nucleu, protectie_login as p, uc_auth, uc_comun, uc_public


@pytest.fixture(autouse=True)
def fara_whatsapp(monkeypatch):
    # Inclusiv apeluri ascunse de un except general. Niciun transport real.
    from core import whatsapp as wa
    apeluri=[]
    def interzis(*args, **kw):
        apeluri.append(True)
        pytest.fail("D1: apel WhatsApp din aplicație")
    for nume in ("trimite_notificare", "trimite_cod", "_cere"):
        monkeypatch.setattr(wa,nume,interzis)
    return apeluri


@pytest.fixture
def local(monkeypatch):
    for k in ("MFA_FERNET_KEY", "LIVRARE_FERNET_KEY"):
        monkeypatch.setenv(k,Fernet.generate_key().decode())
    for k in ("ICONTA_EMAIL_CUTIE","ALERTA_WA_CATRE"):
        monkeypatch.delenv(k,raising=False)
    monkeypatch.setenv("BREVO_API_KEY","simulat-principal")
    monkeypatch.setenv("RESEND_API_KEY","simulat-secundar")
    monkeypatch.setattr(m,"_apel",lambda *a: pytest.fail("Transport neașteptat"))
    alerte = []
    monkeypatch.setattr(canal_intern,"anunta",lambda *a: alerte.append(a) or True)
    db.init_pool()
    pool = db.pool()
    conn = pool.getconn()
    try:
        @contextmanager
        def simulare(schema=None):
            yield conn
        monkeypatch.setattr(db,"get_conn",simulare)
        # Interogarea separată pentru cereri neconfirmate face rollback pe conexiunea proprie.
        monkeypatch.setattr(uc_auth,"_asteapta_confirmare",lambda *a:False)
        with conn.cursor() as c:
            c.execute("DELETE FROM public.alerte_cooldown WHERE categorie LIKE 's8:%'")
            c.execute("DELETE FROM public.cereri_ritm WHERE cheie IN ('login_ip','s8_logari','s8_inscrieri')")
            c.execute("DELETE FROM public.alerte_cooldown WHERE categorie IN ('episod:s8_logari','episod:s8_inscrieri') OR categorie LIKE 'episod:mail-s8:%'")
            c.execute("INSERT INTO public.accounting_firms (nume) VALUES ('S8 sintetic') RETURNING id")
            firm = c.fetchone()[0]
            parola = secrets.token_urlsafe(16)
            email = secrets.token_hex(8)+"@s8.invalid"
            c.execute("INSERT INTO public.users(email,password_hash,nume,prenume,rol,accounting_firm_id,activ) "
                      "VALUES (%s,%s,'Test','Local','admin_firma',%s,true) RETURNING id",(email,nucleu.hash_parola(parola),firm))
            uid = c.fetchone()[0]
            yield SimpleNamespace(conn=conn,cur=c,uid=uid,firm=firm,email=email,parola=parola,alerte=alerte)
    finally:
        conn.rollback()
        pool.putconn(conn)


def test_schema_integrala(local):
    assert reg._schema_acces(local.cur) == []
    local.cur.execute("DROP INDEX public.ix_livrari_control")
    assert reg._schema_acces(local.cur) == ["Lipsește indexul pentru control_la"]


def test_ac413_ip_cont_expirare(local):
    assert p.adresa("::ffff:192.0.2.7") == "192.0.2.7"
    assert p.adresa("2001:0db8::5") == "2001:db8::5"
    for i in range(20):
        date = SimpleNamespace(email=str(i)+"."+local.email,parola=secrets.token_urlsafe(15))
        with pytest.raises(erori.Neautentificat):
            uc_auth.login(date,"192.0.2.7")
    with pytest.raises(erori.PreaDes):
        uc_auth.login(local,"::ffff:192.0.2.7")
    assert uc_auth.login(local,"192.0.2.8")["token"]
    local.cur.execute("UPDATE public.cereri_ritm SET la=now()-interval '900 seconds' WHERE cheie='login_ip'")
    assert uc_auth.login(local,"192.0.2.7")["token"]
    for i in range(5):
        with pytest.raises(erori.Neautentificat):
            uc_auth.login(SimpleNamespace(email=local.email,parola=secrets.token_urlsafe(15)),"192.0.2.%d" % (i+10))
    with pytest.raises(erori.PreaDes):
        uc_auth.login(local,"192.0.2.87")


@pytest.mark.parametrize("tip", ["logari","inscrieri"])
def test_ac415_prag_expirare_fara_date_personale(local,tip):
    prag, sec = p.VARFURI[tip]
    assert (prag,sec) == ((30,300) if tip=="logari" else (10,300))
    def cerere():
        if tip=="inscrieri":
            p.inscriere()
        else:
            p.semnal(p.esec(local.conn,"test-ip"))
    for _ in range(prag-1):
        cerere()
    assert not local.alerte
    cerere()
    cerere()
    assert len(local.alerte)==1 and str(prag) in local.alerte[0][1] and "test-ip" not in str(local.alerte)
    local.cur.execute("UPDATE public.alerte_cooldown SET ultima_trimitere=now()-interval '301 seconds' WHERE categorie=%s",("episod:s8_"+tip,))
    local.cur.execute("UPDATE public.cereri_ritm SET la=now()-interval '301 seconds' WHERE cheie=%s",("s8_"+tip,))
    cerere()
    assert len(local.alerte)==1
    for _ in range(prag-1):
        cerere()
    assert len(local.alerte)==2


def test_ac414_vector_public():
    import base64
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert f.cod_totp(secret,1)=="287082"
    assert f.pas_valid(secret,"287082",0,59)==1
    assert f.pas_valid(secret,"287082",1,59) is None
    assert f.pas_valid(secret,"287082",0,119) is None


@pytest.mark.parametrize("rol", ["admin_firma","angajat","superadmin"])
def test_ac414_parola_si_link(local,rol):
    a=local
    a.cur.execute("UPDATE public.users SET rol=%s WHERE id=%s",(rol,a.uid))
    if rol == "superadmin":
        a.cur.execute("UPDATE public.users SET accounting_firm_id=NULL WHERE id=%s",(a.uid,))
    vechi=uc_auth.login(a,"192.0.2.7")["token"]
    ctx=auth_api.context_din_token(vechi)
    def setare(act,cod="",activare="",parola=a.parola):
        return f.setare(ctx,SimpleNamespace(actiune=act,cod=cod,parola=parola,activare=activare),"192.0.2.7")
    assert setare("stare")=={"activ":False}
    with pytest.raises(erori.CerereGresita):
        setare("incepe",parola=secrets.token_urlsafe(15))
    initial=setare("incepe")
    cod=f.cod_totp(initial["cheie"],int(time.time())//30)
    with pytest.raises(erori.CerereGresita):
        setare("activeaza",cod,initial["activare"]+"modificat")
    r=setare("activeaza",cod,initial["activare"])
    assert r["activ"] and len(set(r["rezerve"]))==8
    assert not auth_api.context_din_token(vechi)["ok"]
    ctx=auth_api.context_din_token(r["token"])
    assert setare("stare")=={"activ":True}
    etat=str(f.citeste(a.cur,a.uid))
    assert initial["cheie"] not in etat and all(x not in etat for x in r["rezerve"])
    assert uc_auth.login(a,"192.0.2.7")=={"necesita_cod":True}
    a.cod_factor=cod
    with pytest.raises(erori.Neautentificat):
        uc_auth.login(a,"192.0.2.7")
    a.cod_factor=r["rezerve"][0]
    assert uc_auth.login(a,"192.0.2.7")["token"]
    with pytest.raises(erori.Neautentificat):
        uc_auth.login(a,"192.0.2.7")
    lien=SimpleNamespace(token="ml_"+secrets.token_urlsafe(25))
    a.cur.execute("INSERT INTO public.tokene_activare(token_hash,user_id,expira) VALUES (%s,%s,now()+interval '10 minutes')",
                  (uc_comun._hash_tok(lien.token),a.uid))
    assert uc_public.magic_login(lien,"192.0.2.7")=={"necesita_cod":True}
    lien.cod_factor="invalid"
    with pytest.raises(erori.Neautentificat):
        uc_public.magic_login(lien,"192.0.2.7")
    lien.cod_factor=r["rezerve"][1]
    assert uc_public.magic_login(lien,"192.0.2.7")["token"]
    with pytest.raises(erori.Neautentificat):
        uc_public.magic_login(lien,"192.0.2.7")
    with pytest.raises(erori.CerereGresita):
        setare("dezactiveaza",lien.cod_factor)
    assert not setare("dezactiveaza",r["rezerve"][2])["activ"]
    assert not auth_api.context_din_token(r["token"])["ok"]
    assert uc_auth.login(a,"192.0.2.7")["token"]


@pytest.mark.parametrize("status,asteptat", [(429,True),(402,True),(403,True),(400,False),(-1,False),(201,False)])
def test_ac411_refuz_sau_incert(local,monkeypatch,status,asteptat):
    apel=[]
    def api(nume,cale,corp):
        apel.append(nume)
        return (status,{}) if nume=="brevo" else (201,{"id":"ref-test"})
    monkeypatch.setattr(m,"_apel",api)
    assert m.trimite({"subject":"simulat"}) is asteptat
    assert apel==(["brevo","resend"] if asteptat else ["brevo"])
    assert len(local.alerte)==1


@pytest.mark.parametrize("eveniment,final", [("delivered","livrat"),("error","acceptat"),("hardBounce","refuz_destinatar"),("spam","refuz_destinatar"),("deferred","neconfirmat")])
def test_ac411_urmarire(local,monkeypatch,eveniment,final):
    apel=[]
    def api(nume,cale,corp=None):
        if corp is None:
            return 200,{"events":[{"messageId":"alt-id","event":"delivered"},{"messageId":"ref-prim","event":eveniment}]}
        apel.append(nume)
        return 201,({"messageId":"ref-prim"} if nume=="brevo" else {"id":"ref-rez"})
    monkeypatch.setattr(m,"_apel",api)
    assert m.trimite({"subject":"secret-s8"},"id-s8")
    local.cur.execute("SELECT id,furnizor,referinta,stare,continut,901 FROM public.livrari_tranzactionale WHERE cerere='id-s8'")
    r=local.cur.fetchone()
    assert r[3]=="acceptat" and b"secret-s8" not in bytes(r[4])
    if eveniment=="error":
        r=r[:-1]+(30,)
        m.controleaza(r)
    m.controleaza(r)
    local.cur.execute("SELECT stare,continut FROM public.livrari_tranzactionale WHERE id=%s",(r[0],))
    assert local.cur.fetchone()==(final,None)
    assert apel==(["brevo","resend"] if eveniment=="error" else ["brevo"])
    assert bool(local.alerte)==(eveniment!="delivered")


def test_ac411_prag(local,monkeypatch):
    for n in (31,30,29):
        monkeypatch.setattr(m,"_apel",lambda *a:(200,{"plan":[{"type":"free","creditsType":"sendLimit","credits":n}]}))
        m.cota("brevo")
        assert len(local.alerte)==int(n<=30)
    assert "brevo" in canal_intern.rezerva("test")[2]


def test_ac411_incident_jurnal_banda_revenire(local, monkeypatch, caplog):
    caplog.set_level("INFO", logger=m.__name__)
    monkeypatch.setattr(m,"_apel",lambda *a:(429,{}))
    assert m.incident_activ() is None
    assert not m.trimite({}) and not m.trimite({})
    assert m.incident_activ() and not local.alerte
    assert caplog.text.count("Pană totală la livrarea")==1
    local.cur.execute("UPDATE public.alerte_cooldown SET ultima_trimitere=clock_timestamp()-interval '125 seconds' "
                      "WHERE categorie='episod:mail-s8:ambele'")
    local.cur.execute("INSERT INTO public.livrari_tranzactionale (furnizor,stare,creat_la) "
                      "VALUES ('brevo','livrat',now()-interval '1 day') RETURNING id")
    m.incident(True,local.cur.fetchone()[0])
    assert m.incident_activ() and not local.alerte
    monkeypatch.setattr(m,"_apel",lambda *a:(201,{"messageId":"proba-ok"}))
    assert m.trimite({},"cerere-ok")
    local.cur.execute("SELECT id,furnizor,referinta,stare,continut,60 FROM public.livrari_tranzactionale WHERE cerere='cerere-ok'")
    r=local.cur.fetchone()
    m.incident(True,r[0])
    assert m.incident_activ() and not local.alerte
    monkeypatch.setattr(m,"_apel",lambda *a:(200,{"events":[{"messageId":"proba-ok","event":"delivered"}]}))
    m.controleaza(r)
    m.controleaza(r)
    assert m.incident_activ() is None and len(local.alerte)==1
    assert "restabilită" in local.alerte[0][0] and "Durata incidentului a fost 0 h 02 min" in local.alerte[0][1]
    monkeypatch.setattr(m,"_apel",lambda *a:(402,{}))
    assert not m.trimite({}) and m.incident_activ()
    assert len(local.alerte)==1 and caplog.text.count("Pană totală la livrarea")==2


def test_ac411_brevo_resend_configurare(local,monkeypatch):
    from core import verifica_configurare_s8 as conf,observare
    for k,v in {"ICONTA_ALERTA_EMAIL":"operator@exemplu.ro",
                "RESEND_LIMITA_ZI":"100","RESEND_LIMITA_LUNA":"3000"}.items():
        monkeypatch.setenv(k,v)
    for k in ("POSTMARK_SERVER_TOKEN","ICONTA_WHATSAPP_SIMULAT","WHATSAPP_TOKEN","ALERTA_WA_CATRE"):
        monkeypatch.delenv(k,raising=False)
    monkeypatch.setattr(observare,"_apel_brevo",lambda key,path:(401,{}))
    assert "cont Brevo neverificabil" in conf.motive()
    monkeypatch.setattr(observare,"_apel_brevo",lambda key,path:(200,{"email":key+"@exemplu.ro"}))
    assert not conf.motive()
    monkeypatch.setattr(m,"_apel",lambda *a:(200,{"id":"ex","last_event":"delivered"}))
    assert m.verdict("resend","ex")=="livrat" and m.verdict("resend","alt")=="necunoscut"
    monkeypatch.setattr(m,"_apel",lambda *a:(200,{"id":"ex","last_event":"failed"}))
    assert m.verdict("resend","ex")=="esec"


def test_ac415_varful_continuu_nu_repeta_alarma(local):
    for _ in range(10):
        p.inscriere()
    assert len(local.alerte)==1
    local.cur.execute("UPDATE public.alerte_cooldown SET ultima_trimitere=now()-interval '30 minutes' "
                      "WHERE categorie='episod:s8_inscrieri'")
    p.inscriere()
    assert len(local.alerte)==1


def test_ac415_ramane_exact_la_prag(local):
    for _ in range(10):
        p.inscriere()
    for _ in range(3):
        local.cur.execute("UPDATE public.cereri_ritm SET la=now()-interval '6 minutes' WHERE ctid=("
                          "SELECT ctid FROM public.cereri_ritm WHERE cheie='s8_inscrieri' ORDER BY la LIMIT 1)")
        p.inscriere()
    assert len(local.alerte) == 1
    local.cur.execute("UPDATE public.cereri_ritm SET la=now()-interval '6 minutes' WHERE cheie='s8_inscrieri'")
    for _ in range(10):
        p.inscriere()
    assert len(local.alerte) == 2


def test_control_fiscal_respecta_canalul_cabinetului(local, monkeypatch):
    from core import notificari as n, observare
    trimise = []
    monkeypatch.setattr(n, "_jurnal", lambda *a, **k: None)
    monkeypatch.setattr(n._wa, "configurat", lambda: True)
    monkeypatch.setattr(n._wa, "trimite_notificare", lambda *args: trimise.append(args) or "local")
    monkeypatch.setattr(observare, "trimite_email_html_sau_semnaleaza", lambda *a, **k: True)
    d = dict(uid=local.uid, canal="whatsapp", acord=True, telefon="+40700000001", confirmat=True, email=local.email)
    assert n.livreaza(1,d,"control_fiscal") == "whatsapp"
    d["canal"] = "email"
    assert n.livreaza(2,d,"control_fiscal") == "email"
    assert len(trimise) == 1 and "WhatsApp" in n.html_email("control_fiscal")


@pytest.mark.parametrize("val", [None, "invalid"])
def test_ac411_mesaj_fara_sigiliu(local,monkeypatch,caplog,val):
    from core import observare
    if val is None:
        monkeypatch.delenv("LIVRARE_FERNET_KEY", raising=False)
    else:
        monkeypatch.setenv("LIVRARE_FERNET_KEY", val)
    apeluri=[]
    def furnizor(nume,cale,corp,**optiuni):
        apeluri.append(nume)
        return (201,{"messageId":"proba-fara-sigiliu"}) if len(apeluri)==1 else (429,{})
    monkeypatch.setattr(m,"_apel",furnizor)
    assert not m.sigilare_disponibila()
    assert observare.trimite_email_html("test@iconta.eu","Confirmare","mesaj-confidential")
    local.cur.execute("SELECT id,continut,stare FROM public.livrari_tranzactionale WHERE referinta='proba-fara-sigiliu'")
    ident,continut,stare=local.cur.fetchone()
    assert continut is None and stare=="acceptat" and "Cheia de sigilare" in caplog.text
    assert "mesaj-confidential" not in caplog.text
    monkeypatch.setattr(m,"verdict",lambda *a:"esec")
    m.controleaza((ident,"brevo","proba-fara-sigiliu",stare,continut,1))
    assert apeluri == ["brevo"]
    assert not m.trimite({"subject": "Ambii furnizori refuză"})
    assert apeluri == ["brevo", "brevo", "resend"]


def test_ac411_fara_cheie_brevo_429_resend_accepta_o_data(local, monkeypatch):
    from core import observare
    monkeypatch.delenv("LIVRARE_FERNET_KEY", raising=False)
    apeluri = []

    def furnizor(nume, cale, corp):
        apeluri.append((nume, cale, corp))
        if nume == "brevo":
            return 429, {}
        return 200, {"id": "resend-ac411"}

    monkeypatch.setattr(m, "_apel", furnizor)
    assert not m.sigilare_disponibila()
    assert observare.trimite_email_html("test@iconta.eu", "Confirmare", "<p>Mesaj de probă</p>",
                                       cerere="ac411-fara-cheie-429")
    assert [(nume, cale) for nume, cale, _ in apeluri] == [("brevo", "smtp/email"), ("resend", "emails")]
    corp = apeluri[1][2]
    assert corp == apeluri[0][2]
    assert corp["to"] == [{"email": "test@iconta.eu"}] and corp["htmlContent"] == "<p>Mesaj de probă</p>"
    local.cur.execute("SELECT id, furnizor, referinta, stare, continut FROM public.livrari_tranzactionale "
                      "WHERE cerere=%s", ("ac411-fara-cheie-429",))
    randuri = local.cur.fetchall()
    assert len(randuri) == 1
    ident, nume, ref, stare, continut = randuri[0]
    assert (nume, ref, stare, continut) == ("resend", "resend-ac411", "acceptat", None)
    monkeypatch.setattr(m, "verdict", lambda *args: "livrat")
    m.controleaza((ident, nume, ref, stare, continut, 1))
    local.cur.execute("SELECT stare, continut FROM public.livrari_tranzactionale WHERE id=%s", (ident,))
    assert local.cur.fetchone() == ("livrat", None)
    assert len(apeluri) == 2


def test_d1_alerte_niciun_apel_whatsapp(local, monkeypatch, fara_whatsapp):
    from core import notificari as n, observare as obs, uc_cont_notificari as u
    monkeypatch.setenv("ALERTA_WA_CATRE","+40700000001")
    monkeypatch.setenv("WHATSAPP_TOKEN","sim")
    monkeypatch.setattr("core.whatsapp.configurat",lambda:True)
    monkeypatch.setattr(n,"_jurnal",lambda *a,**kw:None)
    email=[]
    monkeypatch.setattr(obs,"trimite_email_html_sau_semnaleaza",lambda *a,**kw:email.append((a,kw)) or True)
    d=dict(uid=local.uid,canal="whatsapp",acord=True,telefon="+40700000001",confirmat=True,email=local.email)
    interne=[t for t,meta in n.TIPURI.items() if meta["cine"]=="superadmin"]
    assert {"alerta_legislativa","cerere_import","sesizare"} <= set(interne)
    for t in interne:
        assert n.livreaza(1,d,t)=="email"
        assert email[-1][1]["intern"] == (t in interne)
        assert "WhatsApp" not in email[-1][0][3]
    assert len(email)==len(interne)
    proprietar={"uid":local.uid,"rol":"superadmin"}
    with pytest.raises(erori.FaraDrept):
        u.canal_seteaza(SimpleNamespace(canal="whatsapp",acord=True),proprietar)
    with pytest.raises(erori.FaraDrept):
        u.cere_cod(SimpleNamespace(acord=True),proprietar)
    assert obs._trimite_brevo("Sănătate","Probă")
    p.semnal(("inscrieri",10,300))
    p.semnal(("logari",30,300))
    m.avertizare_cota("brevo",1)
    assert len(local.alerte)==4
    m.incident()
    m.incident()
    assert m.incident_activ() and len(local.alerte)==4
    assert not fara_whatsapp, "D1: apel WhatsApp din aplicație"


def test_d1_suprafata_transportului():
    """Import direct, alias, apel la adaptor sau la Graph API în alte module de aplicație."""
    import ast
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    vazute=[]
    for f in [root/"main.py",*(root/"core").rglob("*.py")]:
        if f.name.startswith("test_") or f.name=="whatsapp.py":
            continue
        text=f.read_text(encoding="utf-8")
        if not any(k in text for k in ("whatsapp","trimite_notificare","graph.facebook.com","trimite_cod")):
            continue
        tree=ast.parse(text)
        if f.relative_to(root).as_posix()=="core/raportari_ai.py":
            # AC524 K1 permite numai adaptorul din funcția care revendică sesizarea escaladată.
            refs=[(n.value.id,n.attr) for n in ast.walk(tree) if isinstance(n,ast.Attribute)
                  and isinstance(n.value,ast.Name) and n.value.id=="_wa"]
            assert sorted(refs)==[("_wa","normalizeaza"),("_wa","trimite_notificare")]
            fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="alerta_escaladare")
            assert any(isinstance(n,ast.Call) and isinstance(n.func,ast.BoolOp) and
                       isinstance(n.func.op,ast.Or) and len(n.func.values)==2 and
                       isinstance(n.func.values[0],ast.Name) and n.func.values[0].id=="transport" and
                       isinstance(n.func.values[1],ast.Attribute) and n.func.values[1].attr=="trimite_notificare" and
                       isinstance(n.func.values[1].value,ast.Name) and n.func.values[1].value.id=="_wa"
                       for n in ast.walk(fn))
        for nod in ast.walk(tree):
            if isinstance(nod,(ast.Import,ast.ImportFrom)):
                for a in nod.names:
                    mod=(getattr(nod,"module","") or "")+"."+a.name
                    if "whatsapp" in mod:
                        vazute.append((f.relative_to(root).as_posix(),mod,a.asname))
            elif isinstance(nod,ast.Call):
                if getattr(nod.func,"attr","") in ("trimite_notificare","trimite_cod","_cere") and getattr(nod.func.value,"id","") in ("_wa","wa","_whatsapp","whatsapp"):
                    vazute.append((f.relative_to(root).as_posix(),nod.func.attr,None))
            elif isinstance(nod,ast.Constant) and isinstance(nod.value,str) and any(
                    x in nod.value for x in ("graph.facebook.com/","alerta_whatsapp.py","core.whatsapp")):
                vazute.append((f.relative_to(root).as_posix(),"transport direct",None))
    assert sorted(vazute)==sorted([
        ("main.py","core.whatsapp","_whatsapp"),
        ("core/uc_auth.py","core.whatsapp","_wa"),
        ("core/uc_cont_notificari.py","core.whatsapp","_wa"),
        ("core/notificari.py","core.whatsapp","_wa"),
        ("core/raportari_ai.py","core.whatsapp","_wa"),
        ("core/uc_cont_notificari.py","trimite_cod",None),
        ("core/notificari.py","trimite_notificare",None),
    ]), vazute


def test_plafon_global_rezerva_zi_noua(local,monkeypatch,caplog):
    cereri=[]
    def furnizor(nume,cale,corp,**kw):
        cereri.append((nume,corp["subject"]))
        if nume=="brevo":
            return 429,{}
        return 201,{"id":"ok"}
    monkeypatch.setattr(m,"_apel",furnizor)
    for i in range(20):
        assert canal_intern.trimite("s8@exemplu.ro","Disc "+str(i),"text",True)
    assert [n for n,_ in cereri]==["brevo","resend"]*20
    assert not canal_intern.trimite("alt@exemplu.ro","Backup","confidențial")
    assert len(cereri)==40 and "Plafon zilnic" in caplog.text
    assert "confidențial" not in caplog.text
    assert [x["tip"] for x in canal_intern.depasiri()]==["backup"]
    assert m.trimite({"subject":"Document"})
    assert cereri[-2:]==[("brevo","Document"),("resend","Document")]
    local.cur.execute("UPDATE public.alerte_cooldown SET ultima_trimitere=now()-interval '2 days' WHERE categorie LIKE 's8:%'")
    assert canal_intern.depasiri()==[]
    assert canal_intern.trimite("s8@exemplu.ro","Zi nouă","conținut")
    assert len(cereri)==44


def test_plafon_raspuns_incert_si_refuz(local,monkeypatch):
    nume=[]
    def apel(n,*args,**kw):
        nume.append(n)
        return 201,{}
    monkeypatch.setattr(m,"_apel",apel)
    assert not canal_intern.trimite("s8@exemplu.ro","Test","text")
    assert nume==["brevo"]
    monkeypatch.setattr(m,"_apel",lambda *a,**kw:(403,{}))
    assert not canal_intern.trimite("s8@exemplu.ro","Test","text")
    local.cur.execute("SELECT COUNT(*) FROM public.alerte_cooldown WHERE categorie LIKE 's8:alerta:%'")
    assert local.cur.fetchone()[0]==1
    m.avertizare_cota("brevo",29)
    monkeypatch.setattr(m,"_apel",lambda n,*a,**kw:nume.append(n) or (201,{"id":"r","messageId":"b"}))
    assert canal_intern.trimite("s8@exemplu.ro","Test","text")
    assert nume==["brevo","resend"]
    m.avertizare_cota("resend-daily",2)
    assert not canal_intern.trimite("s8@exemplu.ro","Test","text")
    assert nume==["brevo","resend"]
    assert m.trimite({"subject":"Document"}) and nume[-1]=="brevo"


def test_plafon_backup_preluat_o_data(local):
    local.cur.execute("INSERT INTO public.alerte_cooldown(categorie) VALUES ('s8:backup:local'),('s8:backup:offsite')")
    canal_intern.preia_backup()
    canal_intern.preia_backup()
    assert sorted(s for s,_ in local.alerte)==["Backup local eșuat","Backup offsite eșuat"]


def test_plafon_indisponibil_nu_blocheaza_tranzactia(local,monkeypatch):
    def eroare(*args):
        raise RuntimeError("plafon indisponibil")
    monkeypatch.setattr(canal_intern,"rezerva",eroare)
    assert not canal_intern.trimite("s8@exemplu.ro","Disc","Mesaj")
    monkeypatch.setattr(m,"_apel",lambda *a:(201,{"messageId":"acceptat"}))
    assert m.trimite({"subject":"Confirmare"})


def test_backup_preia_de_pe_disc_dupa_refuzul_postgres(local, tmp_path, monkeypatch):
    from pathlib import Path
    import subprocess
    director = tmp_path / "marcaje"
    director.mkdir()
    monkeypatch.setenv("ICONTA_BACKUP_MARCAJE", str(director))
    script = (Path(__file__).resolve().parents[1] / "config/iconta-backup.sh").read_text()
    functie = script[script.index("_alerta() {"):script.index("_alerta_local() {")]
    # Doar funcția de semnalare, cu psql indisponibil. Niciun backup sau transport real.
    subprocess.run(["bash","-eu","-c","DIR=$1; psql() { cat >/dev/null; return 1; }; " + functie + "_alerta local", "test", str(tmp_path)],check=True)
    assert (director / "local").is_file()
    canal_intern.preia_backup()
    canal_intern.preia_backup()
    assert [s for s,_ in local.alerte] == ["Backup local eșuat"]
