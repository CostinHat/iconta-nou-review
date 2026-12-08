"""S7. Fiecare caz are o singură identitate REAL. Nu generăm și nu trimitem documente."""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, home, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"
REG = json.loads((Path(__file__).resolve().parents[2] / "core/catalog_ecrane.json").read_bytes())
DIM = [(603, 590), (1366, 768)]


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.3"),(1366,768,"b.4")])
def test_ac376_1_note_din_detalii(browser,lat,h,pas):
    with sesiune_izolata(browser, SEF, lat,h) as c, c.new_page() as pg, verdict_real(pas):
        note = [dict(nota_id=i, data="2026-10-22", eticheta="Nota martor%03d" % i) for i in range(51)]
        card = dict(id=1,tenant_id=105779,stare="aprobata",tip="d394",perioada="2026-10",gata_de_depus=False,
                    fel="declaratie",depasita=True,surse_nevalidate="Surse nevalidate",surse_note=note)
        pg.route("**/coada",lambda r:r.fulfill(json={"coada":[card]}))
        pg.route("**/eu/patru-ochi",lambda r:r.fulfill(json={"activ":True,"efectiv":True}))
        home(pg)
        pg.locator('button.cab-card:has([data-cheie="validat"])').click()
        w = window(pg)
        intrare = w.locator("#val-cauta")
        titlu = w.locator("details:has(.val-surse-note) > summary")
        expect(titlu).to_have_text("Note în ciornă (51)")
        intrare.fill("zzxy98765")
        assert titlu.text_content() == "Note în ciornă (0 din 51)"
        intrare.fill("martor017")
        expect(titlu).to_be_visible()
        titlu.press("Enter")
        btn = w.locator(".val-surse-note button:visible")
        expect(btn).to_have_count(1)
        expect(btn).to_contain_text("martor017")
        intrare.fill("martor038")
        expect(btn).to_have_count(1)
        expect(btn).to_contain_text("martor038")
        intrare.fill("")
        expect(btn).to_have_count(51)
        expect(titlu).to_have_text("Note în ciornă (51)")


@pytest.mark.parametrize("pas", ["b.5"])
def test_ac377_1_inapoi(browser,pas):
    with sesiune_izolata(browser, SEF) as c, c.new_page() as pg, verdict_real(pas):
        firm(pg,F1,"facturi")
        w = window(pg)
        w.locator("#fac-primite").click()
        w.locator("#fp-spv").get_by_text("Deschide Conectare SPV",exact=True).click()
        expect(w.locator(".nav-inapoi-la")).to_contain_text("Facturi primite")
        for lat,h in DIM:
            pg.set_viewport_size({"width":lat,"height":h})
            antet = w.locator(".fereastra-antet")
            expect(antet.locator(".fir-firma-nume")).to_have_text(F1)
            assert antet.inner_text().count(F1)==1 and incape(antet)
        w.locator(".nav-inapoi-la").click()
        expect(w.locator("#fp-manual")).to_be_visible()


def incape(antet):
    m = antet.evaluate("""e => {
        const b = e.getBoundingClientRect();
        return [...e.querySelectorAll('.fir-firma-nume, .fir-firma-cui, .nav-inapoi-la, .fir-acum')].map(t=>{
          const r = document.createRange(); r.selectNodeContents(t);
          const a = t.getBoundingClientRect();
          return [t.className,t.clientWidth||a.width,t.scrollWidth||a.width,a.width>0 && [...r.getClientRects()].every(x=>
             x.left>=Math.max(a.left,b.left)-1 && x.right<=Math.min(a.right,b.right)+1 &&
             x.top>=b.top-1 && x.bottom<=b.bottom+1)];
        })
    }""")
    print("ANTET",m,flush=True)
    return bool(m) and all(l<=w+1 and ok for _,w,l,ok in m)


@pytest.mark.parametrize("pas", ["b.6"])
def test_c291_cabinet(browser,pas):
    with sesiune_izolata(browser,SEF) as c, c.new_page() as pg, verdict_real(pas):
        home(pg)
        pg.locator('button.cab-card:has([data-cheie="validat"])').click()
        antet = window(pg).locator(".fereastra-antet")
        expect(antet.locator(".fir-firma-nume")).to_be_visible()
        assert incape(antet)


