"""Pagina deja autentificată, furnizată de lansatorul de pe copia calificată."""
import re
from urllib.parse import urlsplit
import verifica_pas as VP


def ruleaza(pg, ctx):
    if urlsplit(pg.url).hostname not in ("127.0.0.1","localhost","::1"):
        raise ValueError("Parcursul se rulează pe copia locală sintetică.")
    pg.set_viewport_size({"width":1366,"height":768})
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator("#opt-existente").click()
    pg.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text("KL1 HDD PERFORMANCE TEST SRL",exact=True)).click()
    card=pg.locator("#fa-salariati")
    grup=card.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        pg.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    card.click()
    for _ in range(24):
        antet=pg.locator(".fereastra-overlay:not(.fundal) .pf-intro").first
        data=re.search(r"Luna (\d{2})/(\d{4})",antet.inner_text())
        if not data:
            raise ValueError("Lipsește luna din stat")
        luna=(int(data[2]),int(data[1]))
        if luna==(2026,12):
            break
        pg.locator("#sp-next" if luna<(2026,12) else "#sp-prev").click()
        pg.wait_for_function("old => {const e=document.querySelector('#sp-prev')?.parentElement; return e && !e.innerText.includes(old)}",arg=data[0])
    else:
        raise ValueError("Nu s-a găsit statul pe 12/2026")
    pg.locator("#sp-tabel .sp-rand").nth(5).wait_for()
    pg.locator("#sp-salariat-nou").click()
    pg.locator("#sn-nume").wait_for()
    for pas in ("formular","precompletare"):
        rezultat=VP.verifica_pagina(pg,ctx.lot,pas,ctx.parcurgere,ctx.verificator,ctx.pasi_json,ctx.csv)
        print(pas,rezultat)
        if rezultat[1]=="neexecutat":
            raise RuntimeError(rezultat)
