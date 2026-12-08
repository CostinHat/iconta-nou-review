"""17.5-F11 · probele țintite ale lui Code (în afara plasei fixe), pe copia 8019 cu iconta_test restaurată, la 1366×768 și 603×590.
Completează proba REAL a arhitectului (e2e_fundatie_17_5_F11.py) cu cazurile cerute de comandă pe care REAL nu le măsoară: după prima «←» de la
intrarea directă din cabinet, lista readusă n-are alt pas înapoi (nicio fereastră nevăzută pe drum) (AC237 / AC239); antetul «Detaliu firmă» cu firma deja în lucru (AC240);
semnul «?» pe rândul titlului în celelalte ferestre care îl primesc (Detaliu firmă, Detaliu termen, Verificări, Cartea mare) și o fereastră fără text de
ajutor în catalog, care rămâne fără semn (AC238.a); «Adaugă ajustarea» secundar și refuzul la câmp (AC242) și «Schimbă seria / numerotarea» pe un rând,
de 28 px, cu caseta normală (AC219.1). Fiecare test își face propriile măsuri și pică cu motivul."""
import re

import pytest

from conftest import BAZA, sesiune, sql
from core.ceas_proba import MOMENT_REF
from e2e_ferestre_17_5_Q5 import acasa, firma, origine_proba

CONT = "dovada.71507@sesiuneab.test"
F1 = "F1 Comert Stoc SRL"
TOP = ".fereastra-overlay:not(.fundal) "
DIM = ((1366, 768), (603, 590))
TXT = "const txt = e => (e ? e.textContent.replace(/\\s+/g, ' ').trim() : '');"
SUS = "const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop();"


@pytest.fixture(scope="module")
def rezumate():
    """Rezumatele de consultanță ale firmelor lipsesc din snapshot: se calculează o dată pe copie, ca în pregătirea probei REAL (firma_rezumat)."""
    if sql("SELECT current_database()")[0][0] != "iconta_test":
        raise RuntimeError("bază de test neconfirmată")
    from core import firma_rezumat
    for tid, schema in sql("SELECT id, schema_name FROM public.tenants ORDER BY id"):
        try:
            firma_rezumat.recalculeaza_firma(tid, schema, ["hotarari_aga", "consultanta"])
        except Exception:   # noqa: BLE001 — firma care nu se poate calcula nu intră în listă (ca în REAL)
            pass


@pytest.fixture(params=DIM, ids=lambda d: "%dx%d" % d)
def pg(request, browser, rezumate):
    origine_proba(BAZA)
    w, h = request.param
    ctx = browser.new_context(viewport={"width": w, "height": h})
    ctx.clock.set_fixed_time(MOMENT_REF)
    ctx.add_init_script(sesiune(CONT))
    p = ctx.new_page()
    p.goto(BAZA + "/", wait_until="domcontentloaded")
    yield p
    ctx.close()


def _stare(pg):
    return pg.evaluate("() => {" + TXT + """ const o = [...document.querySelectorAll('.fereastra-overlay:not(.fundal)')]; const t = o.length ? o[o.length - 1] : null;
      return {nivel: o.length, antet: t ? txt(t.querySelector('.fereastra-antet')) : '', titlu: t ? txt(t.querySelector('h2')).replace(/\\s*\\?\\s*$/, '') : ''}; }""")


def _card(pg, titlu):
    """Cardul de pe pagina principală, cu titlul exact; secțiunile pliate se deschid întâi."""
    acasa(pg)
    c = pg.locator("button.cab-card").filter(has=pg.locator(".cab-card-titlu", has_text=re.compile("^%s$" % re.escape(titlu))))
    c.first.wait_for(state="attached", timeout=20000)
    for _ in range(4):
        if c.first.is_visible():
            break
        pg.wait_for_timeout(800)
        for b in pg.locator("button[aria-expanded='false'][aria-controls]").all():
            if b.is_visible():
                b.click()
                pg.wait_for_timeout(200)
    c.first.scroll_into_view_if_needed()
    c.first.click()
    pg.wait_for_timeout(2000)


