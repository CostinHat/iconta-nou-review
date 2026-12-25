"""Parcurgerea anexei F158 pe copia restaurată. Fiecare scenă are propriul context Chromium."""
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytest
from playwright.sync_api import expect

from conftest import sesiune, sql
from core.ceas_proba import MOMENT_REF
from core.pdf_util import bani
from e2e_pilot_17_5_F157 import F1, F5, declaration, firm, home, month, window

CABINET = "FISCALOS ICONTA S.R.L."
F2 = "F2 Profit Amortizare SRL"
F6 = "F6 Migrare Test SRL"
F7 = "F7 Preluare Test SRL"


@contextmanager
def verdict_real(identitate):
    """Un marcaj nativ pentru rezultatul aserțiunilor scenei; erorile de infrastructură se propagă."""
    try:
        yield
    except AssertionError:
        print(f"\nVERDICT {identitate} pica", flush=True)
        raise
    print(f"\nVERDICT {identitate} trece", flush=True)


@pytest.fixture
def pagina(browser, request):
    with browser.new_context(viewport={"width": 1366, "height": 768}, timezone_id="Europe/Bucharest", service_workers="block") as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
        pg = ctx.new_page()
        pg.set_default_timeout(12000)
        yield pg
        director = os.environ.get("ICONTA_CAPTURI_PILOT_V")
        if director and not pg.is_closed():
            dest = Path(director)
            dest.mkdir(exist_ok=True, parents=True)
            pg.screenshot(path=str(dest / (request.node.name + ".png")))
            (dest / (request.node.name + ".txt")).write_text(pg.locator("body").inner_text(), encoding="utf-8")


@pytest.fixture
def coada_octombrie():
    """Unicul rând pregătit local. Documentele și notele sunt cele reale ale F1 din dump."""
    assert sql("SELECT current_database()") == [("iconta_test",)]
    from core import coada_api
    from conftest import _db
    with _db().get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, accounting_firm_id, schema_name FROM public.tenants WHERE nume=%s", (F1,))
        tid, cabinet, schema = cur.fetchone()
        # Situația unei declarații generate înainte de înregistrările din octombrie.
        veche = coada_api.amprenta_surse(cur, schema, "2026-10-01", "2026-10-01")
        acum = coada_api.amprenta_surse(cur, schema, "2026-10-01", "2026-11-01")
        assert veche != acum
        date = {"_an": 2026, "_luna": 10, "_surse": {"de_la": "2026-10-01", "pana_la": "2026-11-01", "amprenta": veche}}
        cur.execute("""INSERT INTO public.declaratii_coada (cabinet_id, tenant_id, tip, perioada, stare, payload)
                       VALUES (%s,%s,'d300','2026-11-25','la_senior',%s::jsonb) RETURNING id""", (cabinet, tid, json.dumps(date)))
        cid = cur.fetchone()[0]
        conn.commit()
    try:
        yield cid
    finally:
        sql("DELETE FROM public.declaratii_coada WHERE id=%s AND tenant_id=%s", (cid, tid))


def test_ac341_note_pliate(pagina, coada_octombrie):
    with verdict_real("b.1"):
        home(pagina)
        asteptate = sql("""SELECT i.id, tenant_9049.eticheta_nota(i.id),
                                   COALESCE(i.document_ref, i.descriere),
                                   COALESCE((SELECT sum(l.suma) FROM tenant_9049.inregistrari_linii l
                                             WHERE l.inregistrare_id=i.id), 0)
                            FROM tenant_9049.inregistrari i
                            WHERE status <> 'validata' AND data >= DATE '2026-10-01'
                              AND data < DATE '2026-11-01' ORDER BY data, id""")
        assert len(asteptate) > 1, "Scena cere note distincte în octombrie la F1"
        with pagina.expect_response(lambda r: r.url.endswith("/coada") and r.request.method == "GET") as raspuns:
            pagina.locator("button.cab-card:has([data-cheie='validat'])").click()
        declaratie = next(d for d in raspuns.value.json()["coada"] if d["id"] == coada_octombrie)
        assert [n["nota_id"] for n in declaratie["surse_note"]] == [r[0] for r in asteptate]
        w = window(pagina)
        card = w.locator(f'.val-card[data-coada-ids="{coada_octombrie}"]')
        expect(card).to_be_visible()
        links = card.get_by_role("button", name=re.compile("Deschide nota"), include_hidden=True)
        expect(card.locator("summary")).to_have_text(f"Note în ciornă ({len(asteptate)})")
        assert links.count() == 0
        assert card.get_by_role("button", name=re.compile("Deschide nota")).count() == 0
        assert w.inner_text().casefold().count("documentele perioadei s-au schimbat după generare") == 1
        card.locator("details summary").click()
        expect(links.first).to_be_visible()
        etichete = [f"Deschide nota {nume} — {document or 'fără document'}, {bani(suma)} lei"
                    for _, nume, document, suma in asteptate]
        expect(links).to_have_text(etichete)
        assert card.get_by_role("button", name=re.compile("Deschide nota")).count() == len(asteptate)
        card.locator("details summary").click()
        expect(links).to_have_count(0)


