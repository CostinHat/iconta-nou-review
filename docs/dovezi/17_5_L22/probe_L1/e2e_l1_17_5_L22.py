"""[17.5-L22, pct. 6] Probele de ecran ale pozițiilor L1 din contracte/contract_L1.txt, pe copia de test (S8 pe E, S8 + migrarea pe C),
la 1366×768 și 603×590 (AC460 prin API). Modul extern plasei: rulează din indexul unui worktree detașat, cu
scripts/rulare_8019.sh --restaureaza <ieșire> --arbore --doar=<fișier>. Fiecare caz scrie «DOVADA <caz> {…}» (intrarea, ce s-a citit,
scrierile numărate) și «VERDICT <caz> trece|pica» numai pentru aserțiunile cerinței; o condiție de montaj lipsă e RuntimeError, nu verdict.
Fără depunere, semnare ori transmitere: VIES și ANAF simulate (ICONTA_ANAF_SIMULAT), DUK local separat (AC419/duk_d390.py)."""
import json
import os
import re
import urllib.error
import urllib.request
from contextlib import contextmanager
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from playwright.sync_api import expect
from psycopg2.sql import Identifier, SQL

from conftest import BAZA, sesiune, sql
from core import mediu_test
from e2e_pilot_17_5_F157 import F1, F5, firm, window
from e2e_pilot_17_5_V import F2, F6, verdict_real
from e2e_reorganizare_17_5_S1 import SEF

F3 = "F3 Intracomunitar SRL"
F4 = "F4 PFA Sistem Real"
LATIMI = [(1366, 768), (603, 590)]
IDS = ["1366", "603"]


@contextmanager
def pagina(browser, lat, inalt, email=SEF):
    mediu_test.verifica()
    if urlsplit(BAZA).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("Serverul probei trebuie să fie local")
    [(db, rol, addr)] = sql("SELECT current_database(), current_user, host(inet_server_addr())")
    if (db, rol) != ("iconta_test", "iconta_test_user") or not ip_address(addr).is_loopback:
        raise RuntimeError("Identitatea bazei de test diferă")
    with browser.new_context(viewport={"width": lat, "height": inalt}, timezone_id="Europe/Bucharest", service_workers="block") as ctx:
        if email:
            ctx.add_init_script(sesiune(email))
        yield ctx.new_page()


def dovada(pg, nume, date):
    print(f"DOVADA {nume} {json.dumps(date, ensure_ascii=False, default=str)}", flush=True)
    d = os.environ.get("E2E_CAPTURI")
    if d:
        loc = Path(d)
        loc.mkdir(parents=True, exist_ok=True)
        (loc / f"L22-{nume}.json").write_text(json.dumps(date, ensure_ascii=False, default=str), encoding="utf-8")
        if pg is not None:
            pg.screenshot(path=str(loc / f"L22-{nume}.png"))


def schema_firmei(nume):
    r = sql("SELECT id, schema_name FROM public.tenants WHERE nume=%s", (nume,))
    if len(r) != 1:
        raise RuntimeError(f"Firma {nume} lipsește din copie")
    return r[0]


def numar(schema, tabel):
    return sql(SQL("SELECT count(*) FROM {}").format(Identifier(schema, tabel)))[0][0]


def scrieri(schema):
    """Numărătoarea scrierilor contabile ale firmei: note (inregistrari), facturi, operațiuni de casă."""
    return {t: numar(schema, t) for t in ("inregistrari", "facturi", "casa_operatiuni")}


def text_vizibil(loc):
    return " ".join((loc.inner_text() or "").split())


def deschide_operatiunea(pg, firma, cheie):
    firm(pg, firma, "operatiuni")
    w = window(pg)
    w.locator(f"button[data-op='{cheie}']").first.wait_for(state="attached", timeout=25000)
    b = w.locator(f"button[data-op='{cheie}']").first
    if not b.is_visible():   # operațiunile rare stau în a doua filă («rap-tab»), ascunsă la deschidere
        frecventa = b.evaluate("e => e.closest('.op-grup').dataset.frecventa")
        w.locator(f".rap-tab[data-grup='{frecventa}']").click()
        expect(b).to_be_visible()
    b.click()
    window(pg).locator("#op-trimite").wait_for(state="attached", timeout=20000)
    pg.wait_for_timeout(1200)   # verificarea aplicabilității la deschidere (o cerere GET) are timp să ajungă
    return window(pg)


