"""17.5-K1 · Facturi primite: b.4 (AC503), b.5 (AC504), b.11 (AC510), b.23 (AC522), b.24 (AC523).

Facturile sunt e-Facturi UBL sintetice (furnizor de probă, CUI cu cifra de control verificată), puse în lista de validat a firmei F1 ca la
importul din SPV; contabilul le validează din ecran. Modulul rulează în afara plasei, cu restaurare.
"""
import datetime
import hashlib
import json
import uuid
from decimal import Decimal

import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"


def cui_proba():
    """Un CUI sintetic, nou la fiecare apel, cu cifra de control calculată (cheia 753217532): furnizor fără istoric."""
    baza = str(uuid.uuid4().int % 9000000 + 41000000)
    s = sum(int(c) * int(k) for c, k in zip(baza.rjust(9, "0"), "753217532")) * 10 % 11
    return baza + str(0 if s == 10 else s)


def _xml(numar, data, linii, furnizor, cui_furnizor):
    """linii = [(denumire, baza, cota)] -> UBL CIUS-RO."""
    baza = sum(Decimal(b) for _d, b, _c in linii)
    tva = sum((Decimal(b) * Decimal(c) / 100).quantize(Decimal("0.01")) for _d, b, c in linii)
    rand = "".join(f"""<cac:InvoiceLine><cbc:ID>{i}</cbc:ID><cbc:InvoicedQuantity unitCode="H87">1</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount currencyID="RON">{Decimal(b):.2f}</cbc:LineExtensionAmount><cac:Item><cbc:Name>{d}</cbc:Name>
    <cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>{c}</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory></cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="RON">{Decimal(b):.2f}</cbc:PriceAmount></cac:Price></cac:InvoiceLine>""" for i, (d, b, c) in enumerate(linii, 1))
    cui_f1 = "".join(ch for ch in sql("SELECT cui FROM public.tenants WHERE nume = %s", (F1,))[0][0] if ch.isdigit())
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:efactura.mfinante.ro:CIUS-RO:1.0.1</cbc:CustomizationID>
  <cbc:ID>{numar}</cbc:ID><cbc:IssueDate>{data}</cbc:IssueDate><cbc:DueDate>{data}</cbc:DueDate><cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>
  <cbc:DocumentCurrencyCode>RON</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty><cac:Party><cac:PostalAddress><cbc:StreetName>Str. Proba 1</cbc:StreetName><cbc:CityName>SECTOR1</cbc:CityName>
    <cbc:CountrySubentity>RO-B</cbc:CountrySubentity><cac:Country><cbc:IdentificationCode>RO</cbc:IdentificationCode></cac:Country></cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>RO{cui_furnizor}</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>{furnizor}</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party><cac:PostalAddress><cbc:StreetName>Str. Comertului 1</cbc:StreetName><cbc:CityName>SECTOR1</cbc:CityName>
    <cbc:CountrySubentity>RO-B</cbc:CountrySubentity><cac:Country><cbc:IdentificationCode>RO</cbc:IdentificationCode></cac:Country></cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>RO{cui_f1}</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>{F1}</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingCustomerParty>
  <cac:TaxTotal><cbc:TaxAmount currencyID="RON">{tva:.2f}</cbc:TaxAmount><cac:TaxSubtotal><cbc:TaxableAmount currencyID="RON">{baza:.2f}</cbc:TaxableAmount>
    <cbc:TaxAmount currencyID="RON">{tva:.2f}</cbc:TaxAmount><cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>21</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>
  <cac:LegalMonetaryTotal><cbc:LineExtensionAmount currencyID="RON">{baza:.2f}</cbc:LineExtensionAmount><cbc:TaxExclusiveAmount currencyID="RON">{baza:.2f}</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="RON">{baza + tva:.2f}</cbc:TaxInclusiveAmount><cbc:PayableAmount currencyID="RON">{baza + tva:.2f}</cbc:PayableAmount></cac:LegalMonetaryTotal>
  {rand}
