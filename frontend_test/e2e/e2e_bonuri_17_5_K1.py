"""17.5-K1 · Bonuri și chitanțe: b.19 (AC518, PDF scanat), b.20 (AC519, poza A4 de 1,7 MB), b.21 (AC520, separarea), b.22 (AC521, dublura).

Paginile de bonuri sunt sintetice (fără date reale), făcute aici; citirea bonului e a modelului simulat al plasei (`ai_pregateste`). Limita de
1 MB a proxy-ului de pe server (nginx, `client_max_body_size` implicit) se simulează în browser: o cerere mai mare primește 413, ca de la proxy.
Modulul rulează în afara plasei, cu restaurare.
"""
import io
import json
import re
import uuid

import pytest
from playwright.sync_api import expect
from conftest import ai_pregateste, sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"
LIMITA_PROXY = 1024 * 1024
POZITII = [(60, 60), (680, 80), (90, 640), (700, 700), (120, 1240), (720, 1260)]
ROTIRI = (0, 90, 0, 0, 180, 0)


def cui_proba():
    """Un CUI sintetic, nou la fiecare apel, cu cifra de control calculată (cheia 753217532)."""
    baza = str(uuid.uuid4().int % 9000000 + 41000000)
    s = sum(int(c) * int(k) for c, k in zip(baza.rjust(9, "0"), "753217532")) * 10 % 11
    return baza + str(0 if s == 10 else s)


def _bon(n):
    from PIL import Image, ImageDraw, ImageFont
    b = Image.new("L", (300, 420), 255)
    d = ImageDraw.Draw(b)
    f = ImageFont.load_default()
    for i, r in enumerate(["SC PROBA K1 SRL", "BON FISCAL", "MARKER K1-%d" % n, "TOTAL %0.2f" % (10.0 * n + 0.5), "23.11.2026"]):
        d.text((20, 30 + i * 40), r, fill=0, font=f)
    for y in range(340, 400, 6):
        d.line((20, y, 280, y), fill=0)
    return b


def _pagina(n_bonuri):
    from PIL import Image
    p = Image.new("L", (1240, 1754), 225)
    for i in range(n_bonuri):
        p.paste(_bon(i + 1).rotate(ROTIRI[i], expand=True, fillcolor=225), POZITII[i])
    return p


def _png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _pdf(*pagini):
    from PIL import Image
    Image.init()
    b = io.BytesIO()
    rgb = [p.convert("RGB") for p in pagini]
    rgb[0].save(b, "PDF", save_all=True, append_images=rgb[1:], resolution=150)
    return b.getvalue()


def _citire(tag, i, cui="", total=None, data="2026-11-23", comerciant="SC PROBA K1 SRL"):
    t = total if total is not None else round(10.0 * i + 0.5, 2)
    return json.dumps({"tip": "bon", "comerciant": comerciant, "cui": cui, "data": data, "total": t, "numar_document": "%s-%d" % (tag, i),
                       "articole": [], "tva": [{"cota": 21, "valoare": round(t * 21 / 121, 2)}], "bon_complet": True, "orientare": 0})


def _bonuri(s, tag):
    return sql('SELECT numar_document, total FROM "%s".bonuri WHERE numar_document LIKE %%s ORDER BY numar_document' % s, (tag + "-%",))


def _deschide(pg):
    firm(pg, F1, "bonuri")
    w = window(pg)
    expect(w.locator("#bc-adauga")).to_be_visible()
    return w


def _proxy(pg, marimi):
    """Limita proxy-ului: cererile mai mari de 1 MB primesc 413 (pagină HTML, ca nginx); celelalte trec. `marimi` = corpurile trimise."""
    def h(route):
        corp = route.request.post_data_buffer or b""
        marimi.append(len(corp))
        if len(corp) > LIMITA_PROXY:
            route.fulfill(status=413, content_type="text/html", body="<html><body><h1>413 Request Entity Too Large</h1></body></html>")
        else:
            route.continue_()
    pg.route(re.compile(r".*/(bonuri/pagini|portal/bon)\b.*"), h)


