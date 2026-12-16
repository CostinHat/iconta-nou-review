"""Parcurs nativ K61 (acțiunile lui Code), pe pagina autentificată a lansatorului: Declarații › D112 11/2026, firma «Proba K61 Salarii SRL».
Acțiunile sunt cele din parcursul arhitectului (~/ghid_incoming/parcurs_17_5_K61.py); alegerea tipului e copiată din
frontend_test/declaratie_tip.py::alege_tipul, pentru că lansatorul permite numai playwright, biblioteca standard și verifica_pas."""
from urllib.parse import urlsplit
import verifica_pas as vp


def alege_tipul(pg, tip, zona=""):
    optiune = zona + "#dec-tip option[value='%s']" % tip
    if not pg.locator(optiune).count() and pg.locator(zona + "#dec-alte").count():
        if pg.get_attribute(zona + "#dec-alte", "aria-expanded") != "true":
            pg.click(zona + "#dec-alte")
        pg.wait_for_selector(optiune, state="attached", timeout=10000)
    assert pg.locator(optiune).count(), "tipul %s nu e în lista Declarații, nici în „Alte declarații”" % tip
    pg.select_option(zona + "#dec-tip", tip)


def deschide(pg, nume, luna="11"):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Este necesară copia locală dispensabilă")
    pg.set_viewport_size({"width": 1366, "height": 768})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has_text=nume).click()
    card = pg.locator("#fa-declaratii")
    grup = card.locator("xpath=ancestor::*[starts-with(@id,'fgc-')][1]")
    if grup.count() and not card.is_visible():
        pg.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    card.click()
    zona = ".fereastra-overlay:not(.fundal) "
    pg.locator(zona + "#dec-tip").wait_for(state="attached")
    alege_tipul(pg, "d112", zona=zona)
    pg.locator(zona + "#dec-an").fill("2026")
    pg.locator(zona + "#dec-an").dispatch_event("change")
    pg.locator(zona + "#dec-luna").select_option(luna)
    pg.locator(zona + "#dec-continua").click()
    # Pe E apare verdictul DUK. Pe C apare solicitarea alegerii.
    pg.locator(zona + ".dec-ok, " + zona + ".dec-eroare, " + zona + ".dec-avert, " + zona + "[name='d112-alegere']").first.wait_for(state="visible", timeout=120000)


def ruleaza(pg, ctx):
    deschide(pg, "Proba K61 Salarii SRL")
    for pas in ("declaratie", "alegere"):
        result = vp.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
        print(pas, result)
        if result[1] == "neexecutat":
            raise RuntimeError(result)