def cauta(pg, text):
    """Căutarea de funcții din fereastra de sus (Ctrl+K): [(titlu, unde)] sau mesajul, după răspunsul serverului pentru `text`."""
    pg.keyboard.press("Control+k")
    camp = pg.locator(".fereastra .cautare-camp").last
    if not camp.count() or not camp.is_visible():
        camp = pg.locator(".bara .cautare-camp").first
    expect(camp).to_be_focused()
    with pg.expect_response(lambda r: urlsplit(r.url).path == "/eu/cautare", timeout=20000):
        camp.fill(text)
    lista = pg.locator("#" + camp.get_attribute("aria-controls"))
    expect(lista).to_be_visible()
    pg.wait_for_timeout(400)
    rez = [(text_vizibil(b.locator(".cautare-titlu")), text_vizibil(b.locator(".cautare-unde")))
           for b in lista.locator("button.cautare-item").all()]
    mesaj = text_vizibil(lista.locator(".cautare-mesaj")) if lista.locator(".cautare-mesaj").count() else ""
    return camp, lista, rez, mesaj


def titlu_sus(pg):
    w = window(pg)
    h = w.locator("h2").first
    h.wait_for(state="visible", timeout=20000)
    return text_vizibil(h)


# ── AC458 — «Termeni și condiții» ─────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac458_termeni(browser, lat, inalt):
    caz = f"AC458-{lat}"
    with pagina(browser, lat, inalt, email=None) as pg:
        pg.goto(BAZA + "/public/termeni", wait_until="domcontentloaded")
        pg.wait_for_load_state("load")
        fila = pg.title()
        bara = pg.evaluate("""() => { const b = document.querySelector('.tc-bara, header, .bara, nav'); return b ? b.innerText.trim() : ''; }""")
        h1 = pg.evaluate("() => { const h = document.querySelector('h1'); return h ? h.innerText.trim() : ''; }")
        dovada(pg, caz, {"url": "/public/termeni", "titlu_fila": fila, "antet_bara": bara, "h1_corp": h1})
        with verdict_real(caz):
            assert "Termeni și condiții" in fila, fila
            assert "Termeni și condiții" in bara, bara


# ── AC434 — «Alege firma» din căutare ─────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac434_alege_firma(browser, lat, inalt):
    caz = f"AC434-{lat}"
    with pagina(browser, lat, inalt) as pg:
        firm(pg, F1)
        camp, lista, rez, mesaj = cauta(pg, "Alege firma")
        titluri = [t for t, _ in rez]
        if "Alege firma" not in titluri:
            raise RuntimeError(f"Căutarea nu întoarce «Alege firma»: {rez} {mesaj}")
        lista.locator("button.cautare-item").nth(titluri.index("Alege firma")).click()
        pg.wait_for_timeout(800)
        w = window(pg)
        butoane_bara = w.evaluate("""el => { const f = el.querySelector('.fereastra') || el; const r = f.getBoundingClientRect();
            return [...f.querySelectorAll('button')].filter(b => { const q = b.getBoundingClientRect();
              return b.checkVisibility() && q.height > 0 && q.top > r.bottom - 110; }).map(b => b.innerText.trim()); }""")
        titlu = titlu_sus(pg)
        dovada(pg, caz, {"cautare": "Alege firma", "fereastra": titlu, "bara_jos": butoane_bara})
        with verdict_real(caz):
            assert not any("Descarcă PDF" in b for b in butoane_bara), butoane_bara
            assert butoane_bara, "bara de jos fără acțiune de alegere"
            rand = w.locator("tr").filter(has=pg.get_by_text(F4, exact=True)).get_by_role("button", name="Deschide")
            expect(rand.first).to_be_visible()
            rand.first.click()
            pg.wait_for_timeout(800)
            activa = pg.evaluate("JSON.parse(sessionStorage.getItem('iconta_firma_in_lucru') || 'null')")
            assert activa and activa.get("nume") == F4, activa


