"""F157. O scenă și un context Chromium separat pentru fiecare nod Pilot."""
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import hashlib
import json
import pytest
from playwright.sync_api import expect

from conftest import BAZA, sesiune
from e2e_fundatie_17_5_F15 import FIELDS as CAMPURI_LISTA
from core.ceas_proba import MOMENT_REF

SNAPSHOT_F156 = "7f44e063e163eb01990e0f873efb799e95006763bdbe76d6cf3e55262c6d655a"
F1 = "F1 Comert Stoc SRL"
F5 = "F5 SRL Salariati SRL"
TOP = ".fereastra-overlay:not(.fundal)"


@pytest.fixture(scope="session")
def bariere_firme_f156(pytestconfig):
    """Rezervă firmele retrase inclusiv pe durata gărzii de teardown a sesiunii."""
    import psycopg2
    from core import firma_rezumat

    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    pytestconfig.add_cleanup(conn.close)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SELECT current_database()")
        assert cur.fetchone() == ("iconta_test",)
        cur.execute("SET lock_timeout = '30s'")

    def asteapta_lucratorul(tid):
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(%s, %s)", (firma_rezumat.CHEIE_BLOCAJ, tid))

    return asteapta_lucratorul


@pytest.fixture
def firma_scenariu_f156(bariere_firme_f156):
    """Numai firma acestei scene; curățenie nativă inclusiv la aserțiune sau pregătire eșuată."""
    from contextlib import closing
    from conftest import firma_noua, sql

    with closing(firma_noua()) as sursa:
        f = next(sursa)
        try:
            yield f
        finally:
            bariere_firme_f156(f["tenant_id"])
    # Verifică și contorul derivat după finalizatorul generatorului nativ.
    assert sql("SELECT EXISTS (SELECT FROM public.tenants WHERE id=%s), "
               "EXISTS (SELECT FROM public.firma_rezumat WHERE tenant_id=%s)",
               (f["tenant_id"], f["tenant_id"])) == [(False, False)]


@pytest.fixture
def firma_e2e(firma_scenariu_f156):
    return firma_scenariu_f156


@pytest.fixture
def firma(patron, firma_scenariu_f156):
    from e2e_bloc_a import pregateste_firma
    pregateste_firma(patron, firma_scenariu_f156)
    return firma_scenariu_f156


@pytest.fixture
def firma_f2(firma):
    from conftest import sql
    try:
        yield firma
    finally:
        sql("DELETE FROM public.ciorne_formular WHERE tenant_id=%s", (firma["tenant_id"],))


def window(pg):
    return pg.locator(TOP)


def home(pg):
    if urlsplit(pg.url).netloc == urlsplit(BAZA).netloc:
        pg.evaluate("sessionStorage.removeItem('iconta_fereastra_deschisa')")
    pg.goto(BAZA + "/", wait_until="domcontentloaded")
    pg.locator("button.cab-card").first.wait_for()


def firm(pg, name, key=None):
    home(pg)
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    window(pg).locator("#opt-existente").click()
    window(pg).locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text(name, exact=True)).click()
    if key:
        target = window(pg).locator("#fa-" + key)
        target.wait_for(state="attached")
        group = target.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
        if group.count() and not group.is_visible():
            window(pg).locator('button[aria-controls="%s"]' % group.get_attribute("id")).click()
        target.click()


def month(pg, prev, nxt, label, wanted):
    for _ in range(18):
        w = window(pg)
        value = w.locator(label).first.inner_text()
        match = re.search(r'(0[1-9]|1[0-2])/(20\d\d)', value)
        assert match, (label, value)
        old = (int(match[2]), int(match[1]))
        if old == wanted:
            return
        w.locator(prev if old > wanted else nxt).click()
        expect(w.locator(label).first).not_to_contain_text(match[0])
    raise AssertionError(("Luna nu a fost găsită", wanted))


def declaration(pg, typ, per, company=F1):
    firm(pg, company, "declaratii")
    w = window(pg)
    w.locator("#dec-tip").wait_for(state="attached")
    row = w.locator(".ds-lista-rand").filter(has_text=re.compile(r'\b'+typ+r'\s*·\s*'+per+r'\b', re.I))
    if not row.first.is_visible() and w.locator("#dec-alte").count() and w.locator("#dec-alte").get_attribute("aria-expanded") != "true":
        w.locator("#dec-alte").click()
    row.first.click()
    w.locator("#dec-continua").click()
    w.locator("#dec-trimite, .dec-eroare, #dec-gol-da, #dec-rect-depusa, #dec-completeaza").first.wait_for(state="attached",timeout=120000)


def help_title(pg, fid):
    w = window(pg)
    btn = w.locator("h2 button[data-ajutor]")
    expect(btn).to_have_count(1)
    assert fid in btn.get_attribute("data-ajutor").split(",")
    btn.press("Enter")
    expect(window(pg).locator(".aj-continut, .aj-sectiune, .ajutor-continut, .aj-linii").first).to_be_visible()
    pg.keyboard.press("Escape")
    expect(w.locator("h2 button[data-ajutor]")).to_be_visible()


