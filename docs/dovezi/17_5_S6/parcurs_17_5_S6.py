"""F176 la 603×590. Pasul a.1 fixează un reper comun, apoi urmează marginea ferestrei."""
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1","localhost"):
        raise ValueError("Copia de test locală este obligatorie")
    pg.set_viewport_size({"width":603,"height":590})
    def citeste(nume):
        print(VP.verifica_pagina(pg, ctx.lot, nume, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv))
    pg.locator(".firmele-mele h2").wait_for()
    citeste("cabinet")
    lista = pg.locator(".firmele-mele")
    lista.get_by_role("row").filter(has=pg.get_by_text("F1 Comert Stoc SRL",exact=True)).get_by_role(
        "button",name="Deschide").click()
    sus = pg.locator(".fereastra-overlay:not(.fundal)")
    sus.locator("#firma-emite-direct").wait_for()
    sus.locator('[data-ecran-destinatie="conectare_spv"]').first.press("Enter")
    sus.locator(".fir-acum",has_text="Conectare SPV").wait_for()
    sus.locator(".fj-butoane #spv-conecteaza.fj-principal").wait_for(state="visible",timeout=20000)
    pg.wait_for_load_state("networkidle",timeout=15000)
    sus.locator(".nav-inapoi").focus()
    pg.keyboard.press("Shift+Tab")
    citeste("spv")
