"""Recepție Z21 în Chromium. Modulele JS sunt cele din arbore, răspunsurile HTTP sunt sintetice."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.fixture(scope="module")
def navigator_z21():
    with sync_playwright() as pw:
        executable = os.environ.get("ICONTA_CHROMIUM")
        options = {"executable_path": executable} if executable else {}
        with pw.chromium.launch(**options) as browser:
            yield browser


@pytest.fixture(params=[(603,600),(1366,768),(1920,1080)], ids=["603x600","1366x768","1920x1080"])
def ecran_z21(navigator_z21, request):
    static = Path(os.environ.get("ICONTA_RADACINA_PRODUS") or Path(__file__).resolve().parents[2]) / "static"
    with navigator_z21.new_context(viewport={"width": request.param[0], "height": request.param[1]}, service_workers="block") as ctx:
        page = ctx.new_page()
        page.set_default_timeout(2200)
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
                # Expunem punctul privat apelat de fereastră, cu implementarea produsului din arborele ales.
                internes = {"firme.js":["ecranBilant", "ecranBanca"], "facturi_ecran.js":["primitaDetaliu","detaliiFactura"],
                            "emitere_ecran.js":["formularEmitere"], "cabinet.js":["randeazaListaConsultanta"],
                            "migrare.js":["formularVectorFirma"]}
                if f.name in internes:
                    code = f.read_text()
                    nume = [n for n in internes[f.name] if re.search(r"(?m)^(?:async )?function "+n+r"\(",code)]
                    route.fulfill(content_type="text/javascript",body=code+"\nexport {"+",".join(nume)+"};")
                else:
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
          let activ; const pas = (titlu, randare) => { activ=randare; corp.dataset.pas = titlu; return randare(corp); };
          window.nav = { deschide:pas, mergi:pas, reiaPasul:()=>activ(corp), setInapoi:()=>{}, seteazaLuna:()=>{}, lunaCurenta:()=>({an:2026,luna:11}) };
          sessionStorage.setItem('iconta_user',JSON.stringify({rol:'admin',poate_pregati:true,poate_valida:true}));
        }""")
        date["/tenants"] = {"tenants": [{"id": 1, "nume": "Firma sintetică", "regim_contabil": "dubla"}]}
        expect.set_options(timeout=1600)
        yield page, date, cereri
        assert not erori, erori


def componenta(pg, modul, expresie):
    pg.evaluate("async () => { const m=await import('/static/js/ecrane/"+modul+".js'); return "+expresie+"; }")


def test_AC869_legaturile_in_card(ecran_z21):
    pg, _, _ = ecran_z21
    componenta(pg,"operatiuni_ecran",'m.ecranOperatiuni(corp,nav,{id:1},{op:"productie",operatie:"obtinere"})')
    zona=pg.locator("#op-productie-legaturi")
    expect(zona).to_be_visible()
    for nume in ["consum","manopera","energie","reteta"]:
        camp=zona.locator("#op-prod-"+nume)
        expect(camp).to_be_visible()
        assert camp.evaluate("""e=>!e.closest('.bara-fixa') && e.getBoundingClientRect().right<=innerWidth+1""")
    expect(pg.locator(".bara-fixa select")).to_have_count(0)


def test_AC939_data_obligatorie_credit(ecran_z21):
    pg, date, cereri = ecran_z21
    ruta="/tenants/1/nota-credit"
    date[ruta]={"ok":True,"inregistrare_id":7,"nota_eticheta":"nr. crt. 1","linii":[]}
    componenta(pg,"operatiuni_ecran",'m.ecranOperatiuni(corp,nav,{id:1},{op:"credit",operatie:"plata"})')
    pg.locator("#op-tip").select_option("scurt")
    for k,v in {"rata":"1000","dobanda":"200","comision":"50","descriere":"Plata ratei"} .items():
        pg.locator("#op-"+k).fill(v)
    pg.locator("#op-data").fill("")
    buton=pg.locator("#op-trimite")
    if buton.is_enabled(): buton.click()
    assert not any(m=="POST" and p==ruta for m,p,_ in cereri)
    pg.locator("#op-data").fill("2026-09-10")
    buton.click()
    expect(pg.locator(".fereastra")).to_contain_text("Notă generată")
    corpuri=[json.loads(b) for m,p,b in cereri if m=="POST" and p==ruta]
    assert len(corpuri)==1 and corpuri[0]["data"]=="2026-09-10"


