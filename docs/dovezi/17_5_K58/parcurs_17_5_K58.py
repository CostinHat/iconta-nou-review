from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg,ctx):
    if urlsplit(pg.url).hostname not in ("localhost","127.0.0.1","::1"):
        raise ValueError("Se cere copia de test locală")
    pg.set_viewport_size({"width":603,"height":590})
    pg.locator('.cab-salut [data-banda="raport"] .cab-card-titlu').wait_for()
    def pas(nume):
        print(VP.verifica_pagina(pg,ctx.lot,nume,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
    pas("cabinet")
    pg.set_viewport_size({"width":1366,"height":768})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text("F1 Comert Stoc SRL",exact=True)).click()
    target = pg.locator("#fa-facturi")
    group = target.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if group.count() and not group.is_visible():
        pg.locator('button[aria-controls="%s"]' % group.get_attribute("id")).click()
    target.click()
    pg.locator("#fac-primite").click()
    pg.locator("#fp-manual").click()
    pg.locator("#pm-data").fill("2026-11-18")
    pg.locator("#pm-tara").fill("DE")
    pg.locator("#pm-cui").fill("DE136695976")
    pg.locator("#pm-cui").press("Tab")
    assert pg.locator("#pm-tara").input_value() == "DE"
    assert pg.locator("#pm-cui").input_value() == "DE136695976"
    field=pg.locator('[data-k56="intrebare-ic"] legend')
    if field.count() and field.is_visible():
        field.scroll_into_view_if_needed()
    pas("factura_ue")
