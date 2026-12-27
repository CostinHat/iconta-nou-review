"""17.5-Z24 pe aplicația întreagă (8019, baza de test), cu text tastat: portalul clientului, obiectul de inventar la neplătitor, partajul cu
datorii, proforma, Consumul AI, lista «Hotărâri AGA» după reîncărcare. Firmă nouă de probă, scoasă la final."""
import re

import pytest
from playwright.sync_api import expect

from conftest import BAZA, firma_noua, sesiune, sql
from e2e_bloc_a import pregateste_firma
from e2e_lot12_start import _scoate_contul
from e2e_lot13_portal_p1 import _client

TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def firma_z24(patron):
    for f in firma_noua():
        pregateste_firma(patron, f, platitor=False)
        yield f


def _pagina(browser, email):
    ctx = browser.new_context(viewport={"width": 1366, "height": 768}, service_workers="block")
    ctx.add_init_script(sesiune(email))
    pg = ctx.new_page()
    pg.erori = []
    pg.on("pageerror", lambda e: pg.erori.append(str(e)))
    pg.goto(BAZA + "/")
    return pg


def _firma(pg, nume, tinta):
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text(nume, exact=True)).click()
    opt = pg.locator(tinta)
    grup = opt.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    opt.click()


def _tasteaza(pg, sel, text):
    c = pg.locator(TOP + sel)
    c.click()
    c.press("Control+a")
    c.press_sequentially(text)
    c.press("Tab")


def _operatie(pg, cheie, titlu):
    b = pg.locator(TOP).get_by_role("button", name=titlu)
    if not b.first.is_visible():
        pg.locator(TOP).get_by_role("tab", name="Rare").or_(pg.locator(TOP).get_by_role("button", name="Rare", exact=True)).first.click()
    b.first.click()
    pg.locator(TOP + "#op-operatie").wait_for(state="attached")


def test_AC1026_nota_neplatitorului(firma_z24, browser):
    pg = _pagina(browser, "patron@prisma-cont.test")
    _firma(pg, firma_z24["nume"], "#fa-operatiuni")
    _operatie(pg, "obiecte", "Obiecte de inventar")
    pg.locator(TOP + "#op-operatie").select_option("achizitie", force=True)
    pg.locator(TOP + "#op-durata_sub_1_an").select_option("false", force=True)
    pg.locator(TOP + "#op-cota").select_option("21", force=True)
    for sel, v in (("#op-denumire", "Imprimantă"), ("#op-numar", "OI-24"), ("#op-furnizor_cui", "14399840"), ("#op-furnizor_nume", "DANTE INTERNATIONAL SA"),
                   ("#op-valoare", "4000")):
        _tasteaza(pg, sel, v)
    pg.locator("#op-trimite").click()
    expect(pg.locator(TOP)).to_contain_text("303 = 401 · 4.840,00 lei", timeout=15000)
    expect(pg.locator(TOP)).not_to_contain_text("4426 = 401")
    assert pg.erori == []
    pg.context.close()


def test_AC426_partajul_pe_ecran(firma_z24, browser):
    s = firma_z24["schema"]
    sql('INSERT INTO "%s".asociati(nume,cnp,cota) VALUES (%%s,%%s,100)' % s, ("Asociat Probă", "1800101400016"))
    iid = sql('INSERT INTO "%s".inregistrari(document_ref,data,descriere,sursa,status) VALUES (%%s,%%s,%%s,%%s,%%s) RETURNING id' % s,
              ("NC 1", "2026-10-01", "probă", "manual", "ciorna"))[0][0]
    for c, v in (("1012", 6000), ("1171", 4000), ("462", 2000)):
        sql('INSERT INTO "%s".inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%%s,\'5121\',%%s,%%s)' % s, (iid, c, v))
    sql('UPDATE "%s".inregistrari SET status=%%s WHERE id=%%s' % s, ("validata", iid))
    pg = _pagina(browser, "patron@prisma-cont.test")
    _firma(pg, firma_z24["nume"], "#fa-operatiuni")
    _operatie(pg, "lichidare", "Lichidare / radiere")
    pg.locator(TOP + "#op-operatie").select_option("incepere", force=True)
    for sel, v in (("#op-document", "Hot. 1"), ("#op-inventar", "PV 1"), ("#op-evaluare", "RE 1")):
        _tasteaza(pg, sel, v)
    pg.locator("#op-trimite").click()
    expect(pg.locator(TOP)).to_contain_text("Document: Hot. 1", timeout=15000)
    expect(pg.locator(TOP)).to_contain_text(re.compile(r"Data: \d\d\.\d\d\.\d{4}"))
    pg.locator(TOP + "#op-operatie").select_option("partaj", force=True)
    pg.locator("#op-trimite").click()
    expect(pg.locator(TOP)).to_contain_text("art. 256", timeout=15000)
    expect(pg.locator(TOP)).to_contain_text("2.000,00 lei")
    assert sql('SELECT count(*) FROM "%s".inregistrari WHERE descriere LIKE \'Partaj%%%%\'' % s)[0][0] == 0
    pg.context.close()


