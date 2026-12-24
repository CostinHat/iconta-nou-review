# -*- coding: utf-8 -*-
"""17.5-Z17 — recepția pozițiilor pe funcțiile reale, în schemă efemeră (ROLLBACK la final), și pe piesele reale ale ecranului (Chromium)."""
import contextlib
import functools
import http.server
import inspect
import re
import socketserver
import threading
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from core import bilant_api, d100, d112_reconciliere, db, declaratii_api, erori, jurnal_api, reconciliere_api, tenant_provisioning
from core.common import Perioada

RAD = Path(__file__).resolve().parents[1]


class _FaraCommit:
    """Conexiunea testului dată use-case-urilor: `commit` nu scrie nimic definitiv."""
    def __init__(self, c):
        self._c = c

    def __getattr__(self, n):
        return getattr(self._c, n)

    def commit(self):
        pass


@pytest.fixture
def srl():
    schema = "test_z17_" + uuid4().hex[:14]
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(tenant_provisioning.parametrizeaza_template((RAD / "tenant_template.sql").read_text(encoding="utf-8"), schema))
                cur.execute(f"SET LOCAL search_path TO {schema}, public")
                cur.execute("INSERT INTO firma_profil (id,nume,cui,adresa,oras,judet,caen,banca,iban,regim_fiscal,platitor_tva,tip_decont,tip_firma,telefon,email,"
                            "declarant_nume,declarant_prenume,declarant_functie) VALUES (1,'PROBA Z17 SRL','14399840','Str 1','Buc','B','6202','BCR',"
                            "'RO49RNCB0000000000000001','profit',true,'L','srl','0210000000','a@b.test','Pop','Ion','administrator')")
            yield conn, schema
        finally:
            conn.rollback()


def _nota(cur, data, deb, cre, suma, sursa="manual", status="validata", descriere="N"):
    cur.execute("INSERT INTO inregistrari (data,status,sursa,descriere,document_ref) VALUES (%s,%s,%s,%s,'DOC') RETURNING id",
                (data, status, sursa, descriere))
    nid = cur.fetchone()[0]
    cur.execute("INSERT INTO inregistrari_linii (inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)", (nid, deb, cre, suma))
    return nid


def _linie(cur, data, suma, tip="incasare", **camp):
    cur.execute("INSERT INTO extras_linii (data,descriere,suma,tip,status) VALUES (%s,%s,%s,%s,'nou') RETURNING id",
                (data, camp.get("descriere", "incasare"), suma, tip))
    return cur.fetchone()[0]


def _cate(cur):
    cur.execute("SELECT count(*) FROM inregistrari")
    return cur.fetchone()[0]


# ── AC861.1 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC861_1_contarea_nu_dubleaza_nota_existenta(srl):
    """Încasarea are deja nota 5121 = 7588 (Operațiuni speciale): «Contează» nu scrie a doua notă fără confirmare; refuzul numește nota."""
    conn, schema = srl
    with conn.cursor() as cur:
        _nota(cur, "2026-10-12", "5121", "7588", 500, sursa="operatiuni", descriere="Venit ocazional")
        lid, n = _linie(cur, "2026-10-12", 500), _cate(cur)
        rez = reconciliere_api.conteaza(conn, schema, lid, cont="7588")
        assert rez.get("eroare"), rez
        assert "există deja" in rez["eroare"] and "500,00" in rez["eroare"], rez
        assert _cate(cur) == n
        cur.execute("SELECT status FROM extras_linii WHERE id=%s", (lid,))
        assert cur.fetchone()[0] == "nou"


