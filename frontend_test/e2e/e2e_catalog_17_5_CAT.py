"""AC374. Căutări din cabinet, alegerea firmei și rezumatele din antet.
Declarațiile F026 (D100), F034 (D394) și F035 (D406) se deschid din cabinet.
"""
import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA, sesiune, sql
from core.ceas_proba import MOMENT_REF
from e2e_pilot_17_5_F157 import F1, home, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"
ASISTENT = "dovada.71508@sesiuneab.test"


def alege_din_cautare(pg, intrare, text, unde=None):
    pg.keyboard.press("Control+k")
    camp = pg.locator(".cautare-camp:focus")
    expect(camp).to_have_count(1)
    def cautarea_ceruta(raspuns):
        ruta = urlsplit(raspuns.url)
        return ruta.path == "/eu/cautare" and parse_qs(ruta.query).get("q") == [text]
    with pg.expect_response(cautarea_ceruta) as citire:
        camp.fill(text)
    assert citire.value.ok, text
    optiuni = camp.locator("..").get_by_role("option").filter(has=pg.locator(".cautare-titlu").and_(pg.get_by_text(intrare["titlu"], exact=True)))
    if unde:
        optiuni = optiuni.filter(has=pg.get_by_text(unde, exact=True))
    expect(optiuni, f"{text!r} trebuie să ofere {intrare['titlu']!r}").to_have_count(1)
    optiuni.click()


@pytest.fixture
def pagina(browser, request):
    assert urlsplit(BAZA).hostname in ("localhost", "127.0.0.1")
    assert sql("SELECT current_database()") == [("iconta_test",)]
    with browser.new_context(viewport={"width": 603, "height": 590}, service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune(getattr(request, "param", SEF)))
        pg = ctx.new_page()
        pg.set_default_timeout(12000)
        yield pg


@pytest.mark.parametrize("q,tip,pas", [
    ("D394","d394","b.1"), ("SAF-T","d406","b.2"), ("d100","d100","b.3"),
    ("D205","d205","b.4"), ("S1003","s1003","b.5"), ("S1005","s1005","b.6"),
])
def test_declaratia_aleasa_in_cabinet(pagina, q, tip, pas):
    with verdict_real(pas):
        pagina.set_viewport_size({"width": 603 if int(pas[2:]) % 2 else 1366,
                                  "height": 590 if int(pas[2:]) % 2 else 768})
        home(pagina)
        pagina.keyboard.press("Control+k")
        camp = pagina.locator("#cautare-globala")
        expect(camp).to_be_focused()
        with pagina.expect_response(lambda r: urlsplit(r.url).path == "/eu/cautare" and
                                    parse_qs(urlsplit(r.url).query).get("q") == [q]) as citire:
            camp.fill(q)
        assert citire.value.ok
        rezultate = citire.value.json()["rezultate"]
        assert any(r.get("tip") == tip for r in rezultate), (q, rezultate)
        opt = pagina.locator("#cautare-rez .cautare-item").filter(has_text=tip.upper() + " —")
        expect(opt).to_have_count(1)
        opt.focus()
        opt.press("Enter")
        rand = window(pagina).get_by_role("row").filter(has=pagina.get_by_role("cell", name=F1, exact=True))
        expect(rand).to_have_count(1)
        rand.get_by_role("button", name="Deschide").press("Enter")
        sel = window(pagina).locator("#bl-tip" if tip.startswith("s") else "#dec-tip")
        expect(sel).to_have_value(tip)


@pytest.mark.parametrize("card,operatiune,pas", [
    ("bilant", None, "b.9"), ("operatiuni", "Chirii / comodat", "b.10"),
])
def test_antetul_f2_se_citeste(pagina, card, operatiune, pas):
    from e2e_pilot_17_5_F157 import firm
    with verdict_real(pas):
        for lat, inalt in [(603, 590), (1366, 768)]:
            pagina.set_viewport_size({"width": lat, "height": inalt})
            nume = "F2 Profit Amortizare SRL"
            firm(pagina, nume, card)
            if operatiune:
                window(pagina).locator("button").filter(has_text=operatiune).click()
            buton = window(pagina).locator("[data-schimba-firma]")
            expect(buton.locator(".fir-firma-nume")).to_have_text(nume)
            dim = buton.evaluate("""b => Array.from(b.querySelectorAll('.fir-firma-nume,.fir-firma-cui'), e => {
                const r=e.getBoundingClientRect(), p=b.getBoundingClientRect();
                return [e.clientWidth,e.scrollWidth,r.left>=p.left-0.5,r.right<=p.right+0.5];
            })""")
            assert len(dim) == 2 and all(w >= sw and st and dr for w,sw,st,dr in dim), (lat, dim)
            print(pas, lat, dim)


