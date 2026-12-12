from urllib.parse import urlsplit

import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("Oracolul cere copia izolată")
    pg.set_viewport_size({"width": 1900, "height": 900})
    for pas, numar in [("meniu", 0), ("propuneri", 30)]:
        alerte = [{"id": i+1, "titlu": f"Propunere de probă {i+1}", "rezumat": "Text sintetic."}
                  for i in range(numar)]
        ruta = "**/admin/alerte-fiscale"
        pg.route(ruta, lambda r: r.fulfill(json={"alerte": alerte}))
        if numar:
            pg.locator(".fereastra-overlay:not(.fundal) .nav-x").last.click()
            pg.locator("#an-propuneri").wait_for(state="hidden")
        with pg.expect_response(lambda r: urlsplit(r.url).path == "/admin/alerte-fiscale" and r.status == 200):
            pg.locator("button.cab-card:has([data-cheie='anunturi'])").click()
        pg.wait_for_function("(n) => !!document.querySelector('#an-propuneri') && document.querySelectorAll('#an-propuneri [data-alerta]').length === n", arg=numar)
        pg.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")
        print(VP.verifica_pagina(pg,ctx.lot,pas,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv))
        pg.unroute(ruta)
    pg.locator("#an-op-msg").click()
    pg.locator("#an-mesaj").wait_for(state="visible")