def test_AC861_1_nota_separata_se_scrie_numai_la_cerere(srl):
    """Două operațiuni reale de aceeași sumă: cu `nota_noua=True` contabilul confirmă că e altă operațiune și nota se scrie o dată."""
    conn, schema = srl
    with conn.cursor() as cur:
        _nota(cur, "2026-10-12", "5121", "7588", 500, sursa="operatiuni")
        lid, n = _linie(cur, "2026-10-12", 500), _cate(cur)
        assert "nota_noua" in inspect.signature(reconciliere_api.conteaza).parameters, "contabilul nu poate confirma o operațiune separată"
        rez = reconciliere_api.conteaza(conn, schema, lid, cont="7588", nota_noua=True)
        assert not rez.get("eroare"), rez
        assert _cate(cur) == n + 1


def test_AC861_1_martor_alta_suma_trece(srl):
    conn, schema = srl
    with conn.cursor() as cur:
        _nota(cur, "2026-10-12", "5121", "7588", 500, sursa="operatiuni")
        lid, n = _linie(cur, "2026-10-12", 499), _cate(cur)
        assert not reconciliere_api.conteaza(conn, schema, lid, cont="7588").get("eroare")
        assert _cate(cur) == n + 1


# ── AC845.1 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC845_1_seria_nu_se_scrie_de_doua_ori():
    """Mesajul și descrierea notei folosesc numele facturii din `pdf_util.serie_nr`, nu o lipire proprie a seriei de număr."""
    text = (RAD / "core/reconciliere_api.py").read_text(encoding="utf-8")
    corp = text[text.index("nota_validata_stornata_si_realocata") - 6000:text.index("── [17.5-K62, AC886]")]
    assert 'f["serie"] or "") + " " + f["numar"]' not in corp
    assert "serie_nr(" in corp


# ── AC951 ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _preluata(cur, zi):
    cur.execute("INSERT INTO solduri_initiale (cont,sold_debitor,sold_creditor,data_referinta) VALUES ('5121',1000,0,%s),('1012',0,1000,%s)", (zi, zi))


@pytest.mark.parametrize("tip", ["d300", "d394", "d406"])
def test_AC951_luna_dinaintea_evidentei_se_refuza(srl, tip):
    """Balanța de preluare e la 30.09.2026: decontul lunii 09/2026 nu se poate face din iConta, deci nu iese pe zero."""
    conn, schema = srl
    with conn.cursor() as cur:
        _preluata(cur, "2026-09-30")
    with pytest.raises((erori.RefuzGenerare, ValueError)) as e:
        declaratii_api.genereaza(conn, schema, tip, {"an": 2026, "luna": 9})
    assert "30.09.2026" in str(e.value), e.value


@pytest.mark.parametrize("tip", ["d300", "d394"])
def test_AC951_martor_luna_din_evidenta_se_genereaza(srl, tip):
    conn, schema = srl
    with conn.cursor() as cur:
        _preluata(cur, "2026-09-30")
    xml, _ = declaratii_api.genereaza(conn, schema, tip, {"an": 2026, "luna": 10})
    assert xml


def test_AC951_trimestrul_acoperit_partial_avertizeaza(srl):
    """Preluare la 31.10.2026, TVA trimestrial: D300 pe T4 se generează (contabilul îl datorează), dar spune ce lună lipsește."""
    conn, schema = srl
    with conn.cursor() as cur:
        cur.execute("UPDATE firma_profil SET tip_decont='T' WHERE id=1")
        _preluata(cur, "2026-07-31")
    _, res = declaratii_api.genereaza(conn, schema, "d300", {"an": 2026, "trim": 3})
    assert any("31.07.2026" in str(a) for a in res.avertismente), res.avertismente


