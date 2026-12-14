"""17.5-K54 · probele E / C ale fluxurilor de cabinet: AC531, AC532, AC533, AC536, AC537, AC538, AC541 (Date firmă), AC542, AC543, AC521 (centrul
acțiunii). Modul în afara plasei (rulare separată pe E și pe C, cu restaurare); datele sunt sintetice, pe firmele de test ale copiei.
Pe E fiecare test trebuie să pice pe aserțiunea poziției lui (reproducerea); pe C trebuie să treacă.
"""
import json
import os
import re
import uuid
from decimal import Decimal
from pathlib import Path

import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, window
from e2e_facturi_17_5_K1 import _de_validat, _deschide, _valideaza, _note
from e2e_banca_17_5_K1 import _f1, _api, _banca, _importa_ecran

SEF = "dovada.71507@sesiuneab.test"
F2 = "F2 Profit Amortizare SRL"
CENTRU = (Path(__file__).resolve().parents[2] / "docs/dovezi/17_5_K54/centru_AC521.js").read_text(encoding="utf-8")


def _captura(nume, date):
    d = os.environ.get("E2E_CAPTURI")
    if d:
        with open(os.path.join(d, nume + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(date, ensure_ascii=False, default=str) + "\n")


def _bon(articole, total, numar="0042"):
    """Un bon sintetic de verificat pe F1 (fără imagine), cu articolele [(denumire, valoare, cont)]. -> (schema, id, comerciant)."""
    _tid, s = _f1()
    com = "BENZINARIE PROBA %s SRL" % uuid.uuid4().hex[:6].upper()
    art = [{"denumire": d, "valoare": float(v), "cont_propus": c} for d, v, c in articole]
    bid = sql('INSERT INTO "%s".bonuri (comerciant, data, total, articole, status, tip, numar_document, nr_imagini) '
              "VALUES (%%s, '2026-11-20', %%s, %%s, 'de_verificat', 'bon', %%s, 0) RETURNING id" % s,
              (com, total, json.dumps(art), numar))[0][0]
    return s, bid, com


def _deschide_bon(pg, com):
    firm(pg, F1, "bonuri")
    w = window(pg)
    w.locator("[data-doc]", has_text=com).first.click()
    expect(w.locator("#d-certifica")).to_be_visible(timeout=20000)
    return w


def _note_totale(s):
    return sql('SELECT count(*) FROM "%s".inregistrari' % s)[0][0]


def test_ac531_ac533_factura_de_mana_carburant_ca_la_xml(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        firm(pg, F1, "facturi")
        w = window(pg)
        w.locator("#fac-primite").click()
        w.locator("#fp-manual").click()
        expect(w.locator("#pm-dest-ajutor")).to_contain_text("deducere 50% – vehicul")          # AC533: ajutorul explică opțiunea
        expect(w.locator("#pm-dest-ajutor")).to_contain_text("art. 298")
        d = w.locator("#pm-l1-descriere")
        d.fill("Benzina fara plumb 95")
        d.dispatch_event("change")
        expect(w.locator("#pm-l1-cont")).to_have_value("6022")                                   # AC531: același cont ca la XML
        expect(w.locator("#pm-l1-motiv")).to_contain_text("combustibil")                         # motivul propunerii, la vedere
        expect(w.locator("#pm-avert-carburant")).to_be_visible()                                 # aceeași avertizare ca la XML
        expect(w.locator("#pm-avert-carburant")).to_contain_text("Deducere 50%")
        expect(w.locator("#pr-cont")).to_have_value("")                                          # AC787: propunerea de pe linie nu completează antetul
        w.locator("#pm-add-linie").click()
        d2 = w.locator("#pm-l2-descriere")
        d2.fill("Servicii contabilitate noiembrie")
        d2.dispatch_event("change")
        pg.wait_for_timeout(800)
        expect(w.locator('.pr-avert-linie[data-linie="1"]')).to_have_count(0)                    # martorul: fără carburant, fără avertizare
        expect(w.locator('.pr-avert-linie[data-linie="0"]')).to_be_visible()
        w.locator("#pm-l1-dest, select.pr-dest").first.select_option("vehicul_50")               # AC533: opțiunea se alege
        expect(w.locator("select.pr-dest").first).to_have_value("vehicul_50")


def test_ac532_ac536_contul_fiecarei_linii_si_o_singura_validare(browser):
    s, pid, numar = _de_validat([("Motorina standard", "400", 21), ("Servicii medicina muncii noiembrie", "200", 21)])
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _deschide(pg, pid)
        expect(w.locator("#pr-cont-l0")).to_have_value("6022")                                   # AC532: contul propriu al fiecărei linii
        expect(w.locator("#pr-cont-l1")).to_have_value("628")
        expect(w.locator("#pr-cont-motiv-l1")).to_contain_text("medicina muncii")
        w.locator("#pr-cont-l1").fill("6588")                                                    # se corectează o singură linie
        expect(w.locator("#pr-cont-l0")).to_have_value("6022")
        avert = w.locator("#pr-avert-carburant")
        expect(avert).to_have_class(re.compile(r"\bcaseta-info\b"))                             # AC536: avizul e informare, nu eroare
        expect(avert).not_to_have_class(re.compile(r"caseta-atentie|ds-rezumat-eroare"))
        _valideaza(pg, w, pid)
        note = _note(s, numar)
        assert ("6022", "401", Decimal("400.00")) in note and ("6588", "401", Decimal("200.00")) in note, note
        expect(w.locator("#pr-valideaza")).to_have_attribute("aria-disabled", "true")            # AC536: a doua validare nu se mai oferă
        cereri = []
        pg.on("request", lambda r: cereri.append(r.url) if "/valideaza" in r.url else None)
        w.locator("#pr-valideaza").click(force=True)
        pg.wait_for_timeout(800)
        assert not cereri, cereri
        tid = _f1()[0]
        st, r = _api(pg, "POST", "/tenants/%d/facturi-primite/%d/valideaza" % (tid, pid), {"cont": "6022"})
        assert st >= 400 or (st == 200 and r.get("stare") == "deja_validata"), (st, r)            # serverul nu validează a doua oară
        assert _note(s, numar) == note                                                           # nicio notă în plus


def test_ac537_ac538_banca_linia_corectata_si_mesajul_importului(browser):
    tid, s = _f1()
    tag = "K54B%s" % uuid.uuid4().hex[:5].upper()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(30000)
        w = _banca(pg)
        _importa_ecran(w, "extras.csv", ("Data;Detalii;Suma\n02.11.2026;%s OP diverse;-300,00\n03.11.2026;Comision administrare cont %s;-15,00\n"
                                          % (tag, tag)).encode("utf-8"))
        pg.wait_for_function("() => (document.querySelector('#bk-mesaj') || {}).innerText && document.querySelector('#bk-mesaj').innerText.includes('importat')")
        msg = " ".join(w.locator("#bk-mesaj").inner_text().split())
        _captura("AC538-mesaj", {"mesaj": msg})
        assert "1 fără potrivire" in msg and "1 operațiune a băncii" in msg, msg                 # AC538: comisionul separat
        assert "din care este" not in msg, msg
        rand = w.locator("tr.tn-rand", has_text="%s OP diverse" % tag)
        lid = sql('SELECT id FROM "%s".extras_linii WHERE descriere LIKE %%s' % s, ("%" + tag + " OP%",))[0][0]
        w.locator("[data-cont='%d']" % lid).click()
        w.locator('#bk-det-%d .bk-cc' % lid).fill("628")
        w.locator("[data-cont-ales='%d']" % lid).click()
        expect(rand).to_contain_text("Contat")
        st, r = _api(pg, "POST", "/tenants/%d/banca/reconciliere/%d/corecteaza" % (tid, lid), {"cont": "6588"})
        assert st == 200, r
        w = _banca(pg)                                                                           # AC537: linia redeschisă
        rand = w.locator("tr.tn-rand", has_text="%s OP diverse" % tag)
        rand.locator(".tn-deschide").click()
        det = w.locator("#bk-det-%d" % lid)
        expect(det.locator(".bk-cc")).to_have_value("6588")
        expect(det).to_contain_text("Nota contată: 6588 = 5121")
        expect(det).not_to_contain_text("Nota propusă")
        expect(rand.locator("[data-cont='%d']" % lid)).to_have_count(0)                          # fără «Contează» / «Alege facturile»
        expect(rand.locator("[data-alege='%d']" % lid)).to_have_count(0)


def test_ac543_suma_articolelor_o_singura_explicatie_si_fara_contare(browser):
    s, bid, com = _bon([("Motorina standard", "100.00", "6022")], "121.00")
    inainte = _note_totale(s)
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _deschide_bon(pg, com)
        cereri = []
        pg.on("request", lambda r: cereri.append(r.url) if "/aproba" in r.url else None)
        # AC778: totalul neînchis oprește certificarea înaintea apăsării.
        certifica = w.locator("#d-certifica")
        expect(certifica).to_have_attribute("aria-disabled", "true")
        expect(certifica).to_have_attribute("title", re.compile("nu se închide cu totalul"))
        expl = w.locator(".caseta-atentie:visible", has_text="nu se închide cu totalul")
        expect(expl).to_have_count(1)                                                            # o singură explicație
        expect(expl).to_contain_text("100,00")
        expect(expl).to_contain_text("121,00")
        expect(expl).to_contain_text("Corectează")                                               # ce poate corecta contabilul
        expect(w.locator("text=!= total")).to_have_count(0)                                       # fără textul tehnic
        assert not cereri, cereri                                                                # contarea rămâne blocată
        assert _note_totale(s) == inainte
        w.locator("#d-val-0").fill("121.00")                                                     # martorul: totalul care se închide pleacă
        expect(certifica).to_be_enabled()
        with pg.expect_response(lambda r: "/aproba" in r.url, timeout=30000) as rr:
            certifica.click()
        assert rr.value.status == 200, rr.value.text()                                           # contarea pleacă și se încheie aici
        assert _note_totale(s) == inainte + 1


def test_ac542_scoate_bonul_din_lista_fara_nota(browser):
    s, bid, com = _bon([("Bon decupat gresit", "0.00", "6022")], "0.00", numar="0043")
    inainte = _note_totale(s)
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _deschide_bon(pg, com)
        w.locator("#d-actiuni summary").click()
        w.locator("#d-actiuni button, #d-actiuni [role=radio]").filter(has_text="Decupaj greșit al pozei").first.click()   # butoanele DS
        w.locator("#d-scoate").click()
        expect(window(pg).locator("#d-certifica")).to_have_count(0)                               # fereastra bonului închisă: lista…
        expect(window(pg).locator("[data-doc]", has_text=com)).to_have_count(0)                  # …fără bonul scos
        assert sql('SELECT status, inregistrare_id FROM "%s".bonuri WHERE id = %%s' % s, (bid,)) == [("scos", None)]
        assert _note_totale(s) == inainte                                                        # nicio notă


@pytest.mark.parametrize("profil", [(603, 590), (1366, 768)])
def test_ac521_centrul_actiunii_dupa_derulare(browser, profil):
    total = "504.18" if profil[0] == 603 else "498.37"                                          # totaluri diferite: fără dublură între cele două probe
    s, bid, com = _bon([("Motorina standard", total, "6022")], total)
    with sesiune_izolata(browser, SEF, *profil) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _deschide_bon(pg, com)
        buton = w.locator("#d-certifica")
        pg.mouse.move(profil[0] // 2, profil[1] // 2)
        for _ in range(40):                                                                      # derularea contabilului până la acțiune
            if buton.evaluate("b => { const d = b.getBoundingClientRect(); return d.bottom < innerHeight - 80; }"):
                break
            pg.mouse.wheel(0, 120)
            pg.wait_for_timeout(60)
        m = buton.evaluate(CENTRU)
        _captura("AC521-%dx%d" % profil, m)
        assert m["in_buton"], m                                                                  # centrul e butonul, nu «▾ detalii»
        cereri = []
        pg.on("request", lambda r: cereri.append(r.url) if "/aproba" in r.url else None)
        pg.mouse.click(*m["centru"])
        pg.wait_for_timeout(1500)
        assert len(cereri) == 1, cereri                                                          # clicul acționează butonul o dată


def test_ac541_date_firma_inchiderea_lunara_se_salveaza_cu_amef_neschimbat(browser):
    s = sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (F2,))[0][0]
    vechi = sql('SELECT activitate_exceptata_amef, activitate_amef, inchidere_lunara_121 FROM "%s".firma_profil WHERE id = 1' % s)[0]
    sql('UPDATE "%s".firma_profil SET activitate_exceptata_amef = true, activitate_amef = NULL WHERE id = 1' % s)   # starea de pe producție
    try:
        with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
            pg.set_default_timeout(30000)
            firm(pg, F2, "datefirma")
            w = window(pg)
            nou = not bool(vechi[2])
            camp = w.locator("#df-inchidere_lunara_121")                                         # Da / Nu (butoanele DS peste lista ascunsă)
            camp.evaluate("(s, v) => { s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", "true" if nou else "false")
            w.locator("#df-salveaza").click()
            pg.wait_for_timeout(2500)
            msg = " ".join(w.locator("#df-msg").inner_text().split())
            _captura("AC541-date-firma", {"mesaj": msg})
            assert "Restul NU" not in msg, msg
            assert sql('SELECT inchidere_lunara_121, activitate_exceptata_amef, activitate_amef FROM "%s".firma_profil WHERE id = 1' % s) == \
                [(nou, True, None)]                                                              # persistă; câmpul AMEF neschimbat
    finally:
        sql('UPDATE "%s".firma_profil SET activitate_exceptata_amef = %%s, activitate_amef = %%s, inchidere_lunara_121 = %%s WHERE id = 1' % s, vechi)
