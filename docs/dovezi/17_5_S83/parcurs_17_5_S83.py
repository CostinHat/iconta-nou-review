"""Oracol de recepție. Deschidem doar meniul, fără parole sau chei în capturi."""
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg,ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1","localhost"):
        raise ValueError("Numai instanța locală")
    pg.set_viewport_size({"width":603,"height":590})
    pg.locator('.cab-salut [data-banda="raport"] .cab-card-titlu').wait_for()
    def pas(nume):
        print(VP.verifica_pagina(pg,ctx.lot,nume,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
    pas("cabinet")
    pg.locator("button.cab-card:has([data-cheie='setari'])").click()
    pg.get_by_role("button",name="Schimbă parola",exact=True).last.wait_for()
    pas("setari")
