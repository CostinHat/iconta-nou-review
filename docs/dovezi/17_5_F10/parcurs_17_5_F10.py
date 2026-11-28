from urllib.parse import urlsplit
import verifica_pas as VP

TOP = ".fereastra-overlay:not(.fundal) "
F1 = "F1 Comert Stoc SRL"


def _asaza(pg):
    pg.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")


def _firma(pg, nume, control):
    pg.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")
    pg.goto(pg.evaluate("location.origin") + "/", wait_until="domcontentloaded")
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator(TOP + "#opt-existente").click()
    pg.locator(TOP + "#firme-lista button.firme-rand").filter(has=pg.get_by_text(nume, exact=True)).click()
    b = pg.locator(TOP + control)
    b.wait_for(state="attached")
    g = b.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if g.count() and not g.is_visible():
        pg.locator(TOP + 'button[aria-controls="' + g.get_attribute("id") + '"]').click()
    b.click()


def _verifica(pg, ctx, pas):
    _asaza(pg)
    print(VP.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv))


def ruleaza(pg, ctx):
    url = urlsplit(pg.url)
    if (url.scheme, url.hostname, url.port) not in (("http", "localhost", 8019), ("http", "127.0.0.1", 8019)):
        raise ValueError("Mediu de probă greșit")
    _firma(pg, F1, "#fa-facturi")
    pg.locator(TOP + "#fac-emite").click()
    pg.locator(TOP + "#em-cui").wait_for(state="visible")
    _verifica(pg, ctx, "emite")