def empty(pg, company, card, open_form, selector):
    firm(pg, company, card)
    if open_form:
        window(pg).locator(open_form).click()
    btn = window(pg).locator(selector)
    btn.wait_for(state="visible")
    if card == "raportz":
        # Dovada nativă pe E numără numai defectul observat după încărcarea formularului.
        pg.locator(TOP + " #z-nr").wait_for(state="visible")
        assert not window(pg).locator("#z-nr").input_value().strip(), "Martorul Z nu este gol"
        enabled = btn.is_enabled()
        print("VERDICT a.1 " + ("pica" if enabled else "trece") + " AC322 Raport Z gol")
    expect(btn).to_be_disabled()
    expect(window(pg)).to_contain_text(re.compile(r"Completează:\s*\S"))
    assert btn.get_attribute("data-motiv-inactiv") or btn.get_attribute("aria-describedby") or btn.get_attribute("title")


def formular_complet(pg, company, card, open_form, selector):
    empty(pg, company, card, open_form, selector)
    w = window(pg)
    if card == "raportz":
        w.locator("#z-natura").select_option("marfuri")   # [C483] alegerea e obligatorie
        inputs = {"#z-data":"2026-11-03","#z-nui":"8000000001","#z-nr":"990154",
                  "#z-21":"121","#z-num":"121","#z-bonuri":"1"}
        required = "#z-nr"
    elif card == "stocuri":
        inputs = {"#sn-numar":"990154","#sn-data":"2026-11-03","#sn-furn":"DANTE INTERNATIONAL SA",
                  "#sn-cui":"14399840"}
        required = "#nir-l0-cantitate"
    else:
        from e2e_pilot_luna import _cnp, SAL1
        inputs = {"#sn-nume":"Probă","#sn-prenume":"Pilot","#sn-cnp":_cnp(SAL1["cnp"]),
                  "#sn-data_angajare":"2026-11-01","#sn-salariu_brut":"5000","#sn-judet_casa":"B"}
        required = "#sn-salariu_brut"
    for field, value in inputs.items():
        w.locator(field).fill(value)
    if card == "stocuri":
        w.locator("#sn-factura-sosita").select_option("false")
        w.locator("#nir-l0-articol").select_option("nou")
        w.locator("#nir-l0-denumire").fill("Articol de probă F154")
        w.locator(required).fill("2")
        w.locator("#nir-l0-pret_achizitie").fill("100")
        w.locator("#nir-l0-cota_tva").select_option("21")
    elif card == "salariati":
        for ident, value in (("tip_norma","intreaga"),("declaratie_copii","false"),("functie_baza","true"),
                             ("scutit_contrib_minim","false"),("tip_contract","nedeterminata")):
            w.locator(f".alegere-butoane:has(+ #sn-{ident}) button[data-valoare='{value}']").click()
        w.locator("#sn-cor-cauta").fill("241107")
        w.locator("#sn-cor-rez [data-cod='241107']").click()
    expect(w.locator(selector)).to_be_enabled()
    w.locator(required).fill("")
    expect(w.locator(selector)).to_be_disabled()
    expect(w).to_contain_text(re.compile(r"Completează:\s*\S"))


def z_month(pg):
    firm(pg,F1,"raportz")
    w = window(pg)
    day = w.locator("#z-data").input_value()
    month(pg,"#z-prev","#z-next","#z-perioada",(2026,10))
    expect(w.locator("#z-descarcare")).to_contain_text(re.compile(r"0*50\b"))
    expect(w.locator("#z-descarcare")).to_contain_text("8000000001")
    w.locator("#z-next").click()
    expect(w.locator("#z-perioada")).to_contain_text("11/2026")
    w.locator("#z-prev").click()
    expect(w.locator("#z-perioada")).to_contain_text("10/2026")
    expect(w.locator("#z-data")).to_have_value(day)


def journal(pg):
    firm(pg,F1,"jurnal")
    month(pg,"#j-prev","#j-next","#j-rezumat .pf-intro",(2026,10))
    w=window(pg)
    w.locator("#j-nota-noua").click()
    expect(w.locator("#je-data")).to_have_value("2026-11-03")
    w.locator("#je-data").fill("2026-10-15")
    expect(w.locator("#je-data")).to_have_value("2026-10-15")
    w.locator("#je-data").fill("")
    expect(w.locator(".fj-motiv")).to_contain_text("data")


def martor(case):
    path = Path(os.environ.get("ICONTA_MARTORI_F156", str(Path.home() / "ghid_incoming/martori_17_5_F156.json")))
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "00f2c43496a96cc0056b95ef6efe7f8af0c08127646b0e8dc5b4994d7d6bca98", "Registrul martorilor F156 a fost modificat"
    data = json.loads(raw)
    assert data["snapshot_sha256"] == SNAPSHOT_F156 and data["baza"] == "iconta_test"
    return data[case]


def d394(pg):
    ref = martor("AC325")
    firm(pg,ref["firma"],"control")
    w=window(pg)
    w.locator("select.cf-luna-comparata").select_option(label=ref["perioada"])
    # Destinația aparține aceluiași refuz, nu primului buton din fereastră.
    row=w.locator(".ds-semnal-cutie").filter(has=pg.locator(".ds-semnal-intreg").filter(has_text="lipsește județul").filter(has_text=ref["nume_partener"]))
    expect(row).to_have_count(1)
    row.locator(".ds-semnal-plie").click()
    expect(row.locator(".ds-semnal-intreg")).to_contain_text(ref["nume_partener"])
    btn=row.get_by_role("button",name=re.compile("client|furnizor|partener",re.I))
    expect(btn).to_be_visible()
    btn.click()
    target=w.locator('[aria-label^="Județul:"]:focus')
    expect(target).to_be_visible()
    assert ref["nume_partener"].casefold() in target.get_attribute("aria-label").casefold()


