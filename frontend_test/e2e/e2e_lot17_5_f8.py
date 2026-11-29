"""17.5-F8 · probele țintite ale lui Code (în afara plasei fixe), pe copia 8019 cu iconta_test restaurată, la 1366×768 și 603×590.
Completează proba REAL a arhitectului (e2e_fundatie_17_5_F8.py) cu cazurile cerute de comandă pe care REAL nu le măsoară: variantele benigne și reale ale
erorii globale (AC231), comutarea casetei de alegere (AC217 / AC218), CNP-ul lipit / restaurat lung și editarea (AC226), al doilea Esc (AC236), scadența
relativă la ±1 (AC233), refuzul emiterii arătat lângă ambele câmpuri (AC220), zebra după filtrare (AC215), detaliul NIR (AC234) și «Schimbă seria» (AC219).
Fiecare test își face propriile măsuri și pică cu motivul; datele scrise (ciorna salariatului, scadența unei facturi) stau pe copia restaurată."""
import datetime
import json
import re

import pytest

from conftest import BAZA, sesiune, sql
from core.ceas_proba import MOMENT_REF
from e2e_ferestre_17_5_Q5 import acasa, firma, origine_proba

CONT = "dovada.71507@sesiuneab.test"
F1, F5 = "F1 Comert Stoc SRL", "F5 SRL Salariati SRL"
TOP = ".fereastra-overlay:not(.fundal) "
DIM = ((1366, 768), (603, 590))
VIZ = ("const viz = e => !!e && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) && e.getClientRects().length > 0 "
       "&& (() => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight; })();")
ATINS = "(b) => { const r = b.getBoundingClientRect(), h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!h && (h === b || b.contains(h)); }"


@pytest.fixture(params=DIM, ids=lambda d: "%dx%d" % d)
def pg(request, browser):
    origine_proba(BAZA)
    w, h = request.param
    ctx = browser.new_context(viewport={"width": w, "height": h})
    ctx.clock.set_fixed_time(MOMENT_REF)
    ctx.add_init_script(sesiune(CONT))
    p = ctx.new_page()
    p.goto(BAZA + "/", wait_until="domcontentloaded")
    yield p
    ctx.close()


def _bara(pg):
    return pg.evaluate("() => { const b = document.getElementById('eroare-globala'); " + VIZ + " return b ? {viz: viz(b), text: b.textContent.trim()} : {viz: false}; }")


def _api(pg, metoda, cale, corp=None):
    return pg.evaluate("""async ([m, cale, corp]) => { const t = sessionStorage.getItem('iconta_token');
      const r = await fetch(cale, {method: m, headers: {Authorization: 'Bearer ' + t, 'Content-Type': 'application/json'}, cache: 'no-store',
        body: corp === null ? undefined : JSON.stringify(corp)}); let dt = null; try { dt = await r.json(); } catch (e) {}
      return {status: r.status, date: dt}; }""", [metoda, cale, corp])


def _tid(nume):
    return sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (nume,))[0]


