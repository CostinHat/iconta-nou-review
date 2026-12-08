"""Oracol de recepție pe o copie locală autentificată, cu firma încă nealeasă."""
from urllib.parse import parse_qs, urlsplit

import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("Este necesară copia de test locală")
    pg.set_viewport_size({"width": 603, "height": 590})
    pg.locator('.cab-salut [data-banda="raport"] .cab-card-titlu').wait_for()
    def citeste(nume):
        print(VP.verifica_pagina(pg, ctx.lot, nume, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv))
    citeste("cabinet")
    pg.keyboard.press("Control+k")
    with pg.expect_response(lambda r: urlsplit(r.url).path == "/eu/cautare" and
                            parse_qs(urlsplit(r.url).query).get("q") == ["D394"]) as cerere:
        pg.locator("#cautare-globala").fill("D394")
    if not cerere.value.ok:
        raise RuntimeError("Citirea căutării a eșuat")
    pg.locator("#cautare-rez:not([hidden])").wait_for()
    citeste("cauta-d394")