def country(pg):
    firm(pg,F1,"facturi")
    w=window(pg); w.locator("#fac-emite").click()
    w.locator("#em-cui").fill("14399840")
    w.locator("#em-cui").press("Tab")
    w.locator("#em-tara").select_option("DE")
    expect(w).to_contain_text(re.compile(r"14399840[^\n]*RO|RO[^\n]*14399840"))
    firm(pg,F1,"clienti")
    # [17.5-T] actualizat la C311 / DS cap. 2, AC385 (static/js/ecrane/clienti_ecran.js:202–224, câmpurile rândului pliate până la «Modifică»): rândul DANTE cu CUI 14399840,
    # unic, își deschide editorul prin [data-editeaza-rand="cl"]; «Țara» se alege numai vizibilă și activă, fără clic forțat
    row=w.locator("tr[data-partener]").filter(has=pg.get_by_role("cell", name="14399840", exact=True)).filter(has_text="DANTE")
    expect(row).to_have_count(1)
    edit=row.locator('[data-editeaza-rand="cl"]')
    expect(edit).to_have_count(1)
    edit.click()
    tara=row.locator('[aria-label^="Țara"]')
    expect(tara).to_be_visible()
    expect(tara).to_be_enabled()
    tara.select_option("DE")
    expect(row).to_contain_text(re.compile(r"14399840[^\n]*RO|RO[^\n]*14399840"))


def takeover_dates(pg):
    firm(pg,F1,"import")
    w=window(pg)
    # Două câmpuri de proveniență asumate în comanda F154, vizibile în interfață.
    bal=w.locator('[data-sursa-preluare="balanta"]')
    partners=w.locator('[data-sursa-preluare="parteneri"]')
    expect(bal).to_contain_text(re.compile(r'\d{2}\.\d{2}\.2026'))
    expect(partners).to_contain_text(re.compile(r'\d{2}\.\d{2}\.2026'))
    expect(bal).to_contain_text("31.07.2026")
    expect(partners).to_contain_text("31.08.2026")
    day=lambda loc: re.search(r'\d{2}\.\d{2}\.2026',loc.inner_text()).group()
    if day(bal)!=day(partners):
        expect(w).to_contain_text(re.compile("difer|distinct|nu coincid",re.I))
    assert re.search(r'balanț|lun[ai] prelu',bal.inner_text(),re.I)
    assert re.search(r'partener|document',partners.inner_text(),re.I)


def d406(pg):
    ref = martor("AC328")
    declaration(pg,"D406",ref["perioada"],ref["firma"])
    box=window(pg).locator(".dec-avert-grup").filter(has_text=re.compile("fără partener",re.I))
    expect(box).to_have_count(1)
    expect(box).to_contain_text(re.compile(r'\d+ linii.*\d+ note',re.I|re.S))
    header=box.locator(".dec-avert-cap").inner_text()
    nlines,nnotes=map(int,re.search(r'(\d+) linii.*?(\d+) note',header,re.I|re.S).groups())
    ids=box.locator("button[data-nota-id]").evaluate_all("(es)=>es.map(e=>e.dataset.notaId)")
    assert nlines == ref["nr_linii"] and nnotes == len(ref["note_ids"]), (header, ref)
    assert nlines > nnotes > 0 and len(ids) == len(set(ids)) == nnotes, (header, ids)
    assert {int(ident) for ident in ids} == set(ref["note_ids"])
    for ident in ref["note_ids"]:
        box.locator(f'button[data-nota-id="{ident}"]').click()
        marked=window(pg).locator(f'tbody[data-nota-id="{ident}"].val-evidentiat')
        expect(marked).to_be_visible()
        expect(window(pg).locator("#j-rezumat")).to_contain_text(ref["perioada"])
        window(pg).locator(".nav-inapoi").click()
        expect(box).to_be_visible()



def obligations(pg):
    firm(pg,F5,"control")
    w=window(pg); area=w.locator("[data-datorate-reconciliate]")
    expect(area).to_be_visible()
    area.get_by_role("button").first.click()
    rows=w.locator("[data-obligatie-cheie]:visible")
    rows.first.wait_for()
    keys=rows.evaluate_all("(a)=>a.map(e=>e.dataset.obligatieCheie)")
    text=area.inner_text()
    total=int(re.search(r'(\d+)\s+(?:declarații\s+)?datorate',text,re.I).group(1))
    assert len(set(keys))==len(keys)==total and all(keys),(text,keys)


def cash_help(pg):
    firm(pg,F1,"casa")
    window(pg).locator("#c-toggle").click()
    help_title(pg,"F017")


def spv(pg):
    firm(pg,F1)
    w=window(pg)
    target=w.locator('button[data-ecran-destinatie="conectare_spv"]')
    target.first.click()
    title=w.locator(".fereastra-fir").inner_text()
    assert re.fullmatch(r'(?:[^›→]+\s*›\s*)?Conectare SPV',title.strip()),title
    w.locator(".nav-inapoi").click()
    expect(target.first).to_be_visible()


