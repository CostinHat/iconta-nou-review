"""Parcurs de recepție 17.5-Z25, pe pagina locală autentificată de lansator."""
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    pg.set_viewport_size({"width": 1366, "height": 768})
    pg.locator("button.cab-card:has([data-cheie='setari'])").click()
    pg.locator(".fereastra-overlay:not(.fundal) .set-meniu").first.wait_for()
    pg.wait_for_timeout(1500)
    rezultat = VP.verifica_pagina(pg, ctx.lot, "setari", ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
    print(rezultat)
    if rezultat[1] == "neexecutat":
        raise RuntimeError(rezultat)
    return rezultat
