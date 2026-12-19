"""Recepție pe profilul sintetic al lotului, serial, în Chromium."""
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from conftest import alege_tipul, alege_perioada
from core.mediu_test import verifica
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, home, window

F1 = "F1 Comert Stoc SRL"
F7 = "F7 Preluare Test SRL"
TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def pagina(browser):
    verifica(os.environ)
    email = os.getenv("EMAIL_TEST", "dovada.71507@sesiuneab.test")
    with sesiune_izolata(browser, email, 1366, 768) as ctx:
        def local(route):
            if urlsplit(route.request.url).hostname in ("localhost", "127.0.0.1", "::1"):
                route.continue_()
            else:
                route.abort()
        ctx.route("**/*", local)
        with ctx.new_page() as pg:
            pg.set_default_timeout(12000)
            yield pg


def deschide(pg, card, pasi=(), firma=F1):
    firm(pg, firma, card)
    w = window(pg)
    for pas in pasi:
        if pas.startswith("text="):
            w.get_by_role("button", name=re.compile(pas[5:], re.I)).first.click()
        else:
            w.locator(pas).first.click()
    return w


def inactiv(b):
    return b.evaluate("""e => e.disabled || e.getAttribute('aria-disabled') === 'true'
                            || e.getAttribute('data-cadru-inactiv') === '1'""")


def declaratie(pg, tip, an):
    w = deschide(pg, "declaratii")
    w.locator("#dec-tip").wait_for(state="attached")
    alege_tipul(pg, tip, zona=TOP)
    alege_perioada(pg, an, zona=TOP)
    return w


def test_AC777_explicatia_veche_este_inlocuita(pagina):
    w = deschide(pagina, "facturi", ["#fac-primite", "#fp-manual"])
    expect(w).to_contain_text(re.compile("deducere 50%",re.I),use_inner_text=True)
    text = w.inner_text().casefold()
    assert "deducere 50%" in text
    assert not ("destinația tva:" in text and "destinația tva a fiecărei linii:" in text), text


def test_AC432_moneda_actualizeaza_imediat_totalul(pagina):
    w = declaratie(pagina, "d318", 2025)
    w.locator("#dec-continua").click()
    w.locator("#d318-tara").select_option("DE", force=True)
    w.locator("#d318-cur").select_option("EUR", force=True)
    expect(w.locator(".fereastra-corp")).to_contain_text(re.compile(r"Total TVA deductibil[^\n]*?0,00\s+EUR\b"),use_inner_text=True)
    assert re.search(r"Total TVA deductibil[^\n]*?0,00\s+EUR\b",w.locator(".fereastra-corp").inner_text())


def test_AC825_statul_singur_nu_alege_moneda(pagina):
    w = declaratie(pagina, "d318", 2025)
    w.locator("#dec-continua").click()
    w.locator("#d318-tara").select_option("DE", force=True)
    assert not w.locator("#d318-cur").input_value()
    expect(w.locator(".fereastra-corp")).to_contain_text("alege moneda")


def test_AC446_d104_cere_calitatea(pagina):
    w = declaratie(pagina, "d104", 2026)
    b = w.locator("#dec-continua")
    assert inactiv(b), w.inner_text()
    assert not w.locator("#d104-regen").is_visible()


def test_AC785_intoarcerea_urmareste_firma(pagina):
    firm(pagina, F1)
    w = window(pagina)
    for nume in ("F6 Migrare Test SRL", F7):
        w.locator("button[data-schimba-firma]").first.click()
        w.locator("tr").filter(has_text=nume).get_by_role("button",name="Deschide").first.click()
        w.locator("#fa-facturi").wait_for(state="attached")
    for pas in range(2):
        w.locator(".nav-inapoi").first.click()
        if pas==0:
            expect(w.locator("h2").first).to_contain_text(re.compile("Alege firma|F6|F1"))
        else:
            expect(w.locator("h2").first).not_to_contain_text("Alege firma")
    if w.count() and w.locator("#fa-facturi").count():
        titlu = w.locator("h2").first.inner_text()
        activ = pagina.locator(".subbara-firma").first.inner_text()
        assert any(n in titlu and n in activ for n in (F1,"F6 Migrare Test SRL",F7)), (titlu, activ)
    else:
        assert not w.count() or "Alege firma" in w.inner_text()


@pytest.mark.parametrize("marime", [(603,590),(1366,768)])
@pytest.mark.parametrize("necitite", [0,1])
def test_AC828_suport(pagina, marime, necitite):
    pagina.set_viewport_size(dict(zip(("width","height"), marime)))
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT id,accounting_firm_id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],))
        uid,cab=c.fetchone()
        ident=None
        if necitite:
            c.execute("""INSERT INTO public.raportari(autor_id,cabinet_id,subiect,stare_necitita) VALUES(%s,%s,'Mesaj necitit pentru recepția Z2',true) RETURNING id""",(uid,cab))
            ident=c.fetchone()[0]
    try:
        with pagina.expect_response(lambda r:r.url.endswith("/raportari/contor")) as mas:
            home(pagina)
        assert mas.value.json()["necitite"]==necitite,mas.value.text()
    finally:
        if ident is not None:
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("DELETE FROM public.raportari WHERE id=%s AND autor_id=%s",(ident,uid))
    card = pagina.locator("[data-banda=raport]")
    badge = card.locator(".cab-card-badge")
    if not necitite:
        expect(badge).to_have_count(0)
        return
    expect(badge).to_have_text("1")
    area = card.evaluate("""e => {const r=new Range();r.selectNodeContents(e.querySelector('.cab-card-titlu'));
        const a=r.getBoundingClientRect(), b=e.querySelector('.cab-card-badge').getBoundingClientRect();
        return Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))
             * Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top));}""")
    assert area == 0, (marime,area)


@pytest.mark.parametrize("marime", [(603,590),(1366,768)])
def test_AC829_rezumat_si_detaliu(pagina, marime,firma_receptie_z2):
    pagina.set_viewport_size(dict(zip(("width","height"),marime)))
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        for cont,suma in [("345",0),("371",Decimal("7427.38"))]:
            c.execute("INSERT INTO articole(denumire,um,cont_stoc) VALUES(%s,'buc',%s) RETURNING id",("Martor "+cont,cont))
            art=c.fetchone()[0]
            if suma:
                c.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-09-10','Recepție Z2','manual','validata') RETURNING id")
                nid=c.fetchone()[0]
                c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,'401',%s)",(nid,cont,suma))
                c.execute("""INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document,inregistrare_id)
                    VALUES(%s,'2026-09-10','intrare',1,%s,%s,'NIR-Z2',%s)""",(art,suma,suma,nid))
    w = deschide(pagina,"stocuri",firma=f["nume"])
    card = w.locator('[data-card="reconciliere"] .card-text')
    expect(card).to_contain_text("7.427,38")
    latimi = card.evaluate("e => [e.scrollWidth,e.clientWidth]")
    assert latimi[0] <= latimi[1], latimi
    card.click()
    for cont,suma in (("345","0,00"),("371","7.427,38")):
        rand = w.get_by_role("row").filter(has=pagina.get_by_role("cell").filter(has_text=re.compile(r"^"+re.escape(cont)+r"$")))
        expect(rand).to_have_count(1)
        expect(rand.get_by_role("cell").nth(1)).to_have_text(suma)
        expect(rand.get_by_role("cell").nth(2)).to_have_text(suma)


def test_AC452_titlul_borderoului(pagina):
    w=deschide(pagina,"facturi",["#fac-istoric"])
    w.get_by_role("button",name=re.compile("^← luna")).first.click()
    expect(w).to_contain_text("Luna 10/2026")
    b=w.locator('button[data-doc="BA-1"]')
    paginare=w.locator("#fac-mai-multe")
    for _ in range(15):
        b.or_(paginare).first.wait_for()
        if b.is_visible():
            break
        paginare.click()
    b.click()
    expect(w.locator("h2").first).to_contain_text("BA-1")
    expect(w).to_contain_text("100,00")
    assert re.search("Borderou de achiziție.*BA-1",w.locator("h2").first.inner_text(),re.I)


def test_AC575_ciornele_de_casa_nu_sunt_documente_pozate(pagina):
    w=deschide(pagina,"verificari")
    w.get_by_role("button",name="luna →").first.click()
    expect(w).to_contain_text("11/2026")
    expect(w.locator(".pf-frand").first).to_be_visible()
    expect(w).to_contain_text(re.compile(r"[1-9]\d*\s+not(?:ă|e) de casă în ciornă",re.I))
    expect(w).to_contain_text("4423")
    assert not re.search(r"Documente pozate de clienți\s+\d+ note de casă în ciornă",w.inner_text()),w.inner_text()