@pytest.mark.parametrize("lat,h,pas",[(603,590,"b.7"),(1366,768,"b.8")])
def test_ac381_banca(browser,lat,h,pas):
    with sesiune_izolata(browser,SEF,lat,h) as c,c.new_page() as pg,verdict_real(pas):
        firm(pg,F1,"banca")
        w = window(pg)
        cauta = w.locator("#bk-cauta")
        cauta.fill("DANTE")
        w.get_by_role("radio",name="Puse deoparte",exact=True).click()
        expect(w.locator("#bk-numar")).to_contain_text(re.compile(r"1 din \d+"))
        expect(w.locator("#bk-dp-tabel tbody.tn-nota:visible")).to_have_count(1)
        gol = w.locator("#bk-nimic:visible,#bk-dp-nimic:visible")
        assert gol.count()==0
        cauta.fill("zzxy98765")
        expect(gol).to_have_count(1)
        cauta.fill("")
        expect(gol).to_have_count(0)
        expect(w.locator("#bk-dp-tabel tbody.tn-nota:visible")).to_have_count(2)


@pytest.mark.parametrize("lat,h,pas",[(603,590,"b.9"),(681,468,"b.10")])
def test_ac382_scadenta(browser,lat,h,pas):
    with sesiune_izolata(browser,SEF,lat,h) as c,c.new_page() as pg,verdict_real(pas):
        firm(pg,F1,"facturi")
        w = window(pg)
        w.locator("#fac-primite").click()
        w.locator("#fp-manual").click()
        data = w.locator("#pm-scadenta")
        expect(w.locator("#pm-moneda + .ds-lista button").first).to_be_visible()
        for x,y in [(lat,h),(1366,768)]:
            pg.set_viewport_size({"width":x,"height":y})
            data.evaluate("e=>e.scrollIntoView({block:'center'})")
            m = data.evaluate("""e=>{
              const a=e.getBoundingClientRect(),b=document.querySelector('#pm-moneda + .ds-lista button').getBoundingClientRect();
              return [Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left)),
                Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)),
                document.elementFromPoint(a.right-10,a.top+a.height/2)===e]; }""")
            print("SCADENTA",x,y,m,flush=True)
            assert m[0]*m[1]==0 and m[2],m


@pytest.mark.parametrize("lat,h,pas",[(603,590,"b.11"),(1366,768,"b.12")])
def test_ac383_serviciu(browser,lat,h,pas):
    with sesiune_izolata(browser,SEF,lat,h) as c,c.new_page() as pg,verdict_real(pas):
        firm(pg,F1)
        w = window(pg)
        w.locator("#firma-emite-direct").click()
        lista = w.locator("#em-l0-articol + .ds-lista")
        titlu = lista.locator(".ds-lista-titlu")
        titlu.click()
        # Orice articol real, inclusiv când testele de dinainte au adăugat alte articole.
        articol = lista.get_by_role("option").filter(has_not_text="fără articol (serviciu)").first
        expect(articol).to_be_visible()
        articol.click()
        sursa = w.locator("#em-l0-articol")
        expect(sursa).not_to_have_value("")
        titlu.click()
        filtru = lista.get_by_role("searchbox")
        filtru.fill("serviciu")
        opt = lista.get_by_role("option").filter(has_text="fără articol (serviciu)")
        assert opt.count()==1 and opt.is_visible(), "Lipsește opțiunea fără articol (serviciu)"
        lista.get_by_role("searchbox").press("Enter")
        expect(sursa).to_have_value("")
        expect(w.locator("#em-l0-fara-articol")).to_be_visible()


# Fără alegerea implicită a altui ecran, fără intervenții asupra DOM-ului produsului.
CAZURI = [
    ("Datele cabinetului (GDPR)", "gdpr", "#gdpr-motiv"),
    ("Clienți F1","cl",'[id^="cl-nume-"]'), ("Furnizori F1","fz",'[id^="fz-nume-"]'),
    ("Compensări F1","cz","#cz-data"), ("Registratură F1","rg","#rg-data"),
    ("Mijloace fixe F1","mf",'[id^="mf-catalog-"]'), ("Plan de conturi F1","pcf","#pcf-simbol"),
    ("Centre de cost F1","cc","#cc-nume"), ("Mișcări și fișe de magazie F1","cv","#cv-den"),
    ("Registrul de evidență fiscală F1","aj","#aj-suma"), ("Registrul-inventar F1","ri","#ri-cont"),
    ("Registre art. 321 F1","r3",'[id^="r3-partener_"]'), ("e-Transport F1","et","#et-ref"),
    ("Chei API","cheie","#set-cheie-nume"), ("Rapoarte comerciale F1","r-var","#r-var-nume"),
    ("Scadențar F1","sc","#sc-optin"), ("Solicitări client F1","sol","#sol-input"),
    ("Panou Admin — Invitații","inv","#inv-email")]


