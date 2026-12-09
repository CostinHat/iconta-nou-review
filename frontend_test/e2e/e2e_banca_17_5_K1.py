"""17.5-K1 · Bancă: b.6 (AC505), b.7 (AC506), b.8 (AC507), b.9 (AC508), b.10 (AC509), b.26 (AC525), b.27 (AC526), b.28 (AC527).

Extrasele sunt CSV-uri sintetice (fără date reale), importate pe firma F1; IBAN-urile și CUI-urile sunt sintetice, cu cifra de control
calculată. Modulul rulează în afara plasei, cu restaurare.
"""
import uuid
from decimal import Decimal

import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import F1, firm, window
from e2e_pilot_17_5_V import verdict_real

SEF = "dovada.71507@sesiuneab.test"


def cui_proba():
    """Un CUI sintetic, nou la fiecare apel, cu cifra de control calculată (cheia 753217532)."""
    baza = str(uuid.uuid4().int % 9000000 + 41000000)
    s = sum(int(c) * int(k) for c, k in zip(baza.rjust(9, "0"), "753217532")) * 10 % 11
    return baza + str(0 if s == 10 else s)


def iban_proba():
    bban = "TEST" + str(uuid.uuid4().int % 10 ** 16).rjust(16, "0")
    n = int("".join(str(int(c, 36)) for c in bban + "RO00"))
    return "RO%02d%s" % (98 - n % 97, bban)


def _analitice(s, n):
    """`n` analitice 5121.xx nefolosite încă în firmă (rulările nu se ciocnesc între ele)."""
    luate = {r[0] for r in sql('SELECT cont_contabil FROM "%s".conturi_bancare' % s)} | {r[0] for r in sql('SELECT simbol FROM "%s".plan_conturi' % s)}
    return [c for c in ("5121.%02d" % i for i in range(40, 99)) if c not in luate][:n]


def _f1():
    return sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (F1,))[0]


def _api(pg, metoda, url, corp=None):
    return pg.evaluate("""([m, u, c]) => fetch(u, {method: m, headers: {'Content-Type': 'application/json', Authorization: 'Bearer ' +
                          sessionStorage.getItem('iconta_token')}, body: c === null ? undefined : JSON.stringify(c)}).then(async r => [r.status, await r.json()])""",
                       [metoda, url, corp])


def _cont_implicit(s):
    """Contul bancar în lei al firmei pe care intră extrasele probei (când firma are mai multe, importul cere alegerea lui)."""
    r = sql('SELECT id FROM "%s".conturi_bancare WHERE NOT de_clarificat AND valuta = \'RON\' ORDER BY id LIMIT 1' % s)
    return str(r[0][0]) if r else ""


def _importa(pg, tid, csv, extra=None):
    if extra is None:
        extra = {"cont_bancar_id": _cont_implicit(sql("SELECT schema_name FROM public.tenants WHERE id = %s", (tid,))[0][0])}
    return pg.evaluate("""([u, b, x]) => { const fd = new FormData(); fd.append('fisier', new Blob([b]), 'extras.csv');
                          Object.entries(x || {}).forEach(([k, v]) => fd.append(k, v));
                          return fetch(u, {method: 'POST', headers: {Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: fd})
                            .then(async r => [r.status, await r.json()]); }""", ["/tenants/%d/banca/reconciliere/import" % tid, csv.decode("utf-8"), extra or {}])


def _linii(pg, tid, tag):
    st, r = _api(pg, "GET", "/tenants/%d/banca/reconciliere" % tid)
    assert st == 200, r
    return [l for l in (r.get("linii") or r.get("extras") or []) if tag in (l.get("descriere") or "")]


def _importa_ecran(w, nume, csv):
    """Importul din ecran: cu mai multe conturi, previzualizarea cere contul — se alege primul (contul extrasului) și se confirmă."""
    w.locator("#bk-fisier").set_input_files({"name": nume, "mimeType": "text/csv", "buffer": csv})
    w.page.wait_for_timeout(1500)
    if w.locator("#bk-previzualizare").count() and w.locator("#bk-import-confirma").count():
        alegere = w.locator("#bk-cont-ales")
        if alegere.is_visible():
            alegere.select_option(index=1 if alegere.locator("option").count() > 1 else 0)
        else:
            w.locator("#bk-previzualizare [role='radio']").first.click()
        w.locator("#bk-import-confirma").click()


