"""17.5-K1 · Import date: b.1 (AC500), b.2 (AC501), b.3 (AC502), b.12 (AC511), b.13 (AC512), b.14 (AC513).

Fișierele de import sunt sintetice, făcute aici (balanță SAGA, situația furnizorilor, asociați, PDF «Vector fiscal» cu text), pe firma F7
(preluare). Modulul rulează în afara plasei, cu restaurare.
"""
import io
import re
import uuid

import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"
F7 = "F7 Preluare Test SRL"


def cui_proba():
    """Un CUI sintetic, nou la fiecare apel, cu cifra de control calculată (cheia 753217532)."""
    baza = str(uuid.uuid4().int % 9000000 + 41000000)
    s = sum(int(c) * int(k) for c, k in zip(baza.rjust(9, "0"), "753217532")) * 10 % 11
    return baza + str(0 if s == 10 else s)


def _balanta(antet_final=("Sold final debitor 31.10.2026", "Sold final creditor 31.10.2026")):
    cap = ["Cont", "Denumire", "Sold initial debitor 01.01.2026", "Sold initial creditor 01.01.2026", "Rulaj debitor", "Rulaj creditor",
           "Total sume debitoare", "Total sume creditoare", *antet_final]
    randuri = [["5121", "Conturi la banci in lei", "100,00", "0,00", "900,00", "500,00", "1000,00", "500,00", "500,00", "0,00"],
               ["1012", "Capital subscris varsat", "0,00", "100,00", "0,00", "0,00", "0,00", "100,00", "0,00", "100,00"],
               ["401", "Furnizori", "0,00", "0,00", "400,00", "800,00", "400,00", "800,00", "0,00", "400,00"]]
    return ("\n".join(";".join(r) for r in [cap, *randuri]) + "\n").encode("utf-8")


def _import(pg, optiune):
    firm(pg, F7, "import")
    w = window(pg)
    w.get_by_role("button", name=re.compile("^" + re.escape(optiune))).first.click()
    return w


def _solduri(pg, continut):
    w = _import(pg, "Solduri inițiale")
    w.locator("input[type=file]").first.set_input_files({"name": "balanta_saga.csv", "mimeType": "text/csv", "buffer": continut})
    expect(w.locator("#mig-data-bal")).to_be_visible(timeout=20000)
    return w


@pytest.mark.parametrize("pas", ["b.1"])
def test_ac500_data_soldurilor_din_antetul_balantei(browser, pas):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _solduri(pg, _balanta())
        expect(w.locator("#mig-data-bal")).to_have_value("2026-10-31")          # «Sold final 31.10.2026» -> 31.10.2026
        expect(w.locator("#mig-data-bal-sursa")).to_contain_text("Sold final debitor 31.10.2026")
        # antete contradictorii: nicio dată propusă, alegerea e a contabilului
        w = _solduri(pg, _balanta(("Sold final debitor 31.10.2026", "Sold final creditor 30.09.2026")))
        expect(w.locator("#mig-data-bal")).to_have_value("")
        expect(w.locator("#mig-data-bal-sursa")).to_contain_text("alege")


def _fetch_form(pg, url, nume, continut, extra=None):
    return pg.evaluate("""([u, n, b, x]) => { const fd = new FormData(); fd.append('fisier', new Blob([new Uint8Array(b)]), n);
                         Object.entries(x || {}).forEach(([k, v]) => fd.append(k, v));
                         return fetch(u, {method: 'POST', headers: {Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: fd})
                           .then(async r => [r.status, await r.json()]); }""", [url, nume, list(continut), extra or {}])


def _fetch_json(pg, url, corp):
    return pg.evaluate("""([u, c]) => fetch(u, {method: 'POST', headers: {'Content-Type': 'application/json', Authorization: 'Bearer ' +
                          sessionStorage.getItem('iconta_token')}, body: JSON.stringify(c)}).then(async r => [r.status, await r.json()])""", [url, corp])