def test_AC576_documentele_fisei_4111(pagina):
    w=deschide(pagina,"fisacont")
    w.locator("#fc-luna").select_option("10",force=True)
    w.locator('#fc-cont option[value="4111"]').wait_for(state="attached")
    w.locator("#fc-cont").select_option("4111",force=True)
    randuri=w.locator(".fd-tabel tbody tr")
    expect(randuri.first).to_contain_text("2026")
    values=randuri.evaluate_all("rs=>rs.map(r=>Array.from(r.cells,c=>c.innerText))")
    assert len(values)==19,values
    def bani(val):
        return Decimal((re.sub(r"[^0-9,-]","",val) or "0").replace(",","."))
    assert any(re.search(r"F1A(?:\s+nr\.?\s*|\s*)14\b",r[1],re.I) for r in values),values
    assert all(r[1].strip() for r in values),values
    for i,r in enumerate(values[1:],1):
        precedent=bani(values[i-1][6])*(-1 if values[i-1][6].endswith("C") else 1)
        actual=bani(r[6])*(-1 if r[6].endswith("C") else 1)
        assert actual==precedent+bani(r[4])-bani(r[5]),(i,r)
    assert bani(values[-1][6])==Decimal("4468.24") and values[-1][6].endswith("D"),values[-1]


def test_AC802_antet_articole_preluate(pagina):
    w=deschide(pagina,"import",["text=Articole și stoc inițial"],F7)
    expect(w).to_contain_text("Încarcă")
    assert "SRLÎncarcă" not in w.inner_text(),w.inner_text()[:520]


def test_AC417_1_motiv_fara_nota(pagina):
    home(pagina)
    mesaj=pagina.evaluate("""async()=>{const {dupaGenerare}=await import('/static/js/api.js');
        const z=document.createElement('div'),b=document.createElement('button');document.body.append(z,b);
        try {dupaGenerare(z,b,{titlu:'Înregistrat în afara bilanțului',note:[],detalii:[]});
          return [z.innerText,b.title,document.getElementById(b.getAttribute('aria-describedby'))?.innerText].filter(Boolean).join(' ');
        } finally {z.remove();b.remove()}}""")
    assert "Înregistrat în afara bilanțului" in mesaj and "Registru jurnal" not in mesaj, mesaj


@pytest.mark.parametrize("dubla",[True,False],ids=["nota_anterioara","stoc_real"])
def test_AC775_validare_refuzata_explica_rezultatul(pagina,firma_receptie_z2,dubla):
    from e2e_facturi_17_5_K1 import _xml,_valideaza
    import hashlib
    f=firma_receptie_z2
    nr="TEST-Z2-775"
    with db.get_conn(f["schema"]) as cn, cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=true WHERE id=1 RETURNING cui")
        cui="".join(ch for ch in c.fetchone()[0] if ch.isdigit())
        xml=_xml(nr,"2026-10-20",[("Marfă pentru probă",100,21)],"DANTE INTERNATIONAL SA","14399840")
        from xml.etree import ElementTree as ET
        tree=ET.fromstring(xml)
        client=tree.find(".//{*}AccountingCustomerParty")
        client.find(".//{*}CompanyID").text="RO"+cui
        client.find(".//{*}RegistrationName").text=f["nume"]
        xml=ET.tostring(tree,encoding="utf-8")
        c.execute("""INSERT INTO efactura_primite(id_mesaj_anaf,cif_emitent,cif_beneficiar,tip,xml_brut,xml_sha256,status)
                VALUES(%s,'14399840',%s,'MANUAL',%s,%s,'ciorna') RETURNING id""",(nr,cui,xml.decode(),hashlib.sha256(xml).hexdigest()))
        pid=c.fetchone()[0]
        if dubla:
            c.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-10-20','Nota manuală de probă','manual','validata') RETURNING id")
            nota=c.fetchone()[0]
            c.executemany("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,'401',%s)",[(nota,"628",100),(nota,"4426",21)])
        c.execute("SELECT COUNT(*) FROM inregistrari")
        n=c.fetchone()[0]
    w=deschide(pagina,"facturi",["#fac-primite",f'.fac-primita-btn[data-id="{pid}"]'],f["nume"])
    w.locator("#pr-cont").fill("371")
    w.locator("#pr-cont-l0").fill("628" if dubla else "371")
    r=_valideaza(pagina,w,pid)
    ct=r["contare"]
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT COUNT(*) FROM inregistrari")
        dupa=c.fetchone()[0]
    zona_rezultat=w.locator("#pr-zona")
    if dubla:
        motiv_afisat=ct.get("motiv") or ct.get("afirmatie",{}).get("motiv")
        if motiv_afisat:
            expect(zona_rezultat).to_contain_text(motiv_afisat,use_inner_text=True)
    else:
        expect(w.locator("#pr-vezi-nota")).to_be_visible()
    text=w.locator("#pr-zona").inner_text()
    if dubla:
        assert ct["cod"]=="POSIBILA_DUBLARE" and not ct.get("inregistrare_id") and not r["stoc"],r
        motiv=ct.get("motiv") or ct.get("afirmatie",{}).get("motiv")
        assert motiv and dupa==n and text.count(motiv)==1,(n,dupa,text,ct)
        assert not re.search(r"intră în stoc|nota (?:s-a scris|a fost scrisă)",text,re.I) and re.search("verific|leagă|asocia",text,re.I),text
    else:
        assert dupa==n+1 and r["stoc"] and ct["inregistrare_id"],r
        assert "stoc" in text.casefold() and w.locator("#pr-vezi-nota").is_visible(),text
    assert not w.locator("#pr-valideaza").is_visible() or inactiv(w.locator("#pr-valideaza"))


def test_AC784_previzualizare_numai_citire(pagina,browser):
    w=deschide(pagina,"acces")
    with pagina.expect_popup() as deschisa:
        w.locator("#ac-btn-preview").click()
    portal=deschisa.value
    try:
        # Deschiderea reală consumă jetonul în aplicație. În dovezi intră doar gazda.
        portal.wait_for_load_state("domcontentloaded")
        assert urlsplit(portal.url).hostname in ("localhost","127.0.0.1","::1")
        portal.get_by_text("Facturi",exact=True).first.click()
        portal.get_by_text(re.compile("Emite factur",re.I)).first.click()
        camp=portal.locator("#em-nume")
        expect(camp,"Numele clientului trebuie afișat în previzualizarea portalului").to_be_visible()
        assert not camp.is_editable(), "În previzualizarea numai pentru citire, numele clientului este editabil"
    finally:
        portal.close()


def test_AC797_pas_date_firma_cu_lipsuri_pe_lista(patron, firma_e2e):
    from e2e_bloc_a import scoate_forma_si_capitalul
    scoate_forma_si_capitalul(patron,firma_e2e)
    firm(patron.pg,firma_e2e["nume"],"import")
    rand=window(patron.pg).locator('[data-strat="date_firma"]')
    rand.wait_for()
    text=rand.inner_text().lower()
    assert "capital" in text and "juridic" in text and ("emit" in text or "factur" in text), text
    assert "ce lipsește oprește facturile și declarațiile" not in text, text


@pytest.mark.parametrize("are_nota",[False, True], ids=["zero","nota"])
def test_AC816_traseul_urmeaza_titlul(pagina,firma_receptie_z2,are_nota):
    from e2e_lot13_admin2 import _rand_coada
    from datetime import datetime
    home(pagina)
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT id,accounting_firm_id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],))
        uid,cabinet=c.fetchone()
        c.execute("SELECT patru_ochi_activ FROM public.accounting_firms WHERE id=%s",(cabinet,))
        inainte=c.fetchone()[0]
        c.execute("UPDATE public.accounting_firms SET patru_ochi_activ=false WHERE id=%s",(cabinet,))
    retinute=[]
    eliberat=False
    def asteapta(route):
        if eliberat:route.continue_()
        else:retinute.append(route)
    qid=None
    try:
        if are_nota:
            qid=_rand_coada(cabinet,firma_receptie_z2["tenant_id"],"nota","nota","11/2026",uid,datetime(2026,11,30),payload={"nota_id":1})
        pagina.route("**/coada",asteapta)
        pagina.reload(wait_until="domcontentloaded")
        pagina.locator("button.cab-card:has([data-cheie=validat])").click()
        w=window(pagina)
        pagina.wait_for_timeout(200)
        assert retinute,"Cererea cozii trebuie observată înainte de a o elibera"
        eliberat=True
        with pagina.expect_response(lambda r:r.url.endswith("/coada")) as real:
            for ruta in retinute:ruta.continue_()
        assert real.value.ok,real.value.text()
        pagina.wait_for_load_state("networkidle")
        asteptat="De validat" if are_nota else "De depus"
        expect(w.locator("h2").first).to_contain_text(asteptat)
        traseu=w.inner_text().split("✕")[0]
        assert asteptat in traseu and ("De depus" if are_nota else "De validat") not in traseu,traseu
        cauta=w.locator("#val-cauta");cauta.fill("zx-nicio-potrivire-z2")
        expect(w).to_contain_text(re.compile("niciun|0 din|nimic|nicio",re.I),use_inner_text=True)
        assert any(k in w.inner_text().lower() for k in ("niciun","0 din","nimic","nicio"))
    finally:
        pagina.unroute("**/coada",asteapta)
        with db.get_conn() as cn,cn.cursor() as c:
            if qid:c.execute("DELETE FROM public.declaratii_coada WHERE id=%s",(qid,))
            c.execute("UPDATE public.accounting_firms SET patru_ochi_activ=%s WHERE id=%s",(inainte,cabinet))


