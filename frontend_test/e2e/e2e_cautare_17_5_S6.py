"""AC379 (F019, F176) și C307 (F034). Rezultatele rămân în fereastră la redimensionare."""
import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import expect

from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import home, window
from e2e_pilot_17_5_V import verdict_real


def masoara(lista):
    return lista.evaluate("""async el => {
      await document.fonts.ready;
      await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)));
      const f = el.closest(".fereastra, .bara").getBoundingClientRect();
      const camp = el.parentElement.querySelector("input").getBoundingClientRect();
      const r = el.getBoundingClientRect();
      const primul = el.querySelector("button.cautare-item");
      const texte = [...primul.querySelectorAll(".cautare-titlu,.cautare-unde")].map(s => {
        const a = document.createRange();
        a.selectNodeContents(s);
        const randuri = [...a.getClientRects()];
        const vizibil = randuri.length > 0 && randuri.every(t =>
          t.left >= r.left && t.right <= r.right && t.top >= r.top && t.bottom <= r.bottom &&
          [t.left+1,t.right-1].every(x => primul.contains(document.elementFromPoint(x,(t.top+t.bottom)/2))));
        return [s.textContent, vizibil];
      });
      return {latime:innerWidth, inaltime:innerHeight, fereastra:[f.left,f.right], camp:[camp.left,camp.width],
        lista:[r.left,r.width], texte, incape:r.left >= Math.max(f.left,0)-0.5 &&
          r.right <= Math.min(f.right,innerWidth)+0.5 && r.top >= camp.bottom-0.5 &&
          r.bottom <= Math.min(el.closest(".fereastra") ? f.bottom : innerHeight,innerHeight)+0.5 && r.width >= camp.width-0.5 &&
          r.left <= camp.left+0.5 && r.right >= camp.right-0.5 && el.scrollWidth <= el.clientWidth};
    }""")


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.207"),(1366,768,"b.208")])
def test_cautare_in_de_validat(browser, lat, h, pas):
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", lat, h) as ctx, ctx.new_page() as pg, verdict_real(pas):
        home(pg)
        pg.locator('button.cab-card:has([data-cheie="validat"])').press("Enter")
        w = window(pg)
        expect(w.locator("#val-cauta")).to_be_visible()
        pg.keyboard.press("Control+k")
        camp = w.locator("#cautare-fereastra")
        expect(camp).to_be_focused()
        camp.fill("Conectare SPV")
        lista = w.locator("#cautare-fereastra-rez")
        primul = lista.get_by_role("option").first
        expect(primul).to_be_visible()
        pg.wait_for_load_state("networkidle", timeout=15000)
        masuri = []
        cealalta = (1366,768) if lat == 603 else (603,590)
        for i,(x,y) in enumerate([(lat,h),cealalta,(lat,h)]):
            if i:
                pg.set_viewport_size({"width":x, "height":y})
            expect(primul).to_be_visible()
            m = masoara(lista)
            print("AC379",pas,i,json.dumps(m,ensure_ascii=False),flush=True)
            masuri.append(m)
            if os.environ.get("E2E_CAPTURI"):
                dest = Path(os.environ["E2E_CAPTURI"])
                dest.mkdir(exist_ok=True,parents=True)
                pg.screenshot(path=dest/f"AC379_{pas}_{i}_{x}.png")
        camp.press("ArrowDown")
        expect(primul).to_have_attribute("aria-selected","true")
        camp.press("Escape")
        expect(lista).to_be_hidden()
        asteptat = [["Conectarea la SPV (ANAF)", True], ["Cabinet › Setări cont", True]]
        assert all(m["incape"] and m["texte"] == asteptat for m in masuri), masuri

def test_cautare_d394_din_cabinet(browser):
    """C307 din captura a.2 a S5. În cabinet, marginea tăiată era cea dreaptă."""
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", 603, 590) as ctx, ctx.new_page() as pg, verdict_real("b.209"):
        home(pg)
        pg.keyboard.press("Control+k")
        camp = pg.locator("#cautare-globala")
        expect(camp).to_be_focused()
        camp.fill("D394")
        lista = pg.locator("#cautare-rez")
        opt = lista.get_by_role("option").first
        expect(opt).to_be_visible()
        pg.wait_for_load_state("networkidle", timeout=15000)
        masuri = []
        for i,(x,y) in enumerate([(603,590),(1366,768),(603,590)]):
            pg.set_viewport_size({"width":x,"height":y})
            expect(opt).to_be_visible()
            m = masoara(lista)
            print("C307","b.209",i,json.dumps(m,ensure_ascii=False),flush=True)
            masuri.append(m)
            if os.environ.get("E2E_CAPTURI"):
                dest = Path(os.environ["E2E_CAPTURI"])
                dest.mkdir(exist_ok=True,parents=True)
                pg.screenshot(path=dest/f"C307_b.209_{i}_{x}.png")
        assert all(m["incape"] and len(m["texte"]) == 2 and m["texte"][0][0].startswith("D394 —")
                   and m["texte"][1][0] == "Declarații" and all(ok for _,ok in m["texte"]) for m in masuri), masuri
