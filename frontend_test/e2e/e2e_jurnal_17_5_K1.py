"""17.5-K1 · Registru jurnal: b.29 (AC528, «Validează toate ciornele filtrate») și b.31 (AC530, «Închidere lunară 6xx/7xx pe 121»).

Fiecare probă ajunge pe E și pe C în același punct funcțional (ecranul, firma, luna, rândurile martor) și judecă prin aserțiunea de
comportament; datele martor se scriu aici, pe firmele sintetice, cu o etichetă unică a rulării. Modulul rulează în afara plasei, cu restaurare.
"""
import datetime
import uuid
from decimal import Decimal

import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"
F7 = "F7 Preluare Test SRL"
PARTENER = ("RO18547290", "PARTENER PROBA SRL")


def _schema(nume):
    return sql("SELECT schema_name FROM public.tenants WHERE nume = %s", (nume,))[0][0]


def _uid(email):
    return sql("SELECT id FROM public.users WHERE email = %s", (email,))[0][0]


def _nota(schema, zi, descriere, linii, autor=None, status="ciorna", document="NC K1"):
    nid = sql('INSERT INTO "%s".inregistrari (data, descriere, sursa, status, creat_de_id, document_ref) VALUES (%%s, %%s, \'manual\', '
              '\'ciorna\', %%s, %%s) RETURNING id' % schema, (zi, descriere, autor, document))[0][0]
    for d, c, s in linii:
        sql('INSERT INTO "%s".inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume) '
            'VALUES (%%s, %%s, %%s, %%s, %%s, %%s)' % schema, (nid, d, c, Decimal(s), *PARTENER))
    if status == "validata":
        sql('UPDATE "%s".inregistrari SET status = \'validata\' WHERE id = %%s' % schema, (nid,))
    return nid


def _la_luna(w, an, luna):
    """Din luna afișată în Registru jurnal până la (an, luna), cu «← luna» / «luna →», așteptând antetul lunii noi."""
    tinta = "Luna %02d/%d" % (luna, an)
    for _ in range(24):
        intro = w.locator(".pf-intro").first
        expect(intro).to_contain_text("Luna ")
        t = intro.inner_text()
        if tinta in t:
            return
        l, a = [int(x) for x in t.split("Luna ")[1].split()[0].split("/")]
        w.locator("#j-prev" if (a, l) > (an, luna) else "#j-next").click()
        expect(w.locator(".pf-intro").first).not_to_contain_text("Luna %02d/%d" % (l, a))
    raise AssertionError("Registrul jurnal nu ajunge la %s" % tinta)


def _sold(schema, cont, zi):
    r = sql('SELECT COALESCE(SUM(CASE WHEN l.cont_debit = %%s THEN l.suma ELSE 0 END) - SUM(CASE WHEN l.cont_credit = %%s THEN l.suma ELSE 0 END), 0) '
            'FROM "%s".inregistrari_linii l JOIN "%s".inregistrari i ON i.id = l.inregistrare_id WHERE i.status = \'validata\' AND i.data <= %%s'
            % (schema, schema), (cont, cont, zi))
    return Decimal(r[0][0] or 0)


@pytest.mark.parametrize("pas", ["b.29"])
def test_ac528_valideaza_toate_ciornele_filtrate(browser, pas):
    s, eu = _schema(F1), _uid(SEF)
    alt = sql("SELECT id FROM public.users WHERE id <> %s AND rol = 'admin_firma' ORDER BY id LIMIT 1", (eu,))[0][0]
    tag = "K1MASA%s" % uuid.uuid4().hex[:6].upper()
    zi = datetime.date(2026, 8, 14)
    proprii = [_nota(s, zi, "%s ciorna %02d" % (tag, i + 1), [("6022", "401", "%d.50" % (i + 1))], autor=eu, document="NC %s-%d" % (tag, i + 1))
               for i in range(63)]
    a_altuia = _nota(s, zi, "%s ciorna a altui autor" % tag, [("6022", "401", "7")], autor=alt, document="NC %s-A" % tag)
    in_afara = _nota(s, zi, "Ciorna din afara filtrului K1", [("6022", "401", "9")], autor=eu, document="NC K1-AFARA")
    stari = lambda ids: dict(sql('SELECT id, status FROM "%s".inregistrari WHERE id = ANY(%%s)' % s, (list(ids),)))   # noqa: E731
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        firm(pg, F1, "jurnal")
        w = window(pg)
        _la_luna(w, 2026, 8)
        w.locator("#jn-cauta").fill(tag)
        expect(w.locator("#jn-numar")).to_contain_text("64")
        buton = w.locator('[data-k1="valideaza-ciorne"]')
        expect(buton).to_be_visible()
        expect(buton).to_have_text("Validează toate ciornele filtrate")
        # anularea: numărul se vede înainte de confirmare, iar «Renunță» nu validează nimic
        buton.click()
        caseta = pg.locator("#caseta-atentie-activa")
        expect(caseta).to_contain_text("Validezi 63 de ciorne din filtru?")
        expect(caseta).to_contain_text("1 ciornă — Ciorna altui autor")
        caseta.locator("#ca-nu").click()
        assert set(stari(proprii).values()) == {"ciorna"}
        # confirmarea: toate cele 63, o singură dată; restul neatinse
        buton.click()
        caseta.locator("#ca-ok").click()
        expect(w.locator("#j-mesaj")).to_contain_text("63 de note validate")
        assert set(stari(proprii).values()) == {"validata"}
        assert stari([a_altuia, in_afara]) == {a_altuia: "ciorna", in_afara: "ciorna"}
        n = sql('SELECT count(*) FROM "%s".registru_jurnal_numere WHERE inregistrare_id = ANY(%%s)' % s, (proprii,))[0][0]
        assert n == 63                                                    # fiecare notă numerotată o dată


