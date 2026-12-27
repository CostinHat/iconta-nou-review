"""Componentele reale în Chromium, cu răspunsuri HTTP sintetice deterministe."""
import mimetypes
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from core.declaratii_speciale import SPECIALE

STATIC = Path(__file__).resolve().parents[2] / "static"


@pytest.fixture(scope="module")
def navigator_z5():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("ICONTA_CHROMIUM") or None)
        yield browser
        browser.close()


@pytest.fixture
def pagina(navigator_z5):
    page = navigator_z5.new_page()
    facturi = [dict(id=i, numar=str(i), data_emitere="2026-11-20", directie="emisa",
                    status="emisa", total=121, tva=21) for i in [*range(1, 25), 47, 48, 49]]
    def raspunde(route):
        u = urlsplit(route.request.url)
        if u.path == "/":
            route.fulfill(content_type="text/html", body='<meta charset=utf-8><link rel=stylesheet href="/static/stil.css"><main id="corp"></main>')
        elif u.path.startswith("/static/"):
            f = STATIC / u.path.removeprefix("/static/")
            if f.suffix == ".js" and f.is_file():
                src = f.read_text()
                # Expune exclusiv în documentul testului funcțiile private existente.
                extra = {"firme.js": "ecranRegistruInventar,ecranRegistre321,ecranBanca,ecranContracte,ecranStatEmis,ecranScoateFirma,desfasurareBrut,ecranAlegeFacturiBanca",
                         "migrare.js": "pasRezultate,wizardVector,formularVectorFirma", "produse_ecran.js": "formularAdauga",
                         "cabinet.js": "randeazaListaConsultanta"}
                if f.name in extra:
                    src += "\nexport {" + extra[f.name] + "};"
                if f.name == "termene.js":
                    src += "\nexport {detaliuTermen};"
                if f.name == "declaratii.js":
                    src += "\nexport {_spLipsuri, _spLista, corpGenerare, intrebareSpeciala, S};"
                if f.name == "facturi_ecran.js":
                    src += "\nexport {_luniIstoric, _cheieIstoric, istoricFacturi, primitaManuala, detaliiFactura};"
                route.fulfill(content_type="text/javascript", body=src)
            elif f.is_file():
                route.fulfill(content_type=mimetypes.guess_type(f.name)[0], path=f)
            else:
                route.fulfill(status=404, body="")
        else:
            q = parse_qs(u.query)
            data = {}
            if "/registre-art321/" in u.path:
                from core.registre_art321 import CAMPURI_CERUTE
                data = {"randuri": [], "campuri_cerute": CAMPURI_CERUTE[u.path.rsplit("/", 1)[1]]}
            elif u.path.endswith("/registru-inventar"):
                data = {"randuri": [], "campuri_cerute": ["cont","element","valoare_contabila","valoare_inventar"]}
            elif u.path.endswith("/declaratii/tipuri"):
                data = {"tipuri":["d100"], "periodicitate":{"d100":"trimestrial"},
                        "datorate":[{"tip":"d100","an":2026,"luna":9,"perioada":label,"termen":"2026-10-26"}
                                    for label in ("09/2026","T3/2026")]}
            elif u.path.endswith("/facturi/47"):
                data = {"id":47, "numar":"47","serie":"F1A","tip":"factura","directie":"emisa", "status":"emisa",
                        "tert_email":"exemplu@example.invalid", "data_emitere":"2026-11-20","total":1936,
                        "iesiri_stoc":[{"articol":"Marfa A","cantitate_text":"20 buc"}],
                        "linii":[{"id":7,"descriere":"Marfa A","um":"buc","cantitate":20,"cantitate_stornata":5,
                                  "pret_unitar":80,"cota_tva":21}]}
            elif u.path.endswith("/stat-plata/emis"):
                data = {"exemplare":[{"id":11,"salariat_id":7,"exemplar":1,"date":{"brut":5000,"net":3000}},
                                     {"id":12,"salariat_id":7,"exemplar":2,"corectie_la":11,"motiv":"Corecție documentată",
                                      "date":{"brut":5500,"net":3300}}],
                        "contradictii":[{"salariat_id":7,"fel":"cifre_diferite"}]}
            elif u.path.endswith("/banca/reconciliere"):
                data = {"linii":[{"id":17, "tip":"plata","status":"contat","suma":"121.00","data":"2026-11-01",
                                  "alocari":{"nota_contata":{"debit":"542"},"fara_document":{"suma":121}}}]}
            elif u.path.endswith("/facturi-primite/cont-propus"):
                data = {"cont":"6022","motiv":"combustibil","carburant":True}
            elif u.path.endswith("/facturi"):
                start = int(q.get("offset", [0])[0])
                n = int(q.get("limit", [len(facturi)])[0])
                data = {"facturi": facturi[start:start+n]}
            elif u.path.endswith("/numerotare"):
                data = {"serie": "F1A", "urmator_numar": 47, "configurata": True, "cote_tva": [21, 0]}
            elif u.path.endswith("/vector"):
                data = {"platitor_tva": True}
            elif u.path.endswith("/tenants"):
                data = {"tenants": []}
            elif "/verifica-cui/" in u.path:
                data = {"gasit": True, "denumire": "Firma exemplu SRL"}
            route.fulfill(json=data)
    page.route("**/*", raspunde)
    page.goto("http://proba.test/")
    yield page
    page.close()


