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



def cauta(pg,titlu):
    pg.keyboard.press("Control+k")
    pg.locator(TOP+"#cautare-fereastra").fill(titlu)
    pg.get_by_role("option").filter(has=pg.get_by_text(titlu,exact=True)).first.click()


def ruleaza(pg,ctx):
    origine=urlsplit(pg.url)
    if origine.scheme!="http" or origine.hostname not in ("localhost","127.0.0.1") or origine.port!=8019:
        raise ValueError("Parcursul cere copia locală 8019")
    def citeste(pas,selector):
        pg.locator(TOP+selector).first.scroll_into_view_if_needed()
        print(VP.verifica_pagina(pg,ctx.lot,pas,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
    pg.set_viewport_size({"width":1366,"height":768})
    deschide_card(pg,"F1 Comert Stoc SRL")
    citeste("firma-initiala",".fir-firma-nume")
    cauta(pg,"Firme existente")
    pg.locator(TOP+"#firme-lista button").filter(has=pg.get_by_text("FISCALOS ICONTA S.R.L.",exact=True)).click()
    cauta(pg,"Istoric facturi")
    pg.locator(TOP+"#fac-prev").wait_for()
    citeste("firma-dupa-cautare",".fir-firma-nume")
    deschide_card(pg,"F5 SRL Salariati SRL","#fa-salariati")
    citeste("reges",'#sp-carduri [data-card="reges"]')