# ── AC231 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac231_bara_globala(pg):
    firma(pg, F1, "#fa-jurnal")
    pg.locator(TOP + "#j-nota-noua").wait_for(state="visible")
    for m in ("ResizeObserver loop completed with undelivered notifications.", "ResizeObserver loop limit exceeded"):
        pg.evaluate("(m) => window.dispatchEvent(new ErrorEvent('error', {message: m}))", m)
        pg.wait_for_timeout(200)
        assert not _bara(pg)["viz"], "avertismentul benign ridică bara: " + m
    # o eroare de aplicație care doar CONȚINE cuvântul ridică bara, cu textul aplicației
    pg.evaluate("() => window.dispatchEvent(new ErrorEvent('error', {error: new Error('ResizeObserver: nodul a dispărut'), message: 'ResizeObserver: nodul a dispărut'}))")
    pg.wait_for_timeout(200)
    b = _bara(pg)
    assert b["viz"] and "Reîncarcă pagina (Ctrl+F5). Dacă problema persistă, anunță-ne." in b["text"], b
    # principalul ferestrei și «+ Notă nouă» rămân vizibile și primesc clicul (bara stă deasupra barei de jos)
    for sel in (TOP + "#j-nota-noua", TOP + ".fereastra-jos button.buton-primar"):
        if pg.locator(sel).count():
            assert pg.locator(sel).first.evaluate(ATINS), "acoperit de bara globală: " + sel
    pg.locator("#eroare-globala .nav-x").click()
    assert not _bara(pg)["viz"]
    pg.evaluate("() => window.dispatchEvent(new PromiseRejectionEvent('unhandledrejection', {promise: Promise.resolve(), reason: new Error('respinsă real')}))")
    pg.wait_for_timeout(200)
    assert _bara(pg)["viz"], "o promisiune respinsă real nu ridică bara"
    pg.locator(TOP + "#j-nota-noua").click()   # clicul real ajunge la buton
    pg.wait_for_timeout(500)


# ── AC214 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac214_grila_aliniata_cu_mesajul(pg):
    firma(pg, F1, "#fa-raportz")
    pg.wait_for_timeout(800)
    b = pg.locator(TOP + ".fereastra-jos button.buton-primar")
    b.first.click()
    pg.wait_for_timeout(800)
    mesaje = pg.locator(TOP + ".grila-campuri .msg-eroare").count()
    rau = pg.evaluate("() => { const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop(); const out = [];"
                      " for (const g of top.querySelectorAll('.grila-campuri')) { const rand = {}; for (const c of g.children) { const i = c.querySelector('input, select');"
                      " if (!i) continue; const k = Math.round(c.getBoundingClientRect().top); (rand[k] = rand[k] || []).push(Math.round(i.getBoundingClientRect().top)); }"
                      " for (const [k, v] of Object.entries(rand)) if (new Set(v).size > 1) out.push([k, v]); } return out; }")
    assert mesaje >= 1, "refuzul nu a pus niciun mesaj sub câmpuri (proba n-ar reproduce constatarea)"
    assert rau == [], "câmpuri dezaliniate pe același rând: %s" % rau


# ── AC217 / AC218 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac217_ac218_alegerea_facturilor(pg):
    firma(pg, F1, "#fa-banca")
    pg.locator(TOP + "#bk-alege").wait_for(state="attached", timeout=30000)
    with pg.expect_response(lambda r: "/banca/reconciliere/import" in r.url and r.request.method == "POST", timeout=60000):
        pg.set_input_files(TOP + "#bk-fisier", {"name": "extras_t8.csv", "mimeType": "text/csv",
                                                "buffer": "Data;Detalii;Suma\n26.10.2026;Incasare proba T8;40,00\n".encode("utf-8")})
    pg.wait_for_timeout(2000)
    pg.locator(TOP + "tr.tn-rand", has_text="proba T8").locator("[data-alege]").first.click()
    ok = pg.locator(TOP + "#bk-pk-ok")
    ok.wait_for(state="attached", timeout=30000)
    inactiv = lambda: ok.get_attribute("aria-disabled") == "true"   # noqa: E731
    assert inactiv() and (ok.get_attribute("title") or "").startswith("Bifează"), "«Contează selectate» activ fără bifă"
    posturi = []
    pg.on("request", lambda r: posturi.append(r.url) if r.method == "POST" and "/conteaza" in r.url else None)
    ok.click(force=True)   # butonul inactiv (aria-disabled) primește clicul omului: refuzul spune motivul, nu pleacă nicio cerere
    pg.wait_for_timeout(500)
    assert not posturi, "fără selecție a plecat POST"
    casete = pg.locator(TOP + "#bk-pk-tabel input[data-fid]")
    c0 = casete.first
    dim = c0.evaluate("(c) => { const r = c.getBoundingClientRect(); return [r.width, r.height, c.getAttribute('aria-label')]; }")
    assert dim[0] >= 24 and dim[1] >= 24 and dim[2].startswith("Alege "), dim
    rand = pg.locator(TOP + "#bk-pk-tabel tbody tr").first
    rand.locator("td").nth(1).click()                      # numărul facturii
    assert c0.is_checked() and not inactiv()
    rand.locator("td").nth(2).click()                      # rândul: comută o dată
    assert not c0.is_checked() and inactiv()
    c0.click()                                             # caseta
    assert c0.is_checked()
    c0.focus()
    pg.keyboard.press("Space")                             # Space pe casetă
    assert not c0.is_checked() and inactiv()