def filter_notes(pg):
    """AC334. Documente de test distincte, trimise în coada reală a cabinetului."""
    from uuid import uuid4
    from core import coada_api, db
    marker = "F156-" + uuid4().hex[:12]
    docs = [marker + "-ALFA", marker + "-BETA"]
    note_ids, coada_ids = [], []
    with db.get_conn("tenant_9049") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(),t.accounting_firm_id,u.id FROM public.tenants t JOIN public.users u "
                        "ON u.accounting_firm_id=t.accounting_firm_id WHERE t.id=105779 AND t.schema_name='tenant_9049' "
                        "AND u.id=71508 AND u.rol='angajat'")
            baza, cabinet, preparator = cur.fetchone()
            assert baza == "iconta_test"
            for doc in docs:
                cur.execute("INSERT INTO inregistrari(data,descriere,document_ref,status,creat_de_id) "
                            "VALUES ('2026-10-15',%s,%s,'ciorna',%s) RETURNING id", (doc, doc, preparator))
                nid = cur.fetchone()[0]
                note_ids.append(nid)
                cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) "
                            "VALUES (%s,'5121','4111',101)", (nid,))
                res = coada_api.retrimite_nota(conn,cabinet,105779,nid,preparator)
                assert res["ok"], res
                coada_ids.append(res["coada_id"])
        conn.commit()
    try:
        home(pg)
        pg.locator("button.cab-card:has([data-cheie='validat'])").click()
        w = window(pg)
        boxes = w.locator(".val-sel:visible")
        toggle = w.locator("#val-sel-toate")
        label = toggle.locator("..")
        action = w.locator("#val-aproba-selectate")
        search = w.locator("#val-cauta")
        search.wait_for()
        search.fill(marker)
        expect(boxes).to_have_count(2)
        expect(label).to_contain_text("(2)")
        assert {int(x) for x in boxes.evaluate_all("(a)=>a.map(b=>b.dataset.nota)")} == set(coada_ids)
        search.fill(docs[1])
        expect(boxes).to_have_count(1)
        expect(boxes).to_have_attribute("data-nota", str(coada_ids[1]))
        expect(label).to_contain_text("(1)")
        toggle.check()
        expect(boxes).to_be_checked()
        expect(action).to_be_enabled()
        expect(action).to_contain_text("(1)")
        toggle.uncheck()
        expect(action).to_be_disabled()
        search.fill(marker + "-ABSENT")
        expect(boxes).to_have_count(0)
        expect(label).to_contain_text("(0)")
        expect(action).to_be_disabled()
        search.fill("")
        for cid in coada_ids:
            expect(w.locator('.val-sel[data-nota="%d"]' % cid)).not_to_be_checked()
        expect(label).to_contain_text("(%s)" % boxes.count())
    finally:
        with db.get_conn("tenant_9049") as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.declaratii_coada WHERE tenant_id=105779 AND id=ANY(%s)",(coada_ids,))
            cur.execute("DELETE FROM inregistrari WHERE id=ANY(%s) AND document_ref=ANY(%s) AND status='ciorna'",
                        (note_ids,docs))
            conn.commit()


def ai(pg):
    firm(pg,F1,"produse")
    w=window(pg)
    row=w.locator(".pr-rand").filter(has_text=re.compile(r'\bAI\b')).first
    toggle=row.locator("details > summary").filter(has_text=re.compile(r"^\s*▾\s*detalii\s*$",re.I))
    expect(toggle).to_have_count(1)
    expect(toggle).to_be_visible()
    panel=toggle.locator("..")
    assert panel.get_attribute("open") is None
    assert "Temeiul cotei:" not in row.inner_text()
    toggle.press("Enter")
    expect(panel).to_contain_text(re.compile(r'Temeiul cotei:\s*\S'))
    assert "Temeiul cotei:" in row.inner_text()
    toggle.press("Enter")
    assert "Temeiul cotei:" not in row.inner_text()


def back_invoice(pg):
    firm(pg,F1,"facturi")
    w=window(pg); w.locator("#fac-istoric").click()
    month(pg,"#fac-prev","#fac-next",".pf-intro:has(#fac-prev)",(2026,10))
    w.locator("#fac-mai-multe").click()
    row=w.locator(".fac-frand-btn").nth(10)
    invoice=row.get_attribute("data-id")
    document = row.get_attribute("data-doc")
    row.click()
    # Întoarcerea se testează din factura încărcată, după ce răspunsul ei a ajuns pe ecran.
    expect(w.locator(".fd-antet h2")).to_contain_text(document)
    w.locator(".nav-inapoi").click()
    expect(w.locator(".pf-intro:has(#fac-prev)")).to_contain_text("10/2026")
    retained=w.locator('.fac-frand-btn[data-id="%s"]'%invoice)
    expect(retained).to_be_focused()
    expect(retained).to_be_in_viewport()


