"""17.5-K54 · probele E / C ale catalogului și ale Migrării cabinetului: AC436 (cele 18 declarații speciale în căutare), AC713 (destinația
meniului condițional «Autentificare în doi pași»), AC534 (după închiderea importului, lista firmelor aceluiași pas), AC513 (clic în timpul
încărcării listei). Modul în afara plasei (rulare separată pe E și pe C, cu restaurare). Pe E fiecare test trebuie să pice pe poziția lui.
"""
import json
import os
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import home, window

SEF = "dovada.71507@sesiuneab.test"
# [17.5-T] actualizat la AC1047 / AC1043 (core/declaratii_speciale.py:49): ies D106, D119, D401 (declarațiile de stat), intră D392; sunt 16
SPECIALE = ("D101G", "D108", "D120", "D130", "D169", "D169N", "D213", "D214", "D392", "D393", "D395", "D397", "D399", "D402", "D403",
            "D407")


def _captura(nume, date):
    d = os.environ.get("E2E_CAPTURI")
    if d:
        with open(os.path.join(d, nume + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(date, ensure_ascii=False) + "\n")


def test_ac436_cele_18_declaratii_speciale_se_gasesc_in_cautare(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        home(pg)
        gasite = {}
        for cod in SPECIALE:
            with pg.expect_response(lambda r, cod=cod: urlsplit(r.url).path == "/eu/cautare" and parse_qs(urlsplit(r.url).query).get("q") == [cod]):
                pg.locator("#cautare-globala").fill(cod)
            pg.wait_for_timeout(300)
            primul = pg.locator("#cautare-rez button.cautare-item .cautare-titlu").first
            gasite[cod] = primul.inner_text() if primul.count() else ""
        _captura("AC436-cautare", gasite)
        assert all(t.startswith(cod + " — ") for cod, t in gasite.items()), gasite
        # [17.5-T] actualizat la AC1047 (core/declaratii_speciale.py:49): D106 a ieșit; cazul eligibil e D392
        pg.locator("#cautare-globala").fill("D392")                                              # cazul eligibil: fereastra declarației
        pg.locator("#cautare-rez button.cautare-item").first.click()
        alege = pg.locator(".fereastra-overlay:not(.fundal)").last
        expect(alege).to_be_visible()


def test_ac713_autentificarea_in_doi_pasi_are_destinatie(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        home(pg)
        pg.locator("button.cab-card:has([data-cheie='setari'])").click()
        w = window(pg)
        w.locator("button.meniu-card", has_text="Autentificare în doi pași").click()
        expect(window(pg).locator("#set-factor")).to_be_visible()                                # destinația reală a meniului
        pg.locator("#cautare-fereastra, #cautare-globala").first.fill("Autentificare în doi pași")
        rez = pg.locator(".cautare-rez:not([hidden]) button.cautare-item .cautare-titlu").first
        expect(rez).to_have_text("Autentificare în doi pași")                                    # și în căutare, pe rolul contului


def _migrare(pg):
    home(pg)
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    w = window(pg)
    w.get_by_text("Migrare cabinet", exact=False).first.click()
    expect(window(pg).locator("#mig-meniu button.mig-op").first).to_be_visible(timeout=30000)
    return window(pg)


@pytest.mark.parametrize("pas,titlu", [("solduri", "Solduri inițiale"), ("asociati", "Asociați")])
def test_ac534_dupa_inchiderea_importului_lista_firmelor_pasului(browser, pas, titlu):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(30000)
        w = _migrare(pg)
        w.locator("#mig-meniu button.mig-op", has_text=titlu).first.click()
        lista = window(pg).locator("#mig-firme .mig-frand")
        expect(lista.first).to_be_visible()
        assert lista.count() >= 2, "pasul are nevoie de cel puțin două firme"
        nume = [" ".join(x.split()) for x in lista.locator(".mig-frand-nume").all_inner_texts()]
        cereri = []
        pg.on("request", lambda r: cereri.append(r.url) if r.method == "POST" else None)
        for i in (0, 1):                                                                         # o firmă, apoi alta, din același pas
            window(pg).locator("#mig-firme .mig-frand").nth(i).click()
            expect(window(pg).locator(".pf-titlu").first).to_contain_text(nume[i])
            window(pg).locator(".fereastra-antet .nav-x").click()
            caseta = pg.locator("#caseta-atentie-activa")
            if caseta.count() and caseta.is_visible():
                caseta.locator("#ca-ok").click()
            expect(window(pg).locator("#mig-firme .mig-frand").first).to_be_visible()             # lista firmelor aceluiași pas
            expect(window(pg).locator(".fereastra-antet").last).to_contain_text(titlu)
        _captura("AC534-%s" % pas, {"firme": nume[:2], "cereri_post": cereri})
        assert not [u for u in cereri if "/import" in u or "/solduri" in u or "/asociati" in u], cereri   # zero importuri noi


def test_ac513_clicul_din_timpul_incarcarii_nu_deschide_un_pas(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        tinute = []
        retine = {"da": True}

        def ruta(route):
            if retine["da"]:
                tinute.append(route)
            else:
                route.continue_()

        home(pg)
        pg.locator("button.cab-card:has([data-cheie='firme'])").click()
        w = window(pg)
        pg.route("**/migrare/status", ruta)
        w.get_by_text("Migrare cabinet", exact=False).first.click()
        for _ in range(100):
            if tinute:
                break
            pg.wait_for_timeout(50)
        assert tinute, "cererea /migrare/status n-a plecat"
        t0 = time.monotonic()
        w = window(pg)
        titlu_inainte = w.locator(".fereastra-antet").last.inner_text()
        pg.mouse.click(683, 400)                                                                 # clic unde va apărea lista, în timpul încărcării
        pg.wait_for_timeout(600)
        expect(window(pg).locator("#mig-firme")).to_have_count(0)                                # niciun pas deschis
        assert window(pg).locator(".fereastra-antet").last.inner_text() == titlu_inainte
        retine["da"] = False
        for r in tinute:
            r.continue_()
        pas = window(pg).locator("#mig-meniu button.mig-op", has_text="Solduri inițiale").first
        expect(pas).to_be_visible(timeout=30000)
        t1 = time.monotonic()
        pas.click()                                                                              # după stabilizare: un singur clic
        expect(window(pg).locator(".fereastra-antet").last).to_contain_text("Solduri inițiale")
        expect(window(pg).locator("#mig-firme")).to_be_visible()
        pg.unroute("**/migrare/status")
        _captura("AC513", {"retinut_s": round(t1 - t0, 3), "titlu_in_incarcare": titlu_inainte})
