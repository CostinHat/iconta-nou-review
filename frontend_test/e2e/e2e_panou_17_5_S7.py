"""AC380. Pe aceeași bază, două roluri și două lățimi. Doar cabinetul pierde tabelul."""
import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import expect

from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, F5, home, window
from e2e_pilot_17_5_V import verdict_real
from e2e_reorganizare_17_5_S1 import ASISTENT, SEF

CARD = "button.cab-card:has([data-cheie='firme'])"


def captura(pg, rol, lat):
    if os.environ.get("CAPTURI_AC380"):
        pg.screenshot(path=str(Path(os.environ["CAPTURI_AC380"]) / f"{rol}_{lat}.png"))


@pytest.mark.parametrize("lat,h,pas", [(603, 590, "b.1"), (1366, 768, "b.2")])
def test_panou_cabinet_si_asistent(browser, lat, h, pas):
    with verdict_real(pas):
        with sesiune_izolata(browser, ASISTENT, lat, h) as c, c.new_page() as pg:
            home(pg)
            tabel = pg.locator(".cab-salut + .firmele-mele")
            expect(tabel.locator("h2")).to_have_text("Firmele mele")
            expect(tabel.locator("tbody tr")).to_have_count(3)
            assert sorted(tabel.locator("tbody td:first-child").all_text_contents()) == sorted(
                [F1, "F2 Profit Amortizare SRL", F5])
            expect(tabel.locator("tbody button")).to_have_count(3)
            captura(pg, "asistent", lat)
            tabel.get_by_role("row").filter(has=pg.get_by_text(F1, exact=True)).get_by_role(
                "button", name="Deschide", exact=True).press("Enter")
            expect(window(pg).locator(".fir-firma-nume")).to_have_text(F1)

        with sesiune_izolata(browser, SEF, lat, h) as c, c.new_page() as pg:
            with pg.expect_response(lambda r: r.url.endswith("/eu/inceput")) as citire:
                home(pg)
            assert citire.value.ok
            inceput = citire.value.json()
            primii = bool(inceput.get("carduri") and not inceput.get("toate_facute"))
            if primii:
                expect(pg.locator("#inceput-carduri .inceput-cap")).to_have_text("Primii pași")
            else:
                expect(pg.locator("#inceput-carduri")).to_be_hidden()
            if pg.locator(".firmele-mele").count():
                pg.locator(".firmele-mele tbody button").first.wait_for()
            expect(pg.locator(CARD)).to_be_visible()
            expect(pg.locator(".cab-grila [data-cheie='control'] .cab-semafor4")).to_be_visible(timeout=30000)
            pg.keyboard.press("Control+k")
            expect(pg.locator("#cautare-globala")).to_be_focused()
            pg.keyboard.press("Escape")
            pg.evaluate("document.fonts.ready")
            captura(pg, "cabinet", lat)
            stare = pg.locator(".cab-salut ~ .cab-grila").evaluate("""e => {
              const r=e.getBoundingClientRect(), s=e.parentElement.querySelector('.cab-salut');
              const carduri=[...e.querySelectorAll(':scope > .cab-card')];
              return {ordine:[...e.parentElement.children].map(n=>n.className),
                tabele:document.querySelectorAll('.firmele-mele,[data-firmele-mele],#titlu-firmele-mele').length,
                titlu:e.parentElement.innerText.split('\\n').some(t=>t.trim()==='Firmele mele'),
                primele:carduri.slice(0,4).map(b=>b.querySelector('[data-cheie]').dataset.cheie),
                inceput:r.top, jos:s.getBoundingClientRect().bottom, latime:document.documentElement.scrollWidth,
                vizibil:carduri[0].getBoundingClientRect().bottom<=innerHeight+1};
            }""")
            print("AC380", lat, json.dumps(stare, ensure_ascii=False), flush=True)
            assert stare["tabele"] == 0 and not stare["titlu"], stare
            assert [e for e in stare["ordine"] if e != "inceput"] == ["cab-salut", "cab-grila"], stare
            assert stare["primele"] == ["validat", "control", "termene", "firme"], stare
            assert stare["jos"] <= stare["inceput"] and stare["latime"] <= lat + 1, stare
            # AC319/320. „Primii pași” se afișează numai dacă au rămas pași de terminat.
            if primii:
                assert pg.locator("#inceput-carduri").evaluate("e => e.getBoundingClientRect().bottom") <= stare["inceput"] + 1
                # Caz-limită vizual separat, fără a marca pașii drept făcuți în bază.
                pg.route("**/eu/inceput", lambda r: r.fulfill(json={**inceput, "toate_facute": True}))
                with pg.expect_response(lambda r: r.url.endswith("/eu/inceput")) as gata:
                    home(pg)
                assert gata.value.ok
                expect(pg.locator("#inceput-carduri")).to_be_hidden()
            expect(pg.locator(".firmele-mele")).to_have_count(0)
            expect(pg.locator(".cab-grila [data-cheie='control'] .cab-semafor4")).to_be_visible(timeout=30000)
            grila = pg.locator(".cab-salut ~ .cab-grila")
            assert grila.evaluate("""e => {
                const salut = e.parentElement.querySelector('.cab-salut').getBoundingClientRect();
                const card = e.querySelector(':scope > .cab-card').getBoundingClientRect();
                return card.top >= salut.bottom-1 && card.bottom <= innerHeight+1;
            }""")
            captura(pg, "cabinet_pasi_incheiati", lat)