@pytest.mark.parametrize("pas", ["b.19"])
def test_ac518_pdf_scanat_cu_doua_pagini(browser, pas):
    s = sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (F1,))[0][0]
    tag = "K1PDF%s" % uuid.uuid4().hex[:6].upper()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        w = _deschide(pg)
        inainte = sql('SELECT count(*) FROM "%s".bonuri' % s)[0][0]
        w.locator("#bc-fisier").set_input_files({"name": "scan_deteriorat.pdf", "mimeType": "application/pdf", "buffer": _pdf(_pagina(1))[:400]})
        expect(w.locator("#bc-msg")).to_contain_text("deteriorat")
        assert sql('SELECT count(*) FROM "%s".bonuri' % s)[0][0] == inainte                       # nimic salvat
        w.locator("#bc-fisier").set_input_files({"name": "scan_doua_pagini.pdf", "mimeType": "application/pdf", "buffer": _pdf(_pagina(1), _pagina(1))})
        pagini = w.locator("#bc-pagini")
        expect(pagini).to_be_visible()
        expect(pagini).to_contain_text("2 pagini")
        expect(w.locator(".bc-pagina")).to_have_count(2)
        assert w.locator(".bc-pagina").evaluate_all("ps => ps.map(p => p.dataset.pagina)") == ["1", "2"]
        for nr in ("1", "2"):
            expect(w.locator('.bc-pagina[data-pagina="%s"]' % nr)).to_contain_text("Pagina %s" % nr)
            expect(w.locator('.bc-pagina[data-pagina="%s"] img' % nr)).to_have_count(1)
        ai_pregateste(_citire(tag, 1), _citire(tag, 2))
        w.locator("#bc-trimite-bonuri").click()
        for _ in range(40):
            if len(_bonuri(s, tag)) == 2:
                break
            pg.wait_for_timeout(500)
        assert [r[0] for r in _bonuri(s, tag)] == ["%s-1" % tag, "%s-2" % tag]


@pytest.mark.parametrize("pas", ["b.20"])
def test_ac519_poza_a4_de_1_7_mb_trece_prin_proxy(browser, pas):
    import random
    from PIL import Image
    s = sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (F1,))[0][0]
    tag = "K1A4%s" % uuid.uuid4().hex[:6].upper()
    im = _pagina(1).convert("RGB")
    rnd = random.Random(1)
    zgomot = Image.frombytes("RGB", (1240, 560), bytes(rnd.randrange(200, 256) for _ in range(1240 * 560 * 3)))
    im.paste(zgomot, (0, 1190))                                   # textura hârtiei scanate: fișierul ajunge la ~1,7 MB
    png = _png(im)
    assert 1_500_000 < len(png) < 2_000_000, len(png)
    marimi = []
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        _proxy(pg, marimi)
        w = _deschide(pg)
        ai_pregateste(_citire(tag, 1))
        w.locator("#bc-fisier").set_input_files({"name": "bon_a4_150dpi.png", "mimeType": "image/png", "buffer": png})
        for _ in range(60):
            if _bonuri(s, tag):
                break
            pg.wait_for_timeout(500)
        assert _bonuri(s, tag) == [("%s-1" % tag, pytest.approx(10.5))], (marimi, w.locator("#bc-msg").inner_text())
        assert marimi and max(marimi) <= LIMITA_PROXY                                              # nicio cerere peste limita proxy-ului
        # un document care tot nu încape: limita și remediul, nu „eroare 413”
        w.locator("#bc-fisier").set_input_files({"name": "scan_mare.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4\n" + b"0" * (LIMITA_PROXY + 10)})
        expect(w.locator("#bc-msg")).to_contain_text("0,9 MB")