# ── AC453 / AC431 — căutarea de funcții ──────────────────────────────────────────────────────────────────────────────────────
TINTE_453 = {
    "MT940": re.compile(r"extras|bancă", re.I),
    "rețetar": re.compile(r"rețet", re.I),
    "bare": re.compile(r"cod(uri)? de bare|codul articolului|articol", re.I),
    "monitor fiscal": re.compile(r"monitor", re.I),
    "fluturași": re.compile(r"fluturaș", re.I),
}
TINTE_431 = {"e-Transport": re.compile(r"e-?Transport", re.I), "producție în curs": re.compile(r"producți", re.I)}


def _fluturas(pg, firma):
    """Din «Salariați» (destinația lui «fluturași»): primul salariat cu stat întocmit, apoi «Fluturaș» -> PDF-ul (numele și luna din el)."""
    w = window(pg)
    rand = w.locator("tr:has(td)").filter(has_text=re.compile(r"\d+ din \d+")).first
    if not rand.count():
        return {"salariat": None, "motiv": "fără salariat cu stat întocmit în lista ferestrei"}
    nume = text_vizibil(rand.locator("td").first)
    rand.locator("td").first.click()
    b = window(pg).locator("#ss-fluturas")
    b.wait_for(state="visible", timeout=20000)
    with pg.expect_download(timeout=60000) as d:
        b.click()
    cale = d.value.path()
    import subprocess
    text = subprocess.run(["pdftotext", "-layout", str(cale), "-"], capture_output=True, text=True).stdout
    luna = re.search(r"(ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)\s+20\d\d|\b\d{2}/20\d\d\b",
                     text, re.I)
    return {"salariat": nume, "fisier": d.value.suggested_filename, "nume_in_pdf": bool(nume) and nume.split()[0] in text,
            "luna_in_pdf": luna.group(0) if luna else None, "text_pdf": " ".join(text.split())[:300]}


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
@pytest.mark.parametrize("firma", [F1, F4], ids=["F1", "F4"])
def test_ac453_cautare(browser, lat, inalt, firma):
    caz = f"AC453-{firma[:2]}-{lat}"
    masuri = {}
    with pagina(browser, lat, inalt) as pg:
        firm(pg, firma)
        are_stoc = window(pg).locator("#fa-stocuri").count() > 0
        for expr, tinta in list(TINTE_453.items()) + ([("rețet", re.compile(r"rețet", re.I)), ("link de plată", None)]):
            firm(pg, firma)
            camp, lista, rez, mesaj = cauta(pg, expr)
            intrare = {"rezultate": rez, "mesaj": mesaj}
            if tinta is not None and rez:
                lista.locator("button.cautare-item").first.click()
                pg.wait_for_timeout(1500)
                try:
                    intrare["destinatie"] = titlu_sus(pg)
                except Exception as e:  # noqa: BLE001 — se consemnează ce vede contabilul
                    intrare["destinatie"] = "(fără fereastră: %s)" % str(e).splitlines()[0][:120]
                tot = text_vizibil(window(pg)) if window(pg).count() else ""
                intrare["text_fereastra"] = tot[:600]
                intrare["tinta_in_fereastra"] = bool(tinta.search(tot)) and (expr != "MT940" or bool(re.search(r"extras", tot, re.I)))
                if expr == "fluturași":
                    intrare["fluturas"] = _fluturas(pg, firma)
            masuri[expr] = intrare
        masuri["firma_are_stocuri"] = are_stoc
        dovada(pg, caz, masuri)
    with verdict_real(caz):
        m = masuri["MT940"]
        assert m["rezultate"] and re.search(r"Bancă", m.get("destinatie", "")) and m["tinta_in_fereastra"], m
        for expr in ("rețetar", "bare"):
            m = masuri[expr]
            if are_stoc:
                assert m["rezultate"] and m["tinta_in_fereastra"], (expr, m)
            else:   # funcția nu se aplică firmei fără stocuri: căutarea nu trimite într-o fereastră care nu există
                assert not m["rezultate"], (expr, m)
        f = masuri["fluturași"]
        assert f["rezultate"] and re.search(r"Salaria", f.get("destinatie", "")), f
        if f["fluturas"].get("salariat"):
            assert f["fluturas"]["nume_in_pdf"] and f["fluturas"]["luna_in_pdf"], f["fluturas"]
        assert masuri["rețet"]["rezultate"], masuri["rețet"]
        assert not masuri["link de plată"]["rezultate"], masuri["link de plată"]
        # «monitor fiscal» (C348) se consemnează, fără verdict: destinația contabilului rămâne deschisă (L23)


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac431_cautare(browser, lat, inalt):
    caz = f"AC431-{lat}"
    masuri = {}
    with pagina(browser, lat, inalt) as pg:
        for expr, tinta in TINTE_431.items():
            firm(pg, F1)
            camp, lista, rez, mesaj = cauta(pg, expr)
            intrare = {"rezultate": rez, "mesaj": mesaj}
            if rez:
                lista.locator("button.cautare-item").first.click()
                pg.wait_for_timeout(1200)
                intrare["destinatie"] = titlu_sus(pg)
            masuri[expr] = intrare
        firm(pg, F5)
        camp, lista, rez, mesaj = cauta(pg, "Generează adeverința salariatului")
        intrare = {"rezultate": rez, "mesaj": mesaj}
        if rez:
            lista.locator("button.cautare-item").first.click()
            pg.wait_for_timeout(1500)
            intrare["destinatie"] = titlu_sus(pg)
            intrare["text_fereastra"] = text_vizibil(window(pg))[:400]
        masuri["adeverinta"] = intrare
        dovada(pg, caz, masuri)
    with verdict_real(caz):
        for expr, tinta in TINTE_431.items():
            assert masuri[expr]["rezultate"], (expr, masuri[expr])
            assert tinta.search(masuri[expr].get("destinatie", "")), (expr, masuri[expr].get("destinatie"))
        a = masuri["adeverinta"]
        assert a["rezultate"] and re.search(r"adeverin", a.get("destinatie", ""), re.I), a


