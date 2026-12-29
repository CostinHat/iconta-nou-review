"""Parcurs de recepție 17.5-Z28: Termenii publici, pe copia locală de test."""
from urllib.parse import urlsplit

import verifica_pas as VP


def ruleaza(pg, ctx):
    u = urlsplit(pg.url)
    if u.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    pg.set_viewport_size({"width": 1366, "height": 768})
    pg.goto("%s://%s/public/termeni" % (u.scheme, u.netloc), wait_until="load")
    rezultate = []
    for pas, reper in (("termeni_firma", "Firmă administrată"), ("termeni_dpa", "persoană împuternicită"),
                       ("termeni_plata", "Modalități de plată")):
        pg.get_by_text(reper).first.evaluate("e => e.scrollIntoView({block: 'start'})")
        r = VP.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
        print(r)
        if r[1] == "neexecutat":
            raise RuntimeError(r)
        rezultate.append(r)
    return rezultate[-1]