@pytest.mark.parametrize("pas", ["b.21"])
def test_ac520_cinci_si_sase_bonuri_pe_o_pagina(browser, pas):
    s = sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (F1,))[0][0]
    tag = "K1SEP%s" % uuid.uuid4().hex[:6].upper()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        w = _deschide(pg)
        w.locator("#bc-fisier").set_input_files({"name": "pagina_6_bonuri.pdf", "mimeType": "application/pdf", "buffer": _pdf(_pagina(6))})
        expect(w.locator("#bc-pagini")).to_be_visible()
        expect(w.locator('.bc-pagina[data-pagina="1"] [data-bon]')).to_have_count(6)
        w.locator("#bc-renunta-pagini").click()
        w.locator("#bc-fisier").set_input_files({"name": "pagina_5_bonuri.png", "mimeType": "image/png", "buffer": _png(_pagina(5))})
        decupaje = w.locator('.bc-pagina[data-pagina="1"] [data-bon]')
        expect(decupaje).to_have_count(5)
        expect(w.locator('.bc-pagina[data-pagina="1"]')).to_contain_text("5 bonuri găsite")
        decupaje.nth(4).locator("[data-scoate]").click()                                             # corectarea separării: unul scos
        expect(decupaje.nth(4)).to_contain_text("scos")
        ai_pregateste(*[_citire(tag, i) for i in range(1, 5)])
        w.locator("#bc-trimite-bonuri").click()
        for _ in range(60):
            if len(_bonuri(s, tag)) == 4:
                break
            pg.wait_for_timeout(500)
        r = _bonuri(s, tag)
        assert len(r) == 4 and len({t for _n, t in r}) == 4                                          # totaluri distincte, fără dubluri
        w.locator("#bc-fisier").set_input_files({"name": "un_bon.png", "mimeType": "image/png", "buffer": _png(_pagina(1))})
        ai_pregateste(_citire(tag + "U", 1))
        for _ in range(60):
            if _bonuri(s, tag + "U"):
                break
            pg.wait_for_timeout(500)
        assert len(_bonuri(s, tag + "U")) == 1                                                       # un bon unic rămâne unic
        expect(w.locator("#bc-pagini")).to_have_count(0)


@pytest.mark.parametrize("pas", ["b.22"])
def test_ac521_dublura_facturii_validate_se_opreste_la_certificare(browser, pas):
    tid, s = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F1,))[0]
    tag = "K1DUB%s" % uuid.uuid4().hex[:6].upper()
    cui = cui_proba()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        r = pg.evaluate("""([t, n, c]) => fetch('/tenants/' + t + '/facturi-primite/manual', {method: 'POST', headers: {'Content-Type': 'application/json',
              Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: JSON.stringify({tert_tara: 'RO', tert_cui: c,
              tert_nume: 'SC PROBA K1 SRL', tert_platitor_tva: true, furnizor_tva_incasare: false, serie: 'K1', numar: n, data_emitere: '2026-11-20', moneda: 'RON', cont: '6022',
              linii: [{descriere: 'Motorina', cantitate: '1', um: 'buc', pret_unitar: '100', cota_tva: '21'}]})}).then(async r => [r.status, await r.text()])""", [tid, tag, cui])
        assert r[0] == 200, r
        w = _deschide(pg)
        ai_pregateste(_citire(tag, 1, cui="RO" + cui, total=121.0, data="2026-11-20", comerciant="SC PROBA %s SRL" % tag))
        w.locator("#bc-fisier").set_input_files({"name": "bon_dublura.png", "mimeType": "image/png", "buffer": _png(_pagina(1))})
        for _ in range(60):
            if _bonuri(s, tag):
                break
            pg.wait_for_timeout(500)
        bid = sql('SELECT id FROM "%s".bonuri WHERE numar_document = %%s' % s, ("%s-1" % tag,))[0][0]
        w.locator(".pf-frand[data-doc]", has_text=tag).first.click()
        expect(w.locator("#d-dubluri")).to_be_visible()
        expect(w.locator("#d-dubluri")).to_contain_text("K1")
        note_inainte = sql('SELECT count(*) FROM "%s".inregistrari' % s)[0][0]
        w.locator("#d-certifica").click()
        if pg.locator("#ca-ok").count():
            pg.locator("#ca-ok").click()
        expect(w.locator(".msg-eroare, .caseta-atentie").filter(has_text="înregistrat").first).to_be_visible()
        assert sql('SELECT inregistrare_id FROM "%s".bonuri WHERE id = %%s' % s, (bid,)) == [(None,)]   # bonul nu s-a contat
        assert sql('SELECT count(*) FROM "%s".inregistrari' % s)[0][0] == note_inainte
        # prin API, la fel (clic repetat / cerere directă)
        st = pg.evaluate("""([t, b]) => fetch('/tenants/' + t + '/bonuri/' + b + '/aproba', {method: 'POST', headers: {'Content-Type': 'application/json',
              Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: JSON.stringify({cont: '6022', comerciant: 'SC PROBA K1 SRL',
              data: '2026-11-20', total: 121, tva: 21})}).then(r => r.status)""", [tid, bid])
        assert st in (409, 422), st
        assert sql('SELECT inregistrare_id FROM "%s".bonuri WHERE id = %%s' % s, (bid,)) == [(None,)]
