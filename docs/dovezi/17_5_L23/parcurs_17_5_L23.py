from urllib.parse import urlsplit
import verifica_pas as VP

TOP = ".fereastra-overlay:not(.fundal)"


def ruleaza(pg,ctx):
    if urlsplit(pg.url).hostname not in ("localhost","127.0.0.1","::1"):
        raise ValueError("Se cere copia de test locală")
    def pas(cheie):
        print(VP.verifica_pagina(pg,ctx.lot,cheie,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
    pg.set_viewport_size({"width":603,"height":590})
    pg.locator('.cab-salut [data-banda="raport"] .cab-card-titlu').wait_for()
    pas("cabinet")
    pg.set_viewport_size({"width":1366,"height":768})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator(TOP).locator("#opt-existente").click()
    pg.locator(TOP).locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text("F3 Intracomunitar SRL", exact=True)).click()
    tinta = pg.locator(TOP).locator("#fa-operatiuni")
    tinta.wait_for(state="attached")
    grup = tinta.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator(TOP).locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    tinta.click()
    pg.locator(TOP).locator('[data-op="achizitie_ic"]').click()
    pg.locator(TOP).locator("#op-cota").wait_for(state="attached")
    pg.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")
    pas("achizitie")