@pytest.mark.parametrize("activ",[True,False],ids=["active","stocuri"])
def test_AC614_continua_refuz_reincercare_descarcare(ecran_z21,activ):
    pg,date,cereri=ecran_z21
    date["/declaratii/tipuri"]={"tipuri":["d406"],"periodicitate":{"d406":"lunar"}}
    date["/tenants/1/firma-profil/date"]={"profil":{}}
    date["/coada"]={"grupe":[]}
    componenta(pg,"declaratii",'m.randeazaDeclaratii(corp,nav,{tenant_id:1,nume:"Firma"})')
    pg.locator("#dec-tip").select_option("d406_active" if activ else "d406_stocuri")
    if activ:
        pg.locator("#dec-d406-an").fill("2025")
    else:
        pg.locator("#dec-d406-de-la").fill("2025-03-01")
        pg.locator("#dec-d406-pana-la").fill("2025-03-31")
    ruta="/tenants/1/d406/"+("active-anual" if activ else "stocuri-cerere")
    date[ruta]=(422,{"detail":"Lipsește jurnalul perioadei"})
    pg.locator("#dec-continua").click()
    expect(pg.locator("#corp")).to_contain_text("Lipsește jurnalul perioadei")
    expect(pg.locator("#dec-continua")).to_be_enabled()
    date[ruta]={"calendar":"lunar","active":2,"fisiere":[{"de_la":"2025-03-01","pana_la":"2025-03-31"}],
                "nume":"cerere.xml","xml_b64":"PHgvPg==","validari":[{"stare":"valid","nume":"cerere.xml"}]}
    pg.locator("#dec-continua").click()
    expect(pg.locator("#corp")).to_contain_text("Pasul 2 din 2")
    expect(pg.locator("#dec-d406-livrare")).to_contain_text("fără erori")
    expect(pg.get_by_text("Descarcă XML",exact=True)).to_be_visible()
    assert len([p for m,p,_ in cereri if m=="POST" and p==ruta])==2


@pytest.mark.parametrize("ong",[True,False],ids=["asociatie","srl"])
def test_AC863_vector_import(ecran_z21,ong):
    pg,date,_=ecran_z21
    date["/tenants/1/vector"]={"ok":True,"ong":ong,"cui":"1234","regim_fiscal":"nonprofit" if ong else "profit"}
    componenta(pg,"migrare",'m.formularVectorFirma(corp,nav,{tenant_id:1,nume:"Firma",tip_firma:"pj"})')
    expect(pg.get_by_text("Organizație nonprofit (CF art. 15)",exact=True)).to_have_count(int(ong))
    expect(pg.locator('[data-v="profit"]')).to_be_visible()


@pytest.mark.parametrize("n",[0,1],ids=["gol","populat"])
def test_AC784_lista_consultanta(ecran_z21,n):
    pg,_,_=ecran_z21
    f=[{"nume":"Prima firmă","cui":"123","masuri":2,"economie":100}] if n else []
    pg.evaluate("""async card=>{const {creeazaNavigator}=await import('/static/js/navigator.js');
      const root=document.createElement('div');document.body.replaceChildren(root);const n=creeazaNavigator(root,()=>{});
      const {randeazaListaConsultanta}=await import('/static/js/ecrane/cabinet.js');
      n.deschide('Consultanță fiscală',c=>randeazaListaConsultanta(c,n,'consultanta',card),{nivel:'cabinet'});}""",{"n":n,"firme":f})
    expect(pg.locator("#cc-lista")).to_be_visible()
    assert pg.locator(".fereastra-corp").inner_text().count("Consultanță fiscală")==1
    expect(pg.locator("#cc-lista")).to_contain_text("Prima firmă" if n else "Nicio firmă cu măsuri care se aplică.")


@pytest.mark.parametrize("serie,tip", [("F1A","factura"),("","factura"),("BA","borderou")])
def test_AC789_AC452_detaliu_document_primit(ecran_z21,serie,tip):
    pg,date,_=ecran_z21
    f={"id":8,"serie":serie,"numar":14,"directie":"primita","tip":tip,"status":"primita","total":120,"data":"2026-09-10","linii":[]}
    date.update({"/tenants/1/facturi":{"facturi":[f]},"/tenants/1/facturi/8":f})
    componenta(pg,"facturi_ecran","m.randeazaFacturi(corp,nav,1,{})")
    pg.locator("#fac-istoric").click()
    pg.locator(".fac-frand-btn").click()
    expect(pg.locator("h2.pf-titlu")).to_contain_text(serie+" nr. 14" if serie else "14")
    if not serie: assert "nr." not in pg.locator("h2.pf-titlu").inner_text()
    expect(pg.locator("#fd-sterge")).to_have_text("Șterge borderoul" if tip=="borderou" else "Șterge factura")
    expect(pg.locator("#fd-corectie-tva")).to_have_count(int(tip=="factura"))