@pytest.mark.parametrize("ecran", ["mesaj", "factor"])
def test_AC767_1_ajutorul_descrie_actiunea_operatorului(browser, ecran):
    from core import db
    from e2e_receptie_17_5_A5 import utilizator
    from e2e_meniuri_17_5_CAT import alege_din_cautare

    verifica(os.environ)
    db.init_pool()
    email = utilizator(True) if ecran == "mesaj" else os.environ["EMAIL_TEST"]
    with sesiune_izolata(browser, email, 1366, 768) as ctx, ctx.new_page() as pg:
        pg.set_default_timeout(12000)
        scrieri = []
        home(pg)
        if ecran == "mesaj":
            pg.locator("button:has([data-cheie='anunturi'])").click()
            pg.locator("#an-op-msg").click()
            camp = pg.locator("#an-mesaj")
            cerut = re.compile(r"(scri|introdu|redact|complet|compun).{0,80}(mesaj|anunț)|(mesaj|anunț).{0,80}(scri|introdu|redact|complet|compun)", re.I | re.S)
        else:
            alege_din_cautare(pg, {"titlu":"Setări cont"}, "Setări cont", "Cabinet")
            pg.get_by_role("button", name="Autentificare în doi pași", exact=True).last.click()
            camp = pg.locator("#set-factor input[type=password]")
            cerut = re.compile(r"(configur|activ|scan|asoci).{0,90}(factor|autentificator|QR|doi pași)|(factor|autentificator|QR).{0,90}(configur|activ|scan|asoci)", re.I | re.S)
        camp.fill("martor-sintetic-z2")
        def observa(req):
            if req.method in {"POST","PUT","PATCH","DELETE"} and re.search(r"/(admin/anunturi|securitate/factor)(?:[/?]|$)",req.url):
                scrieri.append(req.method)
        pg.on("request", observa)
        pg.locator(TOP+"h2 button[aria-label*=Ajutor]").first.click()
        ajutor = pg.locator(TOP+".aj-continut")
        expect(ajutor).to_be_visible()
        continut = ajutor.inner_text()
        # Ghidul normativ conține și descrierea generală. Criteriul privește prima acțiune.
        pasi = re.split(r"(?im)^pas cu pas\s*$", continut, maxsplit=1)
        if len(pasi) == 2:
            randuri = [rand.strip() for rand in pasi[1].splitlines() if rand.strip()]
            assert randuri, continut
            actiune = randuri[0]
        else:
            actiune = continut.split("\n\n", 1)[0]

        pg.keyboard.press("Escape")
        expect(camp).to_have_value("martor-sintetic-z2")
        assert not scrieri, scrieri
        assert cerut.search(actiune), actiune

from decimal import Decimal
from core import db
from conftest import firma_noua


@pytest.fixture
def firma_receptie_z2():
    from e2e_bloc_b import _asigura_serie
    for f in firma_noua():
        _asigura_serie(f)
        yield f


def test_AC597_supervizor_amortizare_noiembrie(pagina):
    from core import supervizor_cache
    with db.get_conn() as cn,cn.cursor() as cur:
        cur.execute("SELECT id,schema_name FROM public.tenants WHERE nume=%s",("F2 Profit Amortizare SRL",))
        tid,schema=cur.fetchone()
    supervizor_cache.recalculeaza_firma(tid,schema,2026,11)
    home(pagina)
    card=pagina.locator("button.cab-card:has([data-cheie='supervizor'])")
    if not card.is_visible():
        grup=card.locator("xpath=ancestor::*[@id and @hidden][1]")
        if grup.count():
            pagina.locator('button[aria-controls="'+grup.get_attribute("id")+'"]').click()
    card.click()
    bloc=window(pagina).locator(".sv-firma").filter(has_text="F2 Profit Amortizare")
    semnal=bloc.locator(".ds-semnal-cutie").filter(has_text="2813").first
    expect(semnal).to_be_visible(timeout=30000)
    buton=semnal.locator(".ds-semnal-plie")
    if buton.count() and buton.get_attribute("aria-expanded")=="false":
        buton.click()
    t=semnal.inner_text()
    # Soldul registrului în noiembrie e totalul celor 12 luni minus rata din decembrie.
    pana_la_nov=Decimal("4600")-Decimal("200")
    assert str(int(pana_la_nov)) in re.sub(r"[.\s]","",t) and "4600,00" not in re.sub(r"[.\s]","",t),t


def test_AC812_contractul_cere_partener_si_emite_pdf(pagina,firma_receptie_z2,tmp_path):
    from pypdf import PdfReader
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as cur:
        cur.execute("UPDATE firma_profil SET patron_nume=%s WHERE id=1 RETURNING patron_nume",("Administrator Sintetic Z2",))
        assert cur.fetchone()==("Administrator Sintetic Z2",)
        cur.execute("INSERT INTO contracte_sabloane(nume,continut) VALUES('Z2 document','Contract cu {{partener_nume}}') RETURNING id")
        sid=cur.fetchone()[0]
        cur.execute("INSERT INTO clienti(nume,cui,adresa) VALUES(%s,%s,%s) RETURNING id",("Client Contract Z2","14399840","Strada Probe"))
        cid=cur.fetchone()[0]
    w=deschide(pagina,"contracte",firma=f["nume"])
    w.locator(f"button[data-gen='{sid}']").click()
    emite=w.locator("#c-gen"); expect(emite).to_be_visible()
    assert w.locator("#c-client").input_value()=="" and inactiv(emite),w.inner_text()
    assert "Z2 document" in w.inner_text() and re.search(r"alege.{0,30}(partener|client)",w.inner_text(),re.I)
    w.locator("#c-client").select_option(str(cid))
    with pagina.expect_download() as downloaded:emite.click()
    fis=tmp_path/"contract.pdf";downloaded.value.save_as(fis)
    assert "Client Contract Z2" in " ".join(page.extract_text() for page in PdfReader(fis).pages)


@pytest.mark.parametrize("compatibila",[False,True],ids=["conflict","aceeasi-identitate"])
def test_AC581_compensare_intre_identitati(pagina,firma_receptie_z2,compatibila):
    from core import facturi_api
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn:
        for i,(sens,nume) in enumerate([("emisa","ALFA Z2 SRL"),("primita","ALFA Z2 SRL" if compatibila else "BETA Z2 SRL")]):
            facturi_api.creeaza_factura(cn,"CZ-Z2-"+str(i),"2026-11-02",sens,[dict(descriere="Serviciu Z2",um="buc",cantitate=1,pret_unitar=100,cota_tva=21,cont_venit="704")],tert_nume=nume,tert_cui="14399840")
        with cn.cursor() as c:
            c.execute("SELECT id,directie FROM facturi ORDER BY id")
            for fid,directie in c.fetchall():
                c.execute("INSERT INTO inregistrari(data,descriere,sursa,status,factura_id) VALUES('2026-11-02','Contare sintetică','factura','validata',%s) RETURNING id",(fid,))
                nid=c.fetchone()[0]
                cd,cc=("4111","704") if directie=="emisa" else ("628","401")
                c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,%s,100)",(nid,cd,cc))
    w=deschide(pagina,"compensari",["[data-selectie=cz]"],f["nume"])
    lista=w.locator("#cz-partener")
    expect(lista).to_be_attached()
    lista.select_option("14399840",force=True)
    w.locator("#cz-numar").fill("Z2-100")
    buton=w.locator("#cz-genereaza")
    if compatibila:
        expect(w.locator("#cz-tabel")).to_contain_text("121,00")
        assert not inactiv(buton),w.inner_text()
    else:
        text=w.locator("#zona-cz").inner_text()
        assert re.search(r"identit|denumiri|clarific",text,re.I) and (not buton.count() or inactiv(buton)),text
        assert "ALFA Z2" in text and "BETA Z2" in text


