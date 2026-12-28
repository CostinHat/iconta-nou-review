"""Parcurs de recepție 17.5-Z6, pe pagina locală autentificată de lansator."""
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    pg.set_viewport_size({"width": 1366, "height": 768})
    card = pg.locator("button.cab-card:has([data-cheie='asistenti'])")
    card.wait_for(state="attached")
    if not card.is_visible():
        pg.locator("#fg-sef button").click()
    card.click()
    pg.locator(".fereastra-overlay:not(.fundal) #asi-adauga").wait_for()
    pg.wait_for_timeout(1500)
    rezultat = VP.verifica_pagina(pg, ctx.lot, "asistenti", ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
    print(rezultat)
    if rezultat[1] == "neexecutat":
        raise RuntimeError(rezultat)
    return rezultat
