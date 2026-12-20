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
    deschide_firma(pg, "F1 Comert Stoc SRL", "#fa-declaratii")
    w = pg.locator(".fereastra-overlay:not(.fundal)")
    tip = w.locator("#dec-tip")
    tip.wait_for(state="attached")
    if not tip.locator('option[value="d318"]').count():
        w.locator("#dec-alte").click()
    tip.select_option("d318", force=True)
    an = w.locator("#dec-an")
    an.fill("2025")
    an.dispatch_event("change")
    w.locator("#dec-continua").click()
    w.locator("#d318-tara").select_option("DE", force=True)
    total = w.locator("p.camp-ajutor").filter(has_text="Total TVA deductibil")
    total.scroll_into_view_if_needed()
    a1 = pas("moneda_nealeasa")
    w.locator("#d318-cur").select_option("EUR", force=True)
    total.scroll_into_view_if_needed()
    return a1, pas("moneda_aleasa")