def test_AC914_factura_din_a_treia_pagina(pagina):
    pagina.evaluate("""async () => {
      const m = await import('/static/js/ecrane/facturi_ecran.js');
      m._luniIstoric.set(m._cheieIstoric(1,{}),{an:2026,luna:11,afisate:10,factura:47});
      await m.istoricFacturi(corp,{},1,{});
    }""")
    expect(pagina.locator(".fac-frand-btn").first).to_be_visible()
    expect(pagina.locator(".fac-frand-btn[data-id='47']")).to_be_focused(timeout=2500)


def test_AC925_rapoartele_din_meniul_firmei(pagina):
    pagina.evaluate("""async () => {
      const m = await import('/static/js/ecrane/firme.js');
      m.deschideFirma({id:1,nume:'F1',tip_firma:'srl',regim_contabil:'dubla'},
                     {deschideLaFirma:(t,n,fn)=>fn(corp)});
    }""")
    card = pagina.locator("#fa-rapoarte")
    # [17.5-Z5, corecția 1] AC925 se închide fără redenumirea cardului: titlul rămâne «Rapoarte comerciale» (firme.js:726)
    assert card.locator(".firme-optiune-titlu").text_content() == "Rapoarte"   # [AC925.1]
    descriere = card.locator(".firme-optiune-desc").text_content().lower()
    assert 0 <= descriere.index("balan") < descriere.index("partener")


def test_AC933_judet_o_singura_data(pagina):
    pagina.evaluate("""async () => {
      const m = await import('/static/js/ecrane/emitere_ecran.js');
      await m.randeazaEmitere(corp,{},1);
      const jud = document.querySelector('#em-judet');
      jud.required=true;
      jud.dispatchEvent(new Event('change',{bubbles:true}));
    }""")
    motiv = pagina.locator("#em-emite").get_attribute("data-motiv-inactiv") or ""
    assert motiv.lower().count("județul clientului") == 1 and "fila" in motiv


@pytest.mark.parametrize("cod", sorted(SPECIALE))
def test_AC935_listele_formularului(pagina, cod):
    liste = SPECIALE[cod].get("liste", [])
    observate = pagina.evaluate("""async listes => {
      const m = await import('/static/js/ecrane/declaratii.js');
      function inspect(l){
        const f={campuri:[],liste:[l]};
        const model=l.cand ? {[l.cand.camp]:l.cand.valoare} : {};
        const lipsuri=m._spLipsuri(f,model);
        const box=document.createElement('div');
        box.innerHTML=m._spLista(l,[],l.cheie,f);
        return [l.singular,l.minim||0,lipsuri,box.innerText||box.textContent];
      }
      return listes.flatMap(l=>[inspect(l),...(l.subliste||[]).map(inspect)]);
    }""", liste)
    for singular, minim, lipsuri, gol in observate:
        if minim:
            assert any(singular in s for s in lipsuri)
        if singular in {"trimitere","poliță","prestare","persoană","deținere"}:
            assert all("un "+singular not in s for s in lipsuri)
            assert "Niciun "+singular not in gol
        assert singular in gol


