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
    deschide_firma(pg, "Z3 verificare baza SRL", "#fa-datefirma")
    pg.locator("button[data-fila=tva]").click()
    pg.locator("#df-fila-tva").wait_for()
    primul=pas("profil")
    tinta=pg.locator("#df-fila-tva").get_by_text("Data înregistrării art. 317", exact=False)
    if tinta.count() and tinta.first.is_visible():
        tinta.first.scroll_into_view_if_needed()
    data_cod = pas("data_cod")
    pg.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")
    pg.goto(urlsplit(pg.url)._replace(path="/", query="", fragment="").geturl(), wait_until="domcontentloaded")
    pg.locator('[data-banda="raport"]').click()
    zona = pg.locator("#rap-zona-sesizare")
    zona.locator("textarea").wait_for()
    prim = pas("formular")
    durata = zona.get_by_text("Primești primul răspuns", exact=False)
    if durata.count():
        durata.first.scroll_into_view_if_needed()
    return primul, data_cod, prim, pas("primul_raspuns")