def test_AC815_bonul_identifica_factura_activa(pagina,firma_receptie_z2):
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as cur:
        def factura(n,original=None):
            cur.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,directie,status,tert_nume,tert_cui,
            bon_fiscal_nr,bon_fiscal_data,storno_din_id) VALUES(%s,'2026-10-22',%s,0,'emisa','emisa',
            'Client Z2','14399840','0002','2026-10-22',%s) RETURNING id""",(n,-10 if original else 10,original))
            return cur.fetchone()[0]
        factura("Z2-ACTIVA"); original=factura("Z2-ORIGINAL");factura("Z2-STORNO",original)
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"])
    bon=w.locator("#em-bon-nr")
    if not bon.is_visible():
        w.get_by_role("tab",name=re.compile("clasific|TVA",re.I)).click()
    bon.fill("0002")
    with pagina.expect_response(lambda r:"bon_nr=0002" in r.url) as cerere:
        w.locator("#em-bon-data").fill("2026-10-22")
        w.locator("#em-bon-data").blur()
    assert cerere.value.ok
    alerta=w.locator("[data-bon-dublura]");expect(alerta).to_be_visible()
    assert "Z2-ACTIVA" in alerta.inner_text() and "Z2-STORNO" not in alerta.inner_text() and "Z2-ORIGINAL" not in alerta.inner_text(),alerta.inner_text()


def test_AC447_D710_cere_dovada_D100_pe_ecran(pagina):
    w=deschide(pagina,"declaratii");w.locator("#dec-tip").wait_for();alege_tipul(pagina,"d710",zona=TOP)
    alege_perioada(pagina,2026,luna=9,trim=3,zona=TOP);w.locator("#dec-continua").click()
    cod=w.locator("#d710-cod");cod.wait_for()
    cod.select_option("121"); w.locator("#d710-i").fill("100"); w.locator("#d710-c").fill("150")
    w.locator("#d710-cota").fill("1");w.locator("#d710-add").click()
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/declaratii/d710" in r.url) as gen:
        w.locator("button#d710-regen:visible").first.click()
    assert gen.value.status==422,("T3 2026, fără D100 depusă, 100 → 150",gen.value.status)
    expect(w).to_contain_text(re.compile("D100.*depus|depus.*D100",re.I))
    assert not w.get_by_role("button",name=re.compile("Trimite în coadă")).is_visible()


def test_AC779_linia_contata_arata_corectura_din_jurnal(pagina,firma_receptie_z2):
    from psycopg2.extras import Json
    from core import reconciliere_api
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as cur:
        cur.execute("""INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-11-05','Z2 nota istorică','banca','validata') RETURNING id""")
        nota=cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'628','5121',100)",(nota,))
        aloc=dict(inregistrari_ids=[nota],nota_contata=dict(debit="628",credit="5121",suma="100"))
        cur.execute("""INSERT INTO extras_linii(data,descriere,suma,tip,status,alocari,fisier_sursa)
            VALUES('2026-11-05','Z2 plata istorică',100,'plata','contat',%s,'Z2.csv') RETURNING id""",(Json(aloc),));lid=cur.fetchone()[0]
        cur.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=cur.fetchone()[0]
        reconciliere_api.corecteaza(cn,f["schema"],f["tenant_id"],lid,uid,cont="6588",partener={"nume":"Partener Z2"})
        cur.execute("SELECT alocari FROM extras_linii WHERE id=%s",(lid,));al=cur.fetchone()[0]
        assert al["corecturi"]
        al["nota_contata"]=aloc["nota_contata"]
        cur.execute("UPDATE extras_linii SET alocari=%s WHERE id=%s",(Json(al),lid))
    w=deschide(pagina,"banca",firma=f["nume"])
    linie=w.locator(f"tbody[data-linie-id='{lid}']")
    linie.locator(".tn-deschide").click()
    text=linie.inner_text()
    assert re.search(r"Nota contată:\s*6588\s*=\s*5121",text,re.I),text


def test_AC789_starea_la_revenirea_din_Date_firma(pagina,firma_receptie_z2):
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn, cn.cursor() as cur:
        cur.execute("UPDATE firma_profil SET forma_juridica='SRL',capital_subscris=NULL,capital_varsat=NULL WHERE id=1")
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"])
    act=w.get_by_role("button",name=re.compile("Deschide Date firmă",re.I)).first
    expect(act).to_be_visible()
    expect(w).to_contain_text(re.compile("lipsește.*capital",re.I))
    t=w.inner_text()
    assert "capitalul social" in t, t
    act.click();expect(w.locator("#df-salveaza")).to_be_attached()
    w.locator("#df-capital_subscris").fill("200")
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/firma-profil/date" in r.url) as salvata:
        w.locator("#df-salveaza").click()
    assert salvata.value.ok,salvata.value.text()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT capital_subscris FROM firma_profil WHERE id=1");assert c.fetchone()[0]==200
    w.locator(".nav-inapoi").click()
    expect(w.locator("#em-emite")).to_be_visible()
    expect(w).to_contain_text(re.compile("completeaz|lipse",re.I),use_inner_text=True)
    assert inactiv(w.locator("#em-emite")) and re.search("completeaz|lipse",w.inner_text(),re.I),w.inner_text()


def test_AC792_actiunea_notei_de_reevaluare_pe_ecran(patron,firma_receptie_z2):
    from e2e_receptie_17_5_K59 import datorie,deschide as deschide_k59,la_luna_ceruta
    from conftest import arata_blocajele_inchiderii
    f=firma_receptie_z2
    _,nota=datorie(f["schema"],validata=False)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE inregistrari SET document_ref='REEV-Z2-30.11' WHERE id=%s",(nota,))
    pg=deschide_k59(patron,f["nume"],"#fa-inchidere")
    la_luna_ceruta(patron,"#il-prev",2026,11)
    zona=arata_blocajele_inchiderii(pg)
    diferenta=(Decimal("5.3442")-Decimal("5.3434"))*1000
    with db.get_conn(f["schema"]) as cn,cn.cursor() as cur:
        cur.execute("SELECT suma FROM inregistrari_linii WHERE inregistrare_id=%s AND cont_debit='401' AND cont_credit='765'",(nota,))
        assert cur.fetchall()==[(diferenta,)]
    b=window(pg).get_by_role("button",name=re.compile("valid.*not|not.*valid|deschide nota",re.I))
    expect(b.first).to_be_visible()
    assert b.count() and b.first.is_visible(),zona.inner_text()
    b.first.click()
    with pg.expect_response(lambda r:r.url.endswith(f"/jurnal/{nota}/valideaza")) as rezultat:
        pg.locator("#ca-ok").click()
    assert rezultat.value.ok,rezultat.value.text()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT i.status,l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id WHERE i.id=%s",(nota,))
        assert c.fetchall()==[("validata",diferenta)]

def test_AC789_AC826_mesajul_detaliat_al_capitalului(pagina,firma_receptie_z2):
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET forma_juridica='SRL',capital_subscris=NULL,capital_varsat=NULL WHERE id=1")
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"])
    w.locator('#em-pregatire-card button[data-card="lipsuri"]').click()
    det=w.locator(".ca-mesaj")
    expect(det).to_contain_text("capitalul social")
    text=det.inner_text()
    assert "fără ea" not in text and "74" in text,text

def test_AC825_oracolul_livrat_in_K59(contabil_nativ):
    from e2e_receptie_17_5_K59 import test_AC432_d318_moneda_statului_la_zero
    abatere=None
    try:
        test_AC432_d318_moneda_statului_la_zero(contabil_nativ)
    except AssertionError as eroare:
        abatere=str(eroare)
    assert abatere is None, "Martorul K59 contrazice alegerea explicită în D318: "+str(abatere)


@pytest.mark.parametrize("tip,firma,calitate", [("d104",F1,"asociat"),("d208","F4 PFA Sistem Real","notar")])
@pytest.mark.parametrize("rasp",["lipsa","nu","da"])
def test_AC446_calitatea_in_ambele_declaratii(pagina,tip,firma,calitate,rasp):
    w=deschide(pagina,"declaratii",firma=firma)
    w.locator("#dec-tip").wait_for(state="attached")
    alege_tipul(pagina,tip,zona=TOP);alege_perioada(pagina,2026,zona=TOP)
    w.locator("#dec-sp-intrebare").wait_for()
    but=w.locator("#dec-continua")
    if rasp!="lipsa":
        w.locator('#dec-sp-intrebare [data-valoare="'+("true" if rasp=="da" else "false")+'"]').click()
    if rasp=="da":
        assert not inactiv(but)
        but.click()
        expect(w.locator("#"+tip+"-regen")).to_be_visible()
    else:
        assert inactiv(but) and not w.locator("#"+tip+"-regen").is_visible()
        assert re.search(calitate,w.inner_text(),re.I)


@pytest.mark.parametrize("cod",["EUR","USD"])
def test_AC432_totalul_se_schimba_numai_dupa_moneda_explicit_aleasa(pagina,cod):
    w=declaratie(pagina,"d318",2025);w.locator("#dec-continua").click()
    w.locator("#d318-tara").select_option("DE",force=True)
    total=w.locator("p").filter(has_text="Total TVA deductibil cerut").last
    expect(total).to_contain_text("alege moneda")
    assert "alege moneda" in total.inner_text() and not w.locator("#d318-cur").input_value()
    w.locator("#d318-cur").select_option(cod,force=True)
    expect(total).to_contain_text(re.compile(r"0,00\s+"+cod+r"\b"),use_inner_text=True)
    assert re.search(r"0,00\s+"+cod+r"\b",total.inner_text()),total.inner_text()


