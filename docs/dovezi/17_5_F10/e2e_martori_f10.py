"""17.5-F10 — martorii lui Code pe iconta_test:8019 (nu e în plasa fixă; se rulează numai prin rulare_8019.sh --restaureaza -> scripts/e2e_poarta.py --doar,
cu copia restaurată înainte și după: testele schimbă numele firmei F1 și al cabinetului și trimit o emitere refuzată).

Comanda F10 pct. 4 (punctele F7 neajunse la C):
- test_antet_martori      (F7 pct. 7, AC207): antetul ferestrei la 603×590 și 1366×768 — firma F1, firma cu nume lung (numele chiar trebuie scurtat),
                           fereastra firmei și o fereastră deschisă din ea, cabinetul cu numele lui și cu nume lung: numele are zona lui (scurtat cu «…»,
                           întreg în `title`), CUI-ul e întreg și vizibil;
- test_campuri_data       (F7 pct. 6, 792.1): fiecare câmp `input[type=date]` vizibil în ferestrele firmei F1 (opțiunile ferestrei firmei, Emite factură)
                           și ale cabinetului, la ambele rezoluții: segmentele datei desenate de Chromium încap în câmp, fără pictograma calendarului peste ele;
- test_refuz_campuri      (F7 pct. 2, AC203): refuzul structurat al emiterii cu mai multe câmpuri păstrează toate motivele, o singură dată, fără „Am înțeles”;
- test_ruta_globala       (F7 pct. 2, AC203): o altă rută de scriere, al cărei refuz nu îl arată niciun ecran, deschide în continuare fereastra globală „Am înțeles”.
Măsurile: <E2E_CAPTURI>/17_5_F10_martori/<test>.json + capturi.
"""
import json
import sys
from pathlib import Path

RAD_E2E = Path(__file__).resolve().parents[3] / "frontend_test" / "e2e"
sys.path.insert(0, str(RAD_E2E))
import importlib.util as _iu  # noqa: E402
_spec = _iu.spec_from_file_location("conftest_e2e_f10", RAD_E2E / "conftest.py")
conftest_e2e = _iu.module_from_spec(_spec)
_spec.loader.exec_module(conftest_e2e)
if getattr(sys.modules.get("conftest"), "sesiune", None) is None:
    sys.modules["conftest"] = conftest_e2e

DIM = ((603, 590), (1366, 768))
F1 = "F1 Comert Stoc SRL"
F1_LUNG = "F1 Comert Stoc Distributie Materiale de Constructii si Amenajari Interioare SRL"
CAB_LUNG = "Cabinet Expertiza Contabila Audit Financiar si Consultanta Fiscala Integrata SRL"
TOP = ".fereastra-overlay:not(.fundal) "

ANTET = r"""() => {
  const f = document.querySelector('.fereastra-overlay:not(.fundal) .fereastra'); const a = f.querySelector('.fereastra-antet');
  const R = e => { if (!e) return null; const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom].map(Math.round); };
  const vis = e => !!e && e.getClientRects().length > 0 && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
  const taiat = e => { const c = e.getBoundingClientRect(); for (let el = e.parentElement; el && el !== f; el = el.parentElement) {
      if (getComputedStyle(el).overflowX !== 'visible' || getComputedStyle(el).overflowY !== 'visible') { const v = el.getBoundingClientRect();
        if (c.left < v.left - .5 || c.right > v.right + .5 || c.top < v.top - .5 || c.bottom > v.bottom + .5) return el.className || el.tagName; } }
    return null; };
  const lovit = e => { const c = e.getBoundingClientRect(); const x = document.elementFromPoint((c.left + c.right) / 2, (c.top + c.bottom) / 2); return !!x && e.contains(x); };
  const nume = a.querySelector('.fir-firma-nume'), cui = a.querySelector('.fir-firma-cui'), fir = a.querySelector('.fereastra-fir');
  return {lat: innerWidth, fir: fir && fir.innerText, title_fir: fir && fir.title, title_firma: (a.querySelector('.fir-firma') || {}).title || null,
    nume: nume && {text: nume.textContent, r: R(nume), vis: vis(nume), scurtat: nume.scrollWidth > nume.clientWidth + 1, title: (nume.closest('[title]') || {}).title || null,
                   elipsa: getComputedStyle(nume).textOverflow},
    cui: cui && {text: cui.textContent, r: R(cui), vis: vis(cui), strans: cui.scrollWidth > cui.clientWidth + 1, taiat_de: taiat(cui), lovit: lovit(cui)},
    antet: R(a), inaltime: Math.round(a.getBoundingClientRect().height), lateral: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1};
}"""

