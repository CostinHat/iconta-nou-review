"""17.5-K1 · parcursul oracolului (a.1–a.6), la 603×590, pe copia locală.

Două lansări: contabilul firmei (a.1–a.5: Bancă, Registru jurnal, Bancă › Contează, Facturi primite › detaliu, Date firmă) și echipa iConta
(a.6: Panou Admin › Raportări). Ramura o dă rolul utilizatorului din sesiunea paginii. Acțiunile sunt numai pe ecran (deschide, încarcă un
fișier sintetic, apasă); verdictele le scrie verifica_pas.py.
"""
import json
import re
import uuid
from urllib.parse import urlsplit

import verifica_pas as VP

TOP = ".fereastra-overlay:not(.fundal)"
F1 = "F1 Comert Stoc SRL"


def _verifica(pg, ctx, pas):
    print(VP.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv))


def _acasa(pg):
    pg.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")   # pagina principală, fără fereastra rămasă deschisă
    pg.goto(urlsplit(pg.url)._replace(path="/", query="", fragment="").geturl(), wait_until="domcontentloaded")
    pg.locator("button.cab-card").first.wait_for()


def _firma(pg, cheie):
    _acasa(pg)
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator(TOP + " #opt-existente").click()
    pg.locator(TOP + " #firme-lista button.firme-rand").filter(has=pg.get_by_text(F1, exact=True)).click()
    tinta = pg.locator(TOP + " #fa-" + cheie)
    tinta.wait_for(state="attached")
    grup = tinta.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator(TOP + ' button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    tinta.click()
    pg.wait_for_timeout(1500)


def _cui_proba():
    baza = str(uuid.uuid4().int % 9000000 + 41000000)
    s = sum(int(c) * int(k) for c, k in zip(baza.rjust(9, "0"), "753217532")) * 10 % 11
    return baza + str(0 if s == 10 else s)


def _xml_carburant(numar, cui_furnizor, cui_firma):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:efactura.mfinante.ro:CIUS-RO:1.0.1</cbc:CustomizationID>
  <cbc:ID>{numar}</cbc:ID><cbc:IssueDate>2026-10-20</cbc:IssueDate><cbc:DueDate>2026-10-20</cbc:DueDate><cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>
  <cbc:DocumentCurrencyCode>RON</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty><cac:Party><cac:PostalAddress><cbc:StreetName>Str. Proba 1</cbc:StreetName><cbc:CityName>SECTOR1</cbc:CityName>
    <cbc:CountrySubentity>RO-B</cbc:CountrySubentity><cac:Country><cbc:IdentificationCode>RO</cbc:IdentificationCode></cac:Country></cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>RO{cui_furnizor}</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>BENZINARIA PROBA {numar} SRL</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party><cac:PostalAddress><cbc:StreetName>Str. Comertului 1</cbc:StreetName><cbc:CityName>SECTOR1</cbc:CityName>
    <cbc:CountrySubentity>RO-B</cbc:CountrySubentity><cac:Country><cbc:IdentificationCode>RO</cbc:IdentificationCode></cac:Country></cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>RO{cui_firma}</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>{F1}</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingCustomerParty>
  <cac:TaxTotal><cbc:TaxAmount currencyID="RON">84.00</cbc:TaxAmount><cac:TaxSubtotal><cbc:TaxableAmount currencyID="RON">400.00</cbc:TaxableAmount>
    <cbc:TaxAmount currencyID="RON">84.00</cbc:TaxAmount><cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>21</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>
  <cac:LegalMonetaryTotal><cbc:LineExtensionAmount currencyID="RON">400.00</cbc:LineExtensionAmount><cbc:TaxExclusiveAmount currencyID="RON">400.00</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="RON">484.00</cbc:TaxInclusiveAmount><cbc:PayableAmount currencyID="RON">484.00</cbc:PayableAmount></cac:LegalMonetaryTotal>
  <cac:InvoiceLine><cbc:ID>1</cbc:ID><cbc:InvoicedQuantity unitCode="H87">1</cbc:InvoicedQuantity><cbc:LineExtensionAmount currencyID="RON">400.00</cbc:LineExtensionAmount>
    <cac:Item><cbc:Name>Motorina standard</cbc:Name><cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>21</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory></cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="RON">400.00</cbc:PriceAmount></cac:Price></cac:InvoiceLine>
</Invoice>
""".encode("utf-8")


def _pas(pg, ctx, pas, actiuni):
    """Acțiunile pasului, apoi verificarea lui; o acțiune care nu se poate face (ecranul de pe E) nu oprește parcursul: oracolul judecă ce se vede."""
    try:
        actiuni()
    except Exception as e:   # noqa: BLE001 — se consemnează; verificarea pasului rulează oricum
        print("pasul %s: acțiunea n-a mers: %s" % (pas, str(e).splitlines()[0][:200]))
    _verifica(pg, ctx, pas)


def _banca(pg):
    _firma(pg, "banca")
    pg.locator(TOP + " #bk-fisier").wait_for(state="attached")


def _banca_conteaza(pg):
    tag = "K1PARCURS%s" % uuid.uuid4().hex[:4].upper()
    pg.locator(TOP + " #bk-fisier").set_input_files({"name": "extras_proba.csv", "mimeType": "text/csv",
                                                     "buffer": ("Data;Detalii;Suma\n02.11.2026;%s OP diverse;-300,00\n" % tag).encode("utf-8")})
    pg.wait_for_timeout(2000)
    if pg.locator(TOP + " #bk-import-confirma").count():
        alegere = pg.locator(TOP + " #bk-cont-ales")
        if alegere.count() and alegere.is_visible():
            alegere.select_option(index=1 if alegere.locator("option").count() > 1 else 0)
        elif pg.locator(TOP + " #bk-previzualizare [role='radio']").count():
            pg.locator(TOP + " #bk-previzualizare [role='radio']").first.click()
        pg.locator(TOP + " #bk-import-confirma").click()
    pg.locator(TOP + " tr.tn-rand", has_text=tag).first.wait_for(timeout=30000)
    _firma(pg, "banca")                                                       # fereastra din nou, fără mesajul importului
    rand = pg.locator(TOP + " tbody", has=pg.locator("tr.tn-rand", has_text=tag))
    rand.first.wait_for(timeout=30000)
    buton = rand.first.locator("[data-cont]").first
    pg.set_viewport_size({"width": 1366, "height": 768})                     # la 603×590 zona tabelului e sub bara de jos: clicul la 1366×768,
    try:
        buton.evaluate("e => e.scrollIntoView({block: 'center'})")
        buton.click(timeout=15000)
        pg.wait_for_timeout(1500)
    finally:
        pg.set_viewport_size({"width": 603, "height": 590})                  # verificarea la 603×590
        pg.wait_for_timeout(800)
    eticheta = pg.locator(TOP + ' [data-k1="cont-corespondent"]:visible label')
    if eticheta.count():
        eticheta.first.evaluate("e => e.scrollIntoView({block: 'start'})")


def _jurnal(pg):
    _firma(pg, "jurnal")
    pg.locator(TOP + " .pf-intro").first.wait_for()
    pg.wait_for_timeout(1000)


def _factura(pg):
    _firma(pg, "facturi")
    pg.locator(TOP + " #fac-primite").click()
    pg.locator(TOP + " #fp-actiuni").wait_for()
    numar = "K1CARB%s" % uuid.uuid4().hex[:6].upper()
    cui_firma = re.sub(r"\D", "", pg.locator(TOP + " .fir-firma-cui").first.inner_text())
    pg.locator(TOP + " #fp-xml").set_input_files({"name": numar + ".xml", "mimeType": "text/xml", "buffer": _xml_carburant(numar, _cui_proba(), cui_firma)})
    buton = pg.locator(TOP + " .fac-primita-btn", has_text=numar)
    buton.first.wait_for(timeout=30000)
    buton.first.click()
    pg.locator(TOP + " #pr-cont").wait_for(timeout=30000)
    optiune = pg.locator(TOP + ' [data-k1="deducere-vehicul"]:visible')
    if optiune.count():
        optiune.first.scroll_into_view_if_needed()


def _date_firma(pg):
    _firma(pg, "datefirma")
    pg.locator(TOP).get_by_role("tab", name="Evidența firmei").click()
    pg.wait_for_timeout(800)
    optiune = pg.locator(TOP + ' [data-k1="inchidere-lunara"]')
    if optiune.count():
        optiune.first.scroll_into_view_if_needed()


def _contabil(pg, ctx):
    _pas(pg, ctx, "banca", lambda: _banca(pg))                                # a.1 · Bancă F1
    _pas(pg, ctx, "banca-conteaza", lambda: _banca_conteaza(pg))              # a.3 · Contează pe o linie fără propunere sigură (importată din ecran)
    _pas(pg, ctx, "jurnal-ciorne", lambda: _jurnal(pg))                       # a.2 · Registru jurnal, cu ciornele proprii ale lunii de lucru
    _pas(pg, ctx, "factura-tva", lambda: _factura(pg))                        # a.4 · factură de carburant nevalidată (XML UBL sintetic)
    _pas(pg, ctx, "inchidere-lunara", lambda: _date_firma(pg))                # a.5 · Date firmă › Evidența firmei


def _raportari(pg):
    _acasa(pg)
    pg.get_by_role("button", name="Raportări").first.click()
    pg.locator(TOP + " .rap-tabs").wait_for()
    pg.wait_for_timeout(1500)


def _echipa(pg, ctx):
    _pas(pg, ctx, "raportari-nerasp", lambda: _raportari(pg))                 # a.6 · Panou Admin › Raportări


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("Parcurs exclusiv pe copia locală")
    pg.set_viewport_size({"width": 603, "height": 590})
    pg.locator("button.cab-card").first.wait_for()
    rol = (json.loads(pg.evaluate("sessionStorage.getItem('iconta_user')") or "{}") or {}).get("rol")
    if rol == "superadmin":
        _echipa(pg, ctx)
    else:
        _contabil(pg, ctx)