def bara_facturii(pg, width, height):
    pg.set_viewport_size({"width": width, "height": height})
    firm(pg, F1, "facturi")
    w = window(pg)
    w.locator("#fac-istoric").click()
    month(pg, "#fac-prev", "#fac-next", ".pf-intro:has(#fac-prev)", (2026, 10))
    row = w.locator('.fac-frand-btn[data-id="73"]')
    expect(row).to_contain_text(re.compile(r"F1A.*17"))
    row.click()
    expect(w.locator(".fd-antet h2, #fd-antet-scurt h2").filter(has_text=re.compile(r"F1A.*17"))).to_be_visible()
    primary = w.locator(".fereastra-jos #fd-email")
    expect(primary).to_be_visible()
    actions = ["fd-pdf", "fd-storno", "fd-chitanta", "fd-saga", "fd-spv"]
    area = "#fd-bara-actiuni .fd-bara-butoane" if width == 390 else ".fd-antet-sus"
    for key in actions:
        expect(w.locator(f"{area} > #{key}")).to_have_count(1)
    body = w.locator(".fereastra-corp")
    for bottom in (False, True):
        body.evaluate("(e, jos) => { const z = e.querySelector('.zona-derulare') || e; z.scrollTop = jos ? z.scrollHeight : 0; }", bottom)
        pg.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")
        result = body.evaluate("""(e, ids) => {
          const elements = ids.map(id => e.querySelector('#' + id));
          const bounds = e.getBoundingClientRect();
          const visible = elements.map(el => {
            const r = el.getBoundingClientRect(), x = r.left + r.width/2, y = r.top + r.height/2;
            return {id: el.id, in_view: r.width > 0 && r.height > 0 && r.left >= -1 && r.right <= innerWidth+1
              && r.top >= Math.max(0, bounds.top)-1 && r.bottom <= Math.min(innerHeight,bounds.bottom)+1,
              reachable: el.contains(document.elementFromPoint(x,y))};
          });
          return {visible, overflow: e.scrollWidth - e.clientWidth};
        }""", actions + ["fd-email"])
        ok = all(v["in_view"] and v["reachable"] for v in result["visible"]) and result["overflow"] <= 1
        if not ok and width == 390:
            print("VERDICT a.2 pica C164 bara facturii la 390x844", flush=True)
        assert ok, (width, height, "la capăt" if bottom else "la început", result)
    if width == 390:
        print("VERDICT a.2 trece C164 bara facturii la 390x844", flush=True)


def stock(pg):
    firm(pg,F1,"stocuri")
    month(pg,"#s-prev","#s-next","#s-rezumat .pf-intro",(2026,10))
    w=window(pg)
    row=w.locator("#s-situatie-tabel tr").filter(has_text="Marfa A")
    btn=row.get_by_role("button",name=re.compile("Marfa A"))
    btn.press("Enter")
    expect(w).to_contain_text("Fișa: Marfa A")
    expect(w).to_contain_text(re.compile(r"\bbuc\b"))
    w.locator(".nav-inapoi").click()
    expect(btn).to_be_focused()


def nir(pg):
    firm(pg,F1,"stocuri")
    w=window(pg)
    month(pg,"#s-prev","#s-next","#s-rezumat .pf-intro",(2026,10))
    w.locator('[data-card="nir"]').click()
    row=w.locator('.nir-deschide[data-numar="3"]')
    row.first.click()
    for amount in ("55,00","27,50","100,00"):
        expect(w).to_contain_text(amount)
    # Antetul NIR este un <th> vizibil fără atribut scope. Îl identificăm în tabelul
    # de pe ecran inclusiv în browserele care îi expun rolul implicit „cell”.
    header = pg.locator("thead th").filter(has_text=re.compile(r"^Debit$"))
    table = w.get_by_role("table").filter(has=header)
    expect(table.locator("thead th").filter(has_text=re.compile(r"^Debit$"))).to_be_visible()
    rows=table.locator("tbody tr")
    expect(rows).to_have_count(3)
    entries=rows.evaluate_all("(rs)=>rs.map(r=>Array.from(r.cells).slice(1,4).map(c=>c.textContent.trim()))")
    assert sorted(entries)==sorted([["371","408","1.000,00"],["4428.01","408","210,00"],["371","401","100,00"]]), entries
    # Cota documentului istoric nu poate fi dedusă din contul creditor.


def salary(pg):
    firm(pg,F5,"salariati"); w=window(pg)
    month(pg,"#sp-prev","#sp-next",".pf-intro:has(#sp-prev)",(2026,11))
    w.locator(".sp-rand").filter(has_text="Ionescu").locator(".sp-deschide").click()
    for val in ("562","1.250","500","269","2.981"):
        expect(w).to_contain_text(re.compile(r'(?<!\d)'+re.escape(val)+r'(?:,00)?(?!\d)'))


def help_decl(pg,typ,per,company,fid):
    declaration(pg,typ,per,company); help_title(pg,fid)


def help_decl_venituri_vechi(pg, typ, per, company, fid):
    """[17.5-T] actualizat la AC948 (static/js/ecrane/declaratii.js:1031): D100 pe trimestrul început înainte de preluare deschide pasul 2
    al veniturilor lunilor din evidența veche (`#dec-d100-vechi`), nu refuzul; ajutorul ferestrei se citește la fel. `declaration` rămâne."""
    firm(pg, company, "declaratii")
    w = window(pg)
    w.locator("#dec-tip").wait_for(state="attached")
    row = w.locator(".ds-lista-rand").filter(has_text=re.compile(r'\b'+typ+r'\s*·\s*'+per+r'\b', re.I))
    if not row.first.is_visible() and w.locator("#dec-alte").count() and w.locator("#dec-alte").get_attribute("aria-expanded") != "true":
        w.locator("#dec-alte").click()
    row.first.click()
    w.locator("#dec-continua").click()
    w.locator("#dec-trimite, .dec-eroare, #dec-gol-da, #dec-rect-depusa, #dec-completeaza, #dec-d100-vechi").first.wait_for(state="attached",timeout=120000)
    help_title(pg, fid)


