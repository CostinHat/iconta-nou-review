"""AC931: răspunsuri HTTP reale, reținute și eliberate în ordinea testului."""
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA, firma_noua
from core import db
from e2e_ferestre_17_5_Q5 import firma, TOP

VECHI = "2026-10-01"
NOU = "2026-11-01"
ASOCIATI = "asociati_la_data"
CONTURI = "conturi_creanta"
BEN = "#op-asociat"
CONT = "#op-cont_creanta"


@pytest.fixture(scope="module")
def beneficiari(firma_e2e):
    with db.get_conn(firma_e2e["schema"]) as cn, cn.cursor() as cur:
        cur.execute("INSERT INTO asociati_istoric (cnp,nume,cota,valabil_pana_la) VALUES (%s,%s,100,'2026-10-31')",
                    ("1900101410011", "Beneficiar octombrie"))
        cur.execute("INSERT INTO asociati (cnp,nume,cota) VALUES (%s,%s,100)",
                    ("2900101410012", "Beneficiar noiembrie"))
    return firma_e2e


def deschide(pg, f):
    firma(pg, f["nume"], "#fa-operatiuni")
    pg.locator(TOP + "button[data-op='asociati']").first.click()
    return pg.locator(TOP + ".fereastra-corp")


def seteaza_data(corp, nume, data):
    camp = corp.locator(nume)
    camp.fill(data)
    camp.press("Tab")


def alege(corp, camp, val):
    zona = corp.locator(camp).locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
    b = zona.locator(f'button[data-valoare="{val}"]')
    if b.count() and b.first.is_visible():
        b.first.click()
    else:
        corp.locator(camp).select_option(val, force=True)


def pregateste(corp):
    alege(corp, "#op-operatie", "imprumut")
    alege(corp, "#op-fel", "acordare")
    alege(corp, "#op-relatie", "alta")
    alege(corp, "#op-dobanda_contract", "da")
    seteaza_data(corp, "#op-scadenta", "2027-10-15")


def cheie(req):
    u = urlsplit(req.url)
    q = parse_qs(u.query)
    return (q.get("data", [""])[0], q.get("ce", [""])[0]) if u.path.endswith("/operatiuni-date") else ("", "")


def vezi(corp, camp, val):
    expect(corp.locator(camp + " option").filter(has_text=val)).to_have_count(1)
    zona = corp.locator(camp).locator("xpath=..")
    expect(zona).not_to_contain_text("Se încarcă")
    expect(zona).not_to_contain_text("Firma nu are asociați")


@pytest.mark.parametrize("runda", range(1, 6), ids=lambda i: f"ordinea_{i}")
def test_AC931_raspunsurile_intarziate_pastreaza_beneficiarul_si_contul(patron, beneficiari, runda):
    pg = patron.pg
    pg.goto(BAZA, wait_until="domcontentloaded")
    pg.set_viewport_size({"width": 603 if runda % 2 else 1366, "height": 590 if runda % 2 else 768})
    corp = deschide(pg, beneficiari)
    pregateste(corp)
    pg.wait_for_load_state("networkidle")
    tinute = {}

    def retine(route):
        k = cheie(route.request)
        if k[0] in (VECHI, NOU) and k[1] in (ASOCIATI, CONTURI):
            tinute[k] = (route, route.fetch())
        else:
            route.continue_()

    def asteapta(k):
        for _ in range(160):
            if k in tinute:
                return
            pg.wait_for_timeout(25)
        pytest.fail(f"Aplicația nu a cerut {k}; cereri observate: {list(tinute)}")

    def raspunde(k):
        asteapta(k)
        route, raspuns = tinute.pop(k)
        assert raspuns.ok, (k, raspuns.status)
        route.fulfill(response=raspuns)
        return raspuns.json()

    pg.route("**/operatiuni-date?**", retine)
    try:
        # Într-o rulare repetată, ciorna poate păstra data finală a rundei anterioare.
        seteaza_data(corp, "#op-data", VECHI)
        asteapta((VECHI, ASOCIATI))
        for camp in (BEN, CONT):
            zona = corp.locator(camp).locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
            expect(zona.get_by_text("Se încarcă", exact=False)).to_be_visible(timeout=1500)
            assert "Firma nu are asociați" not in zona.inner_text()
        seteaza_data(corp, "#op-data", NOU)
        ordine = (ASOCIATI, CONTURI) if runda % 2 else (CONTURI, ASOCIATI)
        primite = {tip: raspunde((NOU, tip)) for tip in ordine}
        assert [x["nume"] for x in primite[ASOCIATI]["asociati"]] == ["Beneficiar noiembrie"]
        assert [x["cont"] for x in primite[CONTURI]["conturi"]] == ["461"]
        vezi(corp, BEN, "Beneficiar noiembrie")
        vezi(corp, CONT, "461")
        beneficiar_id = primite[ASOCIATI]["asociati"][0]["id"]
        alege(corp, BEN, beneficiar_id)
        alege(corp, CONT, "461")
        vechi = {tip: raspunde((VECHI, tip)) for tip in reversed(ordine)}
        assert [x["nume"] for x in vechi[ASOCIATI]["asociati"]] == ["Beneficiar octombrie"]
        assert [x["cont"] for x in vechi[CONTURI]["conturi"]] == ["2675"]
        pg.wait_for_load_state("networkidle")
        expect(corp.locator(BEN)).to_have_value(beneficiar_id)
        expect(corp.locator(CONT)).to_have_value("461")
        assert corp.locator(BEN + ' option:not([value=""])').all_text_contents() == [
            "Beneficiar noiembrie · " + primite[ASOCIATI]["asociati"][0]["cota"] + "%"]
        assert corp.locator(CONT + ' option:not([value=""])').evaluate_all("os=>os.map(o=>o.value)") == ["461"]
        # Redeschide după ce aplicația a salvat ambele alegeri pe server.
        pg.wait_for_function("""() => !Object.keys(localStorage).some(k=>k.startsWith('iconta_ciorna_op_asociati:'))""")
        pg.unroute("**/operatiuni-date?**", retine)
        corp = deschide(pg, beneficiari)
        expect(corp.locator(BEN)).to_have_value(beneficiar_id)
        expect(corp.locator(CONT)).to_have_value("461")
    finally:
        pg.unroute("**/operatiuni-date?**", retine)

def test_AC931_registrul_gol_are_motiv_numai_dupa_raspuns(patron):
    pg = patron.pg
    pg.goto(BAZA, wait_until="domcontentloaded")
    for f in firma_noua():
        corp = deschide(pg, f)
        pregateste(corp)
        pg.wait_for_load_state("networkidle")
        zona = corp.locator(BEN).locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
        motiv = zona.get_by_text("Firma nu are asociați în registru", exact=False)
        expect(motiv).to_be_visible()
        tinute = []
        def retine(route):
            if cheie(route.request) == (VECHI, ASOCIATI):
                tinute.append((route, route.fetch()))
            else:
                route.continue_()
        pg.route("**/operatiuni-date?**", retine)
        try:
            seteaza_data(corp, "#op-data", VECHI)
            expect(zona.get_by_text("Se încarcă", exact=False)).to_be_visible()
            assert not motiv.is_visible()
            for _ in range(160):
                if tinute:
                    break
                pg.wait_for_timeout(25)
            assert len(tinute) == 1
            route, raspuns = tinute[0]
            assert raspuns.ok and raspuns.json()["asociati"] == []
            route.fulfill(response=raspuns)
            expect(motiv).to_be_visible()
            assert "Se încarcă" not in zona.inner_text()
        finally:
            pg.unroute("**/operatiuni-date?**", retine)
