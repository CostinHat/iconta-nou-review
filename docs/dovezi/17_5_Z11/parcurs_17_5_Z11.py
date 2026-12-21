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


def client_Z1(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    def pas(nume):
        rezultat = VP.verifica_pagina(pg, ctx.lot, nume, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
        print(rezultat)
        if rezultat[1] == "neexecutat":
            raise RuntimeError(rezultat)
        return rezultat

    pg.set_viewport_size({"width":1366,"height":768})
    deschide_firma(pg, "F1 Comert Stoc SRL", "#fa-clienti")
    w = pg.locator(".fereastra-overlay:not(.fundal)")
    w.get_by_role("button", name=re.compile("Client nou")).first.click()
    w.locator("#cln-salveaza").wait_for()
    return pas("formular"), pas("lipsuri")


def factura_AC674(pagina, ctx):
    if urlsplit(pagina.url).hostname not in ("localhost","127.0.0.1","::1"):
        raise ValueError("Este necesară instanța locală de test")
    pagina.set_viewport_size({"width":1366,"height":768})
    pagina.locator(".cab-grila").first.wait_for()
    buton=pagina.locator("button.cab-card:has([data-cheie='firme'])")
    if not buton.is_visible():
        pagina.locator('.cab-grila .firme-grup-btn[aria-expanded="false"]').first.click()
    buton.click()
    pagina.locator("#opt-existente, #firme-lista button.firme-rand").first.wait_for()
    if pagina.locator("#opt-existente").is_visible():
        pagina.locator("#opt-existente").click()
    pagina.locator("#firme-lista button.firme-rand",has_text="F1 Comert Stoc").click()
    fereastra=pagina.locator(".fereastra-overlay:not(.fundal)")
    card=fereastra.locator("#fa-facturi")
    card.wait_for(state="attached")
    if not card.is_visible():
        card.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-grup ')][1]").locator(".firme-grup-btn").click()
    card.click()
    fereastra.locator("#fac-istoric").click()
    rand=fereastra.locator('.fac-frand-btn[data-doc="M1-AC674"]')
    fereastra.locator("#fac-prev").wait_for()
    while rand.count()==0 and fereastra.locator("#fac-mai-multe").is_visible():
        nr=fereastra.locator(".fac-frand-btn").count()
        fereastra.locator("#fac-mai-multe").click()
        fereastra.locator(".fac-frand-btn").nth(nr).wait_for(state="attached")
    rand.click()
    fereastra.locator(".fd-antet-sus h2").wait_for()
    ecuson=fereastra.locator(".fd-antet-sus > h2 + .semne-ajutor + .fd-stare")
    print("Document:",fereastra.locator(".fd-antet-sus h2").inner_text(),"| Ecuson:",ecuson.inner_text())
    rezultate=[]
    for pas in ("document","stare"):
        rezultat=VP.verifica_pagina(pagina,ctx.lot,pas,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv)
        if rezultat[1]=="neexecutat":
            raise RuntimeError(rezultat)
        rezultate.append(rezultat)
    return rezultate


def ruleaza(pg, ctx):
    intrare = pg.url
    clienti = client_Z1(pg, ctx)
    pg.goto(intrare)
    facturi = factura_AC674(pg, ctx)
    return [*clienti, *facturi]