def unlock(pg):
    firm(pg,F1,"jurnal")
    w=window(pg)
    for _ in range(15):
        label=w.locator("#j-lock").inner_text()
        if "deblochează" in label.lower():
            w.locator("#j-lock").click(); help_title(pg,"F118"); return
        before=w.locator("#j-rezumat .pf-intro").inner_text()
        w.locator("#j-prev").click()
        expect(w.locator("#j-rezumat .pf-intro")).not_to_have_text(before)
    raise AssertionError("Lipsește martorul unei luni blocate")


def client_help(pg):
    firm(pg,F1,"facturi"); w=window(pg)
    w.locator("#fac-scadentar").click(); w.locator("#sc-clienti").click()
    w.locator(".sc-client-btn").first.click()
    help_title(pg,"F131")


def vat_result(pg):
    firm(pg,F1,"control"); w=window(pg)
    w.locator("select.cf-luna-comparata").select_option(label="10/2026")
    line=w.locator('#cf-incrucisat [data-reconciliere-cont="4423"]')
    expect(line).to_contain_text(re.compile("regulariz",re.I))
    expect(line).to_contain_text("1.341,00")
    expect(line).not_to_contain_text("Diferență neexplicată: 1.341,00")
    declaration(pg,"D300","10/2026")
    expect(w.locator("#dec-fata-balanta")).to_contain_text(re.compile(r'4423.*regulariz',re.I|re.S))


def race(pg):
    firm(pg,F5,"control"); w=window(pg)
    selector=w.locator("select.cf-luna-comparata")
    selector.select_option(label="11/2026")
    area=w.locator("#cf-incrucisat")
    expect(area).to_contain_text("724")
    held=[]
    def intercept(route):
        from urllib.parse import parse_qs
        query=parse_qs(urlsplit(route.request.url).query)
        if query.get("luna")==["9"] and query.get("an")==["2026"]:
            held.append(route)
        else:
            route.continue_()
    pg.route("**/control-fiscal/**",intercept)
    try:
        with pg.expect_request(lambda r:"/control-fiscal/" in r.url and "luna=9" in r.url):
            selector.select_option(label="09/2026")
        if area.is_visible():
            assert "724" not in area.inner_text(), "Cifre din noiembrie după alegerea lunii septembrie"
        selector.wait_for()
        for _ in range(40):
            if held: break
            pg.wait_for_timeout(25)
        assert len(held)==1
        held.pop().continue_()
        expect(area).to_contain_text("646")
        for value in ("2.750","1.100","248"):
            expect(area).to_contain_text(value)
    finally:
        for route in held: route.abort()
        pg.unroute("**/control-fiscal/**",intercept)


SCENE = [
        ("AC322-Z",formular_complet,(F1,"raportz",None,"#z-salveaza")),
        ("AC322-NIR",formular_complet,(F1,"stocuri","#sn-toggle","#sn-salveaza")),
        ("AC322-salariat",formular_complet,(F5,"salariati","#sp-salariat-nou","#sn-salveaza")),
        ("AC323",z_month,()),("AC324",journal,()),("AC325",d394,()),("AC326",country,()),
        ("AC327",takeover_dates,()),("AC328",d406,()),("AC330",obligations,()),
        ("AC331",cash_help,()),("AC332",spv,()),("AC333",race,()),("AC334",filter_notes,()),
        ("AC335",ai,()),("AC336",back_invoice,()),("AC337",stock,()),("AC338",nir,()),("AC339",salary,()),
        ("AC340-D100",help_decl_venituri_vechi,("D100",r"T[1-3]/2026",F1,"F026")),   # [17.5-T] actualizat la AC948 (declaratii.js:1031)
        ("AC340-D112",help_decl,("D112","10/2026",F5,"F028")),
        ("AC340-D300",help_decl,("D300","10/2026",F1,"F031")),
        ("AC340-D394",help_decl,("D394","10/2026",F1,"F034")),
        ("AC340-D406",help_decl,("D406","10/2026",F1,"F035")),
        ("AC340-deblocare",unlock,()),("AC340-client",client_help,()),("F169-F031",vat_result,()),
        ("C164-390x844",bara_facturii,(390,844)), ("C164-1366x768",bara_facturii,(1366,768))]