# ── AC454 — tipurile dispoziției de casă la PFA ─────────────────────────────────────────────────────────────────────────────
FORMULA = re.compile(r"\d{3,4}\s*=\s*\d{3,4}")


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac454_casa_pfa(browser, lat, inalt):
    caz = f"AC454-{lat}"
    masuri = {}
    with pagina(browser, lat, inalt) as pg:
        for firma in (F4, F1):
            firm(pg, firma, "casa")
            w = window(pg)
            w.locator("#c-toggle").click()
            w = window(pg)
            sel = w.locator("#c-cat")
            sel.wait_for(state="attached", timeout=20000)
            optiuni = sel.locator("option").evaluate_all("os => os.filter(o => o.value).map(o => o.label.trim())")
            vizibile = text_vizibil(w.locator("#c-l-cat"))
            masuri[firma] = {"optiuni": optiuni, "vizibil": vizibile}
            if firma == F4:
                dovada(pg, f"{caz}-F4", masuri[firma])
        dovada(pg, caz, masuri)
    with verdict_real(caz):
        f4 = masuri[F4]
        assert f4["optiuni"] and not [o for o in f4["optiuni"] if FORMULA.search(o)], f4["optiuni"]
        assert not FORMULA.search(f4["vizibil"]), f4["vizibil"]
        assert any(re.search(r"Încasare.*client", o) for o in f4["optiuni"]) and any(re.search(r"Plată.*furnizor", o) for o in f4["optiuni"]), f4["optiuni"]
        assert [o for o in masuri[F1]["optiuni"] if FORMULA.search(o)], ("martorul F1 în partidă dublă", masuri[F1])


