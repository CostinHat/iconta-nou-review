"""Oracol de produs. Pagina primită de la lansator este deja autentificată.
[17.5-K59] Copia parcursului arhitectului (~/ghid_incoming/parcurs_17_5_K59.py), fără intrarea de sine stătătoare `main()`: lansatorul
(scripts/lanseaza_verificator.py) refuză importurile `conftest` și `core.mediu_test` din ea; acțiunile și pașii sunt neschimbați."""
import re
from urllib.parse import urlsplit
import verifica_pas as VP

CABINET = '.cab-salut [data-banda="raport"] .cab-card-titlu'
CARD = '#s-carduri [data-card="reconciliere"]'


def deschide_firma(pg, nume, tinta):
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text(nume, exact=True)).click()
    opt = pg.locator(tinta)
    grup = opt.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    opt.click()


def luna_stoc(pg, an, luna):
    antet = pg.locator("#s-rezumat .pf-intro")
    for _ in range(60):
        text = antet.inner_text()
        gasit = re.search(r"Luna\s+(\d{2})/(\d{4})", text)
        if not gasit:
            raise RuntimeError(f"Luna afișată lipsește din antet: {text}")
        perioada = (int(gasit[2]), int(gasit[1]))
        if perioada == (an, luna):
            pg.locator(CARD).wait_for(state="visible")
            return
        pg.locator("#s-prev" if perioada > (an, luna) else "#s-next").click()
        pg.wait_for_function("old => {const e=document.querySelector('#s-rezumat .pf-intro'); return e && !e.innerText.includes(old)}", arg=gasit[0])
    raise RuntimeError("Perioada cerută nu a fost atinsă")


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Se cere copia locală de test")
    def pas(nume):
        rezultat = VP.verifica_pagina(pg, ctx.lot, nume, ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
        print(rezultat)
        if rezultat[1] == "neexecutat":
            raise RuntimeError(rezultat)
        return rezultat

    pg.set_viewport_size({"width": 603, "height": 590})
    pg.locator(CABINET).wait_for()
    reper = pas("cabinet")
    pg.set_viewport_size({"width": 1366, "height": 768})
    deschide_firma(pg, "F1 Comert Stoc SRL", "#fa-stocuri")
    luna_stoc(pg, 2026, 9)
    pg.locator(CARD).scroll_into_view_if_needed()
    return reper, pas("stoc_septembrie")