@pytest.mark.parametrize("pas", ["b.2"])
def test_ac501_tva_la_cota_istorica_si_suma_din_coloana_tva_la_incasare(browser, pas):
    tid, s = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F7,))[0]
    tag = "K1SP%s" % uuid.uuid4().hex[:5].upper()
    cui = cui_proba()
    csv = ("Cont;CUI;Denumire;Nr factura;Data factura;Debit;Credit;TVA la incasare\n"
           f"401;{cui};FURNIZOR PROBA SRL;{tag}1;27.06.2025;0,00;119,00;da\n"
           f"401;{cui};FURNIZOR PROBA SRL;{tag}2;31.07.2025;0,00;119,00;da\n"
           f"401;{cui};FURNIZOR PROBA SRL;{tag}3;01.08.2025;0,00;121,00;da\n"
           f"401;{cui};FURNIZOR PROBA SRL;{tag}4;15.09.2025;0,00;2641,00;45,60\n").encode("utf-8")
    sql('UPDATE "%s".firma_profil SET platitor_tva = true WHERE id = 1' % s)       # furnizorii «da»: deducerea amânată (CF art.297 alin.(2))
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        firm(pg, F7)
        st, r = _fetch_form(pg, "/tenants/%d/parteneri/incarca" % tid, "situatie_furnizori.csv", csv)
        assert st == 200, r
        docs = {d["numar"]: d for x in r["randuri"] for d in (x.get("documente") or [])}
        d4 = docs.get("%s4" % tag) or {}
        assert d4.get("tva_la_incasare") is True and float(d4.get("tva_fisier") or 0) == 45.6, (d4, r.get("erori"))   # suma, nu indicatorul
        st, r2 = _fetch_json(pg, "/tenants/%d/parteneri" % tid, {"randuri": r["randuri"], "inlocuieste": True})
        assert st == 200, r2
        tva = dict(sql('SELECT numar, tva FROM "%s".facturi WHERE numar LIKE %%s' % s, (tag + "%",)))
        assert {k: float(v) for k, v in tva.items()} == {"%s1" % tag: 19.0, "%s2" % tag: 19.0, "%s3" % tag: 21.0, "%s4" % tag: 45.6}, tva


@pytest.mark.parametrize("pas", ["b.3"])
def test_ac502_cota_de_capital_si_cota_de_beneficii(browser, pas):
    tid, s = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F7,))[0]
    csv = ("Nume;CNP;Cota capital;Cota beneficii/pierderi\nPopescu Ion;1800101221144;60;70\nIonescu Ana;2850202221135;40;30\n").encode("utf-8")
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _import(pg, "Asociați")
        w.locator("input[type=file]").first.set_input_files({"name": "asociati.csv", "mimeType": "text/csv", "buffer": csv})
        expect(w.locator("th", has_text="Cotă beneficii/pierderi %")).to_have_count(1)   # coloana separată în previzualizare
        expect(w.locator("[data-prev-import]").first).to_contain_text("2 rânduri intră")
        st, r = _fetch_form(pg, "/tenants/%d/asociati-import/incarca" % tid, "asociati.csv", csv)
        assert st == 200 and [(x["cota"], x["cota_beneficii"]) for x in r["randuri"]] == [(60.0, 70.0), (40.0, 30.0)], r
        st, r2 = _fetch_json(pg, "/tenants/%d/asociati-import" % tid, {"randuri": r["randuri"], "inlocuieste": True})
        assert st == 200, r2
        rez = sql('SELECT cnp, cota, cota_beneficii FROM "%s".asociati ORDER BY cnp' % s)
        assert [(cnp, float(a), float(b)) for cnp, a, b in rez] == [("1800101221144", 60.0, 70.0), ("2850202221135", 40.0, 30.0)]
        brut = 1000                                                                     # împărțirea dividendului pe cota de beneficii
        assert [round(brut * float(b) / 100) for _c, _a, b in rez] == [700, 300]
        firm(pg, F7, "datefirma")
        w = window(pg)
        w.get_by_role("tab", name="Asociați").click()
        expect(w.locator('[id$="-cota_beneficii"]').first).to_have_value("70")


def _vector_pdf():
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    y = 800
    for ln in ["VECTOR FISCAL - document de proba", "Taxa pe valoarea adaugata   lunar   01.04.2024   01.04.2026",
               "Taxa pe valoarea adaugata   trimestrial   12.11.2026", "412 Contributia de asigurari sociale   lunar   23.11.2026",
               "432 Contributia asiguratorie pentru munca   lunar   23.11.2026", "480 Contributia de asigurari sociale de sanatate   lunar   23.11.2026",
               "602 Impozit pe veniturile din salarii   lunar   23.11.2026"]:
        c.drawString(40, y, ln)
        y -= 20
    c.save()
    return b.getvalue()