# ── AC455 / AC425 — motivul la deschidere, zero scrieri ─────────────────────────────────────────────────────────────────────
def _refuz_la_deschidere(pg, firma, cheie, caz, schema):
    inainte = scrieri(schema)
    w = deschide_operatiunea(pg, firma, cheie)
    zona = w.locator("#op-refuz-fel")
    motiv = text_vizibil(zona) if zona.count() else ""
    btn = w.locator("#op-trimite")
    activ = btn.is_enabled() and btn.get_attribute("aria-disabled") != "true"
    if activ:
        btn.click()
        pg.wait_for_timeout(2000)
    dupa = scrieri(schema)
    m = {"firma": firma, "operatiune": cheie, "motiv_la_deschidere": motiv, "buton_activ": activ,
         "mesaj_dupa_trimitere": text_vizibil(w.locator("#op-mesaj")) if w.locator("#op-mesaj").count() else "",
         "scrieri_inainte": inainte, "scrieri_dupa": dupa}
    dovada(pg, caz, m)
    return m


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac455_ong(browser, lat, inalt):
    caz = f"AC455-{lat}"
    _, s1 = schema_firmei(F1)
    with pagina(browser, lat, inalt) as pg:
        srl = _refuz_la_deschidere(pg, F1, "ong", caz + "-F1", s1)
        [(forma,)] = sql(SQL("SELECT forma_juridica FROM {} WHERE id=1").format(Identifier(s1, "firma_profil")))
        try:   # copia eligibilă: aceeași firmă, forma «Altă entitate» (asociație), numai pe copie, refăcută în finally
            sql(SQL("UPDATE {} SET forma_juridica='ALTA' WHERE id=1").format(Identifier(s1, "firma_profil")))
            firm(pg, F1, "operatiuni")
            w = window(pg)
            w.locator("button[data-op='ong']").first.click()
            w.locator("#op-trimite").wait_for(state="attached", timeout=20000)
            pg.wait_for_timeout(1500)
            elig = {"motiv": text_vizibil(w.locator("#op-refuz-fel")), "buton_activ": w.locator("#op-trimite").is_enabled(),
                    "campuri": w.locator("[id^='op-']:is(input,select,textarea)").count()}
            dovada(pg, caz + "-eligibil", elig)
        finally:
            sql(SQL("UPDATE {} SET forma_juridica=%s WHERE id=1").format(Identifier(s1, "firma_profil")), (forma,))
    with verdict_real(caz):
        assert re.search(r"ONG|fără scop patrimonial|forma (ei )?juridic", srl["motiv_la_deschidere"], re.I), srl
        assert srl["scrieri_dupa"] == srl["scrieri_inainte"], srl
        assert not srl["buton_activ"], srl
        assert not elig["motiv"] and elig["buton_activ"] and elig["campuri"] > 0, elig


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac425_taxare_inversa(browser, lat, inalt):
    caz = f"AC425-{lat}"
    _, s3 = schema_firmei(F3)
    _, s1 = schema_firmei(F1)
    with pagina(browser, lat, inalt) as pg:
        f3 = _refuz_la_deschidere(pg, F3, "taxare_inversa", caz + "-F3", s3)
        w = deschide_operatiunea(pg, F1, "taxare_inversa")
        f1 = {"motiv": text_vizibil(w.locator("#op-refuz-fel")), "buton_activ": w.locator("#op-trimite").is_enabled()}
        dovada(pg, caz + "-F1", f1)
    with verdict_real(caz):
        assert re.search(r"art\. ?316|înregistrat", f3["motiv_la_deschidere"]), f3
        assert f3["scrieri_dupa"] == f3["scrieri_inainte"], f3
        assert not f3["buton_activ"], f3
        assert not f1["motiv"] and f1["buton_activ"], f1


# ── AC422 — țara propusă din prefixul codului ───────────────────────────────────────────────────────────────────────────────
def _emitere(pg, firma):
    firm(pg, firma, "facturi")
    w = window(pg)
    w.locator("#fac-emite").click()
    pg.wait_for_selector("#em-cui, #em-config-regim", state="visible", timeout=25000)
    if window(pg).locator("#em-config-regim").count():   # F3 nu are încă numerotarea: «Nu, încep acum» + seria de probă, numai pe copie
        window(pg).locator("#em-nu").click()
        window(pg).locator("#em-serie2").fill("L22-")
        window(pg).locator("#em-salveaza-config2").click()
    try:
        window(pg).locator("#em-cui").wait_for(state="visible", timeout=25000)
    except Exception:
        dovada(pg, "AC422-deschidere-%s" % firma[:2], {"fereastra": text_vizibil(window(pg))[:600]})
        raise RuntimeError("Emiterea nu s-a deschis pe %s" % firma)
    pg.wait_for_timeout(600)
    return window(pg)


