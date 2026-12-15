"""Oracol de produs. Pagina primită de la lansator este deja autentificată.
[17.5-A4] Copia parcursului arhitectului (~/ghid_incoming/parcurs_17_5_A4.py), fără intrarea de sine stătătoare `main()`: lansatorul
(scripts/lanseaza_verificator.py) refuză importurile `conftest` și `core.mediu_test` din ea (C375); acțiunile și pașii sunt neschimbați."""
from urllib.parse import urlsplit
import verifica_pas as VP

CABINET = '.cab-salut [data-banda="raport"] .cab-card-titlu'


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    def pas(nume):
        rezultat = VP.verifica_pagina(pg, ctx.lot, nume, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
        if rezultat[1] == "neexecutat":
            raise RuntimeError(rezultat)
        print(rezultat)
        return rezultat

    pg.set_viewport_size({"width": 603, "height": 590})
    pg.locator(CABINET).wait_for()
    reper = pas("cabinet")
    pg.set_viewport_size({"width": 1366, "height": 768})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text("F1 Comert Stoc SRL",exact=True)).click()
    for grup in ("zilnic","termene"):
        zona = pg.locator("#fgc-"+grup)
        if not zona.is_visible():
            pg.locator('button[aria-controls="fgc-%s"]' % grup).click()
        zona.wait_for()
    pg.locator("#fgc-termene").scroll_into_view_if_needed()
    return reper, pas("intrari_declaratii")
