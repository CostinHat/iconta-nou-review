"""Parcursul oracolului nativ, în sesiunea pe care o deschide verificatorul."""
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
import verifica_pas as VP

# [17.5-F15] ajutoarele probei j (e2e_fundatie_17_5_F15.py: TOP … choose), copiate literal: lansatorul admite numai playwright, verifica_pas și biblioteca standard.
TOP = ".fereastra-overlay:not(.fundal) "
SIZES = ((1366, 768), (603, 590))
FIRM = "F1 Comert Stoc SRL"
FIELDS = {
    "obiect": ("obiect_inv", "lunar", "operatie", "dare_folosinta", "obiect_id", "obiecte",
               "Niciun obiect intrat și nedat în folosință (intrarea cu nota validată)"),
    "factura": ("provizion", "rar", "fel", "creanta", "factura_id", "facturi_neincasate",
                "Nicio factură emisă neîncasată"),
    "trezorerie": ("decont_valuta", "lunar", "tip", "creanta", "cont_banca", "conturi_trezorerie",
                   "Planul firmei n-are niciun cont 5124, 5121 sau 5314"),
}
BANK = {"fara_potrivire": 4, "de_verificat": 1, "partial": 1, "nota_propusa": 1, "nevalidata": 4}
LABELS = ["4 fără potrivire", "1 potrivire de verificat", "1 potrivire parțială", "1 operațiune a băncii", "4 contate, note nevalidate"]


def bank_data():
    rows = []
    for i in range(10):
        row = dict(id=i + 1, data="2026-10-12", tip="incasare", suma=100, descriere="Probă F15", status="nou")
        if i == 4:
            row.update(status="potrivit", alocari=dict(status_match="galben", incredere="de_verificat"))
        if i == 5:
            row["nota_propusa"] = dict(debit="5121", credit="766")
        if i >= 6:
            row.update(status="contat", nota_stare=dict(nota_status="ciorna", nevalidate=1))
        rows.append(row)
    return rows


def choose(page, field, value):
    sel = page.locator(TOP + "#op-" + field)
    loc = sel.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
    radio = loc.locator(f'button[data-valoare="{value}"]')
    if radio.is_visible():
        radio.click()
    elif sel.is_visible():
        sel.select_option(value)
    else:
        text = sel.locator(f'option[value="{value}"]').inner_text()
        loc.locator(".ds-lista-titlu").click()
        loc.get_by_role("option").filter(has_text=text).click()
    if sel.input_value() != value:
        raise ValueError(f"Alegere neexecutată: {field}={value}")

def home(page):
    page.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")
    page.goto(page.evaluate("location.origin")+"/",wait_until="domcontentloaded")
    page.locator("button.cab-card").first.wait_for()

def firm(page, key):
    home(page)
    page.locator("button.cab-card:has([data-cheie='firme'])").click()
    choice=page.locator(TOP+"#opt-existente")
    choice.click()
    page.locator(TOP+"#firme-lista button.firme-rand").filter(has=page.get_by_text(FIRM,exact=True)).click()
    target=page.locator(TOP+key)
    target.wait_for(state="attached")
    group=target.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if group.count() and not group.is_visible():
        page.locator(TOP+'button[aria-controls="'+group.get_attribute("id")+'"]').click()
    target.click()

def ruleaza(pg,ctx):
    origin=urlsplit(pg.url)
    if origin.scheme!="http" or origin.hostname not in ("localhost","127.0.0.1") or origin.port!=8019:
        raise ValueError("Parcursul cere copia 8019")
    def check(step):
        pg.evaluate("()=>document.fonts.ready.then(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))))")
        print(VP.verifica_pagina(pg,ctx.lot,step,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
    pg.set_viewport_size({"width":603,"height":590})
    pattern="**/tenants/105779/banca/reconciliere"
    pg.route(pattern,lambda r:r.fulfill(json={"linii":bank_data()}))
    try:
        firm(pg,"#fa-banca")
        card=pg.locator(TOP+'#bk-carduri [data-card="explicatii"]')
        card.wait_for();card.scroll_into_view_if_needed()
        card.evaluate("(e)=>e.scrollIntoView({block:'center',inline:'center'})")
        pg.wait_for_function("(s)=>{const e=document.querySelector(s),b=e.getBoundingClientRect();return b.left>=0 && b.right<=innerWidth && b.top>=0 && b.bottom<=innerHeight}",arg=TOP+'#bk-carduri [data-card="explicatii"]')
        check("banca")
        card.click()
        for k in BANK:pg.locator(TOP+"#bk-expl-"+k).wait_for(state="attached")
    finally:
        pg.unroute(pattern)
    pg.set_viewport_size({"width":1366,"height":768})
    firm(pg,"#fa-facturi")
    pg.locator(TOP+"#fac-istoric").click()
    # Luna din snapshot este explicită; în funcție de luna de pornire alegem distanța necesară.
    # Alegerea se face prin antetul perioadei, iar documentul are identitate distinctă.
    for _ in range(120):
        prev=pg.locator(TOP+"#fac-prev")
        prev.wait_for(state="visible")
        header=prev.locator("..")
        month=header.inner_text().casefold()
        if 'octombrie 2026' in month or '10/2026' in month or '10.2026' in month:
            break
        prev.click()
        pg.wait_for_function("(old)=>{const b=document.querySelector('.fereastra-overlay:not(.fundal) #fac-prev');return b&&b.parentElement.innerText.toLowerCase()!==old}",arg=month)
    else:
        raise ValueError("NEEXECUTAT: luna 10/2026 a notei martor")
    import re
    row=pg.locator(TOP+"button.fac-frand-btn").filter(has=pg.locator(".pf-frand-nume").filter(has_text=re.compile(r"F1A\s*(?:nr\.?\s*|[-/]\s*)?0*19(?:\D|$)",re.I)))
    while not row.count() and pg.locator(TOP+"#fac-mai-multe").is_visible():
        pg.locator(TOP+"#fac-mai-multe").click()
    assert row.count()==1,"NEEXECUTAT: Factura F1A nr. 19 nu are identitate unică"
    row.click()
    pg.locator(TOP+"#fd-vezi-nota").wait_for(state="attached")
    pg.locator(TOP+"#fd-vezi-nota").click()
    lines=pg.locator(TOP+"#fd-nota-linii")
    lines.wait_for(state="visible")
    assert "31.10.2026" in pg.locator(TOP+"#fd-nota-data").inner_text()
    lines.scroll_into_view_if_needed()
    pg.locator(TOP+"#fd-nota-linii").get_by_text("4111 = 707",exact=False).first.evaluate("(e)=>e.scrollIntoView({block:'center'})")
    check("nota-sursa")

    firm(pg,"#fa-raportz")
    pg.locator(TOP+"#z-salveaza").scroll_into_view_if_needed()
    check("raport-z")
    firm(pg,"#fa-casa")
    pg.locator(TOP+"#c-toggle").click()
    pg.locator(TOP+"h2.pf-titlu").scroll_into_view_if_needed()
    title = pg.locator(TOP + "h2.pf-titlu")
    help_button = title.locator('button[data-ajutor="F017"]')
    check("dispozitie")
    if title.locator("button[data-ajutor]").count() == 1 and help_button.count() == 1:
        with pg.expect_response(lambda r: urlsplit(r.url).path == "/ajutor/F017") as request:
            help_button.click()
        response = request.value
        assert response.ok and response.json()["id"] == "F017"
        pg.locator(TOP + ".aj-continut").wait_for(state="visible")
    check("ajutor-dispozitie")