def _tara_vizibila(w):
    # câmpul «Țara partenerului»: eticheta, selectul-sursă și lista DS vizibilă stau în același <div> (emitere_ecran.js); se citește ce se vede
    camp = w.locator("#em-tara").locator("xpath=..")
    titlu = camp.locator(".ds-lista-titlu")
    return text_vizibil(titlu.first) if titlu.count() else text_vizibil(w.locator("#em-tara option:checked"))


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac422_tara_din_prefix(browser, lat, inalt):
    caz = f"AC422-{lat}"
    m = {}
    with pagina(browser, lat, inalt) as pg:
        w = _emitere(pg, F3)
        m["initial"] = {"sursa": w.locator("#em-tara").input_value(), "vizibil": _tara_vizibila(w)}
        w.locator("#em-cui").fill("DE123456788")
        w.locator("#em-cui").press("Tab")
        pg.wait_for_timeout(1500)
        m["DE123456788"] = {"sursa": w.locator("#em-tara").input_value(), "vizibil": _tara_vizibila(w)}
        dovada(pg, caz + "-DE", m["DE123456788"])
        w.locator("#em-cui").fill("14399840")
        w.locator("#em-cui").press("Tab")
        pg.wait_for_timeout(1500)
        m["RO_fara_prefix"] = {"sursa": w.locator("#em-tara").input_value(), "vizibil": _tara_vizibila(w)}
        w.locator("#em-cui").fill("XX99999")
        w.locator("#em-cui").press("Tab")
        pg.wait_for_timeout(1200)
        m["prefix_nerecunoscut"] = {"sursa": w.locator("#em-tara").input_value(), "vizibil": _tara_vizibila(w)}
        dovada(pg, caz, m)
    with verdict_real(caz):
        assert m["DE123456788"]["sursa"] == "DE" and "Germania" in m["DE123456788"]["vizibil"], m["DE123456788"]
        assert "România" not in m["DE123456788"]["vizibil"], m["DE123456788"]


