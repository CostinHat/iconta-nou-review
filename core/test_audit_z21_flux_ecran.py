"""Formulare reale în Chromium, cereri prin HTTP către aplicație și PostgreSQL."""
from urllib.parse import urlsplit, parse_qs

import pytest
from playwright.sync_api import expect

from core import extrabilant
from core.test_audit_z20_scrieri import pagina_cu_api  # noqa: F401
from core.test_fluxuri_17_5_K56 import SCH, caz, firma, rows, emisa, linie, ok  # noqa: F401


@pytest.fixture(params=[(603, 600), (1366, 768), (1920, 1080)], ids=["603x600", "1366x768", "1920x1080"])
def pagina(pagina_cu_api, request):
    width, height = request.param
    pagina_cu_api.set_viewport_size(dict(width=width, height=height))
    return pagina_cu_api


def test_AC1011_doua_roluri_editeaza_doar_adresa_aleasa(caz, pagina):
    ok(emisa(caz, [linie("Servicii dosar", 100)], tert_adresa="Aleea Clientului 7"))
    rows(caz, """INSERT INTO furnizori(nume,cui,adresa,oras,judet,email)
        VALUES ('Furnizor istoric','410001005','Strada Furnizorului 1','Sibiu','SB','s@example.invalid')""")
    p = pagina
    def deschide():
        p.evaluate("""async tid => {
          const m=await import('/static/js/ecrane/clienti_ecran.js');
          await m.ecranFisaPartener(document.querySelector('#corp'), {}, {id:tid}, 'cui-410001005', {editeaza:true});
        }""", caz["tid"])

    for adresa in ("Strada Furnizorului 8", ""):
        deschide()
        alegere = p.get_by_role("radiogroup", name="Fișa de editat")
        expect(alegere.get_by_role("radio", name="Client")).to_be_checked()
        alegere.get_by_role("radio", name="Furnizor").click(timeout=2500)
        expect(p.locator("#pp-e-nume")).to_have_value("Furnizor istoric")
        p.locator("#pp-e-adresa").fill(adresa)
        with p.expect_response(lambda r:r.request.method=="PUT", timeout=3000) as response:
            p.locator("#pp-e-salveaza").click()
        assert response.value.ok and response.value.request.post_data_json == {"adresa": adresa}
        expect(p.locator("#pp-formular")).to_have_count(0)
        assert rows(caz, "SELECT nume, adresa FROM clienti WHERE cui='410001005'") == [("Client dosar", "Aleea Clientului 7")]
        assert rows(caz, "SELECT nume,COALESCE(adresa,''),email FROM furnizori WHERE cui='410001005'") == [
            ("Furnizor istoric", adresa, "s@example.invalid")]


def test_AC1008_bun_fara_nume_selectat_in_ecran_la_data(caz, pagina):
    with caz["conn"].cursor() as cur:
        extrabilant.scrie(cur, SCH, "2026-11-07", "8038", "D", 1000, "Primire fără nume")
    p = pagina
    p.evaluate("""async tid=>{
      const m=await import('/static/js/ecrane/operatiuni_ecran.js');
      await m.ecranOperatiuni(document.querySelector('#corp'),{lunaCurenta:()=>({an:2026,luna:11}),setInapoi:()=>{},deschide:()=>{},mergi:(titre,ouvre)=>ouvre(document.querySelector('#corp'))},
                             {id:tid},{op:'chirie',fel:'comodat',moment:'restituire'});
    }""", caz["tid"])
    p.locator("#op-fel").select_option("comodat")
    p.locator("#op-moment").select_option("restituire")
    def data(zi):
        with p.expect_response(lambda r: parse_qs(urlsplit(r.url).query).get("ce") == ["bunuri_comodat"]
                               and parse_qs(urlsplit(r.url).query).get("data") == [zi], timeout=3500) as response:
            p.locator("#op-data").fill(zi)
            p.locator("#op-data").dispatch_event("change")
        assert response.value.ok
        assert parse_qs(urlsplit(response.value.url).query).get("data")==[zi]
    data("2026-11-06")
    expect(p.locator("#op-bun_restituit option")).to_have_count(1)
    data("2026-11-07")
    bun = p.locator("#op-bun_restituit")
    expect(bun.locator("option")).to_have_text(["— alege —", "Bun fără denumire · în comodat 1.000,00 lei"])
    bun.select_option(label="Bun fără denumire · în comodat 1.000,00 lei")
    p.locator("#op-valoare").fill("1000")
    with p.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/nota-chirie"), timeout=3500) as response:
        p.locator("#op-trimite").click()
    assert response.value.ok, response.value.text()
    assert response.value.request.post_data_json["referinta_comodat"] == "bun:"
    assert rows(caz, "SELECT sens, document, suma FROM evidenta_extrabilant ORDER BY id") == [
        ("D", None, 1000), ("C", None, 1000)]