@pytest.mark.parametrize("scene", list(CAMPURI_LISTA))
@pytest.mark.parametrize("mode", ["populat","eroare"])
def test_ramurile_listei(browser, scene, mode):
    from urllib.parse import parse_qs
    from e2e_fundatie_17_5_F15 import FIELDS, FIRM, TOP, choose
    from conftest import BAZA, Ecran, sesiune, sql
    url = urlsplit(BAZA)
    assert url.hostname in ("localhost","127.0.0.1") and sql("select current_database()")==[("iconta_test",)]
    key,tab,field,value,target,req,empty_reason = FIELDS[scene]
    payload_key = {"obiect":"obiecte","factura":"facturi","trezorerie":"conturi"}[scene]
    entries = [dict(id=i,denumire="Probă "+str(i),document="Factură "+str(i),partener="Test F15",cont=str(5120+i),
                    data="2026-10-12",valoare=150,sold=150,zile=3) for i in [1,2]]
    for w,h in ((1366,768),(603,590)):
        with browser.new_context(viewport={"width":w,"height":h},service_workers="block") as ctx:
            ctx.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
            seen=[]
            def intercept(rt):
                u=urlsplit(rt.request.url)
                if u.netloc!=url.netloc:return rt.abort()
                if u.path=="/tenants/105779/operatiuni-date" and parse_qs(u.query).get("ce")==[req]:
                    seen.append(rt.request.method)
                    return rt.fulfill(status=503,json={"detail":"Indisponibil în probă"}) if mode=="eroare" else rt.fulfill(json={payload_key:entries})
                return rt.continue_()
            ctx.route("**/*",intercept)
            pg=ctx.new_page();pg.set_default_timeout(12000)
            Ecran(pg,scene).firma(FIRM)
            pg.locator(TOP+"#fa-operatiuni").click()
            pg.locator(TOP+f'button[data-grup="{tab}"]').click()
            pg.locator(TOP+f'button[data-op="{key}"]').click()
            choose(pg,field,value)
            sel=pg.locator(TOP+"#op-"+target)
            loc=sel.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
            if mode=="eroare":
                err=loc.get_by_text("Lista nu s-a putut încărca — reîncearcă",exact=True).filter(visible=True)
                err.first.wait_for()
                assert sel.input_value()=="" and empty_reason not in loc.inner_text()
            else:
                pg.wait_for_function("s=>document.querySelector(s)?.querySelectorAll('option[value]:not([value=\"\"])').length===2",arg=TOP+"#op-"+target)
                choose(pg,target,"2")
                assert sel.input_value()=="2" and empty_reason not in loc.inner_text()
            assert seen and set(seen)=={"GET"}


def test_ac316_ac317_rectificativa_d216_sub_plafon_pastreaza_indexul(patron, firma_e2e):
    """Un autoturism sub plafon este refuzat la inițială și admis la rectificativă cu impozit zero."""
    from e2e_lot11_r import _declaratie_pas1
    import base64
    from xml.etree import ElementTree

    pg = patron.pg
    _declaratie_pas1(patron, firma_e2e["nume"], "d216", 2026)
    antet = {"nume": "Societatea de test", "cif": "99868423", "dom": "Strada Probei 1",
             "inume": "Contabil Test", "ifunc": "CONTABIL"}
    for camp, valoare in antet.items():
        pg.locator("#d216-" + camp).fill(valoare)
    pg.locator("#d216-man").fill("2026")
    pg.locator("#d216-mniv").fill("WVWZZZ1JZXW000001")
    pg.locator("#d216-mval").fill("374999")
    pg.locator("#d216-addm").click()
    assert pg.locator(".msg-eroare[data-camp='d216-mval']").is_visible()
    assert pg.locator(".dec-d216-delm").count() == 0

    pg.locator("#d216-rec").check()
    pg.locator("#d216-addm").click()
    assert pg.locator(".dec-d216-delm").count() == 1
    pg.locator("#d216-index").fill("123456789")
    with pg.expect_response(lambda r: r.url.endswith("/declaratii/d216/valideaza")) as rezultat:
        pg.locator("#d216-regen").click()
    raspuns = rezultat.value
    assert raspuns.status == 200, raspuns.text()
    xml = ElementTree.fromstring(base64.b64decode(raspuns.json()["xml_b64"], validate=True))
    assert xml.get("d_rec") == "1"
    assert xml.get("index_corectie") == "123456789"
    assert xml.get("impozit_mobile") == "0"
    assert xml.find("{*}bun_mobil").get("impozit_mobil") == "0"