# ── AC419 — codul DE la câmp, la achiziția intracomunitară ──────────────────────────────────────────────────────────────────
def _aic(pg, cod, numar, valoare="1000", moneda="RON", data="2026-11-20"):
    w = deschide_operatiunea(pg, F3, "achizitie_ic")
    for camp, v in (("data", data), ("valoare", valoare), ("cod_tva_furnizor", cod), ("numar", numar), ("data_faptului_generator", data)):
        el = w.locator("#op-%s" % camp)
        if el.count():
            el.fill(v)
    if w.locator("#op-nume_furnizor, #op-furnizor").count():
        w.locator("#op-nume_furnizor, #op-furnizor").first.fill("Lieferant Test GmbH")
    pg.wait_for_function("() => [...(document.querySelector('#op-cota')||{options:[]}).options].some(o => o.value === '21')", timeout=20000)
    w.locator("#op-cota").select_option("21")
    w.locator("#op-moneda").select_option(moneda)
    w.locator("#op-cont_destinatie").fill("371")
    w.locator("#op-tip").select_option("bunuri")
    w.locator("#op-trimite").click()
    pg.wait_for_selector('.msg-eroare[data-camp="op-cod_tva_furnizor"], #op-mesaj [data-dupa-generare], #op-mesaj.msg-eroare',
                         state="attached", timeout=30000)
    pg.wait_for_timeout(500)
    return w


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac419_cod_de_la_camp(browser, lat, inalt):
    caz = f"AC419-{lat}"
    _, s3 = schema_firmei(F3)
    tag = uuid4().hex[:6].upper()
    with pagina(browser, lat, inalt) as pg:
        inainte = scrieri(s3)
        w = _aic(pg, "DE123456789", "AIC-%s-1" % tag)
        sub = w.locator('.msg-eroare[data-camp="op-cod_tva_furnizor"]')
        la_camp = text_vizibil(sub) if sub.count() else ""
        dupa_gresit = scrieri(s3)
        facturi_gresit = sql(SQL("SELECT count(*) FROM {} WHERE numar=%s").format(Identifier(s3, "facturi")), ("AIC-%s-1" % tag,))[0][0]
        dovada(pg, caz + "-DE123456789", {"mesaj_la_camp": la_camp, "mesaj_zona": text_vizibil(w.locator("#op-mesaj")),
                                          "scrieri_inainte": inainte, "scrieri_dupa": dupa_gresit, "facturi_cu_numarul": facturi_gresit})
        w = _aic(pg, "DE123456788", "AIC-%s-2" % tag)
        sub2 = w.locator('.msg-eroare[data-camp="op-cod_tva_furnizor"]')
        la_camp2 = text_vizibil(sub2) if sub2.count() else ""
        facturi_bun = sql(SQL("SELECT count(*) FROM {} WHERE numar=%s").format(Identifier(s3, "facturi")), ("AIC-%s-2" % tag,))[0][0]
        dovada(pg, caz + "-DE123456788", {"mesaj_la_camp": la_camp2, "mesaj_zona": text_vizibil(w.locator("#op-mesaj")),
                                          "facturi_cu_numarul": facturi_bun})
        # VIES indisponibil (simulat): mesaj propriu, fără a declara numărul confirmat
        d = os.environ.get("ICONTA_ANAF_SIMULAT")
        if not d:
            raise RuntimeError("ICONTA_ANAF_SIMULAT lipsește: VIES nu se poate simula")
        cale = os.path.join(d, "vies.json")
        vechi = Path(cale).read_text(encoding="utf-8") if os.path.exists(cale) else None
        try:
            v = json.loads(vechi) if vechi else {}
            v["DE123456788"] = {"valid": False, "nume": "", "adresa": "", "eroare": "MS_UNAVAILABLE"}
            Path(cale).write_text(json.dumps(v), encoding="utf-8")
            tid = schema_firmei(F3)[0]
            raspuns = pg.evaluate("""async (u) => { const r = await fetch(u, {headers: {Authorization: 'Bearer ' +
                sessionStorage.getItem('iconta_token')}}); return [r.status, await r.text()]; }""",
                                  f"/tenants/{tid}/verifica-vies?cod_tva=DE123456788")
        finally:
            if vechi is None:
                os.remove(cale)
            else:
                Path(cale).write_text(vechi, encoding="utf-8")
        dovada(None, caz + "-VIES", {"cerere": "GET /tenants/{F3}/verifica-vies?cod_tva=DE123456788", "raspuns": raspuns})
    with verdict_real(caz):
        assert re.search(r"cifr|control|nu e valid", la_camp, re.I), la_camp
        assert facturi_gresit == 0 and dupa_gresit == inainte, (inainte, dupa_gresit, facturi_gresit)
        assert not re.search(r"cifr|nu e valid", la_camp2, re.I), la_camp2
        st, corp = raspuns
        assert st == 200 and re.search(r"indisponibil", corp, re.I) and not re.search(r'"valid": ?true', corp), raspuns


# ── AC420 — data zz.ll.aaaa și cursul cu virgulă ───────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac420_formate(browser, lat, inalt):
    caz = f"AC420-{lat}"
    tag = uuid4().hex[:6].upper()
    rand = ("2026-11-19", "EUR", "5.3442")
    exista = sql("SELECT curs FROM public.curs_bnr_zilnic WHERE data=%s AND moneda=%s", rand[:2])
    with pagina(browser, lat, inalt) as pg:
        try:
            if not exista:   # cursul de probă al contractului, numai pe copie
                sql("INSERT INTO public.curs_bnr_zilnic (data, moneda, curs) VALUES (%s, %s, %s)", rand)
            w = _aic(pg, "DE123456788", "AIC-%s-EUR" % tag, valoare="1000", moneda="EUR", data="2026-11-20")
            mesaj = text_vizibil(w.locator("#op-mesaj"))
            dovada(pg, caz, {"intrare": {"firma": F3, "data": "20.11.2026", "moneda": "EUR", "curs_copie": rand}, "explicatie": mesaj})
        finally:
            if not exista:
                sql("DELETE FROM public.curs_bnr_zilnic WHERE data=%s AND moneda=%s", rand[:2])
    with verdict_real(caz):
        assert "20.11.2026" in mesaj and "× 5,3442" in mesaj, mesaj
        assert not re.search(r"\d{4}-\d{2}-\d{2}", mesaj) and "5.3442" not in mesaj, mesaj


