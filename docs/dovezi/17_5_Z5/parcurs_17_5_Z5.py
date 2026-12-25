"""Parcurs de recepție, pe pagina locală autentificată de lansator."""
import re
from urllib.parse import urlsplit
import verifica_pas as VP

def deschide_firma(pg, nume, tinta):
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text(nume, exact=True)).click()
    opt = pg.locator(tinta)
    grup = opt.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    opt.click()


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    def pas(nume):
        rezultat = VP.verifica_pagina(pg, ctx.lot, nume, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
        print(rezultat)
        if rezultat[1] == "neexecutat":
            raise RuntimeError(rezultat)
        return rezultat

    pg.set_viewport_size({"width":1366,"height":768})
    deschide_firma(pg, "F1 Comert Stoc SRL", "#fa-operatiuni")
    fereastra = pg.locator(".fereastra-overlay:not(.fundal)")
    fereastra.locator('button[data-grup="rar"]').click()
    op = fereastra.locator('button[data-op="lichidare"]')
    op.wait_for()
    a = pas("lista")
    op.click()
    fereastra.get_by_text("Vânzare activ la lichidare").first.wait_for()
    return a, pas("lichidare")