# ── AC226 / AC225 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac225_ac226_salariat_nou(pg):
    id5, _s5 = _tid(F5)
    salvat = int(MOMENT_REF.timestamp() * 1000) - 3600 * 1000
    lung = "1" * 39
    assert _api(pg, "PUT", "/tenants/%d/ciorne-formular/salariat_nou" % id5,
                {"continut": {"v": 1, "salvat_la": salvat, "campuri": {"sn-nume": "Proba", "sn-cnp": lung}}})["status"] in (200, 201)
    firma(pg, F5, "#fa-salariati")
    pg.locator(TOP + "#sp-salariat-nou").click()
    cnp = pg.locator(TOP + "#sn-cnp")
    cnp.wait_for(state="visible")
    pg.wait_for_timeout(1500)
    assert pg.locator(TOP + "#sn-renunta").is_visible() and "păstrat" in pg.locator(TOP + "#sn-ciorna").inner_text()
    assert cnp.input_value() == lung, "ciorna veche cu 39 de cifre trunchiată tăcut la %r" % cnp.input_value()
    pg.locator(TOP + "#sn-salveaza").click()
    pg.wait_for_timeout(600)
    m = pg.locator(TOP + '.msg-eroare[data-camp="sn-cnp"]').inner_text()
    assert m == "CNP-ul are 39 de cifre; trebuie 13.", m
    assert pg.locator(TOP + ".msg-eroare[data-camp]").count() >= 2, "celelalte erori de formă nu se arată împreună"
    cnp.fill("1" * 20)
    assert len(cnp.input_value()) == 13
    for val, asteptat in (("601010112345", "CNP-ul are 12 cifre; trebuie 13."), ("6010101123458", "CNP invalid: cifra de control")):
        cnp.fill(val)
        pg.locator(TOP + "#sn-salveaza").click()
        pg.wait_for_timeout(600)
        assert pg.locator(TOP + '.msg-eroare[data-camp="sn-cnp"]').inner_text().startswith(asteptat)
    cnp.fill("6010101123457")
    pg.locator(TOP + "#sn-salveaza").click()
    pg.wait_for_timeout(600)
    assert pg.locator(TOP + '.msg-eroare[data-camp="sn-cnp"]').count() == 0, "CNP-ul corect e refuzat"
    pg.locator(TOP + "#sn-renunta").click()
    pg.wait_for_timeout(2500)
    g = _api(pg, "GET", "/tenants/%d/ciorne-formular/salariat_nou" % id5)
    assert g["status"] == 404 or not (g["date"] or {}).get("ciorna"), g
    assert cnp.input_value() == "" and pg.locator(TOP + "#sn-nume").input_value() == ""


