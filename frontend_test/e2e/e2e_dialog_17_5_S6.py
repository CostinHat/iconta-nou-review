"""AC375, AC376, AC377. F008, F019, F176. Tastatură, numărătoare și antet."""
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_V import verdict_real
from e2e_pilot_17_5_F157 import F1, home, window

SEF = "dovada.71507@sesiuneab.test"


def firma(pg):
    home(pg)
    w = window(pg)
    rand = pg.locator(".firmele-mele").get_by_role("row").filter(has=pg.get_by_text(F1, exact=True))
    rand.get_by_role("button", name="Deschide").click()
    expect(w.locator("#firma-emite-direct")).to_be_visible()
    return w


def capete(pg, primul, ultimul):
    expect(primul).to_be_visible()
    expect(ultimul).to_be_visible()
    primul.focus()
    expect(primul).to_be_focused()
    pg.keyboard.press("Shift+Tab")
    inapoi = ultimul.evaluate("e => e === document.activeElement")
    ultimul.focus()
    pg.keyboard.press("Tab")
    inainte = primul.evaluate("e => e === document.activeElement")
    assert inapoi and inainte, (inapoi, inainte)


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.197"),(1366,768,"b.198")])
def test_acces(browser, lat,h,pas):
    assert urlsplit(BAZA).hostname in ("localhost","127.0.0.1")
    with browser.new_context(viewport={"width":lat,"height":h},service_workers="block") as ctx, verdict_real(pas):
        pg = ctx.new_page()
        pg.goto(BAZA + "/")
        for s in ["#pagina-acces-btn", "#acces-intra", "#lg-cabinet"]:
            pg.locator(s).click()
        capete(pg, pg.locator("#login-inapoi"), pg.locator("#acc-inreg"))


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.199"),(1366,768,"b.200")])
def test_confirmarea_deasupra_firmei(browser, lat,h,pas):
    with sesiune_izolata(browser,SEF,lat,h) as ctx, ctx.new_page() as pg, verdict_real(pas):
        module = []
        pg.on("request",lambda r: module.append(r.url) if urlsplit(r.url).path.endswith("/js/api.js") else None)
        w = firma(pg)
        assert module, "Nu a fost încărcat api.js"
        pg.evaluate("""async cale => {
          const {confirmaCaseta} = await import(cale);
          window.confirmatS6 = false;
          confirmaCaseta(null, "Confirmarea de probă", () => {window.confirmatS6 = true;});
        }""", module[0])
        dialog = pg.locator("#caseta-atentie-activa")
        nu, da = dialog.locator("#ca-nu"), dialog.locator("#ca-ok")
        capete(pg, nu, da)
        pg.keyboard.press("Tab")
        expect(da).to_be_focused()
        da.evaluate("e => {e.disabled = true;}")
        capete(pg,nu,nu)
        nu.evaluate("e => {e.hidden=true;}")
        pg.keyboard.press("Tab")
        expect(dialog).to_be_focused()
        pg.keyboard.press("Shift+Tab")
        expect(dialog).to_be_focused()
        pg.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        assert not pg.evaluate("() => window.confirmatS6")
        expect(w.locator("#firma-emite-direct")).to_be_visible()
        pg.keyboard.press("Control+k")
        expect(w.locator(".cautare-camp")).to_be_focused()


@pytest.mark.parametrize("lat,h,doi,pas", [
    (603,590,False,"b.201"),(1366,768,False,"b.202"),
    (603,590,True,"b.203"),(1366,768,True,"b.204")])
def test_filtrul_declaratiilor(browser,lat,h,doi,pas):
    with sesiune_izolata(browser,SEF,lat,h) as ctx, ctx.new_page() as pg, verdict_real(pas):
        # Răspunsuri controlate pentru toate grupurile. Nu scriem în coada fiscală.
        coada = [dict(id=i, tenant_id=105779, stare="la_senior", tip=t, perioada="2026-10",
                      gata_de_depus=True, fel="declaratie") for i,t in enumerate(("d112","d394","d300"),1)]
        titluri = [("De depus", 3)]
        if doi:
            coada[1].update(stare="aprobata")
            coada[2].update(stare="aprobata", gata_de_depus=False)
            coada.append(dict(coada[2], id=4, tip="d100", depasita=True))
            titluri = [(x,1) for x in ("De validat", "Aprobate, de depus", "Aprobate, dar nevalidate", "Depășite — de generat din nou")]
        pg.route("**/coada", lambda r:r.fulfill(json={"coada":coada}))
        pg.route("**/eu/patru-ochi", lambda r:r.fulfill(json={"activ":doi,"efectiv":doi}))
        home(pg)
        pg.locator('button.cab-card:has([data-cheie="validat"])').press("Enter")
        w = window(pg)
        tit = w.locator("#val-declaratii > div > .cf-grup-titlu")
        total = len(coada)
        expect(tit).to_have_text([f"{x} ({n})" for x,n in titluri])
        for text,nr in [("D112",1),("inexistent-s6-0804",0),("D394",1),("",total)]:
            w.locator("#val-cauta").fill(text)
            expect(w.locator("#val-declaratii .val-card:visible")).to_have_count(nr)
            suma = f"{nr} din {total}" if text else str(total)
            expect(w.locator("#val-decl-titlu")).to_have_text(f"Declarații ({suma})")
            asteptat = []
            for i,(x,n) in enumerate(titluri):
                cate = nr if not doi else int((text,i) in [("D112",0),("D394",1)])
                sub = f"{cate} din {n}" if text else str(n)
                asteptat.append(f"{x} ({sub})")
            expect(tit).to_have_text(asteptat,timeout=1500)


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.205"),(1366,768,"b.206")])
def test_antet_conectare_spv(browser,lat,h,pas):
    with sesiune_izolata(browser,SEF,lat,h) as ctx, ctx.new_page() as pg, verdict_real(pas):
        w = firma(pg)
        w.locator('[data-ecran-destinatie="conectare_spv"]').first.press("Enter")
        antet = w.locator(".fereastra-antet")
        expect(antet.locator(".fir-acum")).to_have_text("Conectare SPV")
        inapoi = antet.locator(".nav-inapoi")
        expect(inapoi).to_have_accessible_name("Înapoi la " + F1 + " · CUI 401002001")
        expect(antet.locator(".fir-firma-nume")).to_have_text(F1)
        dim = antet.locator("[data-schimba-firma]").evaluate("""b => {
          const parinte = b.getBoundingClientRect();
          return [...b.querySelectorAll(".fir-firma-nume, .fir-firma-cui")].map(e => {
            const r = e.getBoundingClientRect();
            return [e.clientWidth,e.scrollWidth,r.left >= parinte.left-.5,r.right <= parinte.right+.5];
          });
        }""")
        print(lat, dim)
        assert len(dim)==2 and all(x>=y>0 and st and dr for x,y,st,dr in dim), dim
        assert antet.inner_text().count(F1)==1
        inapoi.click()
        expect(w.locator("#firma-emite-direct")).to_be_visible()