def date_firma(date,tip="srl",baza="OMFP 1802"):
    date.update({"/tenants/1/firma-profil/date":{"profil":{"tip_firma":tip,"baza_contabila":baza,"inchidere_lunara_121":False},"lipsuri":[]},
                 "/tenants/1/vector":{"platitor_tva":False,"regim_fiscal":"profit","operatiuni_ic":False},"/tenants/1":{"nume":"Firma"},
                 "/tenants/1/asociati":{"asociati":[]},"/tenants/1/tva-incasare":{"perioade":[]}})


@pytest.mark.parametrize("ong",[True,False],ids=["ong","srl"])
def test_AC857_inchiderea_in_evidenta_firmei(ecran_z21,ong):
    pg,date,_=ecran_z21
    date_firma(date,baza="ONG" if ong else "OMFP 1802")
    componenta(pg,"date_firma","m.randeazaDateFirma(corp,nav,1)")
    pg.locator('button[data-fila=evidenta]').click()
    camp=pg.locator('label[for=df-inchidere_lunara_121]')
    expect(camp).to_be_visible()
    assert camp.inner_text().endswith("1211 și 1213" if ong else "121")


def test_AC943_sectiune_regimuri_scroll(ecran_z21):
    pg,date,cereri=ecran_z21
    date_firma(date)
    pg.evaluate("""async()=>{const {creeazaNavigator}=await import('/static/js/navigator.js');
      const root=document.createElement('div');document.body.replaceChildren(root);const n=creeazaNavigator(root,()=>{});
      const {randeazaDateFirma}=await import('/static/js/ecrane/date_firma.js');
      n.deschide('Date firmă',c=>randeazaDateFirma(c,n,1));}""")
    pg.locator('button[data-fila=tva_incasare]').click()
    panou=pg.locator('#df-fila-tva_incasare')
    pg.locator("#df-salveaza").click()
    expect(pg.locator("#df-msg")).to_contain_text("salvat")
    assert any(m=="POST" and ruta=="/tenants/1/firma-profil/date" for m,ruta,_ in cereri)
    campuri=panou.locator('input:visible:not(.alegere-sursa),select:visible:not(.alegere-sursa),button:visible')
    assert campuri.count()>0
    for camp in campuri.all():
        camp.scroll_into_view_if_needed()
        geom=camp.evaluate("""e=>{const r=e.getBoundingClientRect(); let y=r.top,b=r.bottom,sc=0,par=[];
          for(let a=e.parentElement;a;a=a.parentElement){const s=getComputedStyle(a);
            if(/auto|scroll|hidden|clip/.test(s.overflowY)){
              const q=a.getBoundingClientRect();y=Math.max(y,q.top);b=Math.min(b,q.bottom);
              if(/auto|scroll/.test(s.overflowY)&&a.scrollHeight>a.clientHeight+1)sc++;par.push([a.tagName,a.className,s.overflowY,Math.round(q.height),a.scrollHeight,a.clientHeight]);
            }}
          return [e.id,e.tagName,e.className,b-y,r.height,sc,par];}""")
        assert geom[3]>=geom[4]-1 and geom[4]>=15 and geom[5]<=1,geom


@pytest.mark.parametrize("simpla",[True,False],ids=["simpla-neplatitor","dubla-platitor"])
def test_AC872_factura_primita_si_cont_implicit(ecran_z21,simpla):
    pg,date,_=ecran_z21
    date_firma(date,tip="pfa" if simpla else "srl")
    componenta(pg,"date_firma","m.randeazaDateFirma(corp,nav,1)")
    assert pg.locator("#df-cont_venit").count()==int(not simpla)
    p={"parsabila":True,"numar":"RT 114","firma_platitoare_tva":not simpla,"cont_sugerat":"628",
       "linii":[{"denumire":"Serviciu","cantitate":1,"suma":100,"cont_propus":"628"}],"statut_furnizor":{}}
    componenta(pg,"facturi_ecran","m.primitaDetaliu(corp,nav,1,"+json.dumps(p)+","+json.dumps({"simpla":simpla,"centre":[]})+")")
    assert pg.locator("#pr-natura:visible").count()==int(simpla)
    assert pg.locator("#pr-cont:visible").count()==int(not simpla)
    assert pg.locator(".pr-cont-linie:visible").count()==int(not simpla)
    assert pg.locator(".pr-dest:visible").count()==int(not simpla)
    if simpla:
        assert "D300" not in pg.locator("#corp").inner_text()


