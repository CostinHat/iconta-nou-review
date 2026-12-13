"""Verifică destinația în browser și pe firma aleasă. Inventarul de interogări vine din registru.
Include F026 (D100), F028 (D112), F034 (D394) și F035 (D406).
"""
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA, sesiune
from core.ceas_proba import MOMENT_REF
from core import declaratii_api
from e2e_pilot_17_5_V import verdict_real
from e2e_pilot_17_5_F157 import firm, home, window

RAD = Path(__file__).resolve().parents[2]
SEF = "dovada.71507@sesiuneab.test"


def declaratii_cu_ecran():
    with (RAD / "core/catalog_ecrane.json").open() as fis:
        intrari = [f for p in json.load(fis) for f in p.get("functii", [])
                   if f["fel"] in ("declaratie", "bilant")]
    exceptii = {f["tip"] for f in intrari if f.get("acces") == "fără ecran"}

    return [f for f in intrari if f["tip"] not in exceptii]


def test_declaratiile_cu_ecran_sunt_in_registru():
    with verdict_real("b.14"):
        oferite = {f["tip"] for f in declaratii_cu_ecran()}
        # [17.5-T] actualizat la AC436 (core/catalog_ecrane.json, acces «declarații speciale»: cele 18 au fereastra comună și se caută ca celelalte)
        assert set(declaratii_api._DOAR_API) <= oferite
        asteptate = set(declaratii_api.DECLARATII)
        assert asteptate == {tip for tip in oferite if tip.startswith("d")}, sorted(asteptate - oferite)


@pytest.fixture(scope="module")
def firme_declaratii(browser):
    assert urlsplit(BAZA).hostname in ("127.0.0.1", "localhost")
    with browser.new_context(service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune(SEF))
        pg = ctx.new_page()
        home(pg)
        # Stabilim firma din vectorul fiscal real al snapshotului, înainte de căutare.
        firme = pg.evaluate("""async () => {
          const citeste = async ruta => {
            const r = await fetch(ruta, {headers: {Authorization: 'Bearer '+sessionStorage.getItem('iconta_token')}});
            if (!r.ok) throw new Error(ruta + ' ' + r.status);
            return r.json();
          };
          const {tenants} = await citeste('/tenants');
          const firme = [];
          for (const t of tenants) {
            const d = await citeste('/declaratii/tipuri?tenant_id='+t.id);
            firme.push({nume:t.nume, tip:t.tip_firma, disponibile:d.tipuri.filter(c => !d.neaplicabile[c])});
          }
          return firme;
        }""")
        pg.close()
        return firme


@pytest.fixture(scope="module")
def firme_declaratii_speciale(browser):
    """[17.5-T] adăugat la AC436 (core/catalog_ecrane.json: cele 18 declarații speciale au fereastra din grupul «Declarații speciale», decizia lui
    Costin din 09.12.2026): codurile speciale pe care selectorul firmei le oferă (`speciale`, fără `exclus`), pe fiecare firmă a snapshotului."""
    with browser.new_context(service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune(SEF))
        pg = ctx.new_page()
        home(pg)
        firme = pg.evaluate("""async () => {
          const citeste = async ruta => {
            const r = await fetch(ruta, {headers: {Authorization: 'Bearer '+sessionStorage.getItem('iconta_token')}});
            if (!r.ok) throw new Error(ruta + ' ' + r.status);
            return r.json();
          };
          const {tenants} = await citeste('/tenants');
          const firme = [];
          for (const t of tenants) {
            const d = await citeste('/declaratii/tipuri?tenant_id='+t.id);
            firme.push({nume:t.nume, tip:t.tip_firma, disponibile:(d.speciale || []).filter(f => !f.exclus).map(f => f.cod)});
          }
          return firme;
        }""")
        pg.close()
        return firme


@pytest.fixture
def mediu_declaratii(browser, firme_declaratii):
    with browser.new_context(service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune(SEF))
        yield ctx, firme_declaratii


@pytest.mark.parametrize("intrare", declaratii_cu_ecran(), ids=lambda f: f["tip"].upper())
def test_denumirea_si_fiecare_alias_deschid_declaratia(mediu_declaratii, intrare, request):
    ctx, firme = mediu_declaratii
    cod = intrare["tip"]
    bilant = intrare["fel"] == "bilant"
    if cod in declaratii_api._DOAR_API:   # [17.5-T] actualizat la AC436 (catalog_ecrane.json): firma care primește declarația în grupul «Declarații speciale»
        firme = request.getfixturevalue("firme_declaratii_speciale")
    eligibile = [f["nume"] for f in firme
                 if (f["tip"] == "srl" if bilant else cod in f["disponibile"])]
    assert eligibile, "Snapshotul trebuie să exercite cel puțin o firmă pentru " + cod
    firma = eligibile[0]
    queries = list(dict.fromkeys([intrare["titlu"], *intrare["cuvinte"]]))
    for i, q in enumerate(queries):
        # O filă nouă începe fără firma selectată în sessionStorage de interogarea precedentă.
        for cabinet in (True, False):
            with ctx.new_page() as pg:
                mica = (i % 2 == 0) == cabinet
                pg.set_viewport_size({"width": 603 if mica else 1366, "height": 590 if mica else 768})
                if cabinet:
                    home(pg)
                else:
                    firm(pg, firma)
                pg.keyboard.press("Control+k")
                camp = pg.locator("input.cautare-camp:focus")
                expect(camp).to_have_count(1)
                with pg.expect_response(lambda r: urlsplit(r.url).path == "/eu/cautare" and
                                        parse_qs(urlsplit(r.url).query).get("q") == [q]) as citire:
                    camp.fill(q)
                assert citire.value.ok
                opt = camp.locator("..").get_by_role("option").filter(has=pg.locator(".cautare-titlu").and_(pg.get_by_text(intrare["titlu"], exact=True)))
                expect(opt).to_have_count(1)
                opt.click()
                if cabinet:
                    picker = window(pg)
                    picker.locator("[data-alege-firma] input").fill(firma)
                    rand = picker.get_by_role("row").filter(has=pg.get_by_role("cell", name=firma, exact=True))
                    rand.get_by_role("button", name="Deschide").click()
                destinatie = window(pg)
                expect(destinatie.locator("#bl-tip" if bilant else "#dec-tip"), f"{q!r}, cabinet={cabinet}, {firma}").to_have_value(cod, timeout=20000)
                expect(pg.locator(".fereastra").last.locator(".fereastra-fir")).to_contain_text(firma)