def test_ac342_nota_z(pagina):
    with verdict_real("b.2"):
        for cheie, tabel in (("casa", "#c-tabel"), ("jurnal", "#jn-tabel")):
            firm(pagina, F1, cheie)
            rand = window(pagina).locator(tabel + " tr").filter(has_text="nr 0050").first
            expect(rand).to_contain_text("0050 din 22.10.2026")
            assert "Raport Z 2026-10-22" not in rand.inner_text()


def test_ac344_stoc_validat(pagina):
    with verdict_real("b.3"):
        firm(pagina, F1, "stocuri")
        rand = window(pagina).locator("#s-situatie-tabel tr").filter(has_text="Marfa A")
        expect(rand).to_contain_text("122")
        firm(pagina, F1, "facturi")
        window(pagina).locator("#fac-emite").click()
        opt = window(pagina).locator(".em-l-articol option").filter(has_text="Marfa A").first
        expect(opt).to_contain_text("stoc validat 122 buc")
        assert re.search(r"cu ciornele\s+[\d,.]+ buc", opt.inner_text())
        eticheta = opt.inner_text()
        firm(pagina, F1, "raportz")
        month(pagina, "#z-prev", "#z-next", "#z-perioada", (2026, 10))
        z = window(pagina).locator("select[id^=zd-art-] option").filter(has_text="Marfa A").first
        expect(z).to_have_text(eticheta)


@pytest.fixture
def extras_importat_tarziu():
    """Reimport târziu al unei linii istorice. Se restabilește doar momentul inițial al acelei linii."""
    assert sql("SELECT current_database()") == [("iconta_test",)]
    obiect = sql("""SELECT id, creat_la FROM tenant_9049.extras_linii
                    WHERE data='2026-09-20' AND status <> 'ignorat' ORDER BY id LIMIT 1""")
    assert len(obiect) == 1
    linie, anterior = obiect[0]
    sql("UPDATE tenant_9049.extras_linii SET creat_la=(SELECT max(creat_la) + interval '1 minute' FROM tenant_9049.extras_linii) WHERE id=%s", (linie,))
    try:
        yield
    finally:
        sql("UPDATE tenant_9049.extras_linii SET creat_la=%s WHERE id=%s", (anterior, linie))


def test_ac345_ordine_banca(pagina, extras_importat_tarziu):
    with verdict_real("b.4"):
        firm(pagina, F1, "banca")
        w = window(pagina)
        expect(w.locator("#bk-lucru tr").filter(has_text="20.09.2026").first).to_be_visible()
        for tabel, minim in (("#bk-tabel", 5), ("#bk-dp-tabel", 2)):
            rows = w.locator(tabel + " > tbody > tr.tn-rand:visible")
            date = [datetime.strptime(m[0], "%d.%m.%Y").date() for r in rows.all_inner_texts() if (m := re.match(r"\d{2}\.\d{2}\.\d{4}", r.strip()))]
            assert len(set(date)) >= minim and date == sorted(date, reverse=True), (tabel, date)


