"""Recepție Z20 în Chromium. Modulele JS sunt cele din arbore, răspunsurile HTTP sunt sintetice."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.fixture(scope="module")
def navigator_z20():
    with sync_playwright() as pw:
        executable = os.environ.get("ICONTA_CHROMIUM")
        options = {"executable_path": executable} if executable else {}
        with pw.chromium.launch(**options) as browser:
            yield browser


@pytest.fixture
def ecran_z20(navigator_z20):
    static = Path(os.environ.get("ICONTA_RADACINA_PRODUS") or Path(__file__).resolve().parents[2]) / "static"
    with navigator_z20.new_context(viewport={"width": 1366, "height": 768}, service_workers="block") as ctx:
        page = ctx.new_page()
        page.set_default_timeout(3500)
        cereri, date, erori = [], {}, []
        def raspunde(route):
            url = urlsplit(route.request.url)
            if url.hostname != "127.0.0.1":
                route.abort()
                return
            if url.path == "/":
                route.fulfill(content_type="text/html; charset=utf-8", body=(
                    '<html lang="ro"><meta charset=utf-8><link rel="stylesheet" href="/static/stil.css">'
                    '<div class="fereastra-overlay"><div class="fereastra"><main class="fereastra-corp" id="corp"></main></div></div></html>'))
            elif url.path.startswith("/static/"):
                f = (static / url.path.removeprefix("/static/")).resolve()
                if not f.is_relative_to(static.resolve()) or not f.is_file():
                    route.fulfill(status=404)
                    return
                route.fulfill(path=f, content_type="text/javascript" if f.suffix == ".js" else None)
            else:
                cereri.append((route.request.method, url.path, route.request.post_data))
                r = date.get(url.path)
                if callable(r):
                    r = r(route.request)
                if isinstance(r, tuple):
                    status, payload = r
                else:
                    status, payload = (404,{}) if r is None else (200,r)
                route.fulfill(status=status, json=payload)
        ctx.route("**/*", raspunde)
        page.on("pageerror", lambda e: erori.append(str(e)))
        page.goto("http://127.0.0.1/")
        page.evaluate("""() => {
          window.corp = document.querySelector('#corp');
          const pas = (titlu, randare) => { corp.dataset.pas = titlu; return randare(corp); };
          window.nav = { deschide:pas, mergi:pas, setInapoi:()=>{}, seteazaLuna:()=>{}, lunaCurenta:()=>({an:2026,luna:11}) };
          sessionStorage.setItem('iconta_user',JSON.stringify({rol:'admin',poate_pregati:true,poate_valida:true}));
        }""")
        date["/tenants"] = {"tenants": [{"id": 1, "nume": "Firma sintetică", "regim_contabil": "dubla"}]}
        yield page, date, cereri
        assert not erori, erori


def captura(pg, nume):
    director = os.environ.get("ICONTA_CAPTURI_Z20")
    if director:
        Path(director).mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=Path(director) / (nume + ".png"))


def componenta(pg, modul, expresie):
    pg.evaluate("async () => { const m=await import('/static/js/ecrane/"+modul+".js'); return "+expresie+"; }")


@pytest.mark.parametrize("colectata,deductibila,sold,inregistrata,asteptat,exclus", [
    (-1486.18, 0, 0, False, "de plată 1.486,18 lei", "regularizat"),
    (-100, 250, 0, False, "de recuperat 150,00 lei", "regularizat"),
    (0, 0, -184, True, "TVA-ul lunii e regularizat", "neînregistrată"),
    (-100, 100, -184, False, "solduri nestinse", "e regularizat"),
    (0, 0, -184, False, "Nu apare o notă de regularizare", "e regularizat"),
])
def test_AC930_rezumat_si_tabel(ecran_z20, colectata, deductibila, sold, inregistrata, asteptat, exclus):
    pg, date, _ = ecran_z20
    conturi = [{"cont": c, "sold_final": v, "ciorne": {"note": 0}, "note": []}
               for c, v in [("4427", colectata), ("4426", deductibila), ("4423", sold)]]
    if inregistrata:
        conturi[0]["note"] = [{"contrapartida": "4423", "data": "2026-11-30", "suma": 184, "sens": "debit"}]
    date["/firme/1/verificari"] = {"echilibru": {"ok": True}, "trezorerie": [], "tva": {
        "suma": 1677.69, "rezultat": "de_plata", "cont": "4423",
        "reconciliere": {"sfarsit": "2026-11-30", "inceput": "2026-11-01", "conturi": conturi}}}
    componenta(pg, "firme", "m.deschideVerificari(nav,1,{an:2026,luna:11})")
    rand = pg.locator(".pf-frand").filter(has=pg.get_by_text("TVA", exact=True))
    expect(rand).to_contain_text(asteptat)
    expect(rand).not_to_contain_text(exclus)
    expect(pg.locator("#vf-rtva-tabel tbody tr")).to_have_count(3)
    if inregistrata:
        captura(pg, "AC930_dupa_regularizare")


@pytest.mark.parametrize("client", [True, False])
def test_AC1003_lista_si_totaluri(ecran_z20, client):
    pg, date, _ = ecran_z20
    raspuns = {"linii": [], "clienti": [], "rezumat": {"in_termen": 0}, "optin": False}
    if client:
        raspuns["neinregistrate"] = {"nr": 3, "pe_moneda": [{"moneda": "RON", "suma": 600}, {"moneda": "EUR", "suma": 12.1}]}
    date["/tenants/1/scadentar"] = raspuns
    componenta(pg, "facturi_ecran", "m.scadentarEcran(corp,nav,1,{client:"+json.dumps(client)+"})")
    expect(pg.locator(".cf-sumar")).to_contain_text("0 în termen")
    if client:
        expect(pg.locator("#sc-neinregistrate")).to_contain_text("3 facturi emise, 600,00 lei + 12,10 EUR")
    else:
        expect(pg.locator("#sc-neinregistrate")).to_have_count(0)


@pytest.mark.parametrize("tip,eticheta", [("proforma", "Proformă"), ("aviz", "Aviz de însoțire"), ("factura", "Factură")])
def test_AC992_istoric_si_detaliu(ecran_z20, tip, eticheta):
    pg, date, _ = ecran_z20
    doc = {"id": 8, "serie": {"proforma":"PF","aviz":"AV","factura":"F"}[tip], "numar": 1, "tip": tip,
           "directie":"emisa", "status":"emisa", "total":100, "data":"2026-11-30", "linii": []}
    date.update({"/tenants/1/facturi": {"facturi":[doc]}, "/tenants/1/facturi/8":doc})
    componenta(pg, "facturi_ecran", "m.randeazaFacturi(corp,nav,1,{})")
    pg.locator("#fac-istoric").click()
    rand = pg.locator(".fac-frand-btn")
    expect(rand).to_contain_text(doc["serie"]+" nr. 1")
    if tip != "factura":
        expect(rand).to_contain_text(eticheta)
    expect(pg.locator(".fac-cont")).to_have_count(int(tip == "factura"))
    rand.click()
    expect(pg.locator("h2.pf-titlu")).to_contain_text(eticheta+" "+doc["serie"]+" nr. 1")
    expect(pg.locator("#corp")).to_have_attribute("data-pas", eticheta)
    expect(pg.locator("#fd-vezi-nota")).to_have_count(int(tip == "factura"))


def test_AC875_registru_motiv_numai_la_redeschidere(ecran_z20):
    pg, date, cereri = ecran_z20
    date["/tenants"]["tenants"][0]["regim_contabil"] = "simpla"
    date.update({"/tenants/1/rip/inchideri":{"luni_inchise":["2026-11"]},
                 "/tenants/1/rip/redeschide":{"ok":True}, "/tenants/1/rip/inchide":{"ok":True}})
    componenta(pg, "firme", "m.deschideInchidereLuna(nav,1,2026,11)")
    pg.locator("#il-rip-luna").fill("2026-11")
    pg.locator("#il-rip-redeschide").click()
    expect(pg.locator("#il-rip")).to_contain_text("Scrie motivul redeschiderii")
    assert not [r for r in cereri if r[0] == "POST"]
    pg.locator("#il-rip-motiv").fill("Rectificarea încasării")
    pg.locator("#il-rip-redeschide").click()
    pg.locator("#il-rip-motiv").fill("")
    pg.locator("#il-rip-inchide").click()
    post = [(ruta, json.loads(body)["motiv"]) for metoda,ruta,body in cereri if metoda == "POST"]
    assert post == [("/tenants/1/rip/redeschide", "Rectificarea încasării"), ("/tenants/1/rip/inchide", None)]


@pytest.mark.parametrize("luna", [9, 10, 11])
def test_AC959_card_balanta(ecran_z20, luna):
    pg, date, _ = ecran_z20
    motiv = "Luna 09/2026 e dinaintea preluării: «Sold inițial» și «Sold final» arată soldurile de la 31.10.2026."
    date["/tenants/1/balanta"] = {"randuri": [], "avertismente":
        [{"tip":"inainte_de_preluare", "motiv":motiv}] if luna == 9 else []}
    componenta(pg, "firme", "m.deschideBalanta(nav,1,2026,"+str(luna)+")")
    card = pg.locator('[data-card="rulaje-inainte_de_preluare"]')
    if luna == 9:
        expect(card).to_contain_text("09/2026")
        card.click()
        expect(pg.locator("#b-rulaje")).to_contain_text("31.10.2026")
    else:
        expect(pg.locator("#b-intro")).to_contain_text(f"{luna:02d}/2026")
        expect(card).to_have_count(0)


def test_AC929_detalii_ambele_sensuri(ecran_z20):
    pg, date, _ = ecran_z20
    relatii = {30: ("original", 32, "nr. crt. 32", 1), 31: ("original", 32, "nr. crt. 32", 1),
               32: ("storno", 31, "nr. crt. 30, nr. crt. 31", 2)}
    note = [{"id": i, "data": "2026-11-30", "numar": str(i), "status":"validata", "sursa":"manual",
             "descriere":"Verificare", "linii": [], "storno_rel":{"rol": r,"fel":"pereche","pereche":p,"eticheta":e,"numar":n}}
            for i, (r,p,e,n) in relatii.items()]
    date["/tenants/1/jurnal"] = {"note":note}
    componenta(pg, "firme", "m.ecranJurnal(corp,nav,{id:1},{an:2026,luna:11})")
    for i, mesaj in [(32, "Stornarea notelor nr. crt. 30, nr. crt. 31"), (30, "Stornată de nota nr. crt. 32")]:
        loc = pg.locator(f"#jn-storno-{i}")
        pg.locator(f'[data-nota-id="{i}"] .tn-deschide').click()
        expect(loc).to_be_visible()
        expect(loc).to_contain_text(mesaj)


@pytest.mark.parametrize("lunar,perioada,datorata", [(True,"10/2026",False),(True,"10/2026",True),(False,"T4/2026",False)])
def test_AC881_AC977_pasul_doi(ecran_z20, lunar, perioada, datorata):
    pg, date, cereri = ecran_z20
    date["/declaratii/tipuri"] = {"tipuri":["d100"], "periodicitate":{"d100":"trimestrial"}}
    if datorata:
        date["/declaratii/tipuri"]["datorate"] = [{"tip":"d100","perioada":"10/2026","luna":10,"an":2026,"termen":"2026-11-25","retineri":True}]
    date["/declaratii/d100/valideaza"] = {"xml":"<declaratie100/>","avertismente":[],"validare":{"ok":True}}
    p = {"tenant_id":1, "tip":"d100", "an":2026, ("luna" if lunar else "trim"):10 if lunar else 4}
    componenta(pg, "declaratii", "m.randeazaDeclaratii(corp,nav,{tenant_id:1},"+json.dumps(p)+")")
    pg.locator("#dec-continua").click()
    expect(pg.locator("#corp")).to_contain_text(perioada)
    expect(pg.locator("#corp")).to_contain_text("Pasul 2")
    req = [json.loads(body) for metoda,ruta,body in cereri if metoda == "POST" and ruta.endswith("valideaza")]
    if lunar and not datorata:
        captura(pg, "AC881_D100_lunar")
    assert len(req) == 1
    assert req[0].get("luna") == (10 if lunar else 12) or (not lunar and req[0].get("trim") == 4)


def test_AC429_marja_formular_si_bara(ecran_z20):
    pg, date, _ = ecran_z20
    date["/tenants/1/operatiuni-date"] = {"facturi":[{"id":21,"document":"C nr. 21","total":"100","data":"2026-10-20"}]}
    componenta(pg, "operatiuni_ecran", "m.ecranOperatiuni(corp,nav,{id:1,nume:'Sintetic'},{op:'marja_turism'})")
    pg.select_option("#op-intermediar", "false", force=True)
    bara = pg.evaluate_handle("""async () => {
      const m = await import('/static/js/cadru.js');
      return m.baraDeJos(corp.parentElement,corp,{renunta:()=>{}});
    }""")
    bifa = pg.locator('[name="op-factura-cost"]')
    expect(bifa.locator("..")).to_contain_text("20.10.2026")
    motiv = pg.locator(".fj-motiv")
    expect(motiv).to_contain_text("Facturile de cost")
    bifa.check()
    expect(motiv).not_to_contain_text("Facturile de cost")
    expect(pg.locator("#op-cost_ue")).to_have_value("100,00")
    bifa.uncheck()
    expect(motiv).to_contain_text("Facturile de cost")
    bara.dispose()


@pytest.mark.parametrize("camp,client,asteptat", [(0,False,"Ieșirea mărfii nu este înregistrată"),(2,False,"2"),(None,False,None),(0,True,None)])
def test_AC1002_detaliu_marfa_portal(ecran_z20, camp, client, asteptat):
    pg, date, _ = ecran_z20
    f = {"id": 8, "serie":"F", "numar":1,"tip":"factura","directie":"emisa","total":100,"data":"2026-11-30","linii":[]}
    if camp is not None:
        f["iesiri_marfa_portal"] = camp
    date["/tenants/1/facturi/8"] = f
    componenta(pg, "facturi_ecran", "m.deschideFactura(nav,1,8,{client:"+json.dumps(client)+"})")
    expect(pg.locator("h2.pf-titlu")).to_contain_text("F nr. 1")
    if asteptat:
        expect(pg.locator("#fd-marfa-portal")).to_contain_text(asteptat, ignore_case=True)
    else:
        expect(pg.locator("#fd-marfa-portal")).to_have_count(0)


@pytest.mark.parametrize("tip,rol,stare,titlu,avert",[
    ("factura","admin","refuzata","Factura F nr. 1 emisă",True),
    ("factura","admin","contata","Factura F nr. 1 emisă",False),
    ("factura","client","refuzata","Factura F nr. 1 emisă",False),
    ("proforma","admin","neaplicabil","Proforma PF nr. 1 emisă",False),
    ("aviz","client","neaplicabil","Avizul AV nr. 1 emis",False)])
def test_AC992_AC995_confirmare_din_formular(ecran_z20,tip,rol,stare,titlu,avert):
    rez = emite_document_z20(ecran_z20, tip, rol, stare)
    expect(rez).to_contain_text(titlu)
    if avert:
        expect(rez).to_contain_text("Altă notă are același total")
        expect(rez).to_contain_text("«Contează» pe rândul ei din Istoric facturi")
        captura(ecran_z20[0], "AC995_factura_necontata")
    else:
        expect(rez).not_to_contain_text("necontată")
    if tip == "aviz":
        expect(rez).to_contain_text("A fost trimis către contabil")


def emite_document_z20(ecran_z20, tip, rol, stare):
    pg, date, cereri = ecran_z20
    pg.evaluate("(rol)=>sessionStorage.setItem('iconta_user',JSON.stringify({rol}))", rol)
    serie = {"proforma":"PF","aviz":"AV","factura":"F"}[tip]
    date.update({"/tenants/1/facturi/numerotare":{"configurata":True,"serie":serie,"urmator_numar":1,"platitor_tva":False},
                 "/tenants/1/vector":{"platitor_tva":False}, "/tenants/1/ciorne-formular/factura":{},
                 "/tenants/1/facturi/emite":{"id":8,"serie":serie,"numar":1,"total":100,
                    "contare":{"stare":stare,"afirmatie":{"motiv":"Altă notă are același total."}}}})
    date["/portal/1/facturi/emite"] = date["/tenants/1/facturi/emite"]
    componenta(pg, "emitere_ecran","m.randeazaEmitere(corp,nav,1,{client:"+json.dumps(rol=="client")+"})")
    pg.select_option("#em-tip",tip,force=True)
    pg.fill("#em-cui","14399840")
    pg.fill("#em-nume","Firma sintetică")
    pg.fill("#em-adresa","Strada Probe 1")
    pg.fill("#em-l0-descriere","Consultanță")
    pg.fill("#em-l0-cantitate","1")
    pg.fill("#em-l0-pret_unitar","100")
    pg.locator('button[data-fila="tva"]').click()
    pg.select_option("#em-judet","IS",force=True)
    pg.fill("#em-oras","Iași")
    pg.locator('button[data-fila="factura"]').click()
    pg.locator("#em-emite").click()
    rez = pg.locator("#em-rezultat")
    expect(pg.locator("#em-factura-noua")).to_be_visible()
    cerere = [json.loads(body) for metoda,ruta,body in cereri if metoda == "POST" and ruta.endswith("facturi/emite")]
    assert len(cerere) == 1 and cerere[0]["tip"] == tip
    return rez


def test_AC1002_emite_din_portal_drepturile_si_rutele(ecran_z20):
    pg, _, cereri = ecran_z20
    expect(emite_document_z20(ecran_z20, "factura", "client", "neaplicabil")).to_contain_text("Factura F nr. 1 emisă")
    expect(pg.locator("#em-l0-descriere")).to_have_attribute("data-actiune-camp","POST /portal/{tenant_id}/facturi/cota-linie")
    expect(pg.locator("#em-moneda")).to_have_attribute("data-actiune-camp","POST /portal/{tenant_id}/facturi/previzualizare-lei")
    expect(pg.locator("#em-emite")).to_have_attribute("data-actiune","POST /portal/{tenant_id}/facturi/emite")
    assert [ruta for metoda,ruta,_ in cereri if metoda == "POST" and ruta.endswith("/facturi/emite")] == ["/portal/1/facturi/emite"]
    assert {ruta for _,ruta,_ in cereri}.isdisjoint({
        "/tenants/1/vector","/tenants/1/stocuri/articole","/tenants/1/centre-cost","/tenants/1/produse/potriveste"})


@pytest.mark.parametrize("client", [False, True])
@pytest.mark.parametrize("luna", [9, 10, 11])
def test_AC959_PDF_generat_text_extras(monkeypatch, client, luna):
    from datetime import date
    from unittest.mock import MagicMock
    import io
    from pypdf import PdfReader   # [Z20, pct. 7] pymupdf nu e în mediul aplicației; extragerea textului ca în celelalte teste PDF
    from core import bilant_api, documente_api
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchone.return_value = (None, None, "14399840", False)
    monkeypatch.setattr(documente_api, "balanta", lambda *args: [])
    monkeypatch.setattr(documente_api, "ciorne_balanta", lambda *args: {"luna":0, "inainte":0})
    monkeypatch.setattr(documente_api, "avertisment_balanta", lambda *args: None)
    monkeypatch.setattr(bilant_api, "data_soldurilor", lambda *args: date(2026, 10, 31))
    pdf = documente_api.balanta_pdf(conn,"proba",2026,luna,"Firma sintetică", note_client=[] if client else None)
    text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
    if luna == 9:
        assert "09/2026 e dinaintea preluării" in text and "31.10.2026" in text
    else:
        assert "dinaintea preluării" not in text


@pytest.mark.parametrize("nr,asteptat", [(1,"rămâne închisă înăuntru"),(2,"rămân închise înăuntru")])
def test_AC963_blocaj_din_motor_in_ecran(ecran_z20, monkeypatch, nr, asteptat):
    from datetime import date
    from unittest.mock import MagicMock
    from core import uc_comun, repo_contabilitate, inchidere_luna, mf_registru, repo_mijloace_fixe
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchone.return_value = None   # [Z20, pct. 7] fără notă de stat validată: controlul statului nu deschide baza reală
    monkeypatch.setattr(uc_comun, "_ciorne_in_perioada", lambda *args: nr)
    monkeypatch.setattr(uc_comun, "_facturi_neincheiate_in_perioada", lambda *args: 0)
    monkeypatch.setattr(repo_contabilitate, "ciorne_in_perioada",
                        lambda *args: [(i,date(2026,11,30),str(i),"Document de probă") for i in range(1,nr+1)])
    monkeypatch.setattr(inchidere_luna,"luna_in_curs", lambda *args:"Lună deschisă")
    monkeypatch.setattr(mf_registru,"luni_anterioare_neinregistrate", lambda *args:[])
    monkeypatch.setattr(mf_registru,"sold_creditor_cont", lambda *args:0)
    monkeypatch.setattr(repo_mijloace_fixe,"toate", lambda *args:[])
    monkeypatch.setattr(uc_comun, "control_impozit_trimestru", lambda *args:None)
    ctl = uc_comun.controale_inchidere(conn,"proba",2026,11)
    assert len(next(b for b in ctl["blocaje"] if b["cod"] == "CIORNE")["note"]) == nr
    pg, date_api, _ = ecran_z20
    date_api["/tenants/1/perioade-blocate"] = {"blocate":[], "controale":ctl}
    componenta(pg, "firme", "m.deschideInchidereLuna(nav,1,2026,11)")
    blocaje = pg.locator("#il-sem-blocaje")
    for buton in blocaje.locator('button[aria-expanded="false"]').all():
        if buton.is_visible():
            buton.click()
    expect(blocaje).to_contain_text(asteptat)


def test_AC957_refuz_FIFO_din_motor_in_date_firma(ecran_z20, monkeypatch):
    from unittest.mock import MagicMock
    from core import firma_profil_api, metoda_stoc
    pg, date_api, cereri = ecran_z20
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchone.return_value = None
    monkeypatch.setattr(firma_profil_api, "_instantaneu", lambda *args:{})
    monkeypatch.setattr(firma_profil_api, "cere_perioade_deschise", lambda *args:None)
    def profil(cerere):
        if cerere.method == "GET":
            return {"profil":{"nume":"Firma sintetică","inchidere_lunara_121":False}, "lipsuri":[],
                    "metode_stoc":list(metoda_stoc.ETICHETE.items())+list(metoda_stoc.NESUPORTATE.items())}
        valoare = json.loads(cerere.post_data)["metoda_stoc"]
        r = firma_profil_api.salveaza_date(conn, {"metoda_stoc": valoare}, tenant_id=1,user_id=1)
        assert not r["ok"] and r["cod"] == "METODA_STOC_NESUPORTATA"
        return 422, {"detail":r}
    date_api["/tenants/1/firma-profil/date"] = profil
    date_api["/tenants/1"] = {"id":1, "nume":"Firma sintetică"}
    date_api["/tenants/1/vector"] = {"regim_fiscal":"profit","platitor_tva":False,"operatiuni_ic":False}
    componenta(pg, "date_firma", "m.randeazaDateFirma(corp,nav,1,{})")
    pg.locator("#df-metoda_stoc").select_option("cantitativ_valoric_fifo", force=True)
    pg.locator("#df-salveaza").click()
    eroare = pg.locator('[data-camp="df-metoda_stoc"].msg-eroare')
    expect(eroare).to_contain_text("nu e suportată încă")
    expect(eroare).to_contain_text("FIFO")
    expect(eroare).not_to_contain_text("registrul de restanțe")
    assert any(m == "POST" and ruta.endswith("firma-profil/date") for m,ruta,_ in cereri)


@pytest.mark.parametrize("ids,acord", [([30],"consemnată"),([30,31],"consemnate")], ids=["o_pereche","doua_perechi"])
def test_AC929_mesajul_confirmarii_din_motor(monkeypatch, ids, acord):
    from unittest.mock import MagicMock
    from core import jurnal_api
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchall.return_value = [{"id":i, "status":"validata", "document_ref":f"Act {i}"} for i in [*ids,32]]
    monkeypatch.setattr(jurnal_api, "_relatii_storno", lambda *args:[])
    monkeypatch.setattr(jurnal_api, "_refuz_storno", lambda *args:None)
    monkeypatch.setattr(jurnal_api, "verdict_inversa", lambda *args:{"ok":True})
    monkeypatch.setattr(jurnal_api, "_eticheta", lambda cur,schema,id_:str(id_))
    r = jurnal_api.confirma_storno_existent(conn,"proba",1,30,32,1,motiv="Confruntat cu documentele",originale=ids)
    assert r["ok"] and r["originale"] == ids
    assert ", ".join(map(str,ids)) + " ↔ 32" in r["mesaj"]
    assert acord + " ca stornare" in r["mesaj"]