def test_AC1007_conteaza_din_istoric_si_detaliu_dupa_respingere(caz, pagina, monkeypatch):
    from datetime import datetime, timezone
    from core.test_audit_z21_flux import factura_cu_stoc_respinsa
    from core.test_fluxuri_17_5_K56 import _ConnProxy
    fid, _ = factura_cu_stoc_respinsa(caz)
    from core.test_regresii_17_5_Z20 import _factura
    rows(caz, "SELECT 1")
    with caz["conn"].cursor() as cur:
        nefiscale = [(_factura(cur, nr, "2026-11-06", 120, tip=tip), nr)
                     for nr, tip in (("PRO21", "proforma"), ("AVI21", "aviz"))]
    rows(caz, "SAVEPOINT cerere_ecran")
    monkeypatch.setattr(_ConnProxy, "rollback", lambda self: self.cursor().execute("ROLLBACK TO SAVEPOINT cerere_ecran"))
    p = pagina
    p.clock.set_fixed_time(datetime(2026, 11, 25, 12, tzinfo=timezone.utc))
    def istoric():
        p.evaluate("""async tid => {
          const m = await import('/static/js/ecrane/facturi_ecran.js'), c = document.querySelector('#corp');
          const nav = {mergi:(titlu,deseneaza)=>deseneaza(c),setInapoi:()=>{},lunaCurenta:()=>({an:2026,luna:11})};
          m.randeazaFacturi(c,nav,tid,{});
        }""", caz["tid"])
        p.locator("#fac-istoric").click()

    for doc, numar in nefiscale:
        istoric()
        rand = p.locator(f".fac-frand-btn[data-id='{doc}']")
        expect(rand).to_be_visible(timeout=3000)
        expect(p.locator(f".fac-cont[data-cid='{doc}']")).to_have_count(0)
        rand.click()
        expect(p.locator(".fd-antet-sus h2")).to_contain_text(numar)
        expect(p.get_by_role("button", name="Contează", exact=True)).to_have_count(0)
    istoric()
    expect(p.locator(f".fac-cont[data-cid='{fid}']")).to_be_visible(timeout=3000)
    p.locator(f".fac-frand-btn[data-id='{fid}']").click()
    buton = p.get_by_role("button", name="Contează", exact=True)
    expect(buton).to_be_visible(timeout=2500)
    with p.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/contabilizeaza"), timeout=3500) as prim:
        buton.click()
    assert prim.value.ok
    if prim.value.json().get("cod") == "NESCHIMBATA":
        with p.expect_response(lambda r:"confirma=true" in r.url, timeout=3500) as confirmat:
            p.get_by_role("button", name="Retrimite fără schimbări").click()
        assert confirmat.value.ok
    expect(buton).to_have_count(0)
    assert rows(caz, """SELECT COUNT(*) FROM miscari_stoc m WHERE m.factura_id=%s AND m.tip='iesire' AND m.anuleaza_id IS NULL
                        AND NOT EXISTS (SELECT 1 FROM miscari_stoc r WHERE r.anuleaza_id=m.id)""", (fid,)) == [(2,)]
