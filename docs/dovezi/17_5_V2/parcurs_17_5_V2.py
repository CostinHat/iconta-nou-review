"""Parcurs de produs 17.5-V2, pe copia de test. Primește pagina autentificată de la verificator."""
import re
from urllib.parse import urlsplit

import verifica_pas as VP

TOP = ".fereastra-overlay:not(.fundal) "


def deschide_card(pg, firma, card=None):
    pg.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")
    pg.goto(pg.evaluate("location.origin") + "/", wait_until="domcontentloaded")
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator(TOP + "#opt-existente").click()
    pg.locator(TOP + "#firme-lista button.firme-rand").filter(has=pg.get_by_text(firma, exact=True)).click()
    if card is None:
        return
    tinta = pg.locator(TOP + card)
    tinta.wait_for(state="attached")
    grup = tinta.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator(TOP + f'button[aria-controls="{grup.get_attribute("id")}"]').click()
    tinta.click()


def luna_facturilor(pg, an, luna):
    antet = pg.locator(TOP + ".pf-intro:has(#fac-prev)")
    tinta = an * 12 + luna
    while True:
        afisaj = antet.inner_text()
        gasit = re.search(r"Luna\s+(\d{2})/(\d{4})\b", afisaj)
        if not gasit:
            raise ValueError(f"Perioada nu poate fi citită: {afisaj!r}")
        curenta = int(gasit[2]) * 12 + int(gasit[1])
        if curenta == tinta:
            return
        buton = "#fac-prev" if curenta > tinta else "#fac-next"
        pg.locator(TOP + buton).click()
        pg.wait_for_function(
            "(v) => {const e=document.querySelector('.fereastra-overlay:not(.fundal) .pf-intro:has(#fac-prev)');"
            "return e && e.innerText.match(/Luna\\s+(\\d{2}\\/\\d{4})/)?.[1] !== v}",
            arg=gasit.group(1) + "/" + gasit.group(2),
        )
        nou = antet.inner_text()
        citit = re.search(r"Luna\s+(\d{2})/(\d{4})\b", nou)
        asteptat = curenta + (-1 if curenta > tinta else 1)
        if not citit or int(citit[2]) * 12 + int(citit[1]) != asteptat:
            raise ValueError(f"Schimbarea lunii nu a produs perioada vecină: {nou!r}")


def ruleaza(pg, ctx):
    origine = urlsplit(pg.url)
    if origine.scheme != "http" or origine.hostname not in ("localhost", "127.0.0.1") or origine.port != 8019:
        raise ValueError("Parcursul cere copia locală 8019")

    def citeste(pas):
        print(VP.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv))

    pg.set_viewport_size({"width": 1366, "height": 768})
    deschide_card(pg, "F1 Comert Stoc SRL", "#fa-facturi")
    pg.locator(TOP + "#fac-istoric").click()
    luna_facturilor(pg, 2026, 10)
    citeste("luna-istoric")
    numar = re.compile(r"\bF1A\s*(?:nr\.?\s*|[-/]\s*)?0*19(?:\D|$)", re.I)
    rand = pg.locator(TOP + "button.fac-frand-btn").filter(has=pg.locator(".pf-frand-nume").filter(has_text=numar))
    while not rand.count() and pg.locator(TOP + "#fac-mai-multe").is_visible():
        valoare = pg.locator(TOP + "button.fac-frand-btn").count()
        pg.locator(TOP + "#fac-mai-multe").click()
        pg.wait_for_function("(n)=>document.querySelectorAll('.fereastra-overlay:not(.fundal) button.fac-frand-btn').length > n", arg=valoare)
    if rand.count() != 1:
        raise ValueError("F1A nr. 19 nu are un rând unic în octombrie")
    rand.click()
    pg.locator(TOP + "#fd-vezi-nota").click()
    pg.locator(TOP + "#fd-nota-linii").get_by_text("4111 = 707", exact=False).first.evaluate("(e)=>e.scrollIntoView({block:'center'})")
    citeste("nota-facturii")

    deschide_card(pg, "F1 Comert Stoc SRL", "#fa-casa")
    rez = pg.locator(TOP + "#c-rezumat")
    for _ in range(24):
        text = rez.inner_text()
        luna = re.search(r"Luna (\d{2})/(\d{4})", text)
        if not luna:
            raise ValueError(f"Luna registrului de casă lipsește: {text!r}")
        data = (int(luna[2]), int(luna[1]))
        if data == (2026, 10):
            break
        pg.locator(TOP + ("#c-prev" if data > (2026, 10) else "#c-next")).click()
        pg.wait_for_function("(x) => !document.querySelector('#c-rezumat').innerText.includes(x)", arg=luna[0])
    martor = pg.locator(TOP + "#c-tabel tbody[data-tn='n177'] tr.tn-rand td:nth-child(3)")
    martor.scroll_into_view_if_needed()
    citeste("explicatie-z-0050")

    deschide_card(pg, "FISCALOS ICONTA S.R.L.")
    pg.keyboard.press("Control+k")
    pg.locator(TOP + "#cautare-fereastra").fill("Control fiscal")
    pg.get_by_role("option").filter(has_text="Control fiscal pe toate firmele").click()
    pg.locator(TOP + "#cf-lista tr").filter(has_text="F6 Migrare Test SRL").get_by_role("button", name="Deschide").click()
    pg.locator(TOP + "h2").filter(has_text="Detaliu firmă").first.wait_for()
    citeste("antet-f6-din-fiscalos")