# ── AC952 ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC952_trimestrele_dinaintea_preluarii_nu_sunt_zero(srl, monkeypatch):
    """Firma preluată la 30.09.2026 cu rulaje, fără istoric de declarații: impozitul T1 și T2 nu e cunoscut. D100 pe T3 nu pune tot cumulul pe T3."""
    conn, schema = srl
    monkeypatch.setattr(d100._repo, "d100_depuse_an", lambda cur, s, an: [])
    monkeypatch.setattr(bilant_api, "data_soldurilor", lambda cur, s: date(2026, 9, 30))
    monkeypatch.setattr(d100, "_impozit_cumulat", lambda c, s, an, q, cota=None: {
        "trim": q, "impozit": 7942 if q == 3 else 0, "P": {}, "interval": (date(an, 1, 1), date(an, 3 * q + 1, 1)), "ajustari": {}, "pierdere": 0,
        "recuperata": 0, "sponsorizare": 0, "credit_sponsorizare": 0, "chelt_impozit": 0, "din_conturi": {}})
    with pytest.raises((ValueError, erori.RefuzGenerare)) as e:
        d100.profit_trimestru(conn, schema, Perioada(2026, trim=3))
    assert "Istoric declarații" in str(e.value) and "T1/2026" in str(e.value) and "T2/2026" in str(e.value), e.value
    assert "0,00 lei" not in str(e.value)


def test_AC952_martor_cu_istoric_se_scade(srl, monkeypatch):
    conn, schema = srl
    ist = lambda s: {"obligatii": [{"cod_oblig": "103", "suma_plata": s}]}
    monkeypatch.setattr(d100._repo, "d100_depuse_an", lambda cur, s, an: [(3, ist(2400), "migrare", None), (6, ist(2700), "migrare", None)])
    monkeypatch.setattr(bilant_api, "data_soldurilor", lambda cur, s: date(2026, 9, 30))
    monkeypatch.setattr(d100, "_impozit_cumulat", lambda c, s, an, q, cota=None: {
        "trim": q, "impozit": 7942 if q == 3 else 0, "P": {}, "interval": (date(an, 1, 1), date(an, 3 * q + 1, 1)), "ajustari": {}, "pierdere": 0,
        "recuperata": 0, "sponsorizare": 0, "credit_sponsorizare": 0, "chelt_impozit": 0, "din_conturi": {}})
    assert d100.profit_trimestru(conn, schema, Perioada(2026, trim=3))["suma"] == 2842


# ── AC953 ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _salariat(cur, sid, brut):
    cur.execute("INSERT INTO salariati (id,nume,prenume,cnp,data_angajare,ore_zi,part_time) OVERRIDING SYSTEM VALUE "
                "VALUES (%s,'SUBMINIM','E','1900101410015','2025-01-01',8,false)", (sid,))
    cur.execute("INSERT INTO salariu_istoric (salariat_id,valabil_din,salariu_brut) VALUES (%s,'2025-01-01',%s)", (sid, brut))


def test_AC953_sub_minim_la_baza_minima_ca_in_stat(srl):
    """Normă întreagă, brut 3.000, 11/2026 (minim 4.325, nivel diminuat 4.125): contribuțiile minime 1.031 și 413 (CF art. 146 alin. (5^6))
    trec reconcilierea, cum le calculează și statul de plată; nu se cere «anunță echipa iConta»."""
    conn, schema = srl
    with conn.cursor() as cur:
        _salariat(cur, 5, 3000)
    gen = [{"id": 5, "nume": "SUBMINIM E", "cnp": "1900101410015", "cas": 750, "cass": 300, "pt_aplica": True, "cas_min_pt": 1031, "cass_min_pt": 413}]
    rap = d112_reconciliere.reconciliaza(conn, schema, 2026, 11, gen)
    assert not rap["suspecte"] and not rap["divergente"] and 5 in rap["reconciliati"], rap
    d112_reconciliere.verifica_reconciliere(conn, schema, 2026, 11, gen)


def test_AC953_contributia_minima_gresita_ramane_refuzata(srl):
    conn, schema = srl
    with conn.cursor() as cur:
        _salariat(cur, 5, 3000)
    gen = [{"id": 5, "nume": "SUBMINIM E", "cnp": "1900101410015", "cas": 750, "cass": 300, "pt_aplica": False}]
    with pytest.raises(d112_reconciliere.ReconciliereD112):
        d112_reconciliere.verifica_reconciliere(conn, schema, 2026, 11, gen)