# ── AC236 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac236_esc_un_nivel(pg):
    acasa(pg)
    stiva = "() => { const o = [...document.querySelectorAll('.fereastra-overlay:not(.fundal)')]; const t = o[o.length - 1]; return [o.length, t ? (t.querySelector('.fereastra-antet') || t).textContent.replace(/\\s+/g, ' ').trim() : null]; }"
    for _ in range(2):   # și după o revenire
        pg.locator("#nav-ghid").click()
        pg.locator(TOP + "[data-card='ans-card-inceput']").click()
        pg.wait_for_timeout(1200)
        n0, a0 = pg.evaluate(stiva)
        assert "Primii pași" in (a0 or "")
        titluri = pg.evaluate("() => { const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop(); return [...top.querySelectorAll('h1, h2, h3, .fereastra-titlu, .fereastra-antet *')].filter(e => e.getClientRects().length && !e.children.length && e.textContent.trim() === 'Primii pași').length; }")
        assert titluri == 1, "titlul «Primii pași» de %d ori" % titluri
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(500)
        n1, a1 = pg.evaluate(stiva)
        assert "Prezentarea aplicației" in (a1 or ""), "primul Esc nu readuce prezentarea: %s" % a1
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(500)
        n2, _a2 = pg.evaluate(stiva)
        assert n2 == 0, "al doilea Esc nu închide prezentarea (%d ferestre)" % n2


# ── AC233 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac233_scadenta_relativa(pg):
    id1, s1 = _tid(F1)
    sc = _api(pg, "GET", "/tenants/%d/scadentar" % id1)
    linii = [l for l in ((sc["date"] or {}).get("linii") or []) if l.get("id")]
    assert len(linii) >= 3, "scadențarul F1 are prea puține facturi pentru probă"
    azi = datetime.date.today()
    for l, zile in zip(linii, (0, 1, -1)):
        sql('UPDATE "%s".facturi SET data_scadenta = %%s WHERE id = %%s' % s1, (azi + datetime.timedelta(days=zile), l["id"]))
    firma(pg, F1, "#fa-facturi")
    pg.locator(TOP + "#fac-scadentar").click()
    texte = []
    for l in linii[:3]:
        r = pg.locator(TOP + ".sc-fact-btn[data-id='%s']" % l["id"])
        r.first.wait_for(state="attached", timeout=30000)
        texte.append(r.first.text_content())
    assert "scade azi" in texte[0] and "scade mâine" in texte[1] and "a fost scadentă ieri" in texte[2], texte
    assert not any("în 0 zile" in t for t in texte)


# ── AC220 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac220_refuzul_emiterii_deodata(pg):
    id1, s1 = _tid(F1)
    inainte = sql('SELECT count(*) FROM "%s".facturi' % s1)[0][0]
    r = _api(pg, "POST", "/tenants/%d/facturi/emite" % id1, {"tip": "factura", "linii": [{"descriere": "proba T8", "cantitate": 1, "pret_unitar": 10, "cota_tva": 21},
                                                                                      {"descriere": "", "cantitate": 0, "pret_unitar": 5, "cota_tva": 21}],
                                                           "tert_nume": "Client T8", "cere_adresa_beneficiar": True})
    det = (r["date"] or {}).get("detail") or {}
    campuri = [c.get("camp") for c in det.get("campuri") or []]
    assert r["status"] == 422 and {"em-cui", "em-adresa", "em-l1-descriere", "em-l1-cantitate"} <= set(campuri), (r["status"], campuri)
    assert sql('SELECT count(*) FROM "%s".facturi' % s1)[0][0] == inainte


# ── AC215 / AC234 / AC219 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac215_zebra_dupa_filtrare(pg):
    firma(pg, F1, "#fa-banca")
    pg.locator(TOP + "#bk-alege").wait_for(state="attached", timeout=30000)
    pg.wait_for_timeout(800)
    zebra = "() => { const r = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) tr.tn-rand')].filter(x => x.getClientRects().length).slice(0, 8).map(x => getComputedStyle(x.querySelector('td')).backgroundColor); return r; }"
    z = pg.evaluate(zebra)
    assert len(z) >= 3 and all(z[i] != z[i - 1] for i in range(1, len(z))), z
    cauta = pg.locator(TOP + "input[type=search], " + TOP + "#bk-cauta, " + TOP + ".tn-cautare input").first
    if cauta.count():
        cauta.fill("a")
        pg.wait_for_timeout(600)
        z2 = pg.evaluate(zebra)
        assert len(z2) < 2 or all(z2[i] != z2[i - 1] for i in range(1, len(z2))), z2