# ── AC424 — o singură apariție a cauzei, și la repetare ─────────────────────────────────────────────────────────────────────
def _numara(w, fragment):
    return w.evaluate("""(el, f) => { const t = el.innerText; let n = 0, i = 0; while ((i = t.indexOf(f, i)) >= 0) { n++; i += f.length; }
        return n; }""", fragment)


def _refuz_repetat(pg, w):
    """Trimite formularul de două ori (când butonul e activ) și numără, după fiecare trimitere, aparițiile vizibile ale cauzei refuzului
    (primele 40 de caractere ale mesajului serverului din #op-mesaj, căutate în textul vizibil al ferestrei)."""
    masuri = []
    for _ in range(2):
        btn = w.locator("#op-trimite")
        if not btn.is_enabled():
            masuri.append({"buton_activ": False, "motiv_inactiv": text_vizibil(w.locator("#op-trimite-motiv-generat, #op-motiv-inactiv").first)
                           if w.locator("#op-trimite-motiv-generat, #op-motiv-inactiv").count() else ""})
            break
        btn.click()
        pg.wait_for_selector("#op-mesaj.msg-eroare, #op-mesaj [data-dupa-generare], .refuz-salvare", state="attached", timeout=30000)
        pg.wait_for_timeout(800)
        mesaj = " ".join((w.locator("#op-mesaj").evaluate("e => e.textContent") or "").split())
        frag = mesaj[:40]
        masuri.append({"buton_activ": True, "mesaj": mesaj[:400], "fragment": frag,
                       "aparitii": _numara(window(pg), frag) if frag else 0,
                       "nota_generata": w.locator("#op-mesaj [data-dupa-generare]").count() > 0})
    return masuri


@pytest.mark.parametrize("lat,inalt", LATIMI, ids=IDS)
def test_ac424_o_singura_aparitie(browser, lat, inalt):
    caz = f"AC424-{lat}"
    m = {}
    _, s2 = schema_firmei(F2)
    with pagina(browser, lat, inalt) as pg:
        w = deschide_operatiunea(pg, F3, "taxare_inversa")
        frag = "art. 316"
        n1 = _numara(w, frag)
        if w.locator("#op-trimite").is_enabled():
            w.locator("#op-trimite").click()
            pg.wait_for_timeout(1500)
        n2 = _numara(window(pg), frag)
        m["taxare_inversa_F3"] = {"fragment": frag, "la_deschidere": n1, "dupa_repetare": n2}
        # partajul pe copia F2 fără asociați: asociații se scot numai pe copie și se pun la loc în finally
        tab = Identifier(s2, "asociati")
        coloane = [r[0] for r in sql("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name='asociati' "
                                     "ORDER BY ordinal_position", (s2,))]
        lista = SQL(", ").join(Identifier(c) for c in coloane)
        pastrate = sql(SQL("SELECT {} FROM {}").format(lista, tab))   # în memorie: nicio tabelă auxiliară în schema firmei
        try:
            sql(SQL("DELETE FROM {}").format(tab))
            w = deschide_operatiunea(pg, F2, "lichidare")
            w.locator("#op-operatie").select_option("partaj")
            w.locator("#op-data").fill("2026-11-20")
            w.locator("#op-data").press("Tab")
            pg.wait_for_timeout(800)
            m["lichidare_F2_fara_asociati"] = _refuz_repetat(pg, w)
        finally:
            for r in pastrate:
                sql(SQL("INSERT INTO {} ({}) OVERRIDING SYSTEM VALUE VALUES ({})").format(tab, lista, SQL(", ").join(SQL("%s") for _ in coloane)), r)
            m["asociati_pusi_la_loc"] = sql(SQL("SELECT count(*) FROM {}").format(tab))[0][0] == len(pastrate)
        dovada(pg, caz, m)
    with verdict_real(caz):
        assert m["taxare_inversa_F3"]["la_deschidere"] == 1 and m["taxare_inversa_F3"]["dupa_repetare"] == 1, m["taxare_inversa_F3"]
        lich = m["lichidare_F2_fara_asociati"]
        assert lich and all(x.get("buton_activ") for x in lich) and len(lich) == 2, lich
        assert all(not x["nota_generata"] and re.search(r"asocia", x["mesaj"], re.I) for x in lich), lich
        assert all(x["aparitii"] == 1 for x in lich), [x["aparitii"] for x in lich]