# ── AC942 ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def firma_publica():
    """O firmă de test existentă în public.tenants (audit_log o cere), pentru stornare."""
    db.init_pool()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM public.tenants ORDER BY id LIMIT 1")
            r = cur.fetchone()
    if not r:
        pytest.skip("fără firme de test")
    return r[0]


def test_AC942_nota_din_operatiuni_speciale_se_storneaza(srl, firma_publica):
    """OMFP 1802/2014 pct. 69: nota validată se corectează prin stornare. Nota din Operațiuni speciale, fără document propriu în aplicație, are
    aceeași stornare ca nota manuală: o ciornă cu liniile negative."""
    conn, schema = srl
    with conn.cursor() as cur:
        nid = _nota(cur, "2026-12-10", "5121", "7388", 500, sursa="operatiuni", descriere="Venit AFSP")
        rez = jurnal_api.storneaza_manuala(conn, schema, firma_publica, nid, None, "sumă greșită")
        assert rez.get("ok"), rez
        cur.execute("SELECT i.status, l.cont_debit, l.cont_credit, l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id "
                    "WHERE i.id=%s", (rez["storno_id"],))
        assert cur.fetchall() == [("ciorna", "5121", "7388", Decimal("-500.00"))]


@pytest.mark.parametrize("sursa", ["facturi", "salarii", "amortizare"])
def test_AC942_martor_nota_din_document_ramane_la_documentul_ei(srl, firma_publica, sursa):
    conn, schema = srl
    with conn.cursor() as cur:
        nid = _nota(cur, "2026-12-10", "4111", "704", 500, sursa=sursa)
    assert jurnal_api.storneaza_manuala(conn, schema, firma_publica, nid, None, "x").get("eroare")


# ── AC860.1 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("fel", ["redirectionare_230", "cotizatie"])
def test_AC860_1_explicatia_notei_nu_are_cheia_interna(srl, monkeypatch, fel):
    from core import uc_comun, uc_tenants
    conn, schema = srl
    monkeypatch.setattr(uc_tenants.db, "get_conn", lambda *a, **k: contextlib.nullcontext(_FaraCommit(conn)))
    monkeypatch.setattr(uc_tenants.auth_api, "schema_tenant", lambda *a, **k: schema)
    monkeypatch.setattr(uc_tenants, "motiv_operatiune_exclusa", lambda *a, **k: None)
    monkeypatch.setattr(uc_comun, "cu_eticheta", lambda s, r, *a, **k: r)
    r = uc_tenants.nota_ong(1, {"operatie": "venit", "suma": "500", "fel": fel, "sursa": "banca", "data": "2026-12-10"}, {"uid": 1})
    with conn.cursor() as cur:
        cur.execute("SELECT descriere FROM inregistrari WHERE id=%s", (r["inregistrare_id"],))
        text = cur.fetchone()[0]
    assert "_" not in text and "redirectionare" not in text, text
    assert "7388" in text or "731" in text