def test_ac234_nir_o_singura_derulare_si_ac219_seria(pg):
    firma(pg, F1, "#fa-stocuri")
    pg.locator(TOP + "[data-card='nir']").click()
    pg.locator(TOP + ".nir-deschide").first.wait_for(state="visible", timeout=30000)
    pg.locator(TOP + ".nir-deschide").first.click()
    pg.locator(TOP + "#nir-detaliu-linii").wait_for(state="attached", timeout=30000)
    pg.wait_for_timeout(1000)
    zone = pg.evaluate("() => { const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop(); return [...top.querySelectorAll('*')].filter(e => /(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 1).map(e => String(e.className)); }")
    assert len(zone) <= 1, "detaliul NIR are %d zone de derulare: %s" % (len(zone), zone)
    firma(pg, F1, "#fa-facturi")
    pg.locator(TOP + "#fac-emite").click()
    b = pg.locator(TOP + "#em-schimba-serie")
    b.wait_for(state="attached", timeout=30000)
    iese = b.evaluate("(b) => { const r = b.getBoundingClientRect(); const g = document.createRange(); g.selectNodeContents(b); const t = g.getBoundingClientRect(); return t.right > r.right + 1 || t.bottom > r.bottom + 1 || t.left < r.left - 1 || b.scrollHeight > b.clientHeight + 1; }")
    assert not iese, "«Schimbă seria / numerotarea» iese din casetă"
    b.click()
    pg.wait_for_timeout(800)


# ── AC232 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac232_remediul_statului(pg):
    pg.clock.set_fixed_time(datetime.datetime(2026, 12, 15, 10, 0, 0))
    firma(pg, F5, "#fa-control")
    pg.wait_for_selector(TOP + "#cf-luna-comparata", state="attached", timeout=60000)
    val = pg.evaluate("() => { const s = document.querySelector('" + TOP + "#cf-luna-comparata'); const o = [...s.options].find(x => /^2026-0?10$/.test(x.value)); return o ? o.value : null; }")
    if val and pg.locator(TOP + "#cf-luna-comparata").input_value() != val:
        pg.locator(TOP + "#cf-luna-comparata").select_option(val)
        pg.wait_for_timeout(1500)
    b = pg.locator(TOP + "[data-ecran-destinatie]").filter(has_text="Contabilizează statul")
    assert b.count(), "remediul lipsește pe constatarea 10/2026"
    note0 = sql("SELECT count(*) FROM public.tenants")[0][0]
    b.first.click()
    pg.locator(TOP + "#sp-prev").wait_for(state="visible", timeout=30000)
    pg.wait_for_timeout(800)
    antet = pg.evaluate("() => { const t = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop(); return t.querySelector('.fereastra-antet').textContent; }")
    luna = pg.evaluate("() => { const e = document.querySelector('" + TOP + "#sp-prev'); const p = e && e.closest('.rezumat-fix, .card-rezumat, div'); return p ? p.textContent : ''; }")
    assert "F5 SRL Salariati SRL" in antet and "40510009" in antet, antet
    assert re.search(r"Luna 10/2026", luna), luna[:200]
    assert sql("SELECT count(*) FROM public.tenants")[0][0] == note0


