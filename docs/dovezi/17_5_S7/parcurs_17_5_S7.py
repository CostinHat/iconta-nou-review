"""AC380. Reper vizibil pe E și C, apoi absența tabelului pe panoul cabinetului."""
from urllib.parse import urlsplit

import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("Parcurs exclusiv pe copia locală")
    pg.set_viewport_size({"width": 603, "height": 590})
    pg.locator('.cab-salut [data-banda="raport"] .cab-card-titlu').wait_for()
    pg.locator("button.cab-card:has([data-cheie='firme'])").wait_for()
    for pas in ("cabinet", "panou"):
        print(VP.verifica_pagina(pg, ctx.lot, pas, ctx.parcurgere, ctx.verificator,
                                 ctx.pasi_json, ctx.csv))