</Invoice>
""".encode("utf-8")


def _de_validat(linii, data="2026-10-20", cui=None):
    """O e-Factură primită, în lista de validat a lui F1 (furnizor nou, dacă nu se dă CUI-ul). -> (schema, id rând, număr)."""
    s = sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (F1,))[0][0]
    numar = "K1F%s" % uuid.uuid4().hex[:8].upper()
    cui = cui or cui_proba()
    furnizor = "FURNIZOR PROBA %s SRL" % cui
    xml = _xml(numar, data, linii, furnizor, cui)
    cif = "".join(c for c in sql('SELECT cui FROM "%s".firma_profil WHERE id = 1' % s)[0][0] if c.isdigit())
    pid = sql('INSERT INTO "%s".efactura_primite (id_mesaj_anaf, cif_emitent, cif_beneficiar, tip, xml_brut, xml_sha256, status) '
              "VALUES (%%s, %%s, %%s, 'MANUAL', %%s, %%s, 'ciorna') RETURNING id" % s,
              ("e2e-k1-" + numar, cui, cif, xml.decode("utf-8"), hashlib.sha256(xml).hexdigest()))[0][0]
    return s, pid, numar


def _deschide(pg, pid):
    firm(pg, F1, "facturi")
    w = window(pg)
    w.locator("#fac-primite").click()
    w.locator(".fac-primita-btn[data-id='%d']" % pid).first.click()
    expect(w.locator("#pr-cont")).to_be_visible(timeout=20000)
    return w


def _valideaza(pg, w, pid):
    grup = w.locator("#pr-furnizor-incasare").locator("xpath=preceding-sibling::*[@role='radiogroup'][1]")
    if grup.count():                                                          # ANAF (simulat) nu știe furnizorul de probă: contabilul alege
        grup.get_by_role("radio", name="Nu", exact=True).click()
    with pg.expect_response(lambda r: "/facturi-primite/%d/valideaza" % pid in r.url, timeout=40000) as rr:
        w.locator("#pr-valideaza").click()
        pg.locator("#ca-ok").click()
    assert rr.value.status == 200, rr.value.text()
    return rr.value.json()


def _note(s, numar):
    return sorted((d, c, Decimal(x)) for d, c, x in sql(
        'SELECT l.cont_debit, l.cont_credit, l.suma FROM "%s".inregistrari_linii l JOIN "%s".inregistrari i ON i.id = l.inregistrare_id '
        'JOIN "%s".facturi f ON f.id = i.factura_id WHERE f.numar = %%s AND f.directie = \'primita\'' % (s, s, s), (numar,)))


@pytest.mark.parametrize("pas", ["b.4"])
def test_ac503_contul_de_cheltuiala_propus_si_editabil(browser, pas):
    cui = cui_proba()
    s, pid, numar = _de_validat([("Servicii medicina muncii noiembrie", "200", 21)], cui=cui)
    _s, pid2, _n = _de_validat([("Reinnoire domeniu .ro firma-proba.ro", "80", 21)], cui=cui)     # același furnizor: contul învățat
    _s, pid3, _n = _de_validat([("Reinnoire domeniu .ro firma-proba.ro", "80", 21)])               # alt furnizor, fără istoric
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _deschide(pg, pid)
        expect(w.locator("#pr-cont")).to_have_value("628")                    # furnizor fără istoric: sugestia după linie
        expect(w.locator("#pr-cont-motiv")).to_contain_text("medicina muncii")
        w.locator("#pr-cont").fill("6588")                                     # editarea manuală se păstrează
        _valideaza(pg, w, pid)
        assert ("6588", "401", Decimal("200.00")) in _note(s, numar)
        w = _deschide(pg, pid2)
        expect(w.locator("#pr-cont")).to_have_value("6588")                   # alegerea învățată pe furnizor rămâne prioritară
        w = _deschide(pg, pid3)
        expect(w.locator("#pr-cont")).to_have_value("628")
        expect(w.locator("#pr-cont-motiv")).to_contain_text("domeniu")


@pytest.mark.parametrize("pas", ["b.5"])
def test_ac504_deducere_50_vehicul_la_combustibil(browser, pas):
    s, pid, numar = _de_validat([("Motorina standard", "400", 21)])
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _deschide(pg, pid)
        optiune = w.locator('[data-k1="deducere-vehicul"]').first              # butonul liniei (grupul DS) sau opțiunea listei
        expect(optiune).to_have_text("Deducere 50% – vehicul")
        if w.locator("select.pr-dest").first.is_visible():
            w.locator("select.pr-dest").first.select_option("vehicul_50")
        else:
            expect(optiune).to_be_visible()
            optiune.click()
        w.locator("#pr-cont").fill("6022")
        _valideaza(pg, w, pid)
        assert _note(s, numar) == [("4426", "401", Decimal("42.00")), ("6022", "401", Decimal("42.00")), ("6022", "401", Decimal("400.00"))]
        assert sum(x for _d, _c, x in _note(s, numar)) == Decimal("484.00")


@pytest.mark.parametrize("pas", ["b.23"])
def test_ac522_avertizarea_carburantului_pe_linia_ei_fara_schimbarea_deducerii(browser, pas):
    s, pid, numar = _de_validat([("Motorina standard", "400", 21), ("Servicii contabilitate", "100", 21)])
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _deschide(pg, pid)
        expect(w.locator("#pr-avert-carburant")).to_be_visible()
        expect(w.locator("#pr-avert-carburant")).to_contain_text("Deducere 50%")
        expect(w.locator('.pr-avert-linie[data-linie="0"]')).to_be_visible()
        expect(w.locator('.pr-avert-linie[data-linie="1"]')).to_have_count(0)  # serviciul fără legătură cu vehiculul
        w.locator("#pr-cont").fill("628")
        _valideaza(pg, w, pid)
        assert ("4426", "401", Decimal("105.00")) in _note(s, numar)           # avertizarea nu schimbă deducerea


@pytest.mark.parametrize("pas", ["b.24"])
def test_ac523_corectia_tva_a_facturii_validate(browser, pas):
    s, pid, numar = _de_validat([("Motorina standard", "400", 21)], data="2026-07-20")
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _deschide(pg, pid)
        w.locator("#pr-cont").fill("6022")
        r = _valideaza(pg, w, pid)
        fid = r.get("factura_id") or sql('SELECT id FROM "%s".facturi WHERE numar = %%s AND directie = \'primita\'' % s, (numar,))[0][0]
        firm(pg, F1, "facturi")
        w = window(pg)
        w.locator("#fac-istoric").click()
        rand = w.locator(".fac-frand-btn[data-id='%s']" % fid)
        for _ in range(30):                                                   # istoricul pornește pe luna de azi; factura e din 07/2026
            pg.wait_for_timeout(700)
            if rand.count():
                break
            if w.get_by_text("Luna 07/2026").count() and w.locator("#fac-mai-multe").count():
                w.locator("#fac-mai-multe").click()
            else:
                w.locator("#fac-prev").click()
        rand.first.click()
        buton = w.locator("#fd-corectie-tva")
        expect(buton).to_be_visible()
        buton.click()
        expect(w.locator("#fd-act-rez")).not_to_be_empty()
        if w.locator("#fd-corectie-noua").count():
            w.locator("#fd-corectie-noua").click()
        cor = sql('SELECT nota_id, tva_initial, tva_nedeductibil FROM "%s".corectii_tva WHERE factura_id = %%s' % s, (fid,))
        assert len(cor) == 1 and (Decimal(cor[0][1]), Decimal(cor[0][2])) == (Decimal("84.00"), Decimal("42.00"))
        assert sorted(sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s' % s, (cor[0][0],))) == [
            ("6022", "4426", Decimal("42.00"))]
        assert sql('SELECT status FROM "%s".facturi WHERE id = %%s' % s, (fid,))[0][0] != "ciorna"   # factura rămâne validată
        r2 = pg.evaluate("""([t, f]) => fetch('/tenants/' + t + '/facturi/' + f + '/corectie-tva', {method: 'POST', headers: {'Content-Type':
                              'application/json', Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: '{}'}).then(r => r.status)""",
                         [sql("SELECT id FROM public.tenants WHERE nume = %s", (F1,))[0][0], fid])
        assert r2 in (409, 422)                                               # recalcularea nu dublează
        assert len(sql('SELECT id FROM "%s".corectii_tva WHERE factura_id = %%s' % s, (fid,))) == 1


@pytest.mark.parametrize("pas", ["b.11"])
def test_ac510_comparatia_d300_pe_perioada_din_vector(browser, pas):
    tid, s = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F1,))[0]
    sql('DELETE FROM "%s".vector_fiscal_perioade WHERE obligatie = \'tva\'' % s)
    for per, de_la, pana in (("lunar", datetime.date(2024, 4, 1), datetime.date(2026, 4, 1)), ("trimestrial", datetime.date(2026, 11, 12), None)):
        sql('INSERT INTO "%s".vector_fiscal_perioade (obligatie, periodicitate, de_la, pana_la, sursa) VALUES (\'tva\', %%s, %%s, %%s, \'manual\')' % s,
            (per, de_la, pana))
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        firm(pg, F1)
        def tva(an, luna):
            r = pg.evaluate("""([t, a, l]) => fetch('/control-fiscal/' + t + '?an=' + a + '&luna=' + l, {headers:
                               {Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}}).then(r => r.json())""", [tid, an, luna])
            return (r.get("verificari_contabile") or {}).get("tva_incrucisat") or {}
        noi = tva(2026, 11)
        assert noi.get("perioada") == "T4/2026"                                # noiembrie e în T4 (trimestrial din 12.11.2026), nu în T3
        assert any(str(x.get("motiv", "")).startswith("Lipsește decontul D300 T4/2026") for x in noi.get("constatari") or [])
        assert tva(2025, 3).get("perioada") in ("03/2025", None) and tva(2025, 3).get("perioada") != "T1/2025"   # lunar până la 01.04.2026
        pauza = tva(2026, 7)                                                   # pauza de înregistrare: nimic de comparat
        assert not pauza.get("constatari") and "istoricul vectorului fiscal" in json.dumps(pauza, ensure_ascii=False), pauza