# ── AC222 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac222_bara_fisei_dupa_nota_si_rezolutie(pg):
    w, h = pg.viewport_size["width"], pg.viewport_size["height"]
    alt = (603, 590) if w == 1366 else (1366, 768)
    firma(pg, F1, "#fa-facturi")
    pg.locator(TOP + "#fac-istoric").click()
    fisa = pg.locator(TOP + ".fac-frand-btn[data-doc='F1A9']")
    for _ in range(6):
        pg.wait_for_timeout(1500)
        if fisa.count():
            break
        mai = pg.locator(TOP + "#fac-mai-multe")
        (mai if mai.count() else pg.locator(TOP + "#fac-prev")).click()
    fisa.first.click()
    pg.locator(TOP + "#fd-vezi-nota").wait_for(state="attached", timeout=30000)
    principal = "() => { const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop(); const j = top && top.querySelector('.fereastra-jos'); const b = j ? [...j.querySelectorAll('button.buton-primar')].filter(x => x.getClientRects().length) : []; return b.map(x => x.textContent.trim()); }"
    assert pg.evaluate(principal) == ["Trimite pe email"]
    pg.locator(TOP + "#fd-vezi-nota").click()
    pg.locator(TOP + "#fd-nota-linii").wait_for(state="visible", timeout=30000)
    pg.set_viewport_size({"width": alt[0], "height": alt[1]})
    pg.wait_for_timeout(500)
    pg.locator(TOP + ".nav-inapoi").first.click()
    pg.wait_for_timeout(800)
    assert pg.evaluate(principal) == ["Trimite pe email"], "după ← la %s: %s" % (alt, pg.evaluate(principal))
    pg.set_viewport_size({"width": w, "height": h})
    pg.wait_for_timeout(800)
    assert pg.evaluate(principal) == ["Trimite pe email"], "înapoi la %dx%d: %s" % (w, h, pg.evaluate(principal))
    b = pg.locator(TOP + ".fereastra-jos button.buton-primar").first
    assert b.evaluate(ATINS)
    assert json.dumps(pg.evaluate(principal), ensure_ascii=False)



def test_ac234_nir_lung_o_singura_derulare(pg):
    """AC234 pe conținutul care reproduce constatarea: un NIR cu 14 articole (patru note) — la 603×590 detaliul avea două zone de derulare."""
    id1, _s1 = _tid(F1)
    numar = "F8-%d" % pg.viewport_size["width"]
    linii = [{"denumire": "Articol proba F8 %d %02d" % (pg.viewport_size["width"], k), "cantitate": 1, "pret_achizitie": 10, "cota_tva": 21, "articol_nou": True} for k in range(14)]
    r = _api(pg, "POST", "/tenants/%d/stocuri/nir" % id1, {"numar": numar, "data": "2026-10-26", "furnizor": "FURNIZOR PROBA SRL", "cui": "RO14399840",
                                                          "factura_sosita": False, "linii": linii})
    assert r["status"] in (200, 201), r
    firma(pg, F1, "#fa-stocuri")
    pg.locator(TOP + "[data-card='nir']").click()
    b = pg.locator(TOP + ".nir-deschide[data-numar='%s']" % numar)
    b.first.wait_for(state="visible", timeout=30000)
    b.first.click()
    pg.locator(TOP + "#nir-detaliu-linii").wait_for(state="attached", timeout=30000)
    pg.wait_for_timeout(1200)
    zone = pg.evaluate("() => { const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop(); return [...top.querySelectorAll('*')].filter(e => /(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 1).map(e => String(e.className)); }")
    assert len(zone) <= 1, "detaliul NIR are %d zone de derulare: %s" % (len(zone), zone)
    # derulând corpul se ajunge la ultimul articol și la ultima notă, cu antetul ferestrei la locul lui
    corp = pg.locator(TOP + ".fereastra-corp")
    corp.evaluate("(c) => { c.scrollTop = c.scrollHeight; }")
    pg.wait_for_timeout(300)
    ultima = pg.locator(TOP + "table.fd-tabel").last.locator("tbody tr").last
    assert ultima.evaluate("(r) => { const b = r.getBoundingClientRect(); return b.bottom <= innerHeight && b.top >= 0; }"), "ultima notă nu se atinge prin derularea corpului"