def test_AC938_golirea_dupa_raspunsul_anaf(pagina):
    pagina.evaluate("""async () => {
      const m=await import('/static/js/ecrane/firme.js');
      m.randeazaListaFirme(corp,{deschide:(n,fn)=>fn(corp)},()=>{});
      corp.querySelector('#firme-adauga').click();
    }""")
    cui = pagina.locator("#fn-cui")
    info = pagina.locator("#fn-cui-info")
    cui.fill("403005055")
    expect(info).to_contain_text("Din ANAF")
    pagina.evaluate("""async () => (await import('/static/js/ds_piese.js')).carduriDSAplica(corp)""")
    cui.fill("")
    expect(info).to_be_empty()
    expect(info).to_be_hidden(timeout=1500)
    cui.fill("403005055")
    expect(info).to_be_visible()
    expect(info).to_contain_text("Din ANAF")


def test_AC800_import_firma_fara_raspuns_anaf(pagina):
    pagina.evaluate("""async () => {
      const m = await import('/static/js/ecrane/migrare.js');
      m.pasRezultate(corp,{setInapoi(){}},[{cui:'403008000',gasit:false}],[]);
    }""")
    expect(pagina.get_by_role("checkbox")).to_be_disabled()
    expect(pagina.locator("#mig-importa")).to_be_disabled()
    assert "reîncearcă" in pagina.locator(".mig-rand-sub").inner_text().lower()


def test_AC926_firma_omisa_are_motiv_citibil(pagina):
    pagina.evaluate("""async () => {
      const m=await import('/static/js/ecrane/cabinet.js');
      m.randeazaListaConsultanta(corp,{},'hotarari_aga',{
        n:1,firme:[{tenant_id:1,nume:'F1',disponibil:'400.00'}],total_firme:2,
        excluse:[{tenant_id:8,nume:'F8',motiv:'Completează forma juridică în Date firmă.'}]});
    }""")
    expect(pagina.locator("#corp")).to_contain_text("F8")
    expect(pagina.locator("#corp")).to_contain_text("Completează forma juridică")


@pytest.mark.parametrize("formular", ["produs", "inventar", "art321"])
def test_AC937_formular_gol_completat_si_golit(pagina, formular):
    selector, camp = pagina.evaluate("""async fel => {
      if(fel==='produs'){
        const m=await import('/static/js/ecrane/produse_ecran.js');
        corp.innerHTML='<div id="pr-form-zona"></div>';
        m.formularAdauga(corp,1,()=>{},{categorii:[],bunuri:[]});
        return ['#pr-salveaza','#pr-den'];
      }
      const m=await import('/static/js/ecrane/firme.js');
      if(fel==='inventar'){await m.ecranRegistruInventar(corp,{}, {id:1});return ['#ri-adauga','#ri-element'];}
      await m.ecranRegistre321(corp,{}, {id:1});return ['#r3-adauga','#r3-partener_denumire'];
    }""", formular)
    buton = pagina.locator(selector)
    expect(buton).to_be_attached()
    if formular != "produs":
        pagina.locator('[data-formular-ds]').evaluate("(e)=>e.hidden=false")
    assert buton.get_attribute("aria-disabled") == "true"
    assert "Completează" in (buton.get_attribute("data-motiv-inactiv") or "")
    completari = {
        "produs": {camp: "Raft"},
        "inventar": {camp:"Raft", "#ri-cont":"371", "#ri-valoare_contabila":"0", "#ri-valoare_inventar":"0"},
        "art321": {},
    }[formular]
    if formular == "art321":
        from core.registre_art321 import CAMPURI_CERUTE
        for cheie in CAMPURI_CERUTE["nontransfer"]:
            el = pagina.locator("#r3-"+cheie)
            completari["#r3-"+cheie] = "7" if cheie in {"cantitate", "valoare"} else {"date":"2026-11-02", "number":"7"}.get(el.get_attribute("type"), "Document test")
    for sel, val in completari.items():
        pagina.locator(sel).fill(val)
    expect(buton).to_be_enabled()
    pagina.locator(camp).fill("")
    expect(buton).to_be_disabled()