def test_AC945_sursele_notei(ecran_z21):
    pg,date,_=ecran_z21
    surse=["plata_factura","raport_z","sursa_viitoare"]
    date.update({"/tenants/1/jurnal":{"note":[{"id":i+1,"data":"2026-09-10","document":"Doc","descriere":f"Operațiune {i}",
        "status":"ciorna","derivata":{"fel":k,"unde":"În document"},"linii":[{"debit":"401","credit":"5121","suma":100}]} for i,k in enumerate(surse)]},
        "/tenants/1/centre-cost":{"centre":[]},"/tenants/1/perioade-blocate":{"blocate":[]}})
    componenta(pg,"firme","m.ecranJurnal(corp,nav,{id:1,nume:'Firma'},{an:2026,luna:9})")
    for x in ["din plata facturii","din raportul Z","din document"]:
        expect(pg.locator("#corp")).to_contain_text(x)
    for x in surse: assert x not in pg.locator("#corp").inner_text()


@pytest.mark.parametrize("ok",[True,False],ids=["valid","erori"])
def test_AC976_verdictul_in_vedere_la_tabel_lung(ecran_z21,ok):
    pg,date,_=ecran_z21
    randuri=[{"formular":"F10","cod":str(i),"denumire":f"Rând test {i}","doi_ani":True,"an_precedent":0,"an_curent":i} for i in range(90)]
    date.update({"/tenants/1/categorie-marime":{"categorie":"mica"},
        "/tenants/1/bilant-an-precedent":{"lipsa":[],"sursa":{"F10":"primul_exercitiu"},"de_completat":[],"afirmatie":{"motiv":"Primul exercițiu"}},
        "/tenants/1/s1005-valideaza":{"ok":ok,"erori":"" if ok else "E1","randuri":randuri}})
    componenta(pg,"firme","m.ecranBilant(corp,nav,{id:1})")
    pg.locator("#bl-tip").select_option("s1005")
    pg.locator("#bl-val").click()
    verdict=pg.locator("#bl-rez > p").first
    expect(verdict).to_contain_text("Validare fără erori" if ok else "Erori la validare")
    assert verdict.evaluate("""e=>{let r=e.getBoundingClientRect();return r.top>=0 && r.bottom<=innerHeight+1}""")
    expect(pg.locator("#bl-randuri tbody tr")).to_have_count(90)
    expect(pg.locator("#bl-precedent")).to_contain_text("Primul exercițiu")


def test_AC947_ajutorul_ferestrei(ecran_z21):
    pg,_,_=ecran_z21
    ferestre={"Model factură":"F048","Audit":"F292","Alege facturile":"F073","Conturile bancare ale firmei":"F011",
              "Din factură":"F044","Configurează magazinul":"F102","Mișcări, fișe de magazie":"F089",
              "De unde vin cifrele":"F279","Înainte de preluare în iConta.eu":"F183","Plan de conturi":"F280",
              "Fișa: produs":"F089","Fișa altei funcții":None}
    pg.evaluate("""async()=>{const {creeazaNavigator}=await import('/static/js/navigator.js');
      const root=document.createElement('div');document.body.replaceChildren(root);window.navTest=creeazaNavigator(root,()=>{});}""")
    for t,f in ferestre.items():
        pg.evaluate("""t=>navTest.deschide(t,c=>{c.innerHTML='<h2></h2><p>Detaliu <button class="ajutor-btn" data-ajutor="F001">?</button></p>';c.firstChild.textContent=t;})""",t)
        h=pg.locator(".fereastra-corp h2").last
        expect(h).to_contain_text(t)
        if f: expect(h.locator(".ajutor-btn")).to_have_attribute("data-ajutor",f)
        else: expect(h.locator(".ajutor-btn")).to_have_count(0)