DATE = r"""() => {
  const f = document.querySelector('.fereastra-overlay:not(.fundal) .fereastra'); if (!f) return [];
  const t = (f.querySelector('.fereastra-fir') || {}).innerText || '';
  return [...f.querySelectorAll('input[type=date]')].map((x, i) => { x.setAttribute('data-martor-data', String(i));
    const b = x.getBoundingClientRect(); return {i, id: x.id, fereastra: t.replace(/\s+/g, ' '), vizibil: x.getClientRects().length > 0 && b.width > 0,
      w: Math.round(b.width), golibila: !!x.closest('.data-golibila'), valoare: x.value}; });
}"""


def _cadru(pg):
    pg.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")


def _scrie(nume, date):
    from conftest import CAPTURI
    d = Path(CAPTURI) / "17_5_F10_martori"
    d.mkdir(parents=True, exist_ok=True)
    (d / (nume + ".json")).write_text(json.dumps(date, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def _context(browser, w, h, cont):
    from conftest import sesiune
    from core.ceas_proba import MOMENT_REF
    ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ro-RO")
    ctx.clock.set_fixed_time(MOMENT_REF)
    ctx.add_init_script(sesiune(cont))
    return ctx


def _browser(fn):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        try:
            return fn(b)
        finally:
            b.close()


def _cabinet(pg):
    from e2e_ferestre_17_5_Q5 import acasa
    acasa(pg)
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    pg.locator(TOP + "#opt-existente").wait_for(state="visible")
    _cadru(pg)


def _fereastra_firmei(pg, nume):
    _cabinet(pg)
    pg.locator(TOP + "#opt-existente").click()
    pg.locator(TOP + "#firme-lista button.firme-rand").filter(has=pg.get_by_text(nume, exact=True)).click()
    pg.locator(TOP + "#fa-facturi").wait_for(state="attached")
    _cadru(pg)


def _emite(pg):
    from e2e_ferestre_17_5_Q5 import firma
    firma(pg, F1, "#fa-facturi")
    pg.locator(TOP + "#fac-emite").click()
    pg.locator(TOP + "#em-cui").wait_for(state="visible")
    _cadru(pg)


# ───────────── AC207: antetul ─────────────
def test_antet_martori():
    from conftest import sql
    import e2e_fundatie_17_5_F7 as R
    cab = sql("SELECT af.id, af.nume, af.cui FROM public.users u JOIN public.accounting_firms af ON af.id = u.accounting_firm_id WHERE u.email=%s", (R.CONT_PROBA,))[0]
    cui_f1 = sql("SELECT cui FROM public.tenants WHERE nume=%s", (F1,))[0][0]
    out, abateri = {}, []

    def scena(pg, cheie, nume_asteptat, cui_asteptat, folder, lung):
        m = pg.evaluate(ANTET)
        m["asteptat"] = {"nume": nume_asteptat, "cui": cui_asteptat}
        out[cheie] = m
        pg.screenshot(path=str(folder / (cheie + ".png")))
        c, n = m["cui"] or {}, m["nume"] or {}
        if not c or not c.get("vis") or c.get("strans") or c.get("taiat_de") or not c.get("lovit") or ("CUI %s" % cui_asteptat) not in (c.get("text") or ""):
            abateri.append("%s: CUI-ul nu e întreg și vizibil (%s)" % (cheie, c))
        if not n or not n.get("vis") or not (n.get("text") or "").startswith(nume_asteptat[:3]):
            abateri.append("%s: numele entității lipsește din antet (%s)" % (cheie, n))
        if nume_asteptat not in (n.get("title") or ""):
            abateri.append("%s: numele întreg nu e în title (%s)" % (cheie, n.get("title")))
        if lung and m["lat"] < 700 and not n.get("scurtat"):
            abateri.append("%s: numele lung nu e scurtat la %d px (%s)" % (cheie, m["lat"], n))
        if m["inaltime"] != 56 or m["lateral"]:
            abateri.append("%s: bara de sus %s px, derulare orizontală %s" % (cheie, m["inaltime"], m["lateral"]))

    def ruleaza(browser):
        folder = _scrie("antet", {})
        for nume_f1, nume_cab, eticheta in ((F1, cab[1], "normal"), (F1_LUNG, CAB_LUNG, "lung")):
            sql("UPDATE public.tenants SET nume=%s WHERE cui=%s", (nume_f1, cui_f1))
            sql("UPDATE public.accounting_firms SET nume=%s WHERE id=%s", (nume_cab, cab[0]))
            for w, h in DIM:
                z = "%dx%d" % (w, h)
                ctx = _context(browser, w, h, R.CONT_PROBA)
                try:
                    pg = ctx.new_page()
                    conftest_e2e.Ecran(pg, "f10a").acasa()
                    _cabinet(pg)
                    scena(pg, "%s_cabinet_%s" % (eticheta, z), nume_cab, cab[2], folder, eticheta == "lung")
                    _fereastra_firmei(pg, nume_f1)
                    scena(pg, "%s_firma_%s" % (eticheta, z), nume_f1, cui_f1, folder, eticheta == "lung")
                    pg.locator(TOP + "#fa-facturi").click()
                    pg.locator(TOP + "#fac-emite").click()
                    pg.locator(TOP + "#em-cui").wait_for(state="visible")
                    _cadru(pg)
                    scena(pg, "%s_emite_%s" % (eticheta, z), nume_f1, cui_f1, folder, eticheta == "lung")
                finally:
                    ctx.close()
        sql("UPDATE public.tenants SET nume=%s WHERE cui=%s", (F1, cui_f1))
        sql("UPDATE public.accounting_firms SET nume=%s WHERE id=%s", (cab[1], cab[0]))

    _browser(ruleaza)
    out["abateri"] = abateri
    _scrie("antet", out)
    assert not abateri, abateri


# ───────────── 792.1: câmpurile de tip dată ─────────────
def _masoara_date(pg, folder, cheie, rez):
    import e2e_fundatie_17_5_F7 as R
    # secțiunile pliate ale ferestrei (<details>) se deschid, ca și câmpurile lor să fie măsurate
    pg.evaluate("() => document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra details:not([open])').forEach(d => { d.open = true; })")
    _cadru(pg)
    lista = pg.evaluate(DATE)
    for d in lista:
        if not d["vizibil"]:
            d["judecata"] = "nevăzut (secțiune închisă)"
            rez.append(d)
            continue
        sel = TOP + "[data-martor-data='%d']" % d["i"]
        loc = pg.locator(sel)
        loc.scroll_into_view_if_needed()
        gol = not d["valoare"]
        if gol:   # numai desenul: valoarea pusă fără evenimente, scoasă după măsurare
            loc.evaluate("x => { x.value = '2026-12-27'; }")
        _cadru(pg)
        cd = pg.context.new_cdp_session(pg)
        try:
            obj = cd.send("Runtime.evaluate", {"expression": "document.querySelector(%s)" % json.dumps(sel)})["result"]["objectId"]
            tree = cd.send("DOM.describeNode", {"objectId": obj, "depth": -1, "pierce": True})["node"]
            root = cd.send("DOM.resolveNode", {"backendNodeId": tree["shadowRoots"][0]["backendNodeId"]})["object"]["objectId"]
            fn = R.native_date.__code__.co_consts
            js = next(c for c in fn if isinstance(c, str) and c.startswith("function(){"))
            pac = cd.send("Runtime.callFunctionOn", {"objectId": root, "functionDeclaration": js, "returnByValue": True})
            d.update(pac["result"].get("value") or {"eroare": str(pac)[:200]})
        finally:
            cd.detach()
        if gol:
            loc.evaluate("x => { x.value = ''; }")
        d["lateral"] = pg.evaluate("() => [document.documentElement, document.querySelector('.fereastra-overlay:not(.fundal) .fereastra-corp')]"
                                   ".some(e => e && e.scrollWidth > e.clientWidth + 1)")
        d["judecata"] = "intreg" if d.get("fits") and not d["lateral"] else "taiat"
        rez.append(d)
    if lista:
        pg.screenshot(path=str(folder / (cheie + ".png")))


def test_campuri_data():
    import e2e_fundatie_17_5_F7 as R
    rez = []

    def ruleaza(browser):
        folder = _scrie("date", {})
        for w, h in DIM:
            z = "%dx%d" % (w, h)
            ctx = _context(browser, w, h, R.CONT_PROBA)
            try:
                pg = ctx.new_page()
                conftest_e2e.Ecran(pg, "f10d").acasa()
                # ferestrele cabinetului (cardurile paginii principale)
                carduri = pg.evaluate("() => [...document.querySelectorAll('button.cab-card [data-cheie]')].map(e => e.getAttribute('data-cheie'))")
                from e2e_ferestre_17_5_Q5 import acasa
                for c in carduri:
                    b = pg.locator("button.cab-card:has([data-cheie='%s'])" % c).first
                    try:
                        acasa(pg)
                        b.wait_for(state="attached", timeout=8000)
                        b.evaluate("e => e.click()")   # și cardurile din secțiunile pliate ale paginii
                        pg.locator(TOP + ".fereastra-antet").wait_for(state="visible", timeout=8000)
                        pg.wait_for_timeout(600)
                    except Exception as e:  # noqa: BLE001
                        rez.append({"fereastra": "cabinet:" + c, "eroare": str(e)[:160], "z": z})
                        continue
                    n0 = len(rez)
                    _masoara_date(pg, folder, "cab_%s_%s" % (c, z), rez)
                    for d in rez[n0:]:
                        d.update(z=z, sursa="cabinet:" + c)
                # ferestrele firmei F1: fiecare opțiune a ferestrei firmei
                _fereastra_firmei(pg, F1)
                optiuni = pg.evaluate("() => [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .firme-optiuni button[id]')].map(b => b.id)")
                for o in optiuni:
                    try:
                        _fereastra_firmei(pg, F1)
                        t = pg.locator(TOP + "#" + o)
                        g = t.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
                        if g.count() and not g.is_visible():
                            pg.locator(TOP + 'button[aria-controls="%s"]' % g.get_attribute("id")).click()
                        t.click(timeout=8000)
                        pg.wait_for_timeout(900)
                    except Exception as e:  # noqa: BLE001
                        rez.append({"fereastra": "firma:" + o, "eroare": str(e)[:160], "z": z})
                        continue
                    n0 = len(rez)
                    _masoara_date(pg, folder, "f1_%s_%s" % (o, z), rez)
                    for d in rez[n0:]:
                        d.update(z=z, sursa="firma:" + o)
                _emite(pg)
                n0 = len(rez)
                _masoara_date(pg, folder, "f1_emite_%s" % z, rez)
                for d in rez[n0:]:
                    d.update(z=z, sursa="firma:fa-facturi>fac-emite")
            finally:
                ctx.close()

    _browser(ruleaza)
    taiate = [d for d in rez if d.get("judecata") == "taiat"]
    _scrie("date", {"campuri": rez, "taiate": taiate,
                    "masurate": len([d for d in rez if d.get("judecata") in ("intreg", "taiat")])})
    assert any(d.get("judecata") == "intreg" for d in rez), "niciun câmp de dată măsurat"
    assert not taiate, taiate


# ───────────── AC203: refuzul cu mai multe câmpuri și ruta globală ─────────────
def test_refuz_campuri():
    import e2e_fundatie_17_5_F7 as R
    from core.ceas_proba import MOMENT_REF
    out = {}

    def ruleaza(browser):
        folder = _scrie("refuz_campuri", {})
        day, before, _after = R.dates(MOMENT_REF.date())
        for w, h in DIM:
            z = "%dx%d" % (w, h)
            ctx = _context(browser, w, h, R.CONT_PROBA)
            try:
                pg = ctx.new_page()
                conftest_e2e.Ecran(pg, "f10r").acasa()
                _emite(pg)
                R._fill(pg, day, _after)
                # refuzul structurat al rutei (422, cod LINII_INCOMPLETE, lista `campuri`): cantitatea negativă și prețul lipsă pe aceeași linie
                pg.locator(TOP + "#em-l0-cantitate").fill("-1")
                pg.locator(TOP + "#em-l0-pret_unitar").fill("")
                _cadru(pg)
                with pg.expect_response(lambda r: r.request.method == "POST" and "/facturi/emite" in r.url) as rr:
                    pg.locator(TOP + "#em-emite").click()
                corp = rr.value.json()
                det = corp.get("detail") if isinstance(corp, dict) else None
                det = det if isinstance(det, dict) else {"mesaj": str(det)}
                pg.wait_for_timeout(1500)
                campuri = det.get("campuri") or det.get("erori_campuri") or []
                motive = [c.get("mesaj") for c in campuri if c.get("mesaj")]
                # motivul se caută cu minusul normalizat: ecranul scrie numerele negative cu minusul tipografic („(−1)”, minusReal), serverul cu cratimă
                m = pg.evaluate("""(motive) => { const norm = s => String(s || '').replace(/\\u2212/g, '-').replace(/\\s+/g, ' ').trim();
                  const f = document.querySelector('.fereastra-overlay:not(.fundal) .fereastra');
                  const vis = e => e.getClientRects().length && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
                  const frunze = m => [...document.querySelectorAll('body *')].filter(e => vis(e) && norm(e.innerText).includes(norm(m))
                      && ![...e.children].some(c => vis(c) && norm(c.innerText).includes(norm(m))));
                  const b = f.querySelector('#em-emite').getBoundingClientRect();
                  return {motive: motive.map(m => ({mesaj: m, copii: frunze(m).map(e => e.tagName + '.' + e.className + '#' + e.id)})),
                    modal: !!document.getElementById('refuz-nevazut'), buton: [b.left, b.top, b.right, b.bottom].map(Math.round),
                    rezultat: norm((f.querySelector('#em-rezultat') || {}).innerText)}; }""", motive)
                m["status"] = rr.value.status
                m["detaliu"] = det
                m["erori_campuri"] = campuri
                out[z] = m
                pg.screenshot(path=str(folder / ("refuz_%s.png" % z)))
            finally:
                ctx.close()

    _browser(ruleaza)
    _scrie("refuz_campuri", out)
    for z, m in out.items():
        assert m["status"] in (400, 422) and len(m["erori_campuri"] or []) >= 2, (z, m)
        assert not m["modal"], (z, "fereastra „Am înțeles” deschisă pe ruta emiterii")
        for x in m["motive"]:   # fiecare motiv al serverului e pe ecran (în rezumatul de lângă buton sau lângă câmpul lui)
            assert x["copii"], (z, x)


def test_ruta_globala():
    """O scriere pe altă rută (POST /tenants/{id}/parteneri, fără date), al cărei refuz nu îl afișează niciun ecran: fereastra globală „Am înțeles”
    (api.js `_refuzNevazut`) se deschide în continuare, cu mesajul serverului; ruta emiterii nu e singura care o folosește."""
    import e2e_fundatie_17_5_F7 as R
    from conftest import sql
    tid = sql("SELECT id FROM public.tenants WHERE nume=%s", (F1,))[0][0]
    out = {}

    def ruleaza(browser):
        folder = _scrie("ruta_globala", {})
        ctx = _context(browser, 1366, 768, R.CONT_PROBA)
        try:
            pg = ctx.new_page()
            conftest_e2e.Ecran(pg, "f10g").acasa()
            _fereastra_firmei(pg, F1)
            import re
            src = pg.evaluate("() => [...document.querySelectorAll('script[type=module]')].map(s => s.src)")
            app = (Path(__file__).resolve().parents[3] / "static" / "js" / "app.js").read_text(encoding="utf-8")
            jeton = re.search(r'from "\./api\.js\?v=([0-9a-f]+)"', app).group(1)   # aceeași instanță a modulului ca a aplicației
            api_url = pg.evaluate("location.origin") + "/static/js/api.js?v=" + jeton
            r = pg.evaluate("""async ([u, tid]) => { const api = await import(u); try { await api.api.post(`/tenants/${tid}/parteneri`, {}); return {ok: true}; }
                              catch (e) { return {ok: false, mesaj: String(e && (e.mesaj || e.message) || e)}; } }""", [api_url, tid])
            pg.wait_for_timeout(1200)
            ban = pg.evaluate("""() => { const b = document.getElementById('refuz-nevazut'); return b ? {ruta: b.dataset.ruta, text: b.innerText,
                               buton: !!b.querySelector('.rn-inchide')} : null; }""")
            out.update(module=src, api=api_url, raspuns=r, fereastra=ban)
            pg.screenshot(path=str(folder / "ruta_globala_1366x768.png"))
        finally:
            ctx.close()

    _browser(ruleaza)
    _scrie("ruta_globala", out)
    assert out["raspuns"]["ok"] is False, out
    assert out["fereastra"] and out["fereastra"]["buton"] and "/parteneri" in (out["fereastra"]["ruta"] or ""), out