def deschide_factura(pagina):
    pagina.evaluate("""async () => {
      const m = await import('/static/js/ecrane/facturi_ecran.js');
      await m.detaliiFactura(corp,{deschide:(titlu,fn)=>fn(corp),setInapoi(){}},1,47,{});
    }""")


@pytest.mark.parametrize("ecran,fid", [("vector","F100"),("recurente","F047"),("contracte","F147"),("email","local")])
def test_AC936_ajutor_in_fereastra_activa(pagina, ecran, fid):
    if ecran == "email":
        deschide_factura(pagina)
        pagina.locator("#fd-email").click()
    else:
        pagina.evaluate("""async tip => {
          const nav={setInapoi(){}, inapoiPas(){}, titluCurent:()=>''};
          if(tip==='vector') return (await import('/static/js/ecrane/migrare.js')).wizardVector(corp,nav);
          if(tip==='recurente') return (await import('/static/js/ecrane/facturi_ecran.js')).formSablon(corp,nav,1,{});
          await (await import('/static/js/ecrane/firme.js')).ecranContracte(corp,nav,{id:1});

        }""", ecran)
    if ecran == "contracte":
        pagina.locator("#c-nou").click()
        expect(pagina.locator("#c-continut")).to_be_visible()
    b = pagina.get_by_role("button", name="Ajutor", exact=True)
    expect(b).to_have_count(1,timeout=1400)
    if ecran == "email":
        pagina.locator("#fd-email-input").fill("martor@example.invalid")
        b.press("Enter")
        expect(pagina.locator("#fd-email-ajutor")).to_contain_text("PDF")
        b.press("Space")
        expect(pagina.locator("#fd-email-ajutor")).to_be_hidden()
        expect(pagina.locator("#fd-email-input")).to_have_value("martor@example.invalid")
    else:
        assert b.get_attribute("data-ajutor") == fid




def test_AC924_documentul_ulterior_explica_validarea(pagina):
    pagina.evaluate("""async () => (await import('/static/js/ecrane/firme.js')).ecranBanca(
          corp,{setInapoi(){}},{id:1,nume:'F1'})""")
    select = pagina.locator("#bk-du-doc-17")
    expect(select).to_be_attached(timeout=1800)
    ajutor = select.get_attribute("aria-describedby")
    assert ajutor, "Selectorul fără facturi nu explică filtrul."
    expect(pagina.locator("#"+ajutor)).to_contain_text("validează-i nota în Jurnal")
    expect(select.locator("option")).to_have_count(1)


def test_AC915_factura_manuala_cont_si_adresa(pagina):
    pagina.evaluate("""async () => (await import('/static/js/ecrane/facturi_ecran.js')).primitaManuala(
          corp,{setInapoi(){}},1,{})""")
    tara = pagina.locator("#pm-tara")
    tara.fill("DE")
    tara.dispatch_event("change")
    expect(pagina.locator("#pm-ic-da")).to_be_attached()
    expect(pagina.locator("#pr-platitor")).to_have_count(0,timeout=1200)
    expect(pagina.locator("#pm-valideaza")).to_have_attribute("data-motiv-inactiv",re.compile("adresa furnizorului"))
    for id in ["#pm-adresa","#pm-oras"]:
        expect(pagina.locator(id).locator("xpath=ancestor::label").locator(".oblig")).to_be_visible()
    descriere = pagina.locator('.pm-camp[data-c="descriere"]').first
    descriere.fill("Motorina")
    descriere.dispatch_event("change")
    expect(pagina.locator(".pm-cont-motiv")).to_contain_text("combustibil")
    pagina.locator('.pm-camp[data-c="cont"]').first.fill("628")
    expect(pagina.locator(".pm-cont-motiv")).to_have_count(0)
    expect(pagina.locator("#pr-cont").locator("xpath=ancestor::label").locator(".oblig")).to_be_hidden()


