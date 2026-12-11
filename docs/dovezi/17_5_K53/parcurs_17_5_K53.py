from urllib.parse import urlsplit
import verifica_pas as VP

def ruleaza(pg,ctx):
    if urlsplit(pg.url).hostname not in ("localhost","127.0.0.1","::1"):
        raise ValueError("Se cere copia de test locală")
    pg.set_viewport_size({"width":603,"height":590})
    pg.locator('.cab-salut [data-banda="raport"] .cab-card-titlu').wait_for()
    def pas(cheie):
        print(VP.verifica_pagina(pg,ctx.lot,cheie,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
    pas("cabinet")
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    w=pg.locator('.fereastra-overlay:not(.fundal)').last
    w.locator('#opt-existente').click()
    w.locator('#firme-lista button.firme-rand').filter(has=pg.get_by_text("F1 Comert Stoc SRL",exact=True)).click()
    w.locator('[data-schimba-firma]').click()
    w.get_by_role('heading',name="Alege firma",exact=False).wait_for()
    pas("selector")