def test_AC1002_1_AC1023_clientul_isi_regaseste_factura(firma_z24, patron, browser):
    email = _client(patron, firma_z24, 24)
    try:
        pg = _pagina(browser, email)
        cereri = []
        pg.on("response", lambda r: cereri.append((r.request.method, r.url.split("8019")[-1], r.status)))
        def deschide():
            pg.locator("button.cab-card", has_text="Facturi").first.click()
            pg.locator(TOP + "#fac-emite").click()
            pg.locator(TOP + "#em-nume").wait_for()
        deschide()
        with pg.expect_response(lambda r: "/ciorne-formular/factura" in r.url and r.request.method == "PUT", timeout=15000) as rsp:
            _tasteaza(pg, "#em-nume", "Client tastat SRL")
        assert "/portal/" in rsp.value.url and rsp.value.status == 200
        pg.wait_for_timeout(1000)
        pg.evaluate("localStorage.clear()")
        pg.goto(BAZA + "/")
        pg.reload()
        if not pg.locator(TOP + "#em-nume").count():
            pg.wait_for_timeout(2500)
        if not pg.locator(TOP + "#em-nume").count():
            deschide()
        expect(pg.locator(TOP + "#em-nume")).to_have_value("Client tastat SRL", timeout=15000)
        assert not [c for c in cereri if c[2] == 403], [c for c in cereri if c[2] == 403]
        assert not [c for c in cereri if "/spv/stare" in c[1]]
        pg.context.close()
    finally:
        _scoate_contul(email)


def test_AC914_1_proforma(firma_z24, browser):
    pg = _pagina(browser, "patron@prisma-cont.test")
    _firma(pg, firma_z24["nume"], "#fa-facturi")
    pg.locator(TOP + "#fac-emite").click()
    pg.locator(TOP + "#em-tip").wait_for(state="attached")
    pg.locator(TOP + "#em-tip").select_option("proforma", force=True)
    pg.locator(TOP + "#em-pf").check(force=True)
    for sel, v in (("#em-nume", "Popescu Proba"), ("#em-adresa", "Str. Probei 1"), ("#em-l0-descriere", "Servicii probă"), ("#em-l0-cantitate", "1"),
                   ("#em-l0-um", "buc"), ("#em-l0-pret_unitar", "10")):
        _tasteaza(pg, sel, v)
    motiv = pg.locator("#em-emite").get_attribute("data-motiv-inactiv") or ""
    if "județ" in motiv:
        pg.locator(TOP).get_by_role("tab", name=re.compile("Clasificare")).or_(pg.locator(TOP).get_by_role("button", name=re.compile("^Clasificare"))).first.click()
        pg.locator(TOP + "#em-judet").select_option(index=1, force=True)
    pg.locator("#em-emite").click()
    expect(pg.locator("#em-spre-istoric")).to_contain_text("Vezi proforma PF", timeout=20000)
    pg.context.close()


def test_AC928_1_AC1025_paginile_cabinetului(browser):
    pg = _pagina(browser, "dovada.71507@sesiuneab.test")
    sectiune = pg.locator(".cab-consultanta .firme-grup-btn")
    sectiune.click(timeout=30000)
    pg.locator(".cab-consultanta .cab-card", has_text="Hotărâri AGA").click()
    expect(pg.locator(TOP)).to_contain_text("Firme rămase în afara listei", timeout=15000)
    expect(pg.locator(TOP)).not_to_contain_text("afara v1")
    pg.reload()
    expect(pg.locator(TOP)).to_contain_text("Firme rămase în afara listei", timeout=30000)
    expect(pg.locator("body")).not_to_contain_text("eroare neașteptată")
    assert pg.erori == []
    pg.context.close()


def test_AC1027_pfa_salveaza_factura_de_mana(patron, browser):
    for f in firma_noua("pfa"):
        pregateste_firma(patron, f, platitor=False, regim_fiscal=None)
        pg = _pagina(browser, "patron@prisma-cont.test")
        _firma(pg, f["nume"], "#fa-facturi")
        pg.locator(TOP + "#fac-primite").click()
        pg.locator(TOP + "#fp-manual").click()
        for sel, v in (("#pm-cui", "14399840"), ("#pm-furnizor", "DANTE INTERNATIONAL SA"), ("#pm-numar", "PFA-24"), ("#pm-l1-descriere", "Consumabile birou"),
                       ("#pm-l1-cantitate", "2"), ("#pm-l1-um", "buc"), ("#pm-l1-pret", "50")):
            _tasteaza(pg, sel, v)
        pg.locator(TOP + "#pm-data").fill(pg.evaluate("new Date().toISOString().slice(0,10)"))
        pg.locator(TOP + "#pm-data").press("Tab")
        pg.locator(TOP + "#pm-natura").select_option("6028", force=True)
        for sel in ("#pr-platitor", "#pr-furnizor-incasare"):
            if pg.locator(TOP + sel).count():
                pg.locator(TOP + sel).select_option(index=2, force=True)
        expect(pg.locator("#pm-valideaza")).not_to_have_attribute("aria-disabled", "true", timeout=15000)
        pg.locator("#pm-valideaza").click()
        pg.get_by_role("button", name="Validează", exact=True).last.click()
        pg.wait_for_timeout(4000)
        assert sql('SELECT numar, total FROM "%s".facturi WHERE directie = %%s' % f["schema"], ("primita",))[0][0] == "PFA-24", pg.locator(TOP).inner_text()[-600:]
        assert pg.erori == []
        pg.context.close()