def _deschide_rand(pg, lista):
    """«Deschide» pe rândul lui F1 din lista cabinetului (`lista` = selectorul tabelului), altfel pe primul rând."""
    randuri = pg.locator(TOP + lista + " tbody tr").filter(has=pg.get_by_role("button", name="Deschide", exact=True))
    assert randuri.count() > 0, "lista %s fără rânduri pe copie" % lista
    f1 = randuri.filter(has_text=F1)
    (f1 if f1.count() else randuri).first.get_by_role("button", name="Deschide", exact=True).click()
    pg.wait_for_timeout(2500)


def _inapoi(pg):
    pg.locator(TOP + ".fereastra-antet .nav-inapoi").first.click()
    pg.wait_for_timeout(1500)
    return _stare(pg)


# ── AC237 / AC239: «←» reface drumul parcurs de om ──────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("card, deschis", [("Hotărâri AGA", r"^Decontări asociați"), ("Consultanță fiscală", r"^Consultanță fiscală$")])
def test_ac237_ac239_inapoi_dupa_intrarea_directa(pg, card, deschis):
    _card(pg, card)
    lista = _stare(pg)
    assert lista["titlu"] == card and lista["nivel"] == 1, lista
    _deschide_rand(pg, "#cc-lista")
    d = _stare(pg)
    assert re.search(deschis, d["titlu"]) and "· CUI" in d["antet"] and d["nivel"] == 1, d
    i = _inapoi(pg)
    assert (i["titlu"], i["antet"]) == (lista["titlu"], lista["antet"]), "prima «←» nu readuce lista cabinetului: %s" % i
    # nicio fereastră nevăzută pe drum: lista deschisă de pe pagina principală n-are nimic în spatele ei, deci n-are «←» (numai «✕», [16.8, 759])
    assert not pg.locator(TOP + ".fereastra-antet .nav-inapoi").first.is_visible(), "lista readusă are încă un pas înapoi (o fereastră nevăzută pe drum)"


def test_ac240_detaliu_firma_cu_firma_deja_in_lucru(pg):
    firma(pg, F1, "#fa-facturi")
    pg.wait_for_timeout(1500)
    _card(pg, "Control fiscal")
    rand = pg.locator(TOP + "#cf-lista tbody tr").filter(has=pg.get_by_role("cell", name=F1, exact=True))
    assert rand.count() == 1, "F1 nu e pe un rând al Controlului fiscal"
    rand.first.get_by_role("button", name="Deschide", exact=True).click()
    pg.wait_for_timeout(3000)
    s = _stare(pg)
    assert re.match(r"^←?\s*%s\s*·\s*CUI\s*\d+\s*›\s*Detaliu firmă" % re.escape(F1), s["antet"]), s
    assert pg.locator(".subbara-firma").inner_text().strip() == F1


# ── AC238 / AC238.a: semnul «?» pe rândul titlului ────────────────────────────────────────────────────────────────────────────────────────
def _semne(pg):
    return pg.evaluate("() => {" + SUS + """ const h = top.querySelector('.fereastra-corp h2'); if (!h) return null;
      const semne = [...h.querySelectorAll('.ajutor-btn')].filter(s => s.getClientRects().length).map(s => { const r = s.getBoundingClientRect();
        return {ajutor: s.getAttribute('data-ajutor'), sus: r.top, jos: r.bottom}; });
      const w = document.createTreeWalker(h, NodeFilter.SHOW_TEXT); let n, l = null;
      while ((n = w.nextNode())) { if (!n.textContent.trim() || n.parentElement.closest('.ajutor-btn')) continue;
        const g = document.createRange(); g.selectNodeContents(n); l = [...g.getClientRects()].filter(r => r.width > 1).pop() || l; }
      return {semne, text: l ? {sus: l.top, jos: l.bottom} : null}; }""")


def _pe_rand(m, ajutor):
    assert m and m["text"], "titlul ferestrei lipsește: %s" % m
    assert [s["ajutor"] for s in m["semne"]] == [ajutor], m
    s, t = m["semne"][0], m["text"]
    assert s["sus"] < t["jos"] and s["jos"] > t["sus"], "semnul nu e pe rândul titlului: %s" % m


def test_ac238a_semne_in_ferestrele_cu_text_de_ajutor(pg):
    _card(pg, "Control fiscal")
    _pe_rand(_semne(pg), "F022")
    _deschide_rand(pg, "#cf-lista")
    _pe_rand(_semne(pg), "F022")          # Detaliu firmă
    _card(pg, "Termene")
    if pg.locator(TOP + "table tbody tr").filter(has=pg.get_by_role("button", name="Deschide", exact=True)).count():
        _deschide_rand(pg, "")
        assert _stare(pg)["titlu"] == "Detaliu termen"
        _pe_rand(_semne(pg), "F081,F093")
    firma(pg, F1, "#fa-verificari")
    pg.wait_for_timeout(2000)
    _pe_rand(_semne(pg), "F101")
    firma(pg, F1, "#fa-fisacont")
    pg.wait_for_timeout(2000)
    _pe_rand(_semne(pg), "F061")