def test_AC432_preia_numai_facturile_din_stat_si_perioada_la_cerere(pagina,firma_receptie_z2):
    f=firma_receptie_z2
    from core import db
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=true,caen='6202' WHERE id=1")
        for tara,nr,zi,baza in [("DE","M-318","2025-11-18",1000),("DE","M-ANT","2025-07-14",2000),("FR","M-FR","2025-11-17",3000)]:
            c.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,moneda,directie,status,tert_nume,tert_cui,tert_tara)
                VALUES(%s,%s,%s,%s,'EUR','primita','importata',%s,%s,%s)""",(nr,zi,baza*119/100,baza*19/100,"Furnizor "+nr,tara+"136695976",tara))
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for(state="attached")
    alege_tipul(pagina,"d318",zona=TOP);alege_perioada(pagina,2025,zona=TOP)
    w.locator("#dec-continua").click();w.locator("#d318-tara").select_option("DE",force=True)
    if w.locator("#d318-annual").is_checked():w.locator("#d318-annual").uncheck()
    w.locator("#d318-li").fill("10");w.locator("#d318-ls").fill("12")
    w.locator("#d318-cur").select_option("EUR",force=True)
    assert w.locator(".dec-man-rand").filter(has_text="M-318").count()==0
    preia=w.get_by_role("button",name=re.compile("prei|prelu|import.*factur",re.I))
    expect(preia,"Lipsește acțiunea de preluare la cerere în D318").to_have_count(1)
    assert preia.count()==1,"Lipsește acțiunea de preluare la cerere în D318"
    preia.click()
    rand=w.get_by_role("row").filter(has_text="M-318")
    expect(rand).to_have_count(1)
    assert not w.get_by_text("M-ANT",exact=False).count() and not w.get_by_text("M-FR",exact=False).count()
    assert re.search(r"190(?:[.,]00)?",rand.inner_text())
    rand.get_by_role("checkbox").check()
    rand.get_by_role("spinbutton",name=re.compile("deductibil",re.I)).fill("150")
    w.get_by_role("button",name=re.compile("confirm|aplică|adaugă selec",re.I)).last.click()
    total=w.locator("p").filter(has_text="Total TVA deductibil cerut").last
    expect(total).to_contain_text(re.compile(r"150,00\s+EUR"))
    assert w.locator("#d318-add").is_visible()
    w.locator("#d318-fel").select_option("achizitie",force=True)
    for k,v in [("fnr","M-MANUAL"),("fdata","18.11.2025"),("fbaza","100"),("ftva","19"),("fded","19"),("ffz","Furnizor manual"),("ffzstr","Strada Probe 1")]:
        w.locator("#d318-"+k).fill(v)
    w.locator("#d318-add").click()
    expect(w).to_contain_text("M-MANUAL")
    expect(total).to_contain_text(re.compile(r"169,00\s+EUR"))
    preia.click()
    expect(w.locator(".dec-man-rand").filter(has_text="M-318")).to_have_count(1)
    assert w.locator(".dec-man-rand").filter(has_text="M-318").count()==1


def test_AC777_toate_destinatiile_si_confirmarea_facturii_valide(pagina,firma_receptie_z2):
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],firma_receptie_z2["nume"])
    b=w.locator("#pm-valideaza")
    if not inactiv(b):b.click()
    assert not pagina.locator("#ca-ok").is_visible()
    explicatii=w.locator("#pm-dest-ajutor")
    explicatie=explicatii.inner_text().lower()
    for motiv in ("taxabil","scutit","50%","pro"):
        assert motiv in explicatie,(motiv,explicatie)
    assert not ("destinația tva:" in w.inner_text().lower() and "destinația tva a fiecărei linii:" in w.inner_text().lower())
    for k,v in [("cui","14399840"),("furnizor","DANTE INTERNATIONAL SA"),("numar","Z2-777"),("data","2026-11-18")]:
        w.locator("#pm-"+k).fill(v)
    w.locator("#pm-data").dispatch_event("change")
    w.locator("#pm-l1-cota option[value='21']").wait_for(state="attached")
    for k,v in [("descriere","Servicii"),("cantitate","2"),("um","buc"),("pret","50")]:
        w.locator("#pm-l1-"+k).fill(v)
    w.locator("#pm-l1-cota").select_option("21",force=True);w.locator("#pr-cont").fill("628")
    expect(w.locator("#pm-total")).to_contain_text("121,00")
    assert "121,00" in w.locator("#pm-total").inner_text() and not inactiv(b)
    b.click();expect(pagina.locator("#ca-ok")).to_be_visible()
    assert pagina.locator("#ca-ok:visible").count()==1

def test_AC576_nota_fara_document_nu_inventeaza_numarul_din_explicatie(pagina,firma_receptie_z2):
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-10-12','Analiză 9999 fără piesă','manual','validata') RETURNING id")
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'4111','704',100)",(c.fetchone()[0],))
    w=deschide(pagina,"fisacont",firma=f["nume"])
    w.locator("#fc-luna").select_option("10",force=True)
    w.locator('#fc-cont option[value="4111"]').wait_for(state="attached")
    w.locator("#fc-cont").select_option("4111",force=True)
    r=w.get_by_role("row").filter(has_text="Analiză 9999 fără piesă")
    expect(r).to_be_visible()
    doc=r.get_by_role("cell").nth(1).inner_text()
    assert re.search(r"fără document|document (?:lipsă|nespecificat)",doc,re.I) and "9999" not in doc,doc

@pytest.mark.parametrize("dim", [(603,590),(1366,768)])
@pytest.mark.parametrize("drum", ["analitic117","firma","destinatie","articole","selector"])
def test_AC802_controale_reale_la_doua_dimensiuni(patron,firma_receptie_z2,dim,drum,request):
    from core.test_import_saga import _cp1250
    from e2e_import_saga import _incarca, _pas
    from e2e_lot14_2 import BALANTA_117
    from e2e_bloc_a import pregateste_firma, articol_in_stoc
    f=firma_receptie_z2
    pg=request.getfixturevalue("contabil_nativ").pg if drum=="destinatie" else patron.pg
    pg.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w=window(pg)
    if drum=="analitic117":
        _pas(patron,f,"Solduri ini")
        _incarca(patron,"balanta117.csv",_cp1250(BALANTA_117),"#mig-salveaza-sold")
        sel=w.locator("#mig-analitic-117");sel.wait_for(state="attached")
        control=w.locator("#mig-analitic-117 + .ds-lista")
        if control.count():
            control.get_by_role("button").first.click()
            opt=control.get_by_text(re.compile("1171")).last
            expect(opt).to_be_visible()
            captura_AC802(pg,dim,drum)
            assert opt.evaluate("e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}"),"Opțiunea 1171 este acoperită de bară"
            opt.click()
        else:
            captura_AC802(pg,dim,drum)
            assert sel.is_visible() and sel.evaluate("e=>{const r=e.getBoundingClientRect();return e===document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)}")
            sel.select_option("1171")
        assert sel.input_value()=="1171"
    elif drum=="firma":
        firm(pg,f["nume"])
        w.locator("button[data-schimba-firma]").first.click()
        w.locator("#af-ramai").click()
        captura_AC802(pg,dim,drum)
        sub=pg.locator(".subbara").filter(has_text=f["nume"])
        expect(w.locator("#fa-facturi")).to_be_visible()
        expect(sub).to_be_visible()
        assert w.locator("#fa-facturi").is_visible() and sub.is_visible(),"Rămâi pe firma în lucru trebuie să revină în fișa aceleiași firme"
        clickabil=sub.get_by_role("button").or_(sub.get_by_role("link"))
        expect(clickabil).to_have_count(1)
        expect(clickabil).to_be_visible()
        assert clickabil.count()==1 and clickabil.first.is_visible(),"Firma din subbară trebuie să poată fi redeschisă"
        atins=clickabil.evaluate("""el => {
            const r=el.getBoundingClientRect();
            const top=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
            return top===el || el.contains(top);
        }""")
        assert atins, "Numele firmei din «În lucru» este acoperit de fundal în mod de lucru"
        clickabil.click()
        expect(w.locator("h2").first).to_contain_text(f["nume"])
    elif drum=="destinatie":
        w=deschide(pg,"facturi",["#fac-primite","#fp-manual"],F1)
        w.locator("#pm-data").fill("2026-11-18");w.locator("#pm-data").dispatch_event("change")
        cota=w.locator("#pm-l1-cota")
        cota.locator("option[value='21']").wait_for(state="attached")
        cota.select_option("21",force=True)
        camp=w.locator("#pm-l1-descriere")
        camp.fill("Combustibil")
        camp.scroll_into_view_if_needed()
        y=camp.bounding_box()["y"]
        dest=w.locator("select").filter(has=pg.locator("option[value='vehicul_50']")).first
        dest.select_option("vehicul_50",force=True)
        captura_AC802(pg,dim,drum)
        assert cota.input_value()=="21", "Deducere 50% a golit cota de TVA de 21%"
        assert abs(camp.bounding_box()["y"]-y)<=2,(dim,y,camp.bounding_box())
    elif drum=="articole":
        w=deschide(pg,"import",["text=Articole și stoc inițial"],f["nume"])
        expect(w).to_contain_text("Încarcă")
        text=w.inner_text()
        captura_AC802(pg,dim,drum)
        assert re.search(r"cot[aă]\s+(?:de\s+)?TVA",text,re.I),"Cota TVA lipsește din câmpurile de import"
        assert not re.search(re.escape(f["nume"])+r"Încarc",text),text
    else:
        pregateste_firma(patron,f)
        articol_in_stoc(patron,f,cantitate=100)
        forme=[]
        for i in range(2):
            w=deschide(pg,"facturi",["#fac-emite"],f["nume"])
            sel=w.locator("#em-l0-articol")
            opt=sel.locator("option").filter(has_text="stoc validat 100")
            opt.wait_for(state="attached")
            forme.append(sel.evaluate("""e=>{const v=e.nextElementSibling;return [e.getBoundingClientRect().width, v?.className,
                (v?.querySelector('button')||e).getBoundingClientRect().width, Array.from(e.options,o=>o.text)]}"""))
            captura_AC802(pg,dim,drum+str(i+1))
        assert forme[0]==forme[1],forme


@pytest.mark.parametrize("moment", ["dupa_validare","dupa_generare"])
def test_AC792_blocajul_curent_si_nota_scrisa(patron,firma_receptie_z2,moment):
    from e2e_receptie_17_5_K59 import datorie,deschide as deschide_k59,la_luna_ceruta
    from conftest import arata_blocajele_inchiderii
    s=firma_receptie_z2["schema"]
    fid,_=datorie(s,reevaluata=False)
    with db.get_conn(s) as cn,cn.cursor() as c:
        c.execute("INSERT INTO inregistrari(data,descriere,sursa,status,document_ref) VALUES('2026-11-18','Cheltuială Z2 de validat','manual','ciorna','DOC-Z2-792') RETURNING id")
        nid=c.fetchone()[0]
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'628','401',100)",(nid,))
    pg=deschide_k59(patron,firma_receptie_z2["nume"],"#fa-inchidere")
    la_luna_ceruta(patron,"#il-prev",2026,11)
    w=window(pg)
    zona=arata_blocajele_inchiderii(pg)
    w.locator(f".il-valideaza-nota[data-nota='{nid}']").click()
    with pg.expect_response(lambda r:r.url.endswith(f"/jurnal/{nid}/valideaza")) as valid:
        pg.locator("#ca-ok").click()
    assert valid.value.ok,valid.value.text()
    pg.wait_for_load_state("networkidle")
    zona=arata_blocajele_inchiderii(pg)
    reev=w.locator("#il-reevaluare");reev.wait_for(state="visible")
    if moment=="dupa_validare":
        expect(w.locator(".fereastra-jos:visible")).to_contain_text([re.compile("reevalu",re.I)],use_inner_text=True)
        mesaj=" ".join(w.locator(".fereastra-jos:visible").all_inner_texts())
        assert inactiv(w.locator("#il-lock")) and re.search("reevalu",mesaj,re.I),mesaj
        actiuni=[x.inner_text() for x in w.locator("button.buton-primar:visible,button.fj-principal:visible").all() if not inactiv(x)]
        assert len(actiuni)==1 and "Reevaluare" in actiuni[0],actiuni
    else:
        reev.click()
        diff=(Decimal("5.3442")-Decimal("5.3434"))*1000
        with pg.expect_response(lambda r:"/reevaluare-valuta/nota" in r.url and r.request.method=="POST") as nota:
            w.locator("#rv-genereaza").click()
        assert nota.value.ok,nota.value.text()
        mesaj=w.locator("#rv-mesaj")
        expect(mesaj).to_contain_text("0,80")
        assert re.search(r"401\s*=\s*765",mesaj.inner_text()),mesaj.inner_text()
        acces=mesaj.get_by_role("link").or_(mesaj.get_by_role("button")).filter(has_text=re.compile("not|jurnal",re.I))
        expect(acces.first,"Confirmarea nu oferă acces la nota scrisă").to_be_visible()
        assert acces.count() and acces.first.is_visible(),"Confirmarea nu oferă acces la nota scrisă"
        acces.first.click()
        expect(w).to_contain_text("0,80")
        with db.get_conn(s) as cn,cn.cursor() as c:
            iid=nota.value.json()["inregistrare_id"]
            c.execute("""SELECT r.partener,r.moneda,r.sold_valuta,r.diferenta,l.suma
                         FROM reevaluari_valuta r JOIN inregistrari_linii l USING (inregistrare_id)
                         WHERE r.inregistrare_id=%s AND r.data=%s AND r.cont='401'
                           AND l.cont_debit='401' AND l.cont_credit='765'""",(iid,"2026-11-30"))
            assert c.fetchall()==[("DE123456788","EUR",Decimal(1000),-diff,diff)], "Nota deschisă trebuie să reevalueze exact datoria în EUR a partenerului"



@pytest.mark.parametrize("moment", ["renunta","confirma","actiuni"])
def test_AC779_corectie_din_banca_si_repetare(pagina,firma_receptie_z2,moment):
    from psycopg2.extras import Json
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-11-05','Extras Z2','banca','validata') RETURNING id")
        nid=c.fetchone()[0]
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'628','5121',100)",(nid,))
        aloc=dict(inregistrari_ids=[nid],nota_contata=dict(debit="628",credit="5121",suma="100"))
        c.execute("""INSERT INTO extras_linii(data,descriere,suma,tip,status,alocari,fisier_sursa)
            VALUES('2026-11-05','Z2 test corecție',100,'plata','contat',%s,'Z2.csv') RETURNING id""",(Json(aloc),));lid=c.fetchone()[0]
    def martor():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT count(*) FROM inregistrari");n=c.fetchone()[0]
            c.execute("SELECT alocari FROM extras_linii WHERE id=%s",(lid,));return n,c.fetchone()[0]
    initial=martor()
    w=deschide(pagina,"banca",firma=f["nume"])
    r=w.locator(f"tbody[data-linie-id='{lid}']")
    r.locator(".tn-deschide").click()
    text=r.inner_text()
    assert re.search(r"Nota contată:\s*628\s*=\s*5121",text),text
    if moment=="actiuni":
        for et in ["Contează","Alege facturile"]:
            b=r.get_by_role("button",name=et,exact=True)
            assert b.count()==1 and inactiv(b) and (b.get_attribute("title") or b.get_attribute("aria-describedby")), (et,text)
        assert martor()==initial
        return
    r.locator(".bk-cc").fill("6588")
    if moment=="renunta":
        r.locator(".tn-deschide").click()
        assert martor()==initial
        return
    act=r.locator("[data-corecteaza]")
    with pagina.expect_response(lambda resp:resp.url.endswith(f"/{lid}/corecteaza") and resp.request.method=="POST") as rasp:
        act.click()
    assert rasp.value.ok,rasp.value.text()
    dupa=martor()
    assert dupa[1]["nota_contata"]["debit"]=="6588" and len(dupa[1]["corecturi"])==1
    expect(w.locator("#bk-mesaj")).to_contain_text(re.compile("corect|storn",re.I))
    if not r.locator(".bk-cc").is_visible():r.locator(".tn-deschide").click()
    expect(r).to_contain_text(re.compile("6588\\s*=\\s*5121"))
    act=r.locator("[data-corecteaza]")
    if not inactiv(act):
        with pagina.expect_response(lambda resp:resp.url.endswith(f"/{lid}/corecteaza")):
            act.click()
    assert martor()==dupa


@pytest.mark.parametrize("dim",[(603,590),(1366,768)])
@pytest.mark.parametrize("ce", ["formular_stoc","email"])
def test_AC802_dupa_emitere(patron,firma_receptie_z2,dim,ce):
    from e2e_bloc_b import _client
    from e2e_bloc_a import pregateste_firma,articol_in_stoc
    f=firma_receptie_z2
    pregateste_firma(patron,f)
    aid=articol_in_stoc(patron,f,cantitate=100,pret=12)
    pg=patron.pg;pg.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w=deschide(pg,"facturi",["#fac-emite"],f["nume"])
    _client(pg)
    w.locator("#em-l0-articol option").filter(has_text="stoc validat 100").wait_for(state="attached")
    w.locator("#em-l0-articol").select_option(str(aid),force=True)
    w.locator("#em-l0-cantitate").fill("2")
    w.locator("#em-l0-pret_unitar").fill("20")
    w.locator("#em-l0-cota").select_option("21",force=True)
    w.locator("#em-emite").click()
    pleaca=w.locator("#em-poarta-da");pleaca.wait_for(state="visible")
    with pg.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/facturi/emite")) as rasp:
        pleaca.click()
    assert rasp.value.ok,rasp.value.text()
    if ce=="formular_stoc":
        urm=w.get_by_role("button",name=re.compile("factură nouă|următoarea factură",re.I))
        pg.wait_for_function("""() => {
            const w=document.querySelector('.fereastra-overlay:not(.fundal)');
            if (!w) return false;
            const cui=w.querySelector('#em-cui'), linie=w.querySelector('#em-l0-descriere');
            return (cui && linie && !cui.value && !linie.value) ||
                   w.querySelector('#em-rezultat.em-emisa') ||
                   Array.from(w.querySelectorAll('button')).some(b =>
                       b.getClientRects().length && /factură nouă|următoarea factură/i.test(b.innerText));
        }""")
        if urm.count() and urm.is_visible():urm.click()
        captura_AC802(pg,dim,ce)
        assert not w.locator("#em-cui").input_value() and not w.locator("#em-l0-descriere").input_value(),"Formularul păstrează clientul sau articolul facturii emise"
        opt=w.locator("#em-l0-articol option").filter(has_text="stoc")
        text=" ".join(opt.all_text_contents())
        assert re.search("98 buc|cu ciornele 98",text) and "cu ciornele 100" not in text,text
    else:
        fid=rasp.value.json()["factura_id"]
        w=deschide(pg,"facturi",["#fac-istoric"],f["nume"])
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT numar,storno_din_id FROM facturi WHERE id=%s",(fid,))
            numar,stornata=c.fetchone()
        assert stornata is None
        w.locator(f".fac-frand-btn[data-id='{fid}']").click()
        mail=w.get_by_role("button",name=re.compile("trimite pe e-?mail",re.I))
        expect(mail.first).to_be_visible()
        captura_AC802(pg,dim,ce)
        assert mail.count() == 1 and mail.first.evaluate("e => e.id === 'fd-email' && !!e.closest('.fereastra-jos') && e.matches('[data-actiune-principala],.fj-principal')"), "C164: emailul trebuie să fie acțiunea principală unică în bara de jos pentru factura emisă "+str(numar)


def captura_AC802(pg,dim,scena):
    """Documente sintetice ale firmei de unică folosință."""
    from pathlib import Path
    dest=os.environ.get("DOVEZI_ECRAN_Z2")
    if dest:
        path=Path(dest);path.mkdir(parents=True,exist_ok=True)
        pg.screenshot(path=str(path/f"AC802_{scena}_{dim[0]}x{dim[1]}.png"),timeout=5000)


def test_AC575_ciornele_de_stoc_si_casa_in_doua_luni(pagina):
    from core import db, repo_main
    w = deschide(pagina, "verificari")
    w.locator("#vf-prev").wait_for()
    with db.get_conn() as cn, cn.cursor() as c:
        c.execute("SELECT schema_name FROM public.tenants WHERE nume=%s", (F1,))
        schema = c.fetchone()[0]
        casa = repo_main.select_casa_operatiuni(c, schema)[0]
    citiri = {}
    for luna in (11, 10):
        with pagina.expect_response(lambda r: "/verificare-stocuri" in r.url) as stoc:
            w.locator("#vf-next" if luna == 11 else "#vf-prev").click()
        expect(w.locator("#vf-rezumat")).to_contain_text(f"{luna}/2026")
        valoare = Decimal(str(stoc.value.json()["ciorne"]))
        assert valoare > 0 and casa > 0
        text_stoc = w.locator("#vf-ciorne-stoc")
        expect(text_stoc).to_contain_text(f"{valoare:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."))
        titlu = text_stoc.locator("xpath=../..").inner_text()
        assert "stoc" in titlu.lower() and "casă" not in titlu and "pozate" not in titlu
        rand = w.locator(".pf-frand").filter(has_text=re.compile(rf"\b{casa} not(?:e|ă) de casă în ciornă", re.I))
        expect(rand).to_have_count(1)
        citiri[luna] = (rand.inner_text(), w.locator(".pf-frand").filter(has_text="4423").first.inner_text())
    assert all("4423" in tva for _, tva in citiri.values()) and citiri[10][1] != citiri[11][1], citiri
    assert all("pozate" not in numerar.casefold() for numerar, _ in citiri.values()), citiri


@pytest.mark.parametrize("previzualizare", [True, False], ids=["numai_citire", "drept_emitere"])
def test_AC784_lipire_si_tastatura_fara_scrieri(pagina, browser, previzualizare):
    from contextlib import ExitStack
    from urllib.parse import urljoin
    with ExitStack() as st:
        if previzualizare:
            w=deschide(pagina,"acces")
            with pagina.expect_popup() as pop:
                w.locator("#ac-btn-preview").click()
            pg=pop.value
            pg.get_by_text("Facturi",exact=True).first.click()
            pg.get_by_text(re.compile("Emite factur",re.I)).first.click()
            field=pg.locator("#em-nume")
        else:
            pg=pagina
            field=deschide(pg,"facturi",["#fac-emite"]).locator("#em-nume")
        field.wait_for()
        original=field.input_value()
        scrieri=[]
        pg.on("request", lambda r: scrieri.append((r.method,r.url)) if r.method in {"POST","PUT","PATCH","DELETE"} and "/tenants/" in r.url else None)
        pg.context.grant_permissions(["clipboard-read","clipboard-write"],origin=pg.url.split("/",3)[0]+"//"+pg.url.split("/")[2])
        field.click(force=True)
        pg.keyboard.press("End")
        pg.keyboard.type("TastaZ2")
        tastat=field.input_value()
        pg.evaluate("navigator.clipboard.writeText('LipireZ2')")
        pg.keyboard.press("Control+v")
        pg.wait_for_load_state("networkidle")
        lipit=field.input_value()
        assert not scrieri, scrieri
        assert (tastat, lipit) == ((original, original) if previzualizare else (original+"TastaZ2",original+"TastaZ2LipireZ2")), (original,tastat,lipit)


def test_AC797_corectarea_capitalului_stinge_numai_lipsa_lui(patron, firma_e2e):
    from e2e_bloc_a import scoate_forma_si_capitalul
    from e2e_lot13_migr import _balanta_api
    from core import db
    f=firma_e2e
    _balanta_api(patron,f,(("5121",200,0),("1012",0,200)))
    scoate_forma_si_capitalul(patron,f)
    pg=patron.pg
    w=deschide(pg,"import",firma=f["nume"])
    rand=w.locator('[data-strat="date_firma"]')
    initial=rand.inner_text().casefold()
    # Contabilul salvează un capital diferit. Forma juridică rămâne lipsă în profil.
    rand.click()
    w.locator("#df-forma_juridica").select_option("",force=True)
    w.locator('button[data-fila="bilant"]').click()
    w.locator("#df-capital_subscris").fill("350")
    with pg.expect_response(lambda r:r.request.method=="POST" and "/firma-profil/date" in r.url) as salvat:
        w.locator("#df-salveaza").click()
    assert salvat.value.ok,salvat.value.text()
    w=deschide(pg,"import",firma=f["nume"])
    dupa=w.locator('[data-strat="date_firma"]').inner_text().casefold()
    w.locator('[data-strat="date_firma"]').click()
    w.locator('button[data-fila="bilant"]').click()
    propus=w.locator("#df-capital-propus")
    expect(propus).to_contain_text("200,00")
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT capital_subscris,forma_juridica FROM firma_profil WHERE id=1")
        assert c.fetchone() in ((350,None),(350,""))
    expect(propus).to_contain_text("350,00")
    assert "capital" in initial and "juridic" in initial and "capital" not in dupa and "juridic" in dupa,(initial,dupa)


@pytest.mark.parametrize("moment", ["primire","restituire","cu_nota"])
def test_AC417_1_comodat_si_navigarea_la_nota_reala(pagina,firma_receptie_z2,moment):
    from e2e_bloc_b import _firma_gata
    f=firma_receptie_z2;_firma_gata(f)
    w=deschide(pagina,"operatiuni",firma=f["nume"])
    op=w.locator('button[data-op="chirie"]')
    op.wait_for(state="attached")
    if not op.is_visible():
        grup=op.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    op.click()
    w.locator("#op-fel").select_option("chirie_platita" if moment=="cu_nota" else "comodat",force=True)
    w.locator("#op-data").fill("2026-10-19")
    if moment=="cu_nota":
        w.locator("#op-chirie").fill("1500")
        w.locator("#op-cota").select_option("21",force=True)
        w.locator("#op-proprietar").select_option("pj",force=True)
        w.locator("#op-furnizor_cui").fill("14399840")
        w.locator("#op-furnizor_nume").fill("DANTE INTERNATIONAL SA")
    else:
        if moment=="restituire":
            from core import leasing as _ls, mf_note as _mfn, extrabilant as extrabilant_api
            with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
                extrabilant_api.scrie(c,f["schema"],"2026-10-10","8038","D",1500,"Bun primit",document="CONTRACT-1500")
        w.locator("#op-descriere").fill("CONTRACT-1500")
        w.locator("#op-valoare").fill("1500")
        w.locator("#op-moment").select_option(moment,force=True)
    with pagina.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/nota-chirie")) as real:
        w.locator("#op-trimite").click()
    assert real.value.ok,real.value.text()
    r=real.value.json();rez=w.locator("#op-mesaj")
    if moment=="cu_nota":
        ids=r["inregistrari"]; assert len(ids)==1
        buton=w.locator("#op-deschide-nota");expect(buton).to_be_visible()
        buton.click()
        expect(w).to_contain_text(re.compile("registru jurnal|detaliu notă|notă contabilă",re.I))
        expect(w.locator(f'tbody[data-nota-id="{ids[0]}"]')).to_be_visible()
    else:
        assert r["inregistrari"]==[] and "8038" in str(r["extrabilant"]),r
        expect(rez).to_contain_text("8038")
        btn=w.locator("#op-trimite")
        motiv=btn.evaluate("e=>[e.title,document.getElementById(e.getAttribute('aria-describedby'))?.innerText].filter(Boolean).join(' ')")
        assert not w.locator("#op-deschide-nota").count() and "jurnal" not in motiv.casefold() and re.search("extrabilan|afara bilan|8038",motiv,re.I), (moment,motiv)


def test_AC452_audit3_detaliul_facturii_obisnuite(pagina,firma_receptie_z2):
    from core import facturi_api
    f=firma_receptie_z2
    nr="F-AUDIT-452"
    with db.get_conn(f["schema"]) as cn:
        facturi_api.creeaza_factura(cn,nr,"2026-11-02","emisa",[dict(descriere="Servicii",um="buc",cantitate=1,pret_unitar=100,cota_tva=21,cont_venit="704")],tert_nume="Client Z2",tert_cui="14399840")
    w=deschide(pagina,"facturi",["#fac-istoric"],f["nume"])
    factura=w.locator('button[data-doc="'+nr+'"]')
    factura.click()
    expect(w).to_contain_text(nr)
    expect(w.locator("h2").first).to_contain_text(re.compile("factur",re.I),use_inner_text=True)
    antet=w.locator("h2").first.inner_text()
    assert nr in w.inner_text() and "factur" in antet.casefold() and "borderou" not in antet.casefold(),antet


@pytest.mark.parametrize("divergent",[True,False],ids=["14399840_F1A33_TI5","CUI_distincte"])
def test_AC581_audit3_documentele_identitatii_din_propunere(pagina,firma_receptie_z2,divergent):
    from core import facturi_api
    f=firma_receptie_z2
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        for i,(sens,numar,partener,cui) in enumerate([("emisa","F1A33","ALFA Z2","14399840"),
                ("primita","TI-5","BETA Z2","14399840" if divergent else "18547290")]):
            facturi_api.creeaza_factura(cn,numar,"2026-11-02",sens,[dict(descriere="Servicii",um="buc",cantitate=1,pret_unitar=100,cota_tva=21,cont_venit="704")],tert_nume=partener,tert_cui=cui)
            c.execute("SELECT id FROM facturi WHERE numar=%s",(numar,));fid=c.fetchone()[0]
            c.execute("INSERT INTO inregistrari(data,descriere,sursa,status,factura_id) VALUES('2026-11-02','Contare sintetică','factura','validata',%s) RETURNING id",(fid,));nid=c.fetchone()[0]
            d,cr=("4111","704") if sens=="emisa" else ("628","401")
            c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,%s,100)",(nid,d,cr))
    w=deschide(pagina,"compensari",firma=f["nume"])
    w.locator("#cz-rezumat").wait_for()
    buton=w.locator("[data-selectie=cz]")
    if buton.is_visible():buton.click()
    zone=w.locator("#cz-partener")
    if divergent and zone.count() and zone.locator('option[value="14399840"]').count():
        zone.select_option("14399840",force=True)
        expect(w.locator('#cz-tabel').or_(w.get_by_text(re.compile("clarific|conflict|identit",re.I))).first).to_be_visible()
    if divergent:
        for identificator in ("F1A33","TI-5","ALFA Z2","BETA Z2"):
            expect(w).to_contain_text(identificator,use_inner_text=True)
    txt=w.inner_text()
    if divergent:
        assert all(t in txt for t in ("F1A33","TI-5","ALFA Z2","BETA Z2")) and re.search("clarific|conflict|identit",txt,re.I),txt
    else:
        assert not zone.locator('option[value="14399840"],option[value="18547290"]').count(),txt
        assert not w.locator('#cz-tabel tr').filter(has_text="TI-5").count(),txt


@pytest.mark.parametrize("pas",[0,1,2],ids=["firma_F7","selector_F7","firma_F6"])
def test_AC785_audit3_identitate_la_fiecare_pas(pagina,pas):
    f6="F6 Migrare Test SRL"
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT nume,id,cui FROM public.tenants WHERE nume IN (%s,%s)",(f6,F7))
        date={n:(tid,str(cui)) for n,tid,cui in c}
    firm(pagina,F1);w=window(pagina)
    for nume in (f6,F7):
        w.locator("button[data-schimba-firma]").first.click()
        w.locator("tr").filter(has_text=nume).get_by_role("button",name="Deschide").first.click()
        expect(w.locator("h2").first).to_contain_text(nume)
    for indice in range(pas):
        w.locator(".nav-inapoi").first.click()
        expect(w.locator("h2").first).to_contain_text("Alege firma" if indice==0 else f6)
    nume=f6 if pas==2 else F7
    tid,cui=date[nume]
    expect(pagina.locator(".subbara-firma").first).to_have_text(nume,use_inner_text=True)
    assert pagina.locator(".subbara-firma").first.inner_text().strip()==nume
    if pas==1:
        expect(w.locator("h2").first).to_contain_text("Alege firma")
        assert "Alege firma" in w.locator("h2").first.inner_text()
        for firma in (f6,F7):
            rand=w.locator("tr").filter(has_text=firma)
            expect(rand).to_have_count(1)
            expect(rand).to_contain_text(date[firma][1],use_inner_text=True)
            assert rand.count()==1 and date[firma][1] in rand.inner_text()
    else:
        expect(w.locator("h2").first).to_contain_text(nume)
        expect(w.locator("h2").first).to_contain_text(cui)
        titlu=w.locator("h2").first.inner_text()
        assert nume in titlu and cui in titlu,titlu
        antet=w.locator(".fir-firma:visible").first
        assert nume in antet.get_attribute("title") and cui in antet.get_attribute("title")
        opt=w.locator("#fa-datefirma")
        if not opt.is_visible():
            group=opt.locator("xpath=ancestor::div[contains(@class,'firme-optiuni')][1]")
            w.locator('button[aria-controls="'+group.get_attribute("id")+'"]').click()
        # Răspunsurile sosite târziu din fișa închisă nu sunt cereri inițiate de clicul de aici.
        pagina.wait_for_load_state("networkidle")
        cereri=[]
        def citeste(r):
            if r.method=="GET":
                p=urlsplit(r.url).path
                if re.search(r"/tenants/\d+(?:/|$)",p):
                    cereri.append(p)
        pagina.on("request",citeste)
        try:
            with pagina.expect_response(lambda r:r.request.method=="GET" and urlsplit(r.url).path.endswith("/firma-profil/date")) as profil:
                opt.click()
            assert profil.value.ok, "Date firmă trebuie să poată citi profilul firmei selectate"
            expect(w.locator("#df-cui")).to_have_value(re.compile(r"^(?:RO)?"+re.escape(cui)+r"$",re.I))
            expect(w.locator("#df-fila-firma")).to_be_visible()
            firme={int(re.search(r"/tenants/(\d+)",p).group(1)) for p in cereri}
            assert firme=={tid}, (nume,cereri)
        finally:
            pagina.remove_listener("request",citeste)


@pytest.fixture(autouse=True)
def contul_scenariului(request, monkeypatch):
    """Alege cabinetul în fiecare caz, inclusiv în module cu firme din ambele cabinete."""
    suita = bool({"firma_e2e", "firma_receptie_z2"} & set(request.fixturenames))
    email = "patron@prisma-cont.test" if suita else "dovada.71507@sesiuneab.test"
    if request.node.originalname == "test_AC828_suport":
        email = request.getfixturevalue("titular_suport")[0]
    monkeypatch.setenv("EMAIL_TEST", email)


@pytest.fixture
def contabil_nativ(browser, request):
    from conftest import _ecran
    yield from _ecran(browser, request, "dovada.71507@sesiuneab.test")


# Fixtura nativă creează un membru sintetic distinct și îl curăță după fiecare caz.
from e2e_securitate_17_5_S8 import titular as titular_suport
