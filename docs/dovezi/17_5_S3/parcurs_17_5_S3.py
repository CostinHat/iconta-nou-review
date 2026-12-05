"""Parcursul S3 pe copia de test, la 603×590."""
from urllib.parse import urlsplit

import verifica_pas as VP


FEREASTRA = ".fereastra-overlay:not(.fundal) "


def ruleaza(pg, ctx):
    origine = urlsplit(pg.url)
    if origine.hostname not in ("localhost", "127.0.0.1") or origine.port != 8019:
        raise ValueError("Parcursul S3 cere copia de test pe portul 8019")
    pg.set_viewport_size({"width": 603, "height": 590})
    start = pg.evaluate("location.origin") + "/"
    firme = pg.locator("button.cab-card:has([data-cheie='firme'])")

    def cabinet():
        pg.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")
        pg.goto(start, wait_until="domcontentloaded")
        firme.wait_for()

    def deschide_f1():
        firme.click()
        pg.locator(FEREASTRA + "#opt-existente").click()
        lista = pg.locator(FEREASTRA + "#firme-lista button.firme-rand")
        lista.filter(has=pg.get_by_text("F1 Comert Stoc SRL", exact=True)).click()
        pg.locator(FEREASTRA + "#fa-facturi").wait_for()

    def citeste(pas):
        print(VP.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere,
                                 ctx.verificator, ctx.pasi_json, ctx.csv))

    cabinet()
    deschide_f1()
    citeste("drumul-vechi")
    cabinet()
    if pg.locator(".firmele-mele").count():
        pg.locator(".firmele-mele tbody button").first.wait_for()
    citeste("pagina-cabinetului")
    deschide_f1()
    citeste("fereastra-firmei")
