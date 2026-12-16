"""Parcurs nativ A5, pe o pagină autentificată din copia izolată."""
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost","127.0.0.1","::1"):
        raise ValueError("Este necesară instanța locală de test")
    pg.set_viewport_size({"width":1366,"height":768})
    pg.locator("button:has([data-cheie='invitatii'])").click()
    pg.locator("[data-selectie=inv]").click()
    pg.locator("#inv-email").wait_for()
    def pas(nume):
        rezultat = VP.verifica_pagina(pg,ctx.lot,nume,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv)
        print(nume, rezultat)
        if rezultat[1] == "neexecutat":
            raise RuntimeError(rezultat)
        return rezultat
    a1 = pas("invitatie")
    pg.locator("#inv-email").fill("fara-at")
    pg.locator("#inv-email").blur()
    return a1, pas("adresa_invalida")
