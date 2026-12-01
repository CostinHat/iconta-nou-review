"""Parcursul oracolului nativ, în sesiunea pe care o deschide verificatorul."""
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
    pg.set_viewport_size({"width":1366,"height":768})
    firm(pg,"#fa-facturi");pg.locator(TOP+"#fac-emite").click();pg.locator(TOP+"#em-cui").wait_for()
    check("emite")
    pg.set_viewport_size({"width":603,"height":590})
    pattern="**/tenants/105779/banca/reconciliere"
    pg.route(pattern,lambda r:r.fulfill(json={"linii":bank_data()}))
    try:
        firm(pg,"#fa-banca")
        card=pg.locator(TOP+'#bk-carduri [data-card="explicatii"]')
        card.wait_for();card.scroll_into_view_if_needed()
        check("banca")
        card.click()
        for k in BANK:pg.locator(TOP+"#bk-expl-"+k).wait_for(state="attached")
    finally:
        pg.unroute(pattern)
    for name in FIELDS:
        op,tab,field,value,target,key,reason=FIELDS[name]
        endpoint="**/tenants/105779/operatiuni-date?ce="+key+"*"
        pg.route(endpoint,lambda r:r.fulfill(json={"obiecte":[],"facturi":[],"conturi":[]}))
        try:
            firm(pg,"#fa-operatiuni")
            pg.locator(TOP+f'button[data-grup="{tab}"]').click()
            pg.locator(TOP+f'button[data-op="{op}"]').click()
            choose(pg,field,value)
            loc=pg.locator(TOP+"#op-"+target).locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
            pg.wait_for_function("([s,t])=>document.querySelector(s)?.closest('.camp')?.textContent.includes(t)",arg=[TOP+"#op-"+target,reason])
            loc.scroll_into_view_if_needed()
            check(name)
        finally:pg.unroute(endpoint)
    pg.set_viewport_size({"width":1366,"height":768})
    home(pg)
    card=pg.locator('button.cab-card:has([data-cheie="consultanta"])')
    if not card.is_visible():pg.locator("#fg-consultanta button").first.click()
    card.click();pg.locator(TOP+"#cc-lista").wait_for();check("consultanta")
    firm(pg,"#fa-consultanta");m=pg.locator(TOP+'[data-masura="M2"]')
    m.locator(".cs-det-btn").click()
    line=m.get_by_text("Estimarea de bază privește",exact=False)
    if line.count():line.first.scroll_into_view_if_needed()
    else:m.get_by_text("Voucherele de vacanță nu sunt calculate",exact=False).first.scroll_into_view_if_needed()
    check("vouchere")

    firm(pg,"#fa-regfiscal")
    adj=pg.locator(TOP+"#aj-adauga")
    adj.wait_for(state="visible")
    assert not pg.locator(TOP+"#aj-suma").input_value().strip()
    adj.scroll_into_view_if_needed()
    check("ajustare")
    firm(pg,"#fa-facturi")
    pg.locator(TOP+"#fac-primite").click()
    trigger=pg.locator(TOP+"#fp-verifica")
    trigger.wait_for(state="attached")
    reason=pg.locator(TOP+"#fp-verifica-motiv")
    reason.wait_for(state="visible")
    reason.scroll_into_view_if_needed()
    check("primite-spv")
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
    check("nota-sursa")

    firm(pg,"#fa-stocuri")
    pg.locator(TOP+"#cv-toggle").click()
    search=pg.locator(TOP+"#cv-art-cauta")
    search.fill("Marfa A")
    select=pg.locator(TOP+"#cv-art")
    option=select.locator("option").filter(has_text="Marfa A")
    option.first.wait_for(state="attached")
    assert option.count()==1,"NEEXECUTAT: articolul nu e unic"
    if select.is_visible():
        select.select_option(value=option.get_attribute("value"))
    else:
        btn=select.locator("..").locator(".ds-lista-titlu").first
        btn.click()
        pg.get_by_role("option").filter(has_text="Marfa A").first.click()
    # Leagă afișarea fișei de articolul ales, cu select nativ sau listă compusă.
    articol = option.get_attribute("value")
    assert select.input_value() == articol, "NEEXECUTAT: alt articol selectat"
    with pg.expect_response(lambda r: urlsplit(r.url).path == f"/tenants/105779/stocuri/articole/{articol}/fisa") as raspuns:
        pg.locator(TOP + "#cv-fisa").click()
    assert raspuns.value.ok, "NEEXECUTAT: fișa articolului nu s-a încărcat"
    articol_primit = raspuns.value.json()["articol"]
    assert (str(articol_primit["id"]), articol_primit["denumire"], articol_primit["um"]) == (articol, "Marfa A", "buc"), "NEEXECUTAT: alt articol sau altă unitate"
    assert re.search(r"\bbuc\b", option.text_content()), "NEEXECUTAT: unitatea lipsește din alegerea articolului"
    titlu = pg.locator(TOP + "#cv-fisa-zona .pf-frand-nume:has(+ .cv-fisa-totaluri)").first
    titlu.wait_for(state="visible")
    assert titlu.inner_text().strip() == "Fișa: Marfa A", "NEEXECUTAT: altă fișă de magazie"
    totaluri = pg.locator(TOP + "#cv-fisa-zona .cv-fisa-totaluri")
    totaluri.wait_for(state="visible")
    titlu.evaluate("(el) => el.scrollIntoView({block: 'center'})")
    check("miscari-articol")
