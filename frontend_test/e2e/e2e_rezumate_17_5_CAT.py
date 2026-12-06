"""Limitele AC374 cu răspunsuri controlate; contractul pe snapshot folosește separat răspunsurile reale."""
from urllib.parse import urlsplit

import re
from urllib.parse import parse_qs
from conftest import sql
from e2e_pilot_17_5_V import verdict_real

import pytest
from playwright.sync_api import expect

from conftest import BAZA, sesiune
from core.ceas_proba import MOMENT_REF
from e2e_pilot_17_5_F157 import home


@pytest.mark.parametrize("economie,asteptat", [("0.00", "2 firme"), ("120.00", "2 firme · 120,00 lei/an")])
def test_consultanta_afiseaza_economia_cand_exista(browser, economie, asteptat):
    assert urlsplit(BAZA).hostname in ("127.0.0.1", "localhost")
    with browser.new_context(service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
        pg = ctx.new_page()
        def card(route):
            r = route.fetch()
            assert r.ok
            raspuns = r.json()
            raspuns["carduri"]["consultanta"].update(n=2, economie=economie, in_recalculare=0)
            route.fulfill(response=r, json=raspuns)
        pg.route("**/cabinet/consultanta", card)
        home(pg)
        pliant = pg.locator("#fg-consultanta button")
        if pliant.get_attribute("aria-expanded") == "false":
            pliant.click()
        expect(pg.locator(".cab-card-sinteza[data-cheie=consultanta]")).to_have_text(asteptat)


@pytest.mark.parametrize("pregatite,acceptate,asteptat", [
    (0, "—", []), (2, "—", ["2 lucrări pregătite luna aceasta"]),
    (2, "0%", ["2 lucrări pregătite luna aceasta", "0% acceptate din prima"]),
    (0, "75%", ["75% acceptate din prima"]),
])
def test_bara_asistentului_pastreaza_valorile_masurate(browser, pregatite, acceptate, asteptat):
    assert urlsplit(BAZA).hostname in ("127.0.0.1", "localhost")
    with browser.new_context(service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune("dovada.71508@sesiuneab.test"))
        pg = ctx.new_page()
        raspuns = {"ok": True, "motivationale": [
            {"cheie": "pregatite", "valoare": pregatite, "eticheta": "lucrări pregătite luna aceasta"},
            {"cheie": "acceptate", "valoare": acceptate, "eticheta": "acceptate din prima"},
        ]}
        pg.route("**/eu/calitate?*", lambda r: r.fulfill(json=raspuns))
        with pg.expect_response(lambda r: urlsplit(r.url).path == "/eu/calitate") as cerere:
            home(pg)
        assert cerere.value.json() == raspuns
        pg.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")
        expect(pg.locator(".bara3 .bara3-item")).to_have_text(asteptat)
        expect(pg.locator(".bara3 .bara3-sep")).to_have_count(max(0,len(asteptat)-1))


SEF = "dovada.71507@sesiuneab.test"
ASISTENT = "dovada.71508@sesiuneab.test"


@pytest.fixture
def pagina(browser, request):
    assert urlsplit(BAZA).hostname in ("localhost", "127.0.0.1")
    assert sql("SELECT current_database()") == [("iconta_test",)]
    with browser.new_context(viewport={"width": 603, "height": 590}, service_workers="block") as ctx:
        email = getattr(request, "param", SEF)
        moment = MOMENT_REF
        if email == ASISTENT:
            # C305. /eu/calitate cere doar limita de jos. Alegem o lună după
            # ultima lucrare a acestui cont, inclusiv după restul plasei.
            [(prima_zi,)] = sql(
                "SELECT (date_trunc('month', max(d.creat_la)::date) + interval '1 month')::date "
                "FROM public.declaratii_coada d JOIN public.users u ON u.id = d.creat_de_id "
                "WHERE u.email = %s", (email,))
            if prima_zi and prima_zi > moment.date():
                moment = moment.replace(year=prima_zi.year, month=prima_zi.month)
        ctx.clock.set_fixed_time(moment)
        ctx.add_init_script(sesiune(email))
        pg = ctx.new_page()
        pg.set_default_timeout(12000)
        yield pg


def test_card_consultanta_zero(pagina):
    with verdict_real("b.7"):
        home(pagina)
        grup = pagina.locator("#fg-consultanta button")
        if grup.get_attribute("aria-expanded") == "false":
            grup.click()
        card = pagina.locator("[data-cheie='consultanta'].cab-card-sinteza")
        expect(card).to_be_visible()
        expect(card).to_contain_text("firm")
        assert not re.search(r"(?<![\d.,])0,00\s+lei/an", card.inner_text()), card.inner_text()


@pytest.mark.parametrize("pagina", [ASISTENT], indirect=True)
def test_bara_fara_activitate(pagina):
    with verdict_real("b.8"):
        with pagina.expect_response(lambda r: urlsplit(r.url).path == "/eu/calitate") as cerere:
            home(pagina)
        raspuns = cerere.value
        de = pagina.evaluate("() => { const a = new Date(); return a.getFullYear() + '-' + String(a.getMonth()+1).padStart(2,'0') + '-01'; }")
        assert raspuns.ok and parse_qs(urlsplit(raspuns.url).query)["de"] == [de]
        data = raspuns.json()
        assert data["ok"] and data["pregatite"] == 0 and data["evaluate"] == 0, (de, data)
        valori = {x["cheie"]: x["valoare"] for x in data["motivationale"]}
        assert valori.get("pregatite") == 0 and valori.get("acceptate") == "—", valori
        print("C305", de, valori)
        bara = pagina.locator(".bara3")
        expect(bara).to_have_count(1)
        # Așteaptă randarea, inclusiv în varianta veche unde indicatorii ar fi vizibili.
        pagina.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")
        assert not bara.locator(".bara3-item, .bara3-sep").count(), bara.inner_text()