@pytest.mark.parametrize("cod", ["d130","d393","d399"])
def test_AC934_butonul_numeste_motivul_nedatorarii(pagina, cod):
    pagina.evaluate("""async cod => {
        const m=await import('/static/js/ecrane/declaratii.js');
        await m.randeazaDeclaratii(corp,{}, {tenant_id:1,nume:'F'});
        const s=m.S; s.tip=cod; s.spec[cod]={cod,pentru_cine:'Caz special.',exclus:'Declarația nu se datorează pentru forma firmei.'};
        s.spRasp[cod]={tenant_id:1}; corp.innerHTML='<div id="dec-speciala"></div><button id="continua">Continuă</button>';
        await m.intrebareSpeciala(corp,corp.querySelector('#continua'));
    }""", cod)
    expect(pagina.locator("#continua")).to_be_disabled()
    assert pagina.locator("#continua").get_attribute("aria-describedby") == "dec-sp-motiv"
    expect(pagina.locator("#dec-sp-motiv")).to_contain_text("nu se datorează")


@pytest.mark.parametrize("dim", [(603,590),(1366,768)])
@pytest.mark.parametrize("fel", ["firma", "cabinet"])
def test_AC932_firma_si_drumul_sunt_separate(pagina, fel, dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    pagina.evaluate("""async fel => {
      sessionStorage.setItem('iconta_user',JSON.stringify({rol:'admin_firma',nume:'Contabil',nume_firma:'Cabinet de probă SRL'}));
      sessionStorage.setItem('iconta_firma_in_lucru',JSON.stringify({id:1,nume:'Firmă cu denumire lungă pentru această verificare SRL'}));
      const {creeazaNavigator}=await import('/static/js/navigator.js');
      document.body.insertAdjacentHTML('beforeend','<div id="aplicatie"></div>');
      window.navZ5=creeazaNavigator(document.querySelector('#aplicatie'),()=>{});
      const cuprins=(c)=>{ c.innerHTML='<h2>Registru jurnal</h2>'; };
      if (fel==='firma') navZ5.deschideLaFirma({id:1,nume:'Firmă cu denumire lungă pentru această verificare SRL'},'Registru jurnal',cuprins,{lat:'lucru'});
      else navZ5.deschide('Registru jurnal',cuprins,{lat:'lucru',nivel:'cabinet'});
    }""", fel)
    btn = pagina.locator("[data-redeschide-firma]")
    expect(btn).to_be_visible()
    title = pagina.locator(".fereastra-antet").last
    expect(title).to_be_visible()
    expect(pagina.locator(".fereastra-corp h2")).to_have_text("Registru jurnal")
    # Finalul animației CSS; geometria și elementul cu drept de clic sunt citite în același cadru.
    pagina.evaluate("Promise.all(document.getAnimations().map(a=>a.finished.catch(()=>{})))")
    if fel == "firma":
        # Antetul ferestrei scrie deja firma: numele din bară rămâne sub fereastră, titlul e liber, iar fereastra își păstrează înălțimea.
        expect(pagina.locator(".fereastra-antet .fir-firma")).to_contain_text("Firmă cu denumire lungă")
        assert pagina.evaluate("""() => {
          const ov=document.querySelector('.fereastra-overlay');
          const deasupra=[...document.querySelectorAll('.fereastra-antet,.fereastra-corp h2')].some(e=>{ const r=e.getBoundingClientRect();
            for (let x=r.left+2;x<Math.min(r.right,innerWidth);x+=8) for (let y=r.top+2;y<r.bottom;y+=6)
              if (document.elementFromPoint(x,y)?.closest('[data-redeschide-firma]')) return true;
            return false; });
          return !deasupra && parseFloat(getComputedStyle(ov).paddingTop) <= 24;
        }""")
        return
    assert pagina.evaluate("""() => {
      const b=document.querySelector('[data-redeschide-firma]').getBoundingClientRect();
      return [...document.querySelectorAll('.fereastra-antet,.fereastra-corp h2')].every(e=>{
        const r=e.getBoundingClientRect();
        return Math.max(0,Math.min(b.right,r.right)-Math.max(b.left,r.left))*Math.max(0,Math.min(b.bottom,r.bottom)-Math.max(b.top,r.top))===0;
      }) && document.elementFromPoint(b.x+b.width/2,b.y+b.height/2).closest('[data-redeschide-firma]')!==null;
    }""")
    btn.focus()
    expect(btn).to_be_focused()


@pytest.mark.parametrize("op", ["reevaluare","lichidare"])
def test_AC424_1_o_singura_eroare_pe_operatie(pagina, op):
    pagina.evaluate("""async op => {
      const m=await import('/static/js/ecrane/operatiuni_ecran.js');
      const cadru=await import('/static/js/cadru.js');
      const corp=document.querySelector('#corp'); corp.className='fereastra-corp'; const f=document.createElement('div'); f.className='fereastra';
      corp.replaceWith(f); f.append(corp);
      await m.ecranOperatiuni(corp,{setInapoi(){},mergi:(n,fn)=>fn(corp),titluCurent:()=>''},{id:1},{op});
      cadru.baraDeJos(f,corp,{renunta(){}});
    }""", op)
    b = pagina.locator("#op-trimite")
    expect(b).to_be_attached()
    b.evaluate("(el)=>el.click()")
    field=pagina.locator("#op-operatie")
    msg=pagina.locator(".msg-eroare[data-camp='op-operatie']")
    expect(msg).to_be_visible(timeout=1400)
    assert msg.get_attribute("id") in field.get_attribute("aria-describedby").split()
    from re import findall, IGNORECASE
    assert len(findall(r"completează\s*:\s*operație",pagina.locator(".fereastra").inner_text(),IGNORECASE))==1


def test_AC911_istoric_si_comparatie(pagina):
    pagina.evaluate("""async () => (await import('/static/js/ecrane/firme.js')).ecranStatEmis(
       corp,{deschide:(n,fn)=>fn(corp)}, {id:1},2026,11,[{id:7,nume:'Salariat test',brut:5700,net:3450}])""")
    expect(pagina.get_by_role("button",name="Deschide PDF pentru tipărire")).to_have_count(2,timeout=1400)
    for s in ("5.000,00","3.000,00","5.500,00","3.300,00","5.700,00","3.450,00","Corecție documentată"):
        expect(pagina.locator("#se-tabel")).to_contain_text(s)
    pagina.get_by_role("button",name="Corectează").click()
    for s in ("5.500,00","3.300,00","5.700,00","3.450,00"):
        expect(pagina.locator(".pf-intro")).to_contain_text(s)


@pytest.mark.parametrize("rol",[("clienti","em"),("furnizori","pm")])
def test_AC912_sursa_si_adresa_manuala(pagina, rol):
    fel,prefix = rol
    pagina.route("**/partener-din-evidenta?**",lambda r:r.fulfill(json={"nume":"Partener din sold","adresa":"Adresă din factură",
            "oras":"Iași","surse":{"nume":"soldul partenerului","adresa":"ultima factură","oras":"ultima factură"}}))
    if fel == "clienti":
        pagina.evaluate("async () => (await import('/static/js/ecrane/emitere_ecran.js')).randeazaEmitere(corp,{},1)")
    else:
        pagina.evaluate("async () => (await import('/static/js/ecrane/facturi_ecran.js')).primitaManuala(corp,{},1,{})")
    pagina.evaluate("""pre => {
        document.querySelector('#'+pre+'-adresa').value='Manual';
        const c = document.querySelector('#'+pre+'-cui'); c.value='123456'; c.dispatchEvent(new Event('change'));
    }""",prefix)
    expect(pagina.locator("#"+prefix+"-oras")).to_have_value("Iași")
    expect(pagina.locator("#"+prefix+"-adresa")).to_have_value("Manual")
    sursa=pagina.locator("#em-cui-sursa" if fel=="clienti" else "#pm-adresa-sursa")
    expect(sursa).to_contain_text("soldul partenerului")
    expect(sursa).to_contain_text("ultima factură")


def test_AC688_mutatia_de_125_lei(pagina):
    r = pagina.evaluate("""async () => {
        const {desfasurareBrut} = await import('/static/js/ecrane/firme.js');
        const s = {brut_contractual:5000,brut:4815.34,cm_retineri:50};
        return [s,{...s,cm_retineri:175}].map(x => desfasurareBrut(x));
    }""")
    assert re.search(r"Rețineri CM: 50,00 lei", r[0])
    assert r[0].replace("50,00 lei","175,00 lei") == r[1]
    assert "5.000,00" in r[1] and "4.815,34" in r[1]




def test_AC928_cost_necunoscut_si_precizie(pagina):
    pagina.route("**/consum-ai?**",lambda r:r.fulfill(json={"randuri":[{"nume":"A","apeluri":2,"documente":1,"usd":"0.005"},
                                                                     {"nume":"B","apeluri":1,"documente":1,"usd":None}]}))
    pagina.evaluate("async () => (await import('/static/js/ecrane/consum_ai.js')).ecranConsum(corp)")
    expect(pagina.locator("#ai-consum tbody tr").first).to_contain_text("0,005")   # [17.5-Z24, AC928.1] virgula zecimală
    expect(pagina.locator("#ai-consum tbody tr").last).to_contain_text("cost necunoscut")


@pytest.mark.parametrize("caz",["goala","patru_note","necunoscut"])
def test_AC690_verificari_vizibile(pagina,caz):
    from core import tenant_stergere as ts
    detalii={k:0 for k,_ in ts.EVIDENTA_PUBLIC+ts.EVIDENTA_SCHEMA}
    if caz != "goala":
        detalii.update(inregistrari=4,artefacte_produse=1)
    ev=dict(detalii=detalii,nedecis=["etransport_trimiteri"] if caz=="necunoscut" else [],motive=[])
    raspuns=dict(nume="Firma martor",cui="123456",se_poate_sterge=caz=="goala",urme_de_pastrat={},
                 evidenta=ev,curatare=[],verificari=ts.verificari(ev),ce_dispare=[],
                 clienti_de_dezactivat=[],asistenti_de_dezactivat=[],confirmare_ceruta="123456")
    pagina.route("**/scoatere*",lambda r:r.fulfill(json=raspuns))
    pagina.evaluate("async () => (await import('/static/js/ecrane/firme.js')).ecranScoateFirma(corp,{}, {id:1})")
    baza=pagina.locator("#sf-verificari-baza")
    if caz=="goala":
        assert baza.text_content().count(": 0") == 5
    else:
        expect(baza).to_contain_text("Artefacte păstrate: 1")
        expect(pagina.locator("#sf-verificari-rest")).to_contain_text("Note contabile: 4")
    if caz=="necunoscut":
        expect(baza).to_contain_text("necunoscut")
    expect(pagina.locator("#sf-sterge")).to_have_count(1 if caz=="goala" else 0)


def test_AC426_documente_in_interfata(pagina):
    pagina.evaluate("""async () => {
      const m=await import('/static/js/ecrane/operatiuni_ecran.js');
      await m.ecranOperatiuni(corp,{setInapoi(){},mergi:(titlu,fn)=>fn(corp),titluCurent:()=>''}, {id:1}, {op:'lichidare'});
    }""")
    sel=pagina.locator("#op-operatie")
    sel.select_option("incepere")
    expect(pagina.locator("#op-inventar")).to_be_visible()
    expect(pagina.locator("#op-evaluare")).to_be_visible()
    expect(pagina.locator("#op-trimite")).to_have_text("Consemnează etapa")
    sel.select_option("vanzare_activ")
    expect(pagina.locator("#op-inventar")).to_be_hidden()
    expect(pagina.locator("#op-pret")).to_be_visible()


def test_AC915_note_moneda_si_mijloc_fix(pagina):
    pagina.route("**/facturi/previzualizare-lei", lambda r: r.fulfill(json={
        "ok":True,"curs":"5.3494","data_curs":"2026-11-17"}))
    pagina.evaluate("async () => (await import('/static/js/ecrane/facturi_ecran.js')).primitaManuala(corp,{},1,{})")
    pagina.route("**/verifica-cui/**", lambda r: r.fulfill(json={"gasit":False}))
    pagina.locator("#pm-cui").fill("403005055")
    pagina.locator("#pm-cui").dispatch_event("change")
    expect(pagina.locator("#pr-platitor")).to_be_attached()
    expect(pagina.locator("#pr-cont").locator("xpath=ancestor::label").locator(".oblig")).to_be_visible()
    pagina.locator("#pm-tara").fill("DE")
    pagina.locator("#pm-tara").dispatch_event("change")
    pagina.locator("#pm-data").fill("2026-11-18")
    pagina.locator("#pm-moneda").select_option("EUR")
    pagina.locator('.pm-camp[data-c="cont"]').first.fill("371")
    pagina.locator('.pm-camp[data-c="cantitate"]').first.fill("1")
    pagina.locator('.pm-camp[data-c="pret_unitar"]').first.fill("1000")
    pagina.locator('[data-natura="bunuri"]').click()
    rez = pagina.locator("#pm-ic-natura-efect")
    expect(rez).to_contain_text("371 = 401 5.349,40")
    expect(rez).to_contain_text("4426 = 4427 1.123,37")
    pagina.locator('.pm-camp[data-c="cont"]').first.fill("2131")
    expect(rez).to_contain_text("2131 = 404 5.349,40")



def test_AC915_confirmarea_documentului_validat(pagina):
    pagina.route("**/facturi/numerotare?**", lambda r:r.fulfill(json={"cote_permise":[0,21]}))
    pagina.route("**/facturi-primite/manual", lambda r:r.fulfill(json={
        "contare":{"inregistrare_id":47,"linii":[{"debit":"2131","credit":"404","suma":"5349.40"},
                                               {"debit":"4426","credit":"4427","suma":"1123.37"}]},
        "mijloace_fixe":[{"cod":"MF-01","denumire":"Utilaj de probă","valoare":"5349.40"}]}))
    pagina.evaluate("async () => (await import('/static/js/ecrane/facturi_ecran.js')).primitaManuala(corp,{},1,{})")
    pagina.locator("#pm-data").fill("2026-11-18")
    expect(pagina.locator("#pm-l1-cota option[value='0']")).to_be_attached()
    for id_, val in [("pm-tara","DE"),("pm-cui","DE944"),("pm-furnizor","Firma test"),("pm-adresa","Strada 1"),
                     ("pm-oras","Berlin"),("pm-numar","47")]:
        pagina.locator("#"+id_).fill(val)
        pagina.locator("#"+id_).dispatch_event("change")
    for camp,val in [("descriere","Utilaj de probă"),("um","buc"),("cantitate","1"),("pret_unitar","5349.40"),("cont","2131")]:
        pagina.locator(f'.pm-camp[data-c="{camp}"]').first.fill(val)
    pagina.locator("#pm-l1-cota").select_option("0")
    pagina.locator('[data-natura="bunuri"]').click()
    pagina.locator("#pm-valideaza").click()
    pagina.locator("#ca-ok").click()
    mesaj = pagina.locator("#pr-zona")
    for text in ("Factură primită validată", "2131 = 404 5.349,40", "4426 = 4427 1.123,37", "MF-01", "Utilaj de probă"):
        expect(mesaj).to_contain_text(text)
    expect(mesaj).not_to_contain_text("Cheltuiala creată")


def test_AC688_disponibilul_din_registrul_inventar(pagina):
    pagina.route("**/rip/inventar/**",lambda r:r.fulfill(json={"data_referinta":"2026-11-30","banca":125,"casa":75,"disponibilitati":200,
        "total_creante":0,"total_datorii":0,"total_mijloace_fixe":0,"total_activ":200,"activ_net":200}))
    pagina.evaluate("""async () => {
        const {ecranRip} = await import('/static/js/ecrane/rip_ecran.js');
        await ecranRip(document.querySelector('#corp'),{}, {id:1}, {an:2026,luna:11});
    }""")
    pagina.locator("#r-inv").click()
    expect(pagina.get_by_text(re.compile("Total disponibil în bancă și casă: 200,00 lei"))).to_be_visible()