def _cont_bancar(pg, tid, s, iban, cont):
    """Precondiția: contul bancar al firmei (IBAN -> analitic). Prin ecranul conturilor (ruta lui); pe o versiune fără registrul conturilor
    (ruta lipsește), direct în tabelul copiei — proba judecă apoi importul, nu crearea contului. -> id."""
    st, r = _api(pg, "POST", "/tenants/%d/banca/conturi" % tid, {"iban": iban, "cont": cont, "banca": "Banca Test", "valuta": "RON"})
    if st == 404:
        return sql('INSERT INTO "%s".conturi_bancare (iban, banca, cont_contabil, valuta, sursa) VALUES (%%s, \'Banca Test\', %%s, \'RON\', '
                   '\'manual\') RETURNING id' % s, (iban, cont))[0][0]
    assert st == 200, r
    return r.get("id") or (r.get("cont") or {}).get("id")


def _banca(pg):
    firm(pg, F1, "banca")
    w = window(pg)
    expect(w.locator("#bk-fisier")).to_be_attached()
    return w


@pytest.mark.parametrize("pas", ["b.6"])
def test_ac505_numarul_facturii_cu_spatii_leaga_unic_factura(browser, pas):
    tid, s = _f1()
    tag = "K1R%s" % uuid.uuid4().hex[:5].upper()
    cui = cui_proba()
    nr = "%05d" % (uuid.uuid4().int % 900 + 100)                                  # «TEST00427»: seria lipită, zerourile semnificative
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        st, r = _api(pg, "POST", "/tenants/%d/facturi-primite/manual" % tid, {
            "tert_tara": "RO", "tert_cui": cui, "tert_nume": "FURNIZOR %s SRL" % tag, "tert_platitor_tva": True, "furnizor_tva_incasare": False,
            "serie": "", "numar": "TEST" + nr, "data_emitere": "2026-10-05", "moneda": "RON", "cont": "628",
            "linii": [{"descriere": "Servicii", "cantitate": "1", "um": "buc", "pret_unitar": "673.55", "cota_tva": "21"}]})
        assert st == 200, r
        linii = ["Data;Detalii;Suma"] + ["%02d.10.2026;%s plata diversa %d;-%d,00" % (6 + i % 20, tag, i, 10 + i) for i in range(21)]
        linii.insert(11, "15.10.2026;%s Plat factura TEST %s %s;-815,00" % (tag, nr, "FURNIZOR %s SRL" % tag))
        csv = ("\n".join(linii) + "\n").encode("utf-8")
        st, r = _importa(pg, tid, csv)
        assert st == 200, r
        plata = [l for l in _linii(pg, tid, tag) if "TEST " + nr in l["descriere"]]
        assert len(plata) == 1
        aloc = ((plata[0].get("alocari") or {}).get("alocari") or [])
        assert [(a.get("factura") or {}).get("numar") for a in aloc] == ["TEST" + nr], plata[0]
        assert [Decimal(str(a["suma"])) for a in aloc] == [Decimal("815")]
        st, r2 = _importa(pg, tid, csv)                                           # reimportul nu stinge de două ori
        assert st == 200 and not r2.get("linii"), r2
        assert len([l for l in _linii(pg, tid, tag) if "TEST " + nr in l["descriere"]]) == 1


@pytest.mark.parametrize("pas", ["b.7"])
def test_ac506_alegerea_analiticului_la_import(browser, pas):
    tid, s = _f1()
    tag = "K1C%s" % uuid.uuid4().hex[:5].upper()
    i1, i2 = iban_proba(), iban_proba()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        a1, a2 = _analitice(s, 2)
        for iban, cont in ((i1, a1), (i2, a2)):
            _cont_bancar(pg, tid, s, iban, cont)
        w = _banca(pg)
        w.locator("#bk-fisier").set_input_files({"name": "extras_fara_iban.csv", "mimeType": "text/csv",
                                                 "buffer": ("Data;Detalii;Suma\n20.10.2026;%s comision;-5,00\n" % tag).encode("utf-8")})
        prev = w.locator("#bk-previzualizare")
        expect(prev).to_be_visible()
        alegere = w.locator("#bk-cont-ales")
        if alegere.is_visible():
            alegere.select_option(label=next(o for o in alegere.locator("option").all_inner_texts() if a2 in o))
        else:
            prev.get_by_role("radio", name=__import__("re").compile(a2.replace(".", r"\."))).click()
        w.locator("#bk-import-confirma").click()
        expect(w.locator("#bk-prev-mesaj, #bk-mesaj, .msg-ok").filter(has_text=a2).first).to_be_visible()
        cb = sql('SELECT b.cont_contabil FROM "%s".extras_linii l JOIN "%s".conturi_bancare b ON b.id = l.cont_bancar_id WHERE l.descriere LIKE %%s'
                 % (s, s), ("%" + tag + "%",))
        assert cb == [(a2,)]