def test_AC853_refuz_emitere_document_inchis_apoi_factura_noua(ecran_z21):
    pg,date,cereri=ecran_z21
    urmator=[114]
    def numerotare(_):
        return {"configurata":True,"serie":"RT","urmator_numar":urmator[0],"scadenta_zile":30,
                "platitor_tva":False,"cote_permise":[0],"cont_venit_implicit":"704"}
    ruta="/tenants/1/facturi/emite"
    date.update({"/tenants/1/facturi/numerotare":numerotare,"/tenants/1/vector":{"platitor_tva":False},
        "/tenants/1/produse/potriveste":{},"/tenants/1/articole":{"articole":[]},"/tenants/1/centre-cost":{"centre":[]},
        ruta:(422,{"detail":"Perioada este închisă."})})
    componenta(pg,"emitere_ecran","nav.deschide('Emite factură', c=>m.randeazaEmitere(c,nav,1))")
    for camp,val in {"cui":"12345","nume":"Client de probă","adresa":"Strada A 1","l0-descriere":"Consultanță",
                     "l0-cantitate":"1","l0-pret_unitar":"100","l0-um":"oră"}.items():
        pg.locator("#em-"+camp).fill(val)
    pg.locator('button[data-fila="tva"]').click()
    pg.locator("#em-oras").fill("Iași")
    pg.locator("#em-judet").select_option("IS")
    pg.locator('button[data-fila="factura"]').click()
    pg.locator("#em-emite").click()
    expect(pg.locator("#corp")).to_contain_text("Perioada este închisă.")
    expect(pg.locator("#em-nume")).to_be_editable()
    urmator[0]=115
    date[ruta]={"id":16,"serie":"RT","numar":"RT-114","total":100,"moneda":"RON","tip":"factura"}
    pg.locator("#em-emite").click()
    expect(pg.locator("#em-emisa-nr")).to_contain_text("RT nr. 114")
    expect(pg.locator("#em-emisa-nr")).to_contain_text("urmează")   # AC206: numărul următor rămâne vizibil, lângă documentul emis
    expect(pg.locator("#em-numar")).to_contain_text("115")
    for sel in ["#em-nume","#em-data","#em-l0-descriere","#em-judet","#em-tipop"]:
        expect(pg.locator(sel)).to_be_disabled()
    pg.locator("#em-factura-noua").click()
    expect(pg.locator("#em-nume")).to_be_editable()
    expect(pg.locator("#em-nume")).to_have_value("")
    expect(pg.locator("#em-numar")).to_be_visible()
    expect(pg.locator("#em-numar")).to_contain_text("115")
    assert len([r for r in cereri if r[0]=="POST" and r[1]==ruta])==2


@pytest.mark.parametrize("simpla",[True,False],ids=["pfa","srl"])
def test_AC872_propunere_comision_banca(ecran_z21,simpla):
    pg,date,_=ecran_z21
    date["/tenants/1/banca/reconciliere"]={"linii":[{"id":10,"data":"2026-03-05","descriere":"Comision extras","suma":10,"tip":"plata","status":"nou",
        "nota_propusa":{"debit":"627","credit":"5121"},"alocari":{}}]}
    componenta(pg,"firme","m.ecranBanca(corp,nav,"+json.dumps({"id":1,"regim_contabil":"simpla" if simpla else "dubla"})+")")
    expect(pg.locator("#corp")).to_contain_text("comision bancar" if simpla else "627 = 5121")
    if simpla:
        assert not re.search(r"\b(627|5121)\b",pg.locator("#corp").inner_text())


def test_AC857_linia_ong_fara_repartizare(ecran_z21):
    pg,date,_=ecran_z21
    data={"id":5,"data":"2026-03-10","document":"Doc 1","descriere":"Materiale","status":"ciorna",
          "linii":[{"debit":"602","credit":"401","suma":100}],
          "ong_linii":[{"linie_id":4,"debit":"602","credit":"401","suma":100,"activitate":None}]}
    date.update({"/tenants/1/jurnal":{"note":[data]},"/tenants/1/centre-cost":{"centre":[]},"/tenants/1/perioade-blocate":{"blocate":[]}})
    componenta(pg,"firme","m.ecranJurnal(corp,nav,{id:1,nume:'Asociație'},{an:2026,luna:3})")
    pg.locator(".tn-deschide").click()
    mesaj=pg.locator("[data-ong-mesaj]")
    expect(mesaj).to_be_visible()
    for et in ["1211","1213","Nu","nu generează nota de închidere"]: expect(mesaj).to_contain_text(et)