@pytest.mark.parametrize("nume,cheie,selector,pas", [(*r,"b."+str(i)) for i,r in enumerate(CAZURI,13)],ids=[r[1] for r in CAZURI])
def test_selectie(browser,nume,cheie,selector,pas):
    user = sql("select email from public.users where rol='superadmin' and activ=true order by id limit 1")[0][0] if cheie=="inv" else SEF
    with sesiune_izolata(browser,user) as c,c.new_page() as pg,verdict_real(pas):
        if cheie=="gdpr":
            pasi = next(f["pasi"] for e in REG for f in e.get("functii",[]) if f.get("id")=="setari.gdpr")
        else:
            pasi = next(e["pasi"] for e in REG if e["nume"]==nume)
        if nume.endswith(" F1"):
            firm(pg,F1,pasi[0]["click"].removeprefix("#fa-"))
            pasi = pasi[1:]
        else:
            home(pg)
        for p in pasi:
            elem = pg.locator(p["click"])
            if p.get("text"):
                elem = elem.filter(has_text=p["text"])
            elem.first.click()
        w = window(pg)
        camp = w.locator(selector).first
        camp.wait_for(state="attached")
        deschide = w.locator(f'[data-selectie="{cheie}"],[data-editeaza-rand="{cheie}"]').first
        assert not camp.is_visible() and deschide.is_visible(), (nume,selector)
        from scripts.verificator_design import selectie_initiala
        masura = selectie_initiala(pg,nume)
        assert masura["verdict"]=="TRECE",masura
        deschide.press("Enter")
        expect(camp).to_be_visible()
        assert selectie_initiala(pg,nume)["verdict"]=="PICĂ"
        if cheie in ("cl","fz","mf"):
            assert w.locator(selector).filter(visible=True).count()==1
        else:
            deschide.click()
            expect(camp).to_be_hidden()
        if cheie=="gdpr":
            expect(w.locator("#gdpr-cere")).to_be_hidden()
        if cheie=="cc":
            for zona,control in [("cc-raport","#cc-de"),("cc-bugete","#cc-an")]:
                w.locator(f'[data-selectie="{zona}"]').click()
                expect(w.locator(control)).to_be_visible()


@pytest.mark.parametrize("pas",["b.31"])
def test_r12_d177(browser,pas):
    with sesiune_izolata(browser,SEF) as c,c.new_page() as pg,verdict_real(pas):
        d177 = next(e for e in REG if e["nume"].startswith("Declarație D177 "))
        assert d177["firma"]=="F2" and " F2 " in d177["nume"]
        firm(pg,"F2 Profit Amortizare SRL","declaratii")
        w = window(pg)
        w.locator("li.ds-lista-rand").filter(has_text="D177").first.click()
        w.locator("#dec-continua").click()
        expect(w.locator('[id^="d177-"]').first).to_be_attached()


@pytest.mark.parametrize("pas",["b.32"])
def test_r12_rezultate(browser,pas):
    with sesiune_izolata(browser,SEF) as c,c.new_page() as pg,verdict_real(pas):
        rute = [e for e in REG if e["nume"] in ("Rezultate D394 din cabinet","Rezultate SPV din De validat")]
        assert len(rute)==2, "R12 trebuie să măsoare listele de rezultate deschise"
        from scripts.verificator_design import _pas
        for e in rute:
            home(pg)
            for p in e["pasi"]:
                _pas(pg,p)
            lista = pg.locator(".cautare-rez:visible")
            expect(lista).to_have_count(1)
            assert lista.evaluate("""e=>{
                const b=e.getBoundingClientRect();
                return b.left>=0 && b.right<=innerWidth && !!e.querySelector(".cautare-item");
            }""")