@pytest.mark.parametrize("pas", ["b.31"])
def test_ac530_inchidere_lunara_pe_121(browser, pas):
    s = _schema(F7)
    zi, sf = datetime.date(2026, 10, 15), datetime.date(2026, 10, 31)
    _nota(s, zi, "Cheltuiala K1 600", [("6022", "401", "600")], status="validata", document="NC K1-600")
    _nota(s, zi, "Venit K1 1000", [("4111", "707", "1000")], status="validata", document="NC K1-1000")
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(20000)
        firm(pg, F7, "datefirma")
        w = window(pg)
        w.get_by_role("tab", name="Evidența firmei").click()
        optiune = w.locator('[data-k1="inchidere-lunara"]')
        expect(optiune).to_be_visible()
        expect(optiune.locator("label")).to_have_text("Închidere lunară 6xx/7xx pe 121")
        optiune.get_by_role("radio", name="Da", exact=True).click()
        w.locator("#df-salveaza").click()
        expect(w.locator("#df-msg")).not_to_be_empty()
        assert sql('SELECT inchidere_lunara_121 FROM "%s".firma_profil WHERE id = 1' % s) == [(True,)]
        firm(pg, F7, "jurnal")
        w = window(pg)
        _la_luna(w, 2026, 10)
        expect(w.locator("#j-lock")).to_have_text("Blochează luna")
        expect(w.locator("#j-lock")).to_be_enabled()
        # soldurile de dinainte (pe copia restaurată: 6022 debit 600, 707 credit 1.000, 121 zero)
        b6, b7, b121 = _sold(s, "6022", sf), _sold(s, "707", sf), _sold(s, "121", sf)
        assert b6 >= Decimal("600") and b7 <= Decimal("-1000")
        w.locator("#j-lock").click()
        expect(w.locator("#j-mesaj")).to_contain_text("e blocată")
        # o singură notă echilibrată, validată: 121 = 6022 600, 707 = 121 1.000; 6xx / 7xx zero, 121 crește pe credit cu 400
        note = sql('SELECT i.id, i.status FROM "%s".inregistrari i WHERE i.sursa = \'inchidere_luna\' AND i.data = %%s AND NOT EXISTS ('
                   'SELECT 1 FROM "%s".perioade_inchideri p WHERE p.nota_inchidere_id = i.id AND p.nota_storno_id IS NOT NULL) '
                   'AND i.descriere NOT LIKE \'Stornarea%%%%\'' % (s, s), (sf,))
        assert len(note) == 1 and note[0][1] == "validata"
        linii = sorted(sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s' % s, (note[0][0],)))
        assert linii == [("121", "6022", b6), ("707", "121", -b7)]
        assert (_sold(s, "6022", sf), _sold(s, "707", sf), _sold(s, "121", sf)) == (0, 0, b121 + b6 + b7)
        # redeschiderea: stornarea legată de notă restabilește soldurile
        w.locator("#j-lock").click()
        w.locator("#bl-motiv").fill("corectez o factură a lunii (probă K1)")
        w.locator("#bl-deblocheaza").click()
        expect(w.locator("#j-lock")).to_have_text("Blochează luna")
        leg = sql('SELECT nota_inchidere_id, nota_storno_id FROM "%s".perioade_inchideri WHERE actiune = \'redeschisa\' AND an = 2026 '
                  'AND luna = 10 ORDER BY cand DESC LIMIT 1' % s)
        assert leg and leg[0][0] == note[0][0] and leg[0][1]
        assert (_sold(s, "6022", sf), _sold(s, "707", sf), _sold(s, "121", sf)) == (b6, b7, b121)