def test_def_612_606_inventarul_in_fereastra_lui_cu_randul_lipsei_sub_articol(patron, firma):
    """612: „Rândul cu lipsă e înghesuit”; 606: „«neimputabila» fără diacritice”. Pașii: un articol cu denumire lungă în stoc (5 buc,
    date de pornire: ruta „Intrare”) -> Stocuri -> „Mișcări, fișe…” -> „Inventar (stoc faptic)”: fereastra inventarului, tabel -> faptic 3:
    rândul lipsei apare SUB articol, cu încadrarea din trei butoane („lipsă imputabilă”, „lipsă neimputabilă”, „lipsă justificată …”), iar
    denumirea stă pe cel mult două rânduri -> „lipsă neimputabilă”, cota 21 -> „Salvează inventarul”: fereastra se închide, Stocuri arată notele
    diferențelor și „Lipsa neimputabilă …” (cu diacritice).
    MUTAȚIA: rândul lipsei pus pe rândul articolului -> ROȘU."""
    from e2e_lot13_firme2 import AZI, _F, _api, _card, _ok, _tag
    f = firma
    _ok(_api(patron, "POST", "/tenants/%d/firma-profil/date" % f["tenant_id"], {"metoda_stoc": "cantitativ_valoric"}), "metoda de stoc")
    den = "Marfa cu denumire lungă pentru inventarul E2E 612, ambalaj de carton %d" % _tag()
    aid = _ok(_api(patron, "POST", "/tenants/%d/stocuri/intrare" % f["tenant_id"], {"denumire": den, "um": "buc", "data": AZI.isoformat(),
                                                                                "cantitate": 5, "pret_unitar": 10, "document": "NIR E2E 612"}),
              "intrare")["articol_id"]   # date de pornire: articolul în stoc
    patron.firma(f["nume"])
    _card(patron, "stocuri", "#cv-toggle")
    pg = patron.pg
    pg.click("#cv-toggle")
    pg.wait_for_selector("#cv-inv", timeout=20000)
    pg.click("#cv-inv")
    pg.wait_for_selector(_F + "#cvi-tabel", timeout=20000)
    pg.fill(_F + "#cvi-a%d-faptic" % aid, "3")
    pg.wait_for_selector(_F + "#cvi-a%d-lipsa-zona" % aid, state="visible", timeout=5000)
    g = pg.evaluate("""(id) => { const n = document.querySelector('#cvi-a' + id + '-rand .cvi-denumire'), z = document.querySelector('#cvi-a' + id + '-lipsa-zona');
      const lh = parseFloat(getComputedStyle(n).lineHeight) || parseFloat(getComputedStyle(n).fontSize) * 1.3;
      return {randuri: Math.round(n.getBoundingClientRect().height / lh), sub: z.getBoundingClientRect().top >= n.getBoundingClientRect().bottom - 1,
              butoane: [...z.querySelectorAll('.alegere-butoane button')].map((b) => b.textContent.trim())}; }""", aid)
    patron.captura("randul_lipsei")
    assert g["sub"] and g["randuri"] <= 2, g
    assert g["butoane"] == ["lipsă imputabilă", "lipsă neimputabilă", "lipsă justificată (distrusă, pierdută, furată — dovedit)"], g
    pg.click(_F + "#cvi-a%d-lipsa-zona .alegere-butoane button[data-valoare='neimputabila']" % aid)
    # articolul intrat pe ruta „Intrare” n-are cota în nomenclator: contabilul scrie cota cu care s-a dedus TVA-ul (ajustarea 635 = 4427;
    # fără ea, refuzul stă lângă câmp — `stocuri_cv_api`, HG 1/2016 titlul VII pct.78 alin.(6) lit.a)
    pg.fill(_F + "#cvi-a%d-cota" % aid, "21")
    pg.click(_F + "#cvi-salveaza")
    pg.wait_for_function("() => document.body.innerText.includes('Inventarul din')", timeout=30000)
    patron.captura("dupa_inventar")
    t = patron.fereastra()
    assert "Lipsa neimputabilă" in t and "neimputabila" not in t, t[-1500:]


def test_def_c73_1_a_doua_achizitie_necorporala_cu_aceeasi_factura_se_refuza(patron, firma_f2):
    """C73.1. Pașii lui Costin: Operațiuni -> „Achiziție necorporală”, licența cu factura LIC-73 de la 14399840 (1.000 + 210) -> „Generează
    nota”: nota 205 = 404 / 4426 = 404 -> aceeași factură a doua oară (scrisă „LIC 73”): refuzul spune că factura LIC-73 de la DANTE e deja
    înregistrată (data, totalul 1.210,00 lei); nicio a doua notă 205, nicio a doua factură.
    MUTAȚIA: core/facturi_api.py, refuzul din `creeaza_factura` scos -> a doua notă 205 -> ROȘU."""
    from conftest import sql
    from e2e_lot12_fact2 import AZI, _necorporala, _note_205
    pg = _necorporala(patron, firma_f2, "LIC-73")
    pg.wait_for_selector("#op-mesaj .caseta-ok", timeout=30000)
    assert _note_205(firma_f2) == 1
    pg = _necorporala(patron, firma_f2, "LIC 73")
    pg.wait_for_function("() => (document.querySelector('#op-mesaj') || {innerText: ''}).innerText.includes('e deja înregistrată')",
                         timeout=30000)
    patron.captura("a_doua_refuzata")
    t = " ".join(pg.inner_text("#op-mesaj").split())
    assert "Factura LIC-73 de la DANTE INTERNATIONAL SA e deja înregistrată: factura LIC-73 din %s, 1.210,00 lei." % AZI.strftime(
        "%d.%m.%Y") in t, t   # AZI-dat-de-test (data facturii scrisă de test în #op-data)
    # OMFP 2634/2015 pct.58 lit.c: un document, o înregistrare — imobilizarea și TVA-ul de dedus nu se dublează
    assert _note_205(firma_f2) == 1
    assert sql('SELECT count(*) FROM "%s".facturi WHERE directie = \'primita\'' % firma_f2["schema"])[0][0] == 1


@pytest.mark.parametrize("name,run,args", SCENE, ids=[case[0] for case in SCENE])
def test_pilot_17_5_F157(browser, name, run, args):
    origin = urlsplit(BAZA)
    assert origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1"} and origin.port == 8019
    folder = Path(os.environ.get("E2E_CAPTURI") or os.environ.get("E2E_TEMP", "/tmp/e2e_poarta")) / "17_5_F157"
    folder.mkdir(parents=True, exist_ok=True)
    with browser.new_context(viewport={"width":1366,"height":768}, timezone_id="Europe/Bucharest",
                             service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
        pg = ctx.new_page()
        pg.set_default_timeout(12000)
        capture = str(folder / (name + ".png"))
        try:
            run(pg, *args)
        except Exception:
            try:
                pg.screenshot(path=capture, timeout=30000)
            except Exception as error:
                print(f"Captură indisponibilă pentru {name}: {error}", flush=True)
            raise
        pg.screenshot(path=capture, timeout=30000)
