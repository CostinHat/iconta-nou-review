"""Proba nativă 17.5-S8. Numai date sintetice și transport capturat."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import time
from urllib.parse import urlsplit
import pytest
from playwright.sync_api import expect
from conftest import BAZA, sql
from core import mediu_test, nucleu
from e2e_pilot_17_5_V import verdict_real
from e2e_pilot_17_5_F157 import home
from e2e_meniuri_17_5_CAT import sesiune_izolata, alege_din_cautare
from e2e_inregistrare_libera import _login


@pytest.fixture
def titular():
    mediu_test.verifica()
    assert urlsplit(BAZA).hostname in ("localhost","127.0.0.1")
    email=secrets.token_hex(10)+"@s8.test"
    parola=secrets.token_urlsafe(17)+"!4Z"
    uid, = sql("INSERT INTO public.users (email,password_hash,nume,prenume,rol,accounting_firm_id,activ,"
               "telefon,notificari_salvate_la,bun_venit_vazut_la) SELECT %s,%s,'Test','Local','admin_firma',"
               "accounting_firm_id,true,telefon,now(),now() FROM public.users WHERE email=%s RETURNING id",
               (email,nucleu.hash_parola(parola),"dovada.71507@sesiuneab.test"))[0]
    try:
        yield email,parola
    finally:
        sql("DELETE FROM public.audit_log WHERE user_id=%s",(uid,))
        sql("DELETE FROM public.users WHERE id=%s AND email=%s",(uid,email))


def independent(cheie):
    h=hmac.new(base64.b32decode(cheie),struct.pack(">Q",int(time.time())//30),hashlib.sha1).digest()
    n=h[-1] & 15
    return "%06d" % ((int.from_bytes(h[n:n+4],"big") & 2147483647)%1000000)


@pytest.mark.parametrize("lat,h,pas",[(603,590,"b.1"),(1366,768,"b.2")])
def test_activare_si_autentificare(browser,titular,lat,h,pas):
    email,parola=titular
    with verdict_real(pas):
        with sesiune_izolata(browser,email,lat,h) as c, c.new_page() as pg:
            home(pg)
            alege_din_cautare(pg,{"titlu":"Setări cont"},"Setări cont","Cabinet")
            pg.get_by_role("button",name="Schimbă parola",exact=True).last.wait_for()
            card = pg.get_by_role("button", name="Autentificare în doi pași", exact=True)
            assert card.count()==1, "AC414 lipsește din Setări cont"
            assert not pg.locator("#set-factor input").count()
            card.press("Enter")
            zona=pg.locator("#set-factor")
            fer=pg.locator(".fereastra").filter(has=zona)
            zona.locator("input[type=password]").fill(parola)
            fer.get_by_role("button",name="Începe configurarea").click()
            zona.locator("code").wait_for()
            qr = zona.get_by_role("img", name="Cod QR pentru aplicația de autentificare")
            expect(qr).to_be_visible()
            assert qr.get_attribute("src").startswith("data:image/png;base64,")
            assert qr.evaluate("e => e.complete && e.naturalWidth > 100 && e.offsetWidth <= innerWidth")
            if os.environ.get("E2E_CAPTURI"):
                pg.screenshot(path=os.path.join(os.environ["E2E_CAPTURI"],f"factor-activare-{lat}.png"),
                              mask=[qr,zona.locator("code"),zona.locator("input")])
            zona.locator("input[autocomplete=one-time-code]").fill(independent(zona.locator("code").inner_text()))
            fer.get_by_role("button",name="Activează verificarea").click()
            expect(zona.get_by_role("status").first).to_contain_text("Verificare activată")
            coduri=zona.locator("pre").inner_text().splitlines()
            assert len(coduri)==8 and len(set(coduri))==8
            c.grant_permissions(["clipboard-read","clipboard-write"],origin=BAZA)
            fer.get_by_role("button",name="Copiază codurile").click()
            assert pg.evaluate("navigator.clipboard.readText()").splitlines()==coduri
            if os.environ.get("E2E_CAPTURI"):
                pg.screenshot(path=os.path.join(os.environ["E2E_CAPTURI"],f"factor-recuperare-{lat}.png"),
                              mask=[zona.locator("pre")])
            fer.get_by_role("button",name="Închide",exact=True).click()
            expect(zona.locator("pre")).to_have_count(0)
        with browser.new_context(viewport={"width":lat,"height":h},service_workers="block") as c, c.new_page() as pg:
            _login(pg,email,parola)
            pg.locator("#factor-login").wait_for()
            assert pg.get_by_role("dialog",name="Autentificare în doi pași").is_visible()
            assert not pg.evaluate("sessionStorage.getItem('iconta_token')")
            pg.locator("#factor-login").fill(coduri[0])
            pg.locator("#factor-login").press("Enter")
            pg.locator("button.cab-card").first.wait_for()
            assert pg.evaluate("!!sessionStorage.getItem('iconta_token')")
            assert pg.evaluate("!JSON.stringify(sessionStorage).includes('rezerve')")


def test_limita_ip(browser):
    mediu_test.verifica()
    assert urlsplit(BAZA).hostname in ("127.0.0.1","localhost")
    ip="2001:db8::"+secrets.token_hex(2)
    prefix=secrets.token_hex(10)
    with verdict_real("b.3"),browser.new_context() as c:
        try:
            def incearca(i):
                return c.request.post(BAZA+"/auth/login",headers={"X-Real-IP":ip},
                                      data={"email":prefix+str(i)+"@s8.test","parola":secrets.token_urlsafe()}).status
            assert [incearca(i) for i in range(20)]==[401]*20
            assert incearca(20)==429, "AC413 lipsește blocarea între conturi"
        finally:
            import ipaddress
            sql("DELETE FROM public.login_esecuri WHERE email LIKE %s",(prefix+"%@s8.test",))
            sql("DELETE FROM public.cereri_ritm WHERE cheie='login_ip' AND ip=%s",
                (hashlib.sha256(str(ipaddress.ip_address(ip)).encode()).hexdigest(),))


def test_vehicul_alarma(monkeypatch):
    from core import observare
    import urllib.request
    cereri=[]
    class Acceptat:
        status=201
        def __enter__(self):
            return self
        def __exit__(self,*a):
            return False
        def read(self):
            return json.dumps({"messageId":"proba"}).encode()
    monkeypatch.setattr(urllib.request,"urlopen",lambda req,timeout:cereri.append(req) or Acceptat())
    for k in ("ALERTA_WA_CATRE","ICONTA_EMAIL_CUTIE","POSTMARK_SERVER_TOKEN"):
        monkeypatch.delenv(k,raising=False)
    monkeypatch.setenv("ICONTA_ALERTA_EMAIL","s8@iconta.eu")
    monkeypatch.setenv("BREVO_API_KEY","simulat")
    from contextlib import contextmanager
    from core import db
    from cryptography.fernet import Fernet
    mediu_test.verifica()
    db.init_pool()
    pool=db.pool()
    conn=pool.getconn()
    @contextmanager
    def imprumuta():
        yield conn
    monkeypatch.setattr(db,"get_conn",imprumuta)
    monkeypatch.setenv("LIVRARE_FERNET_KEY",Fernet.generate_key().decode())
    monkeypatch.setenv("RESEND_API_KEY","rezerva")
    try:
        with verdict_real("b.4"),conn.cursor() as cur:
            cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie LIKE 's8:%' OR categorie LIKE 'episod:mail-s8:%'")
            for i in range(20):
                assert observare._trimite_brevo("Disc plin","probă")
            assert len(cereri)==20
            assert not observare._trimite_brevo("Disc plin","a 21-a"), "AC411 alerta 21 a plecat"
            assert len(cereri)==20
            cur.execute("SELECT COUNT(*) FROM public.alerte_cooldown WHERE categorie='s8:banda:disc'")
            assert cur.fetchone()[0]==1
            assert observare.trimite_email_html("s8@iconta.eu","Confirmare","<p>Probă</p>")
            assert len(cereri)==21 and json.loads(cereri[-1].data)["subject"]=="Confirmare"
            assert {r.headers["Api-key"] for r in cereri}=={"simulat"}
    finally:
        conn.rollback()
        pool.putconn(conn)


def test_varf_inscrieri(monkeypatch,tmp_path):
    """Întrerupem înscrierea înainte de creare, după numărare. Cutie proprie, fără rețea."""
    from contextlib import contextmanager
    from core import uc_auth,db
    mediu_test.verifica()
    db.init_pool()
    pool=db.pool()
    conn=pool.getconn()
    @contextmanager
    def imprumuta():
        yield conn
    class Oprire(Exception):
        pass
    def opreste(date):
        raise Oprire()
    monkeypatch.setattr(uc_auth,"_valideaza_formularul",opreste)
    monkeypatch.setattr(db,"get_conn",imprumuta)
    monkeypatch.setenv("ICONTA_EMAIL_CUTIE",str(tmp_path))
    monkeypatch.setenv("ICONTA_ALERTA_EMAIL","alerta@s8.test")
    try:
        with verdict_real("b.5"),conn.cursor() as cur:
            cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie LIKE 's8:alerta:%'")
            cur.execute("DELETE FROM public.cereri_ritm WHERE cheie='s8_inscrieri'")
            cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie='episod:s8_inscrieri'")
            for i in range(11):
                with pytest.raises(Oprire):
                    uc_auth.register(None)
                assert len(list(tmp_path.glob("*.json")))==int(i>=9), "AC415 prag 10 în 5 minute"
            text=next(tmp_path.glob("*.json")).read_text()
            assert "10" in text and "5 minute" in text
    finally:
        conn.rollback()
        pool.putconn(conn)


def test_refuzul_acceptarii_fara_id(monkeypatch):
    from core import observare, db
    from cryptography.fernet import Fernet
    from contextlib import contextmanager
    mediu_test.verifica()
    db.init_pool()
    pool=db.pool()
    conn=pool.getconn()
    @contextmanager
    def imprumuta():
        yield conn
    class Ambiguu:
        status=201
        def __enter__(self):
            return self
        def __exit__(self,*a):
            return False
        def read(self):
            return b'{}'
    apeluri=[]
    def capteaza(req, timeout):
        corp=json.loads(req.data)
        apeluri.append((req.full_url, corp["subject"], corp["to"]))
        return Ambiguu()
    monkeypatch.setattr(db,"get_conn",imprumuta)
    monkeypatch.setattr("urllib.request.urlopen",capteaza)
    for k in ("ALERTA_WA_CATRE","ICONTA_EMAIL_CUTIE","POSTMARK_SERVER_TOKEN"):
        monkeypatch.delenv(k,raising=False)
    adresa_alerta="operator-s8@exemplu.ro"
    monkeypatch.setenv("ICONTA_ALERTA_EMAIL",adresa_alerta)
    monkeypatch.setenv("BREVO_API_KEY","simulat")
    monkeypatch.setenv("RESEND_API_KEY","rezerva")
    monkeypatch.setenv("LIVRARE_FERNET_KEY",Fernet.generate_key().decode())
    try:
        with verdict_real("b.6"), conn.cursor() as cur:
            # Fiecare rulare începe cu buget disponibil și fără un incident deja semnalat.
            cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie LIKE 's8:alerta:%' "
                        "OR categorie LIKE 'episod:mail-s8:%'")
            assert not observare.trimite_email_html("s8@iconta.eu","Confirmare","<p>Probă</p>"), "AC411 fără messageId"
            brevo="https://api.brevo.com/v3/smtp/email"
            assert apeluri==[
                (brevo, "Confirmare", [{"email":"s8@iconta.eu"}]),
                (brevo, "[iConta.eu] Livrare email", [{"email":adresa_alerta}]),
            ], "AC411 un singur mesaj tranzacțional și o singură alertă internă"
    finally:
        conn.rollback()
        pool.putconn(conn)


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.7"),(1366,768,"b.8")])
def test_banda_pana_numai_proprietar(browser, lat, h, pas):
    from e2e_inregistrare_libera import SUPERADMIN
    mediu_test.verifica()
    assert urlsplit(BAZA).hostname in ("localhost","127.0.0.1")
    categorie = "episod:mail-s8:ambele"
    with verdict_real(pas), sesiune_izolata(browser, SUPERADMIN, lat, h) as c, c.new_page() as pg:
        home(pg)
        banda = pg.locator("#incident-email")
        assert banda.count() == 1, "AC411 D1 lipsește banda incidentului în Panou Admin"
        assert not banda.is_visible()
        pg.locator('button[data-deschide="factor"]').click()
        panou_factor = pg.locator(".fereastra").filter(has=pg.locator("#set-factor"))
        expect(panou_factor.get_by_label("Parola actuală")).to_be_visible()
        panou_factor.get_by_role("button",name="Închide",exact=True).click()
        assert sql("INSERT INTO public.alerte_cooldown(categorie,ultima_trimitere) VALUES (%s,now()) "
                   "ON CONFLICT DO NOTHING RETURNING categorie", (categorie,)) == [(categorie,)]
        try:
            def actualizeaza():
                pg.evaluate("window.dispatchEvent(new Event('focus'))")
            actualizeaza()
            expect(banda).to_be_visible(timeout=8000)
            expect(banda).to_contain_text("Emailurile tranzacționale nu se livrează")
            assert banda.get_attribute("role") == "alert"
            assert banda.evaluate("""e=>{const r=e.getBoundingClientRect();
                const [rosu,verde,albastru]=getComputedStyle(e).backgroundColor.match(/[0-9]+/g).map(Number);
                return rosu>verde && rosu>albastru && r.left>=0 && r.right<=innerWidth &&
                  r.top>=0 && r.bottom<=innerHeight && e.scrollWidth<=e.clientWidth+1;}""")
            import os
            if os.environ.get("E2E_CAPTURI"):
                banda.screenshot(path=os.path.join(os.environ["E2E_CAPTURI"], "S8-D1-%s.png" % lat))
            pg.reload()
            expect(banda).to_be_visible()
            with sesiune_izolata(browser,"dovada.71507@sesiuneab.test",lat,h) as client, client.new_page() as pc:
                home(pc)
                assert not pc.locator("#incident-email").count()
                status = pc.evaluate("""async()=> (await fetch('/admin/incident-email',
                    {headers:{Authorization:'Bearer '+sessionStorage.getItem('iconta_token')}})).status""")
                assert status==403
            assert banda.is_visible()
        finally:
            sql("DELETE FROM public.alerte_cooldown WHERE categorie=%s", (categorie,))
        actualizeaza()
        expect(banda).to_be_hidden(timeout=8000)
        assert not banda.inner_text().strip()
        assert sql("INSERT INTO public.alerte_cooldown(categorie,ultima_trimitere) VALUES ('s8:banda:disc',now()) "
                   "ON CONFLICT DO NOTHING RETURNING categorie") == [("s8:banda:disc",)]
        try:
            # Prima citire întoarce o fotografie veche. A doua focalizare, în cursul
            # primei citiri, trebuie să relanseze consultarea înainte de cele 30 s.
            def raspuns_vechi(ruta):
                # Prima cerere e pornită și încă fără răspuns în momentul celei de-a doua focalizări.
                actualizeaza()
                ruta.fulfill(json={"inceput": None, "depasiri": []})
            pg.route("**/admin/incident-email", raspuns_vechi, times=1)
            actualizeaza()
            expect(banda).to_contain_text("Plafonul de 20 de alerte",timeout=8000)
            expect(banda).to_contain_text("disc")
            assert "nu se livrează" not in banda.inner_text()
            pg.reload()
            expect(banda).to_be_visible()
            if os.environ.get("E2E_CAPTURI"):
                banda.screenshot(path=os.path.join(os.environ["E2E_CAPTURI"], "S8-plafon-%s.png" % lat))
        finally:
            sql("DELETE FROM public.alerte_cooldown WHERE categorie='s8:banda:disc'")
        actualizeaza()
        expect(banda).to_be_hidden(timeout=8000)