@pytest.mark.parametrize("tip", ["D300", "D394"], ids=["AC346", "AC347"])
def test_declaratii(pagina, tip):
    with verdict_real("b.5" if tip == "D300" else "b.6"):
        declaration(pagina, tip, "10/2026")
        w = window(pagina)
        bloc = w.locator("#dec-blocaj")
        expect(bloc).to_contain_text("rapoartelor Z")
        assert w.inner_text().count("Declarația nu se depune până la validarea rapoartelor Z") == 1
        expect(w.locator("#dec-trimite")).to_be_disabled()
        if tip == "D300":
            buton = w.get_by_role("button", name="Adaugă rând manual", exact=True)
            expect(buton).to_be_visible()
            assert w.locator("#d300-rand, #dec-d300-manual details").count() == 0
            assert w.locator("#dec-rezultat").evaluate("(el) => !!(el.compareDocumentPosition(el.closest('.fereastra').querySelector('#d300-deschide')) & Node.DOCUMENT_POSITION_FOLLOWING)")
            buton.click()
            editor = window(pagina)
            expect(editor.locator("h2")).to_contain_text("Rânduri manuale D300")
            expect(editor.locator("#d300-rand")).to_be_visible()
            assert editor.locator("#dec-rezultat").count() == 0
            editor.locator(".nav-inapoi").click()
            expect(window(pagina).locator("#dec-blocaj")).to_contain_text("rapoartelor Z")
        else:
            assert "Avertismentele nu opresc depunerea" not in w.inner_text()
            assert "decont" not in bloc.inner_text().lower()
            assert "din declarație" in bloc.inner_text().lower()


def din_cautare(pg):
    firm(pg, CABINET)
    pg.keyboard.press("Control+k")
    camp = pg.locator("#cautare-fereastra")
    expect(camp).to_be_focused()
    camp.fill("Control fiscal")
    pg.get_by_role("option").filter(has_text="Control fiscal pe toate firmele").click()
    expect(window(pg).locator("#cf-lista")).to_be_visible()


def detaliu(pg, nume):
    window(pg).locator("#cf-lista tr").filter(has_text=nume).get_by_role("button", name="Deschide").click()
    expect(window(pg).locator("h2").first).to_contain_text("Detaliu firmă")


@pytest.mark.parametrize("nume", [F2, F5], ids=["F022", "F162"])
def test_ac348_semnale(pagina, nume):
    with verdict_real("b.7" if nume == F2 else "b.8"):
        din_cautare(pagina)
        detaliu(pagina, nume)
        semnale = window(pagina).locator(".ds-semnal-text")
        expect(semnale.first).to_be_attached()
        filtre = ("Verificat: bunurile declarate în D390",) if nume == F2 else ("Cont de trezorerie 5121", "Verificat (partidă dublă")
        # [17.5-T] stabilizat: AC754 (C343), istoricul auditului sosește după primul semnal, așteaptă acum câte un rând .ds-semnal-text pentru fiecare prefix din filtre
        for prefix in filtre:
            expect(semnale.filter(has_text=re.compile("^" + re.escape(prefix))).first).to_be_attached()
        texte = semnale.all_text_contents()
        assert any("Verificat" in t or "trezorerie" in t.lower() for t in texte), texte
        assert not [t for t in texte if t.rstrip().endswith("…")]
        for prefix in filtre:
            randuri = semnale.filter(has_text=re.compile("^" + re.escape(prefix)))
            assert randuri.count() > 0, prefix
            for rand in randuri.all():
                assert rand.evaluate("el => el.getBoundingClientRect().height <= 2 * parseFloat(getComputedStyle(el).lineHeight) + 0.5"), rand.inner_text()
        if nume == F2:
            cutie = semnale.filter(has_text=filtre[0]).locator("xpath=ancestor::div[contains(@class,'ds-semnal-cutie')][1]")
            cutie.locator(".ds-semnal-plie").click()
            expect(cutie.locator(".ds-semnal-detalii")).to_contain_text("11/2026")
            expect(cutie.locator(".ds-semnal-detalii")).to_contain_text("D300 depus")
        else:
            limita = window(pagina).locator(".ds-semnal-text:visible").filter(has_text=re.compile(r"^Verificat \(partidă dublă")).first
            expect(limita).to_have_text("Verificat (partidă dublă): coerența pachetului preluat.")
            cutie = limita.locator("xpath=ancestor::div[contains(@class,'ds-semnal-cutie')][1]")
            detalii = cutie.locator(".ds-semnal-detalii")
            expect(detalii).to_be_hidden()
            cutie.get_by_role("button", name=re.compile("detalii")).click()
            expect(detalii).to_be_visible()
            expect(detalii).to_have_text(limita.get_attribute("title"))
            expect(detalii).to_contain_text("Auditul verifică coerența internă")



