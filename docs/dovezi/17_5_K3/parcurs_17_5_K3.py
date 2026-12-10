"""Oracol F1, pe copia de test, cu răspunsul OCR neinterpretabil pregătit în simulator."""
from pathlib import Path
from urllib.parse import urlsplit

import verifica_pas


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("Parcursul K3 cere copia de test locală.")
    pg.set_viewport_size({"width": 603, "height": 590})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    w = pg.locator(".fereastra-overlay:not(.fundal)")
    w.locator("#opt-existente").click()
    w.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text("F1 Comert Stoc SRL", exact=True)).click()
    intrare = w.locator("#fa-bonuri")
    intrare.wait_for(state="attached")
    grup = intrare.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        w.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    intrare.click()
    w.locator("#bc-adauga").scroll_into_view_if_needed()
    verifica_pas.verifica_pagina(pg, ctx.lot, "lista_bonuri", ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)

    w.locator("#bc-fisier").set_input_files(str(Path(__file__).with_name("bon_sintetic.pdf")))
    w.locator("#bc-trimite-bonuri").click()
    pg.wait_for_function("""() => document.querySelector('#bc-reluare') !== null ||
        (document.querySelector('#bc-adauga') !== null && document.querySelector('#bc-pagini') === null)""")
    buton = w.locator("#bc-reincearca")
    if buton.count():
        # [17.5-K3] imaginile decupajelor se încarcă după randare; bara de jos fixă acoperă marginea de jos a zonei derulabile,
        # deci butonul se aduce în mijlocul ferestrei (scroll_into_view_if_needed îl socotea deja vizibil sub bară)
        pg.wait_for_function("() => Array.from(document.querySelectorAll('#bc-reluare img')).every(i => i.complete)")
        buton.evaluate("b => b.scrollIntoView({block: 'center'})")
    verifica_pas.verifica_pagina(pg, ctx.lot, "bon_refuzat", ctx.parcurgere, ctx.verificator, ctx.pasi_json, ctx.csv)
