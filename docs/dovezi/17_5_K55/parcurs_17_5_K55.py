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
    pg.set_viewport_size({"width":1366,"height":768})
    pg.locator("#cautare-globala").fill("D106")
    pg.wait_for_function("() => { const l=document.querySelector('#cautare-rez'); return !!l && !l.hidden && !!(l.querySelector('.cautare-mesaj') || l.querySelector('.cautare-item')); }")
    pas("cautare")