@pytest.mark.parametrize("pas", ["b.12"])
def test_ac511_vectorul_fiscal_pe_perioade_si_d112(browser, pas):
    s = sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (F7,))[0][0]
    sql('DELETE FROM "%s".vector_fiscal_perioade' % s)                            # istoricul pornește gol (precondiția probei)
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _import(pg, "Vector fiscal")
        sectiune = w.locator("#vf-perioade")
        expect(sectiune).to_be_visible()
        w.locator("#vf-per-fisier").set_input_files({"name": "vector_fiscal.pdf", "mimeType": "application/pdf", "buffer": _vector_pdf()})
        prev = w.locator("#vf-per-previzualizare")
        expect(prev.locator(".vf-per-rand[data-i]")).to_have_count(6)
        expect(prev.locator('.vf-per-rand[data-i="1"] .vf-p-de')).to_have_value("2026-11-12")
        w.locator("#vf-per-confirma").click()
        expect(w.locator("#vf-per-mesaj")).to_contain_text("6 perioade adăugate")
        expect(w.locator("#vf-d112")).to_contain_text("lunar, din 23.11.2026")
        # reimportul nu dublează; suprapunerea se refuză
        w.locator("#vf-per-fisier").set_input_files({"name": "vector_fiscal.pdf", "mimeType": "application/pdf", "buffer": _vector_pdf()})
        w.locator("#vf-per-confirma").click()
        expect(w.locator("#vf-per-mesaj")).to_contain_text("erau deja în istoric")
        w.locator("#vf-per-adauga").click()
        rand = w.locator("#vf-per-previzualizare .vf-per-rand[data-i]").last
        rand.locator(".vf-p-per").select_option("lunar")
        rand.locator(".vf-p-de").fill("2025-01-01")
        rand.locator(".vf-p-pana").fill("2025-06-30")
        w.locator("#vf-per-confirma").click()
        expect(w.locator("#vf-per-mesaj")).to_contain_text("se suprapune")
        assert sql('SELECT count(*) FROM "%s".vector_fiscal_perioade' % s) == [(6,)]


@pytest.mark.parametrize("pas", ["b.13"])
def test_ac512_escape_si_x_inchid_numai_fereastra_activa(browser, pas):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        w = _solduri(pg, _balanta())
        stiva = pg.locator(".fereastra-overlay").count()
        pg.keyboard.press("Escape")                                              # previzualizare nesalvată: întâi confirmarea
        caseta = pg.locator("#caseta-atentie-activa")
        expect(caseta).to_be_visible()
        caseta.locator("#ca-nu").click()                                          # anularea închiderii
        expect(w.locator("#mig-data-bal")).to_be_visible()
        pg.keyboard.press("Escape")
        caseta.locator("#ca-ok").click()
        expect(w.locator("#mig-data-bal")).to_have_count(0)                       # fereastra importului s-a închis…
        expect(window(pg).locator(".fir-acum")).to_have_text("Firme existente")   # …numai ea: fereastra de dedesubt rămâne
        assert pg.locator(".fereastra-overlay").count() == stiva
        expect(pg.locator(":focus")).to_contain_text(F7)                          # focusul revine la declanșator (rândul firmei)
        # X: aceeași închidere, într-o probă separată
        w = _solduri(pg, _balanta())
        w.locator(".fereastra-antet .nav-x").click()
        caseta.locator("#ca-ok").click()
        expect(window(pg).locator(".fir-acum")).to_have_text("Firme existente")
        expect(pg.locator(":focus")).to_contain_text(F7)
        assert pg.locator(".fereastra-overlay").count() == stiva


@pytest.mark.parametrize("pas", ["b.14"])
def test_ac513_migrare_cabinet_asteapta_stabilizarea_listei(browser, pas):
    import time
    from e2e_pilot_17_5_F157 import home
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)

        def incet(route):
            time.sleep(2.5)
            route.continue_()

        def cade(route):
            route.fulfill(status=500, content_type="application/json", body='{"detail": "probă: serverul nu răspunde"}')

        def deschide():
            home(pg)
            pg.locator("button.cab-card:has([data-cheie='firme'])").click()
            w = window(pg)
            w.get_by_text("Migrare cabinet", exact=False).first.click()
            return w

        pg.route("**/migrare/status", incet)                                     # încărcare întârziată controlat
        w = deschide()
        incarcare = w.locator(".mig-incarcare[aria-busy='true'][role='status']")
        expect(incarcare).to_be_visible()                                         # încărcarea se vede
        expect(incarcare).to_have_count(0, timeout=30000)
        expect(w.locator("[aria-busy='true']")).to_have_count(0)                  # lista stabilizată: activă
        pg.unroute("**/migrare/status")
        pg.route("**/migrare/status", cade)                                       # eroarea, apoi reîncercarea
        w = deschide()
        expect(w.locator("#mig-eroare-incarcare")).to_contain_text("nu s-a putut încărca")
        pg.unroute("**/migrare/status")
        w.locator("#mig-reincearca").click()
        expect(w.locator("#mig-eroare-incarcare")).to_have_count(0)
        expect(w.locator(".mig-incarcare")).to_have_count(0, timeout=30000)