# ── ecranul: piesele reale, în Chromium ─────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def pagina():
    from playwright.sync_api import sync_playwright

    class _S(socketserver.ThreadingTCPServer):
        allow_reuse_address, daemon_threads = True, True

    class _H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = _S(("127.0.0.1", 0), functools.partial(_H, directory=str(RAD)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--no-sandbox"])
        pg = br.new_page(viewport={"width": 1366, "height": 768})
        pg.route("**/z17.html", lambda r: r.fulfill(content_type="text/html", body='<!doctype html><link rel="stylesheet" href="/static/stil.css"><body></body>'))
        pg.goto("http://127.0.0.1:%d/z17.html" % srv.server_address[1])
        yield pg
        br.close()
    srv.shutdown()


TABEL = ('<table class="ds-tabel"><thead><tr><th>Nr.</th><th>Data</th><th>Explicație</th></tr></thead><tbody>'
         '<tr><td>1</td><td>10.12.2026</td><td>Venit din donații <button>Detalii</button></td></tr></tbody></table>')


@pytest.mark.parametrize("lista", ["jn-lista", "pf-lista"])
def test_AC941_tabelul_din_zona_de_derulare_nu_intra_in_alt_tabel(pagina, lista):
    r = pagina.evaluate("""async ([t, cls]) => {
        document.body.innerHTML = `<div id="c"><div class="${cls}"><div class="zona-derulare" data-zona-derulare>${t}</div></div></div>`;
        const m = await import('/static/js/ds_piese.js');
        m.listeDSAplica(document.querySelector('#c')); m.listeDSAplica(document.querySelector('#c'));
        return {tabele: document.querySelectorAll('#c table').length, imbricate: document.querySelectorAll('#c table table').length};
    }""", [TABEL, lista])
    assert r == {"tabele": 1, "imbricate": 0}, r


def test_AC941_martor_lista_simpla_devine_tabel(pagina):
    r = pagina.evaluate("""async () => {
        document.body.innerHTML = '<div id="c"><div class="pf-lista">' + [1,2,3].map(i => `<div class="rand"><div>Înregistrarea numărul ${i} din listă</div><button>Deschide</button></div>`).join('') + '</div></div>';
        const m = await import('/static/js/ds_piese.js');
        m.listeDSAplica(document.querySelector('#c'));
        return document.querySelectorAll('#c table.ds-tabel tbody tr').length;
    }""")
    assert r == 3


def test_AC946_editeaza_are_stilul_aplicatiei(pagina):
    sursa = (RAD / "static/js/ecrane/asistenti.js").read_text(encoding="utf-8")
    cls = re.search(r'<button class="([^"]+)" data-act="edit">', sursa).group(1)
    r = pagina.evaluate("""(cls) => {
        document.body.innerHTML = `<button id="a" class="${cls}">Editează</button><button id="b">Editează</button>`;
        const s = (i) => { const c = getComputedStyle(document.getElementById(i)); return [c.backgroundColor, c.borderTopStyle, c.borderTopLeftRadius].join('|'); };
        return [s('a'), s('b')];
    }""", cls)
    assert r[0] != r[1] and "outset" not in r[0], r


def test_AC950_confirmarea_arata_totalurile_vechi_si_noi(pagina):
    """Întrebarea de dinaintea înlocuirii cuprinde textul serverului (`avertisment_inlocuire`: totalurile vechi și noi), nu numai o întrebare."""
    sursa = (RAD / "static/js/ecrane/migrare.js").read_text(encoding="utf-8")
    fn = sursa[sursa.index("function _confirmaInlocuirea("):]
    fn = fn[:fn.index("\n}\n") + 3]
    r = pagina.evaluate("""(fn) => {
        let html = null, salvat = 0;
        const _confirmaInLoculButonului = (z, h, t, da) => { html = h; };
        const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
        const f = eval("(" + fn.trim() + ")");
        f(null, {avertisment_inlocuire: "Balanța veche: 34.650,00; cea nouă: 41.000,00 <b>"}, "Înlocuiesc", () => { salvat++; }, "Înlocuiești balanța?");
        return {html, salvat};
    }""", fn)
    assert r["salvat"] == 0
    assert "34.650,00" in r["html"] and "41.000,00" in r["html"] and "Înlocuiești" in r["html"] and "<b>" not in r["html"], r


# ── AC950, a doua parte ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC950_fereastra_previne_dublarea_lui_117():
    """Solduri inițiale spune, înainte de înlocuire, că o notă veche pe contul 117 dublează rezultatul reportat."""
    sursa = (RAD / "static/js/ecrane/migrare.js").read_text(encoding="utf-8")
    corp = sursa[sursa.index("function importSolduriFirma("):]
    assert "note pe contul 117" in corp[:12000]