@pytest.mark.parametrize("pas",["b.33"])
def test_istoric_fara_facturi_in_luna_anterioara(browser,pas):
    with sesiune_izolata(browser,SEF) as c,c.new_page() as pg,verdict_real(pas):
        traseu = next(e["pasi"] for e in REG if e["nume"]=="Detaliu factură F1")
        assert any("istoric_cu_facturi" in p for p in traseu), "Un singur pas înapoi depinde de lună"
        from scripts.verificator_design import _pas
        import datetime
        pg.clock.set_fixed_time(datetime.datetime(2026,12,7,10))
        firm(pg,F1,"facturi")
        for p in traseu[1:]:
            _pas(pg,p)
        expect(window(pg).locator("#fd-pdf")).to_be_visible()


@pytest.mark.parametrize("ident,cheie,selector,pas", [
    ("import.plan_conturi","cont-import","#pc-simbol","b.34"),
    ("portal.pmesaje","mesaj-portal","#sol-input","b.35"),
])
def test_selectie_portal_si_import(browser,ident,cheie,selector,pas):
    f = next(f for e in REG for f in e.get("functii",[]) if f.get("id")==ident)
    user = sql("select email from public.users where rol='client' and activ=true order by id limit 1")[0][0] if ident.startswith("portal.") else SEF
    with sesiune_izolata(browser,user) as c,c.new_page() as pg,verdict_real(pas):
        pasi = f["pasi"]
        if user == SEF:
            firm(pg,F1,"import")
            pasi = pasi[1:]
        else:
            home(pg)
        for p in pasi:
            el = pg.locator(p["click"])
            if "text" in p:
                el = el.filter(has=pg.get_by_text(p["text"],exact=True))
            el.first.click()
        w = window(pg)
        camp = w.locator(selector)
        camp.wait_for(state="attached")
        buton = w.locator(f'[data-selectie="{cheie}"]')
        assert not camp.is_visible() and buton.is_visible(), ident
        from scripts.verificator_design import selectie_initiala
        for lat,h in DIM:
            pg.set_viewport_size({"width":lat,"height":h})
            assert selectie_initiala(pg,"ecran:"+ident)["verdict"]=="TRECE"
            buton.press("Enter")
            expect(camp).to_be_visible()
            assert selectie_initiala(pg,"ecran:"+ident)["verdict"]=="PICĂ"
            buton.click()
            expect(camp).to_be_hidden()


@pytest.mark.parametrize("pas",["b.36"])
def test_cota_articol_din_stoc(browser,pas):
    with sesiune_izolata(browser, SEF) as c, c.new_page() as pg, verdict_real(pas):
        def produse(r):
            raspuns = r.fetch()
            date = raspuns.json()
            date["produse"] = [dict(articol_id=i,din_stoc=True,denumire="Articol "+str(i),um="buc",
                                    propunere={"cota_tva":21,"document":"NIR de probă"}) for i in (8101,8102)]
            r.fulfill(response=raspuns,json=date)
        pg.route("**/tenants/*/produse",produse)
        firm(pg,F1,"produse")
        w = window(pg)
        sel = w.locator("#pr-cota-s8101")
        sel.wait_for(state="attached")
        deschide = w.locator('[data-selectie="cota-s8101"]')
        assert not sel.is_visible() and deschide.is_visible(), "Editorul TVA trebuie deschis la alegerea rândului"
        from scripts.verificator_design import selectie_initiala
        for lat,h in DIM:
            pg.set_viewport_size({"width":lat,"height":h})
            assert selectie_initiala(pg,"Produse F1")["verdict"]=="TRECE"
            deschide.click()
            expect(w.locator("#pr-cota-salveaza-s8101")).to_be_visible()
            expect(w.locator("#pr-cota-salveaza-s8102")).to_be_hidden()
            assert selectie_initiala(pg,"Produse F1")["verdict"]=="PICĂ"
            deschide.click()
        w.locator("#pr-propunere-alege-s8101").click()
        expect(sel).not_to_have_value("")
        expect(w.locator("#pr-cota-salveaza-s8101")).to_be_visible()
        expect(w.locator("#pr-cota-salveaza-s8102")).to_be_hidden()
