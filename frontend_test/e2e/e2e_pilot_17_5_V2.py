"""Probe V2 pe snapshotul F156. Toate modificările de stare aparțin bazei de test."""
import re
from contextlib import contextmanager
from pathlib import Path
import os
from xml.etree import ElementTree

import pytest
from playwright.sync_api import expect

from conftest import alege_tipul, alege_perioada, sesiune, sql
from core.ceas_proba import MOMENT_REF
from e2e_bloc_a import _api, _ok, pregateste_firma
from e2e_bloc_d import _nota_validata
from e2e_pilot_17_5_F157 import F1, TOP, firm, home, month, window
from e2e_pozitii_validate import _pas2, firma_proaspata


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


def test_ac353_sesizarea_cere_text(pagina):
    with verdict_real("b.15"):
        home(pagina)
        pagina.locator("[data-banda='raport']").click()
        w = window(pagina)
        text, submit = w.locator("#rap-text"), w.locator("#rap-trimite")
        motiv = w.locator("#rap-motiv")
        expect(submit).to_be_disabled()
        expect(motiv).to_be_visible()
        expect(motiv).to_have_text("Completează: Ce ai observat?")
        text.fill("   ")
        expect(submit).to_be_disabled()
        text.fill("Probă locală")
        expect(submit).to_be_enabled()
        expect(motiv).to_be_hidden()
        text.fill("")
        assert submit.is_disabled() and motiv.is_visible()


@pytest.fixture
def pereche_note():
    """Două ciorne ale pregătitorului real 71508. Retragere numai după ID-urile proprii."""
    from uuid import uuid4
    from core import coada_api, db
    marker = "V2-" + uuid4().hex
    ids, note = [], []
    with db.get_conn("tenant_9049") as conn, conn.cursor() as cur:
        cur.execute("SELECT current_database(), t.accounting_firm_id FROM public.tenants t JOIN public.users u "
                    "ON u.accounting_firm_id=t.accounting_firm_id WHERE t.id=105779 AND t.schema_name='tenant_9049' "
                    "AND u.id=71508 AND u.rol='angajat'")
        baza, cabinet = cur.fetchone()
        assert baza == "iconta_test"
        for suffix in ("1", "2"):
            doc = marker + suffix
            cur.execute("INSERT INTO inregistrari(data,descriere,document_ref,status,creat_de_id) "
                        "VALUES ('2026-10-15',%s,%s,'ciorna',71508) RETURNING id", (doc, doc))
            nid, = cur.fetchone()
            cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,'5121','4111',101)", (nid,))
            response = coada_api.retrimite_nota(conn,cabinet,105779,nid,71508)
            assert response["ok"], response
            ids.append(response["coada_id"])
            note.append(nid)
        conn.commit()
    try:
        yield marker, ids
    finally:
        with db.get_conn("tenant_9049") as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.declaratii_coada WHERE tenant_id=105779 AND id=ANY(%s)", (ids,))
            cur.execute("DELETE FROM inregistrari WHERE id=ANY(%s) AND status='ciorna' AND document_ref=ANY(%s)",
                        (note, [marker+"1", marker+"2"]))
            conn.commit()


def test_ac355_motivul_selectiei(pagina, pereche_note):
    with verdict_real("b.16"):
        marker, ids = pereche_note
        home(pagina)
        pagina.locator("button.cab-card:has([data-cheie='validat'])").click()
        w = window(pagina)
        w.locator("#val-cauta").fill(marker)
        box = w.locator('.val-sel[data-nota="%s"]' % ids[0])
        b = w.locator("#val-aproba-selectate")
        motiv = w.locator("#val-selectie-motiv")
        expect(b).to_be_disabled()
        expect(motiv).to_be_visible()
        expect(motiv).to_have_text("Bifează notele pe care le validezi împreună.")
        expect(b).to_have_attribute("aria-describedby", re.compile(r"\bval-selectie-motiv\b"))
        box.check()
        expect(b).to_be_enabled()
        expect(motiv).to_be_hidden()
        box.uncheck()
        assert b.is_disabled() and motiv.is_visible()


