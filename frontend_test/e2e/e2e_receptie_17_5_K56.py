"""REAL pe E și C. Restaurare separată. Martorul a.2 folosește aceeași legendă ca testul AC795."""
from contextlib import contextmanager
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA
from core import mediu_test
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, window
from e2e_pilot_17_5_V import verdict_real
from e2e_reorganizare_17_5_S1 import SEF


@contextmanager
def manual(browser, lat, inalt):
    mediu_test.verifica()
    if urlsplit(BAZA).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Copia locală de test este obligatorie")
    with sesiune_izolata(browser, SEF, lat, inalt) as context, context.new_page() as pg:
        firm(pg, F1, "facturi")
        w = window(pg)
        w.locator("#fac-primite").click()
        w.locator("#fp-manual").click()
        expect(w.locator("#pm-numar")).to_be_visible()
        yield pg, w


@pytest.mark.parametrize("pas,lat,inalt",[("b.101",603,590),("b.102",1366,768)],ids=["b.101","b.102"])
def test_decizia_ic_nu_e_implicita(browser,pas,lat,inalt):
    with manual(browser,lat,inalt) as (pg,w):
        w.locator("#pm-data").fill("2026-11-18")
        w.locator("#pm-tara").fill("DE")
        w.locator("#pm-cui").fill("DE136695976")
        w.locator("#pm-cui").press("Tab")
        grup = w.get_by_role("group",name="Achiziție intracomunitară?",exact=True)
        with verdict_real(pas):
            expect(grup).to_be_visible()
            da = grup.get_by_role("radio",name="Da",exact=True)
            nu = grup.get_by_role("radio",name="Nu",exact=True)
            expect(da).not_to_be_checked()
            expect(nu).not_to_be_checked()
            nu.click()
            motiv = w.get_by_label("Motiv",exact=True)
            expect(motiv).to_be_visible()
            expect(motiv).to_have_value("")
            da.click()
            expect(motiv).to_be_hidden()
            expect(w.locator('[data-k56="efect-ic"]')).to_contain_text("taxare inversă")


@pytest.mark.parametrize("pas",["b.103"],ids=["b.103"])
def test_propunere_linie_nu_devine_contul_facturii(browser,pas):
    with manual(browser,1366,768) as (pg,w):
        w.locator("#pm-data").fill("2026-11-03")
        w.locator("#pm-tara").fill("RO")
        w.locator("#pm-l1-descriere").fill("Motorina")
        with pg.expect_response(lambda r:"/facturi-primite/cont-propus?" in r.url) as reply:
            w.locator("#pm-l1-descriere").press("Tab")
        assert reply.value.ok, reply.value.status
        expect(w.locator("#pm-l1-cont")).to_have_value("6022")
        with verdict_real(pas):
            expect(w.locator("#pr-cont")).to_have_value("")


@pytest.mark.parametrize("pas",["b.104"],ids=["b.104"])
def test_formular_gol_nu_cere_confirmarea_validarii(browser,pas):
    with manual(browser,603,590) as (pg,w):
        act = w.locator("#pm-valideaza")
        expect(act).to_be_attached()
        with verdict_real(pas):
            assert act.evaluate("""e => e.disabled || e.getAttribute('aria-disabled') === 'true'
                                      || e.dataset.cadruInactiv === '1'"""), "formular gol: validare activă"
            if act.is_enabled() and act.get_attribute("aria-disabled") != "true":
                act.click()
            expect(pg.locator("#ca-ok")).not_to_be_visible()


@pytest.mark.parametrize("pas,lat,inalt",[("b.105",603,590),("b.106",1366,768)],ids=["b.105","b.106"])
def test_ac794_casa_explica_unde_se_leaga_avansul(browser,pas,lat,inalt):
    mediu_test.verifica()
    assert urlsplit(BAZA).hostname in ("localhost","127.0.0.1","::1")
    with sesiune_izolata(browser, SEF, lat, inalt) as context, context.new_page() as pg:
        firm(pg, F1, "casa")
        window(pg).locator("#c-toggle").click()
        w = window(pg)
        w.locator("#c-cat").select_option("incasare_client")
        avans = w.locator("#c-avans")
        expect(avans).to_be_visible()
        avans.check()
        with verdict_real(pas):
            ajutor = w.locator("#c-ajutor-avans-numerar")
            expect(ajutor).to_be_visible()
            for reper in ("factura de avans", "Leagă de factură", "ciornă", "prin bancă"):
                expect(ajutor).to_contain_text(reper)
            avans.uncheck()
            expect(ajutor).to_be_hidden()
            w.locator("#c-cat").select_option("plata_furnizor")
            w.locator("#c-avans").check()
            expect(ajutor).to_be_hidden()