def test_alege_firma_din_cabinet(pagina):
    with verdict_real("b.11"):
        home(pagina)
        alege_din_cautare(pagina, {"titlu":"Alege firma"}, "Alege firma")
        lista = window(pagina).locator("[data-alege-firma]")
        expect(lista).to_be_visible(timeout=22000)
        rand = lista.get_by_role("row").filter(has=pagina.get_by_text(F1, exact=True))
        rand.get_by_role("button", name="Deschide").click()
        expect(window(pagina).locator("#fa-facturi")).to_be_attached()
        expect(window(pagina).locator(".fereastra-fir")).to_contain_text(F1)


def test_stornarea_incepe_in_lista_lunii(pagina):
    with verdict_real("b.12"):
        # Octombrie pe ceasul browserului: snapshotul conține facturi emise în această lună.
        pagina.clock.set_fixed_time(MOMENT_REF.replace(month=10, day=31))
        home(pagina)
        scrieri = []
        pagina.on("request", lambda r: scrieri.append((r.method,urlsplit(r.url).path))
                  if r.method in {"POST","PUT","PATCH","DELETE"} else None)
        functie = {"titlu": "Stornează factura"}
        alege_din_cautare(pagina, functie, "storno factură")
        lista = window(pagina).locator("[data-alege-firma]")
        expect(lista).to_be_visible()
        lista.get_by_role("row").filter(has=pagina.get_by_text(F1, exact=True)).get_by_role("button", name="Deschide").click()
        f = window(pagina)
        expect(f.locator(".fir-acum")).to_have_text("Istoric facturi")
        expect(f.locator(".fereastra-fir")).to_contain_text(F1)
        expect(f.locator(".pf-intro").first).to_contain_text("10/2026")
        expect(f.locator("#fd-storno-ok")).to_have_count(0)
        f.locator("#fac-prev").click()
        expect(f.locator(".pf-intro").first).to_contain_text("09/2026")
        alege_din_cautare(pagina, functie, "Stornează factura")
        expect(f.locator(".pf-intro").first).to_contain_text("10/2026")
        expect(f.locator("#fd-storno-ok")).to_have_count(0)
        f.locator('button[data-doc="F1A18"]').click()
        expect(f.locator("#fd-storno")).to_be_enabled()
        expect(f.locator("#fd-storno-ok")).to_have_count(0)
        f.locator("#fd-storno").click()
        expect(f.get_by_role("button", name="Confirm stornarea")).to_be_visible()
        assert not scrieri, scrieri


def test_matricea_deschide_detaliul_firmei_din_fereastra_activa(pagina):
    import json
    from pathlib import Path
    from playwright.sync_api import TimeoutError as TimpDepasit
    from verificator_design import _pas
    with verdict_real("b.13"):
        catalog = {e["nume"]: e for e in json.loads((Path(__file__).resolve().parents[2] /
                                                     "core/catalog_ecrane.json").read_bytes())}
        for cheie, nume in [("F2", "F2 Profit Amortizare SRL"), ("F5", "F5 SRL Salariati SRL")]:
            home(pagina)
            for pas in catalog["Detaliu firmă " + cheie]["pasi"]:
                try:
                    _pas(pagina, pas)
                except TimpDepasit as eroare:
                    if not pas.get("index_rand") or "intercepts pointer events" not in str(eroare):
                        raise
                    raise AssertionError(f"{cheie}: matricea apasă rândul acoperit de fereastra activă") from eroare
            expect(window(pagina).locator(".fir-acum")).to_have_text("Detaliu firmă")
            expect(window(pagina).locator(".fir-firma-nume")).to_have_text(nume)


def test_matricea_alege_firma_chiar_din_cabinet(pagina):
    import json
    from pathlib import Path
    from verificator_design import _pas

    with verdict_real("b.16"):
        registru = json.loads((Path(__file__).resolve().parents[2] / "core/catalog_ecrane.json").read_bytes())
        [intrare] = [e for e in registru if e["nume"] == "Alege firma"]
        assert intrare["nivel"] == "cabinet" and intrare["pasi"]
        for lat, h in ((603, 590), (1366, 768)):
            pagina.set_viewport_size({"width": lat, "height": h})
            home(pagina)
            expect(pagina.locator("button.cab-card:has([data-cheie='firme']) .cab-card-titlu")).to_have_text("Firme")
            expect(pagina.locator(".firmele-mele")).to_have_count(0)
            expect(pagina.locator(".fereastra-overlay:visible")).to_have_count(0)
            for pas in intrare["pasi"]:
                tinta = pas.get("scrie") or pas.get("click")
                if tinta:
                    expect(pagina.locator(tinta).first).to_be_visible(timeout=6000)
                _pas(pagina, pas)
            fer = window(pagina)
            expect(fer.locator(".fir-acum")).to_have_text("Alege firma")
            lista = fer.locator("[data-alege-firma]")
            expect(lista).to_be_visible()
            lista.get_by_role("row").filter(has=pagina.get_by_text(F1, exact=True)).get_by_role(
                "button", name="Deschide").click()
            expect(window(pagina).locator("#firma-emite-direct")).to_be_visible()
            expect(window(pagina).locator(".fir-firma-nume")).to_have_text(F1)