@pytest.mark.parametrize("pas", ["b.8"])
def test_ac507_soldurile_din_soldul_intermediar(browser, pas):
    tid, _s = _f1()
    tag = "K1S%s" % uuid.uuid4().hex[:5].upper()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        for ordine in (1, -1):
            randuri = ["03.10.2026;%s incasare %d;200,00;1200,00" % (tag, ordine), "05.10.2026;%s plata %d;-50,00;1150,00" % (tag, ordine)][::ordine]
            st, r = _importa(pg, tid, ("Data;Detalii;Suma;Sold\n" + "\n".join(randuri) + "\n").encode("utf-8"))
            assert st == 200, r
            sol = r.get("solduri") or {}
            ini, fin = (sol.get("initial") or {}).get("extras"), (sol.get("final") or {}).get("extras")
            assert ini is not None and fin is not None, sol                      # soldurile reconstituite din soldul intermediar
            assert (Decimal(str(ini)), Decimal(str(fin))) == (Decimal("1000"), Decimal("1150")), sol
            assert not sol.get("abateri"), sol
        st, r = _importa(pg, tid, ("Data;Detalii;Suma;Sold\n03.10.2026;%s x;200,00;1200,00\n05.10.2026;%s y;-50,00;1150,01\n" % (tag, tag)).encode("utf-8"))
        assert [a["diferenta"] for a in (r.get("solduri") or {}).get("abateri") or []] == [0.01]   # diferența de un ban, localizată


@pytest.mark.parametrize("pas", ["b.9"])
def test_ac508_card_pe_542_cu_titular_si_pachetul_pe_627(browser, pas):
    tid, _s = _f1()
    tag = "K1P%s" % uuid.uuid4().hex[:5].upper()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        csv = ("Data;Detalii;Suma\n10.10.2026;%s Plata POS card 4111 titular POPESCU ION;-120,00\n"
               "11.10.2026;%s Taxa lunara pachet ING FIX;-25,00\n" % (tag, tag)).encode("utf-8")
        st, r = _importa(pg, tid, csv)
        assert st == 200, r
        l = {("card" if "POS" in x["descriere"] else "pachet"): x for x in _linii(pg, tid, tag)}
        card, pachet = l["card"]["nota_propusa"], l["pachet"]["nota_propusa"]
        assert (card["debit"], card["credit"], card.get("titular")) == ("542", "5121", "Popescu Ion"), card
        assert (pachet["debit"], pachet["credit"]) == ("627", "5121"), pachet


@pytest.mark.parametrize("pas", ["b.10"])
def test_ac509_imprumutul_asociatului_si_cel_fara_sursa(browser, pas):
    tid, s = _f1()
    tag = "K1I%s" % uuid.uuid4().hex[:5].upper()
    asoc = sql('SELECT nume FROM "%s".asociati ORDER BY id LIMIT 1' % s)
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        randuri = ["12.10.2026;%s Imprumut firma conform contract;5000,00" % tag]
        if asoc:
            randuri.append("13.10.2026;%s Imprumut asociat %s conform contract de imprumut;3000,00" % (tag, asoc[0][0]))
        st, r = _importa(pg, tid, ("Data;Detalii;Suma\n" + "\n".join(randuri) + "\n").encode("utf-8"))
        assert st == 200, r
        l = {("asociat" if "asociat" in x["descriere"] else "firma"): x for x in _linii(pg, tid, tag)}
        fara = l["firma"]["nota_propusa"] or {}
        assert not fara.get("debit") and "creditorul" in (fara.get("cere") or ""), fara      # fără sursă: se cere creditorul
        if asoc:
            a = l["asociat"]["nota_propusa"]
            assert (a["debit"], a["credit"]) == ("5121", "4551") and (a.get("partener_nume") or "").upper() == asoc[0][0].upper(), a


@pytest.mark.parametrize("pas", ["b.26"])
def test_ac525_contul_corespondent_ales_si_corectat(browser, pas):
    tid, s = _f1()
    tag = "K1E%s" % uuid.uuid4().hex[:5].upper()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        w = _banca(pg)
        _importa_ecran(w, "extras.csv", ("Data;Detalii;Suma\n02.11.2026;%s OP diverse;-300,00\n" % tag).encode("utf-8"))
        rand = w.locator("tr.tn-rand", has_text=tag)
        expect(rand).to_have_count(1)
        lid = sql('SELECT id FROM "%s".extras_linii WHERE descriere LIKE %%s' % s, ("%" + tag + "%",))[0][0]
        w.locator("[data-cont='%d']" % lid).click()
        editor = w.locator('#bk-det-%d [data-k1="cont-corespondent"]' % lid)
        expect(editor).to_be_visible()
        expect(editor.locator("label").first).to_have_text("Cont corespondent")
        editor.locator(".bk-cc").fill("473")
        w.locator("[data-cont-ales='%d']" % lid).click()
        expect(rand).to_contain_text("Contat")
        nota = sql('SELECT l.cont_debit, l.cont_credit, l.suma FROM "%s".inregistrari_linii l JOIN "%s".inregistrari i ON i.id = l.inregistrare_id '
                   'WHERE i.descriere LIKE %%s' % (s, s), ("%" + tag + "%",))
        assert [(d, cr, Decimal(x)) for d, cr, x in nota] == [("473", "5121", Decimal("300.00"))]
        # corectarea din Bancă, cu urmă de audit
        st, r = _api(pg, "POST", "/tenants/%d/banca/reconciliere/%d/corecteaza" % (tid, lid), {"cont": "627"})
        assert st == 200, r
        assert sql("SELECT count(*) FROM public.audit_log WHERE actiune = 'corectura_nota_banca' AND entitate_id = %s", (lid,)) == [(1,)]