def test_AC457_cifrele_reflecta_filtrele_din_jurnal(ecran_z21):
    from urllib.parse import parse_qs, urlsplit
    pg,date,_=ecran_z21
    def raspuns(req):
        q=parse_qs(urlsplit(req.url).query)
        randuri=[{"id":i,"nivel":"cabinet","clasa":cl,"moment":"2026-09-10","descriere":ce,"autor":"sistem"}
                 for i,cl,ce in [(1,"D","a înregistrat o ieșire din stoc"),(2,"A","a exportat dosarul")]]
        if "fel" in q: randuri=[r for r in randuri if q["fel"][0] in r["descriere"]]
        return {"randuri":randuri,"total":len(randuri),"pe_clasa":{k:sum(r["clasa"]==k for r in randuri) for k in "AD"}}
    date["/jurnal-actiuni"]=raspuns
    componenta(pg,"activitate_cabinet","m.randeazaActivitateCabinet(corp,nav)")
    expect(pg.locator(".ac-cifra").first).to_have_text("2")
    pg.locator("#ja-fel").fill("stoc")
    expect(pg.locator("#ja-numar")).to_contain_text("1 eveniment")
    assert pg.locator(".ac-cifra").all_inner_texts()==["1","1","0"]
    pg.locator("#ja-de-la").fill("2025-01-01")
    expect(pg.locator(".ac-per-on")).to_have_count(0)
    pg.locator("#ja-fel").fill("inexistent")
    expect(pg.locator("#ja-lista")).to_contain_text("Niciun eveniment")
    assert pg.locator(".ac-cifra").all_inner_texts()==["0","0","0"]


def test_AC614_raport_mixt_pe_fisiere(ecran_z21):
    pg,date,_=ecran_z21
    date["/declaratii/tipuri"]={"tipuri":["d406"],"periodicitate":{"d406":"lunar"}}
    date["/tenants/1/firma-profil/date"]={"profil":{}}
    date["/coada"]={"grupe":[]}
    componenta(pg,"declaratii",'m.randeazaDeclaratii(corp,nav,{tenant_id:1,nume:"Firma"})')
    pg.locator("#dec-tip").select_option("d406_stocuri")
    pg.locator("#dec-d406-de-la").fill("2025-01-01")
    pg.locator("#dec-d406-pana-la").fill("2025-03-31")
    fs=[{"nume":f"L{i}.xml","de_la":f"2025-0{i}-01","pana_la":f"2025-0{i}-28"} for i in [1,2,3]]
    date["/tenants/1/d406/stocuri-cerere"]={"calendar":"lunar","fisiere":fs,"nume_zip":"stocuri.zip","zip_b64":"UEs=",
        "validari":[{"nume":"L1.xml","stare":"valid"},{"nume":"L2.xml","stare":"erori","erori":"E1"},{"nume":"L3.xml","stare":"gri"}]}
    pg.locator("#dec-continua").click()
    rez=pg.locator("#dec-d406-livrare")
    for mes in ["L1.xml: validat fără erori","L2.xml: erori","E1","L3.xml: neverificat"]: expect(rez).to_contain_text(mes)
    expect(rez.get_by_text("Descarcă arhiva ZIP",exact=True)).to_be_visible()


def test_AC614_perioada_lunara_urmeaza_fluxul_declaratiilor(ecran_z21):
    pg,date,cereri=ecran_z21
    date["/declaratii/tipuri"]={"tipuri":["d406"],"periodicitate":{"d406":"lunar"}}
    date["/tenants/1/firma-profil/date"]={"profil":{}}
    date["/coada"]={"grupe":[]}
    date["/declaratii/d406/valideaza"]=(422,{"detail":"Luna de probă"})
    componenta(pg,"declaratii",'m.randeazaDeclaratii(corp,nav,{tenant_id:1,nume:"Firma"})')
    pg.locator("#dec-tip").select_option("d406")
    pg.locator("#dec-continua").click()
    expect(pg.locator("#corp")).to_contain_text("Luna de probă")
    assert any(m=="POST" and p=="/declaratii/d406/valideaza" for m,p,_ in cereri)
    assert not any(m=="POST" and p.startswith("/tenants/1/d406/") for m,p,_ in cereri)
