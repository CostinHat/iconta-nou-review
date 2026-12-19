"""Parcurs R12 pe copia calificată. Se oprește înaintea oricărei atribuiri."""
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg,ctx):
    if urlsplit(pg.url).hostname not in ("localhost","127.0.0.1","::1"):
        raise ValueError("Se cere copia locală de test")
    pg.set_viewport_size({"width":610,"height":599})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text("KL1 HDD PERFORMANCE TEST SRL",exact=True)).click()
    banca=pg.locator("#fa-banca")
    grup=banca.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    banca.click()
    pg.locator('#bk-carduri [data-card="conturi"]').click()
    pg.get_by_role("heading",name="Conturile bancare ale firmei").wait_for()
    rezultate=[]
    for pas in ("conturi","intrare"):
        rezultat=VP.verifica_pagina(pg,ctx.lot,pas,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv)
        if rezultat[1]=="neexecutat":
            raise RuntimeError(rezultat)
        rezultate.append(rezultat)
    return rezultate