def test_ac238a_fereastra_fara_text_de_ajutor_ramane_fara_semn(pg):
    """F280 are ajutor de la F12. Păstrăm și controlul negativ pe «Alege firma»."""
    import csv
    from pathlib import Path

    with (Path(__file__).resolve().parents[2] / "FUNCTIONALITATI.csv").open(encoding="utf-8-sig", newline="") as f:
        catalog = list(csv.DictReader(f))
    [plan] = [r for r in catalog if r["ID"] == "F280"]
    assert plan["ajutor"].strip() and "Plan de conturi" in plan["Acces UI"]
    firma(pg, F1, "#fa-planconturi")
    semn = pg.locator(TOP + '.fereastra-corp h2 [data-ajutor="F280"]')
    semn.wait_for(state="visible")
    _pe_rand(_semne(pg), "F280")
    with pg.expect_response(lambda r: r.url.endswith("/ajutor/F280") and r.request.method == "GET") as raspuns:
        semn.click()
    assert raspuns.value.ok and raspuns.value.json()["ajutor"].strip() == plan["ajutor"].strip()
    corp = pg.locator(TOP + ".aj-continut")
    corp.wait_for(state="visible")
    assert "Caută contul sintetic după simbol sau după denumire." in corp.inner_text()
    pg.keyboard.press("Escape")
    semn.wait_for(state="visible")

    assert not [r["ID"] for r in catalog if r["Functionalitate"].strip() == "Alege firma" and r["ajutor"].strip()]
    pg.locator(TOP + "button[data-schimba-firma]").click()
    pg.locator(TOP + "[data-alege-firma] tbody tr").first.wait_for(state="visible")
    assert _stare(pg)["titlu"] == "Alege firma"
    m = _semne(pg)
    assert m and m["text"] and m["semne"] == [], m
    assert pg.locator(TOP + ".fereastra-corp h2 [data-ajutor]").count() == 0


# ── AC242 și AC219.1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac242_ajustarea_secundara_cu_refuzul_la_camp(pg):
    firma(pg, F1, "#fa-regfiscal")
    pg.locator(TOP + '[data-selectie="aj"]').click()
    b = pg.locator(TOP + "#aj-adauga")
    b.wait_for(state="visible", timeout=20000)
    assert b.evaluate("b => b.classList.contains('buton-secundar') && !b.classList.contains('buton-primar') && !b.closest('.fereastra-jos')")
    principale = pg.evaluate("() => {" + SUS + TXT + """ return [...top.querySelectorAll('button.buton-primar, button.fj-principal')]
      .filter(b => b.getClientRects().length).map(b => [txt(b), !!b.closest('.fereastra-jos')]); }""")
    assert principale == [["Descarcă PDF", True]], principale
    # F15, AC248. Refuzul precedă clicul și explică toate datele lipsă.
    assert b.is_disabled()
    e = pg.locator(TOP + "#aj-adauga-motiv")
    e.wait_for(state="visible", timeout=5000)
    assert all(x in e.inner_text() for x in ("Rândul D101", "Trimestrul", "Suma"))
    assert "aj-adauga-motiv" in b.get_attribute("aria-describedby").split()


def test_ac219_1_schimba_seria_pe_un_rand_in_caseta_normala(pg):
    firma(pg, F1, "#fa-facturi")
    pg.locator(TOP + "#fac-emite").click()
    b = pg.locator(TOP + "#em-schimba-serie")
    b.wait_for(state="visible", timeout=30000)
    m = b.evaluate("""b => { const g = document.createRange(); g.selectNodeContents(b); const r = b.getBoundingClientRect(), t = g.getBoundingClientRect();
      return {h: Math.round(r.height), iese: t.bottom > r.bottom + 1 || t.right > r.right + 1, taiat: b.scrollHeight > b.clientHeight + 1}; }""")
    assert not m["iese"] and not m["taiat"] and m["h"] >= 28, m