def test_ac356_bonul_nu_se_conteaza(pagina):
    with verdict_real("b.17"):
        assert sql("SELECT numar,bon_fiscal_nr,to_char(bon_fiscal_data,'DD.MM.YYYY') FROM tenant_9049.facturi WHERE id=64") == [("F1A13","0002","22.10.2026")]
        firm(pagina, F1, "facturi")
        w = window(pagina)
        w.locator("#fac-istoric").click()
        month(pagina, "#fac-prev", "#fac-next", ".pf-intro:has(#fac-prev)", (2026, 10))
        row = w.locator('.fac-frand-btn[data-id="64"]')
        expect(w.locator(".fac-frand-btn").first).to_be_visible()
        for _ in range(3):  # Cele 28 de facturi F1 din dump încap în trei pagini
            if row.count():
                break
            before = w.locator(".fac-frand-btn").count()
            w.locator("#fac-mai-multe").click()
            expect(w.locator(".fac-frand-btn").nth(before)).to_be_visible()
        expect(row).to_contain_text("13")
        b = w.locator('.fac-cont-bon[data-cid="64"]')
        expect(b).to_be_disabled()
        expect(w.locator("#fac-bon-motiv-64")).to_be_visible()
        expect(w.locator("#fac-bon-motiv-64")).to_have_text("Vânzarea de pe bonul fiscal nr. 0002 din 22.10.2026 este deja înregistrată prin raportul Z. Factura nu se contează a doua oară.")
        assert w.locator('.fac-cont[data-cid="64"]').count() == 0


def test_ac357_expirarea_spv_in_format_numeric(pagina):
    with verdict_real("b.18"):
        # Dumpul nu conține un token. Răspuns local exclusiv pentru ecran, fără chei sau apeluri ANAF.
        home(pagina)
        pagina.route("**/spv/stare", lambda route: route.fulfill(json={"conectat":True,"access_expira":"2027-01-14",
            "emitent_certificat":"Emitent de probă","cuiuri":[],"expira_curand":False}))
        pagina.locator("button.cab-card:has([data-cheie='setari'])").click()
        window(pagina).locator("button.meniu-card", has_text="Conectare SPV").click()
        mesaj = window(pagina).locator("#spv-stare")
        expect(mesaj).to_contain_text("14.01.2027")
        assert "ianuarie" not in mesaj.inner_text()


def test_ac354_f1_refuza_trimestrul_incomplet(pagina):
    with verdict_real("b.19"):
        firm(pagina, F1, "declaratii")
        window(pagina).locator("#dec-tip").wait_for(state="attached", timeout=30000)
        alege_tipul(pagina, "d100", zona=TOP + " ")
        alege_perioada(pagina, 2026, None, 3, zona=TOP + " ")
        window(pagina).locator("#dec-continua").click()
        # [17.5-T] actualizat la AC948 (static/js/ecrane/declaratii.js:1031): trimestrul început înainte de preluare (31.07.2026) nu se mai
        # refuză pe loc; pasul 2 numește luna lipsă și cere veniturile ei, cu documentul evidenței vechi; fără ele D100 rămâne negenerat
        vechi = window(pagina).locator("#dec-d100-vechi")
        expect(vechi).to_contain_text("31.07.2026")
        expect(window(pagina).locator("#d100v-7")).to_have_count(1)
        window(pagina).locator("#d100v-regen").click()
        expect(window(pagina)).to_contain_text("Scrie documentul din care iei veniturile")
        assert window(pagina).locator("#dec-trimite").count() == 0


def test_ac354_f026_trimestru_complet(patron, firma_proaspata):
    with verdict_real("b.20"):
        # Reproduce venitul verificat în F1 pe firma separată, cu întregul T3 în evidență.
        data, suma = sql("SELECT i.data,l.suma FROM tenant_9049.inregistrari i JOIN tenant_9049.inregistrari_linii l "
                         "ON l.inregistrare_id=i.id WHERE i.id=1 AND i.status='validata' AND l.cont_credit='707'")[0]
        assert data.isoformat()=="2026-09-20" and suma==1000
        pregateste_firma(patron, firma_proaspata)
        _ok(_api(patron, "POST", "/tenants/%d/firma-profil/date" % firma_proaspata["tenant_id"],
                 {"luna_preluare": "2026-07"}), "Începutul trimestrului în evidență")
        _nota_validata(firma_proaspata, data.isoformat(), "4111", "707", float(suma), "Venit F026 T3 complet")
        xml = _pas2(patron, firma_proaspata, "d100", 2026, trim=3)
        obligatii = [e for e in ElementTree.fromstring(xml).iter() if e.get("cod_oblig")=="121"]
        assert len(obligatii)==1 and obligatii[0].get("suma_dat")=="10"
        assert "cont 707: 1.000,00 lei" in " ".join(patron.fereastra().split())