@pytest.mark.parametrize("pas", ["b.27"])
def test_ac526_plata_furnizorului_cere_partenerul(browser, pas):
    tid, s = _f1()
    tag = "K1F%s" % uuid.uuid4().hex[:5].upper()
    cui = cui_proba()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        w = _banca(pg)
        _importa_ecran(w, "extras.csv", ("Data;Detalii;Suma\n02.11.2026;%s OP plata furnizor;-500,00\n" % tag).encode("utf-8"))
        expect(w.locator("tr.tn-rand", has_text=tag)).to_have_count(1)
        lid = sql('SELECT id FROM "%s".extras_linii WHERE descriere LIKE %%s' % s, ("%" + tag + "%",))[0][0]
        w.locator("[data-cont='%d']" % lid).click()
        editor = w.locator('#bk-det-%d [data-k1="cont-corespondent"]' % lid)
        expect(editor).to_be_visible()                                            # nu 401 fără partener: contabilul alege
        editor.locator(".bk-cc").fill("401")
        editor.locator(".bk-cp").fill("FURNIZOR %s SRL" % tag)
        editor.locator(".bk-cpc").fill(cui)
        w.locator("[data-cont-ales='%d']" % lid).click()
        expect(w.locator("tr.tn-rand", has_text=tag)).to_contain_text("Contat")
        p = sql('SELECT l.cont_debit, l.partener_cui, l.partener_nume FROM "%s".inregistrari_linii l JOIN "%s".inregistrari i ON i.id = l.inregistrare_id '
                'WHERE i.descriere LIKE %%s' % (s, s), ("%" + tag + "%",))
        assert [(d, "".join(ch for ch in (pc or "") if ch.isdigit()), pn) for d, pc, pn in p] == [("401", cui, "FURNIZOR %s SRL" % tag)]


@pytest.mark.parametrize("pas", ["b.28"])
def test_ac527_fiecare_iban_pe_analiticul_lui(browser, pas):
    tid, s = _f1()
    tag = "K1A%s" % uuid.uuid4().hex[:5].upper()
    i1, i2 = iban_proba(), iban_proba()
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        pg.set_default_timeout(30000)
        firm(pg, F1)
        conturi = {}
        a1, a2 = _analitice(s, 2)
        for iban, cont in ((i1, a1), (i2, a2)):
            conturi[cont] = _cont_bancar(pg, tid, s, iban, cont)
        suma = {a1: 1, a2: 2}
        for runda, ordine in ((1, (a1, a2)), (2, (a2, a1))):                     # importuri succesive, apoi în ordine inversă
            for cont in ordine:
                csv = ("Data;Detalii;Suma\n2%d.10.2026;%s comision %s runda %d;-%d,00\n" % (runda, tag, cont, runda, suma[cont])).encode("utf-8")
                st, r = _importa(pg, tid, csv, {"cont_bancar_id": str(conturi[cont])})
                assert st == 200, r
        legate = sql('SELECT b.cont_contabil, count(*) FROM "%s".extras_linii l JOIN "%s".conturi_bancare b ON b.id = l.cont_bancar_id '
                     'WHERE l.descriere LIKE %%s GROUP BY 1 ORDER BY 1' % (s, s), ("%" + tag + "%",))
        assert legate == [(a1, 2), (a2, 2)]
        for l in _linii(pg, tid, tag):                                            # contarea: fiecare pe analiticul lui
            st, r = _api(pg, "POST", "/tenants/%d/banca/reconciliere/%d/conteaza" % (tid, l["id"]), {})
            assert st == 200, r
        sold = dict(sql('SELECT l.cont_credit, sum(l.suma) FROM "%s".inregistrari_linii l JOIN "%s".inregistrari i ON i.id = l.inregistrare_id '
                        'WHERE i.descriere LIKE %%s GROUP BY 1' % (s, s), ("%" + tag + "%",)))
        assert {k: Decimal(v) for k, v in sold.items()} == {a1: Decimal("2.00"), a2: Decimal("4.00")}   # solduri separate, suma lor = sinteticul
        st, r = _api(pg, "GET", "/tenants/%d/banca/conturi" % tid)
        assert {x["cont"] for x in r["conturi"] if x["iban"] in (i1, i2)} == {a1, a2}