def test_ac349_copii_si_iesire(pagina):
    with verdict_real("b.9"):
        firm(pagina, F5, "salariati")
        w = window(pagina)
        w.locator("#sp-salariat-nou").click()
        copii = w.locator("#sn-copii_scolarizati")
        et = w.locator("#sn-declaratie_copii").locator("xpath=ancestor::div[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]").locator(".camp-eticheta")
        copii.fill("0")
        assert "*" not in et.inner_text()
        expect(w.get_by_role("button", name=re.compile("Gata, înapoi"))).to_have_count(0)
        copii.fill("1")
        expect(et).to_contain_text("*")
        assert "*" in et.inner_text()
        copii.fill("0")
        assert "*" not in et.inner_text()


def test_ac350_ajutor_portofoliu(pagina):
    with verdict_real("b.10"):
        home(pagina)
        pagina.locator("button.cab-card:has([data-cheie='firme'])").click()
        w = window(pagina)
        w.locator("#opt-existente").click()
        expect(w.locator("h2 [data-ajutor]")).to_have_count(1)
        for nume in (F1, CABINET):
            firm(pagina, nume)
            expect(w.locator("h2 [data-ajutor]")).to_have_count(1)
            panel = w.locator(".firme-scoatere")
            panel.locator("summary").click()
            assert panel.inner_text().count("Două acte diferite") == 1


@pytest.mark.parametrize("nume", [F6, F7], ids=["F6", "F7"])
def test_ac351_antet_entitate(pagina, nume):
    with verdict_real("b.11" if nume == F6 else "b.12"):
        din_cautare(pagina)
        antet = window(pagina).locator(".fereastra-fir")
        assert "FISCALOS" not in antet.inner_text()
        detaliu(pagina, nume)
        expect(antet).to_contain_text(nume)
        assert "FISCALOS" not in antet.inner_text()


def test_ac352_pozitie(pagina):
    with verdict_real("b.13"):
        def masura():
            return window(pagina).locator(".fereastra").evaluate("""el => {
                el.style.animationName = "none";
                void el.offsetWidth;
                el.style.animationName = "";
                const animatii = el.getAnimations().filter(a => a.effect);
                const pozitii = [el.getBoundingClientRect().top];
                for (const a of animatii) {
                    a.pause(); a.currentTime = 0; pozitii.push(el.getBoundingClientRect().top);
                    a.finish();
                }
                pozitii.push(el.getBoundingClientRect().top);
                return pozitii;
            }""")
        din_cautare(pagina)
        cautare = masura()
        home(pagina)
        pagina.locator("button.cab-card:has([data-cheie='control'])").click()
        expect(window(pagina).locator("#cf-lista")).to_be_visible()
        clic = masura()
        # [17.5-T] actualizat la [17.5-Z5, AC932] (static/stil.css:4100, static/js/navigator.js:256): peste fereastra de lucru numele firmei în lucru își
        # păstrează bara, iar stratul ferestrei rezervă locul antetului măsurat (padding-top = max(8px, --margine-firma-in-lucru)); fereastra începe la marginea
        # rezervată, nu la 16 px ca pe bază. AC352 rămâne: aceeași poziție din căutare și din clic, la toate cadrele animației
        rezervat = window(pagina).evaluate("ov => Math.round(ov.getBoundingClientRect().top + parseFloat(getComputedStyle(ov).paddingTop))")
        assert set(cautare + clic) == {rezervat}, (cautare, clic, rezervat)


def test_f022_d205_inainte_de_infiintare(pagina):
    with verdict_real("b.14"):
        din_cautare(pagina)
        detaliu(pagina, F2)
        w = window(pagina)
        expect(w.locator(".ds-semnal-text").first).to_be_attached()
        assert not re.search(r"D205.{0,100}note validate pe 2025", w.text_content(), re.I)
