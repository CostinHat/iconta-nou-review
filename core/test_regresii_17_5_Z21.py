"""Probele lotului 17.5-Z21: fiecare poziție are o probă care pică pe E (codul de dinainte) și trece după reparație."""
import ast
import csv
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from core.test_regresii_17_5_Z20 import _factura, _functie, _node, _nota, _profil, _sold, firma, pagina  # noqa: F401

RAD = Path(__file__).resolve().parents[1]
JS = RAD / "static" / "js"


def _js(f):
    return (JS / f).read_text(encoding="utf-8")


# ── AC948: D100 micro la firma preluată în cursul trimestrului ──────────────────────────────────────────────
def _micro(c, schema):
    _profil(c, regim_fiscal="micro", platitor_tva=False, tip_firma="srl", oras="București", judet="B", adresa="Str. A 1", caen="4711",
            declarant_nume="Popa", declarant_prenume="Ana", declarant_functie="ADMINISTRATOR", telefon="0210000000", email="a@example.invalid",
            banca="Banca", iban="RO49AAAA1B31007593840000", data_infiintare="2020-01-15")
    _sold(c, "5121", 1000, 0, "2026-08-31")
    _sold(c, "1012", 0, 1000, "2026-08-31")
    _nota(c, "2026-09-10", [("4111", "707", 10000)])


VECHI = {"document": "Balanțele 07 și 08/2026", "luni": {"7": "4000", "8": "6000,50"}}


def _d100(conn, schema, manual=None):
    from core import d100
    from core.common import Perioada
    return d100.genereaza(conn, schema, Perioada(2026, trim=3), manual)


def test_AC948_refuzul_cere_veniturile_lunilor_din_evidenta_veche(firma):
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
    with pytest.raises(ValueError) as e:
        _d100(conn, schema)
    d = e.value.detaliu()
    assert (d["cod"], d["luni"], d["an"]) == ("D100_VENITURI_EVIDENTA_VECHE", [7, 8], 2026)
    assert "iulie, august" in str(e.value)


def test_AC948_veniturile_scrise_intra_in_baza(firma):
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
    _xml, res = _d100(conn, schema, {"venituri_evidenta_veche": VECHI})
    assert res.obligatii[0].suma_dat == 200   # 1% × (10.000 + 4.000 + 6.000,50) = 200,005 -> 200
    assert any("Balanțele 07 și 08/2026" in x and "iulie 4.000,00 lei" in x for x in res.sinteza)


@pytest.mark.parametrize("date_, cuvant", [
    ({"document": "", "luni": {"7": "1", "8": "2"}}, "documentul"),
    ({"document": "B", "luni": {"7": "1"}}, "august"),
    ({"document": "B", "luni": {"7": "1", "8": "2", "9": "3"}}, "luna 9"),
    ({"document": "B", "luni": {"7": "abc", "8": "2"}}, "iulie")])
def test_AC948_datele_incomplete_se_refuza(firma, date_, cuvant):
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
    with pytest.raises(ValueError, match=cuvant):
        _d100(conn, schema, {"venituri_evidenta_veche": date_})


def test_AC948_trimestrul_intreg_din_evidenta_veche_ramane_refuzat(firma):
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
        c.execute("UPDATE solduri_initiale SET data_referinta='2026-09-30'")
    with pytest.raises(ValueError, match="evidența începe după 30.09.2026"):
        _d100(conn, schema, {"venituri_evidenta_veche": VECHI})


def test_AC948_corpul_cererii_ajunge_la_generator(monkeypatch):
    from core import d100, declaratii_api
    vazut = {}
    monkeypatch.setattr(d100, "genereaza", lambda conn, schema, per, manual=None: vazut.update(manual or {}))
    declaratii_api._d100(None, "s", {"an": 2026, "trim": 3, "manual": {"venituri_evidenta_veche": VECHI}, "cota": 1})
    assert vazut == {"venituri_evidenta_veche": VECHI, "cota": 1}


# ── AC951.1 ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC951_1_termenele_folosesc_regula_generarii():
    s = (RAD / "core" / "firma_rezumat.py").read_text(encoding="utf-8")
    f = s[s.index("def _termene_una_firma("):]
    assert "separa_inainte_de_evidenta(cs, schema, vector," in f[:f.index("firme_eval.append")]


# ── AC1007 ──────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("status, respinsa, asteptat", [("ciorna", True, True), ("ciorna", False, False), ("validata", True, False)])
def test_AC1007_nota_respinsa_se_spune_pe_factura(monkeypatch, status, respinsa, asteptat):
    from core import contare_facturi as cf, note_derivate as nd
    monkeypatch.setattr(cf, "note_pe_facturi", lambda *a: {5: [{"id": 9, "status": status, "data": "2026-12-01", "e_contare": True}]})
    monkeypatch.setattr(cf._et, "note", lambda *a: [(9, "nr. crt. 1 din 01.12.2026")])
    monkeypatch.setattr(nd, "respinsa", lambda *a: respinsa)
    assert cf.stare_contare(None, "", [5])[5]["respinsa"] is asteptat


def test_AC1007_butonul_apare_si_pe_nota_respinsa():
    assert "(!f.nota_contare || f.nota_contare.respinsa) && !f.motiv_necontare" in _js("ecrane/facturi_ecran.js")


# ── AC1000 / AC457.1: jurnalul acțiunilor ───────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("tip,eticheta", [("aviz", "Avizul"), ("proforma", "Proforma"), ("factura", "Factura")])
def test_AC1000_numarul_facturii_ca_in_restul_aplicatiei(tip, eticheta):
    from core import jurnal_actiuni as ja

    class Cur:
        def __init__(self):
            self.r, self.description = [], []

        def execute(self, q, p=()):
            if "jurnal_actiuni j" in q:
                self.description = [type("C", (), {"name": n}) for n in ("document_tip", "document_ref", "schema_name", "felul")]
                self.r = [("facturi", "7", "t", ja.FELUL_FACTURA_EMISA)]
            else:
                self.r = [("RT", "RT-114", tip) if "tip" in q else ("RT", "RT-114")]

        def fetchall(self):
            return self.r

        def fetchone(self):
            return self.r[0]
    r = ja.actiuni_echipa(Cur(), 1)[0]
    assert (r["document"], r["document_fel"]) == ("RT nr. 114", eticheta)   # AC1020


def _rute():
    s = (RAD / "main.py").read_text(encoding="utf-8")
    return {(m.upper(), p) for m, p in re.findall(r'^@app\.(post|put|patch|delete)\(\s*"([^"]+)"', s, re.M)}


def test_AC457_1_fiecare_ruta_care_scrie_are_descrierea_ei():
    from core import jurnal_actiuni as ja
    from core.jurnal_actiuni_texte import DESCRIERI_RUTE
    rute = _rute() - ja.CLASA_I
    assert not rute - set(DESCRIERI_RUTE) - set(ja.DESCRIERI), "rute fără descriere pentru contabil (core/jurnal_actiuni_texte.py)"
    import main   # [17.5-Z25, AC1049] și deschiderile refuzate (GET) au text; ruta trebuie să existe
    toate = {(m, r.path) for r in main.app.routes for m in (getattr(r, "methods", None) or ())}
    assert not {k for k in DESCRIERI_RUTE if k not in (toate if k[0] == "GET" else rute)}, "descrieri pentru rute care nu mai există"


@pytest.mark.parametrize("ruta, text", [
    (("POST", "/tenants/{tenant_id}/stocuri/iesire"), "a înregistrat o ieșire din stoc"),
    (("POST", "/tenants/{tenant_id}/banca/reconciliere/{linie_id}/ignora"), "a ignorat linia de extras nr. 4"),
    (("POST", "/tenants"), "a adăugat o firmă"),
    (("POST", "/tenants/{tenant_id}/firma-profil/date"), "a salvat Date firmă")])
def test_AC457_1_descrierea_pe_cuvintele_contabilului(ruta, text):
    from core import jurnal_actiuni as ja
    assert ja.descriere_din_ruta(*ruta, {"tenant_id": 1, "linie_id": 4}) == text


@pytest.mark.parametrize("rand, asteptat", [
    ({"felul": "POST /tenants/{tenant_id}/stocuri/iesire", "descriere": "a ieșit din cont stocuri"}, "a înregistrat o ieșire din stoc"),
    ({"felul": "POST /tenants/{tenant_id}/facturi/{factura_id}/storno", "descriere": "a înregistrat facturi nr. 8", "document_tip": "facturi",
      "document_ref": "8", "tenant_id": 3}, "a stornat factura RT nr. 114"),
    ({"felul": "PUT /tenants/{tenant_id}/clienti/{client_id}", "descriere": "a modificat clientul nr. 7", "document_tip": "clienti", "document_ref": "7"},
     "a modificat clientul"),
    ({"felul": "GET /tenants/{tenant_id}/audit/dosar", "descriere": "a descărcat dosarul de audit"}, "a descărcat dosarul de audit"),
    ({"felul": "sistem", "descriere": "text al sistemului"}, "text al sistemului")])
def test_AC457_1_randurile_vechi_si_fara_id_intern(rand, asteptat):
    from core import jurnal_actiuni as ja
    assert ja.text_afisat(rand, {(3, "facturi", "8"): "RT nr. 114"}) == asteptat


# ── AC864.1 ─────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("stoc, chelt, propus", [("301", "607", "601"), ("302", "607", "602"), ("371", "607", None), ("301", "601", None), ("301", "711", None)])
def test_AC864_1_contul_de_consum_propus_pe_articolul_existent(stoc, chelt, propus):
    from core.stocuri_cv_api import observatii_articol
    o = [x["propus"] for x in observatii_articol({"denumire": "Orez", "um": "kg", "cont_stoc": stoc, "cont_cheltuiala": chelt}, {}) if x["fel"] == "cont_consum"]
    assert o == ([propus] if propus else [])


def test_AC864_1_contul_se_schimba_la_alegerea_contabilului(firma):
    from core import stocuri_cv_api as cv
    conn, schema = firma
    with conn.cursor() as c:
        c.execute("INSERT INTO articole(denumire, um, cont_stoc, cont_cheltuiala) VALUES ('Orez','kg','301','607') RETURNING id")
        aid = c.fetchone()[0]
    assert cv.set_cont_cheltuiala(conn, schema, aid, "601")["cont_cheltuiala"] == "601"
    with conn.cursor() as c:
        c.execute("SELECT cont_cheltuiala FROM articole WHERE id=%s", (aid,))
        assert c.fetchone()[0] == "601"
    for rau in ("371", "", "6xx", "699"):
        assert "eroare" in cv.set_cont_cheltuiala(conn, schema, aid, rau), rau
    assert cv.set_cont_cheltuiala(conn, schema, aid + 99, "601") is None


# ── AC868.1 ─────────────────────────────────────────────────────────────────────────────────────────────────
def _linie(**k):
    return dict({"status": "nou", "tip": "incasare", "suma": Decimal("3480"), "descriere": "Decontare POS raport Z 0007", "valuta": False, "alocari": {"alocari": []},
                 "cont_bancar": None, "nota_propusa": {"debit": "5121", "credit": "542", "suma": "3480", "sigur": True}}, **k)


def test_AC868_1_linia_veche_primeste_regula_de_azi():
    from core.reconciliere_api import propunere_la_zi
    n = propunere_la_zi(_linie(cont_bancar="5121.02"), {})
    assert (n["debit"], n["credit"], n["sigur"]) == ("5121.02", "5125", True)


@pytest.mark.parametrize("schimb", [{"status": "contat"}, {"alocari": {"alocari": [{"factura_id": 1, "suma": "1"}]}}, {"descriere": "Ordin de plata X"},
                                    {"nota_propusa": {"debit": "5121", "credit": "5125.01", "sigur": True}}])
def test_AC868_1_ce_nu_e_al_regulii_ramane(schimb):
    from core.reconciliere_api import propunere_la_zi
    l = _linie(**schimb)
    assert propunere_la_zi(l, {}) == l["nota_propusa"]


def test_AC868_1_contarea_vede_aceeasi_propunere(firma):
    from psycopg2.extras import RealDictCursor
    from core import reconciliere_api as rec
    conn, schema = firma
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        _profil_rd(conn)
        c.execute("INSERT INTO extras_linii(data, descriere, suma, tip, nota_propusa, alocari) VALUES ('2026-09-12','Decontare POS raport Z 7',3480,'incasare',%s,%s) RETURNING id",
                  (json.dumps({"debit": "5121", "credit": "542", "sigur": True}), json.dumps({"alocari": []})))
        lid = c.fetchone()["id"]
        assert rec._linie_cu_cont(c, schema, lid)["nota_propusa"]["credit"] == "5125"
    assert [x["nota_propusa"]["credit"] for x in rec.lista(conn, schema)] == ["5125"]


def _profil_rd(conn):
    with conn.cursor() as c:
        _profil(c, platitor_tva=True)


# ── AC614.1 ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC614_1_verdictul_validatorului_pe_fiecare_fisier(monkeypatch):
    from core import duk, uc_declaratii as uc
    monkeypatch.setattr(duk, "valideaza", lambda xml, tip, an=None, luna=None: {"stare": "valid"} if xml == "bun" else {"stare": "erori", "erori": "E1"})
    v = uc._validari_d406([("a.xml", "bun", 2026, 9), ("b.xml", "rau", 2026, 10)] + [("c%d.xml" % i, "bun", 2026, 11) for i in range(4)])
    assert [x["stare"] for x in v] == ["valid", "erori", "valid", "valid", "gri", "gri"] and v[1]["erori"] == "E1"


def test_AC614_1_ecranul_spune_verdictul_si_are_pasul_2():
    s = _js("ecrane/declaratii.js")
    out = _node("const esc=(x)=>String(x), cate=(n,a,b)=>n+' '+(n===1?a:b);\n" + _functie("ecrane/declaratii.js", "verdictD406") + """
      console.log(JSON.stringify([verdictD406([{stare:"valid"}]), verdictD406([{stare:"erori",nume:"b",erori:"E1"}]), verdictD406([]), verdictD406([{stare:"valid"},{stare:"gri",nume:"c"}])]))""")
    assert "fără erori" in out[0] and "E1" in out[1] and "nu a fost verificat" in out[2] and out[3].count("1 din 2 fișiere") == 1
    assert 'nav.mergi("Declarații", (c) => pas2D406(c, nav, cerere))' in s


# ── ecrane: texte, ordine, ajutor ───────────────────────────────────────────────────────────────────────────
def test_AC857_1_textul_inchiderii_la_asociatie():
    f = _functie("ecrane/date_firma.js", "_blocInchidere121")
    ong, srl, pfa = _node("const selectDaNu=()=>'';\n" + f + """
      console.log(JSON.stringify([_blocInchidere121({profil:{baza_contabila:"ONG"}},false), _blocInchidere121({profil:{}},false), _blocInchidere121({profil:{}},true)]))""")
    assert "1211" in ong and "1213" in ong and "7xx = 121 " not in ong and "7xx = 121 " in srl and pfa == ""
    assert "închiderea lunii o cere" not in _js("ecrane/firme.js")


def test_AC863_1_regimul_nonprofit_in_vectorul_din_import():
    s = _js("ecrane/migrare.js")
    assert 'data-v="nonprofit"' in s and "ong: sv.ong === true" in s


def test_AC945_sursa_notei_are_nume():
    from core.note_derivate import UNDE
    s = _js("ecrane/firme.js")
    b = s[s.index("const NUME_SURSA = {"):]
    chei = set(re.findall(r"(\w+): \"", b[:b.index("};")]))
    assert chei == set(UNDE) and 'text: "din " + (der.fel ||' not in s


def test_AC976_verdictul_bilantului_sub_actiuni():
    s = _js("ecrane/firme.js")
    assert s.index('<div id="bl-rez"') < s.index('<div id="bl-precedent"')


def test_AC869_1_legaturile_productiei_in_card():
    s = _js("ecrane/operatiuni_ecran.js")
    i = s.index('<div id="op-productie-legaturi"')
    assert s.index('<div class="bara-fixa">', i) - i < 300, "câmpurile producției stau înaintea barei de jos, nu în ea"


def test_AC943_sectiunea_datelor_firmei_are_zona_ei():
    s = _js("ecrane/date_firma.js")
    i = s.index('data-zona-derulare')
    assert i < s.index('${panou("firma"') and s.index('${panou("istoric"') < s.index('<div class="bara-fixa"><div id="df-msg">')


def test_AC947_ferestrele_au_ajutor_existent():
    s = _js("navigator.js")
    b = s[s.index("const AJUTOR_FEREASTRA = ["):]
    per = dict(re.findall(r'\["([^"]+)", "(F\d{3})"\]', b[:b.index("];")]))
    with open(RAD / "FUNCTIONALITATI.csv", encoding="utf-8-sig") as f:
        cu_ajutor = {r["ID"] for r in csv.DictReader(f) if (r["ajutor"] or "").strip()}
    assert not set(per.values()) - cu_ajutor
    assert {"Model factură", "Audit", "Alege facturile", "Conturile bancare ale firmei", "De unde vin cifrele"} <= set(per)


def test_AC984_descrierile_operatiunilor_au_diacritice():
    lex = json.loads((RAD / "core" / "lexicon_diacritice.json").read_text(encoding="utf-8"))
    rele = []
    for n in ast.walk(ast.parse((RAD / "core" / "uc_tenants.py").read_text(encoding="utf-8"))):
        if not (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in ("d0", "descr", "desc") for t in n.targets)):
            continue
        for c in ast.walk(n.value):
            if isinstance(c, ast.Constant) and isinstance(c.value, str) and " " in c.value.strip():
                rele += [w for w in re.findall(r"[A-Za-z]{4,}", c.value) if lex.get(w.lower(), w.lower()) != w.lower()]
    assert not rele, rele


def test_AC872_1_partida_simpla_fara_conturi_pe_ecran():
    s = _js("ecrane/facturi_ecran.js")
    f = s[s.index("function primitaDetaliu("):s.index("function sumaCuMoneda(")]
    assert 'campNatura("pr-natura"' in f and "faraTva" in f and "if (!simpla) butonNota(" in f
    d = _js("ecrane/date_firma.js")
    assert '${pfa ? "" : `<label class="camp" for="df-cont_venit">' in d
    assert "numeNota" in _js("ecrane/firme.js")


# ── ecran, în browser ───────────────────────────────────────────────────────────────────────────────────────
def test_AC853_1_documentul_emis_nu_se_mai_modifica(pagina):
    pagina.set_content("""<div id="c"><div id="em-fila-factura"><input id="a"><select id="b"><option>x</option></select><button id="l">+</button></div>
      <div id="em-fila-tva"><input id="d"></div><div id="em-rezultat"><button id="n">Factură nouă</button></div></div>""")
    r = pagina.evaluate("(f) => { const fn = eval('(' + f + ')'); const c = document.getElementById('c'); fn(c);"
                        " return [...c.querySelectorAll('input,select,button')].map((e) => [e.id, e.disabled]).concat([['emisa', c.dataset.emisa]]); }",
                        _functie("ecrane/emitere_ecran.js", "ingheataDocumentul"))
    assert dict(map(tuple, r)) == {"a": True, "b": True, "l": True, "d": True, "n": False, "emisa": "1"}


def test_AC789_1_seria_fara_separator_si_la_deschidere():
    """„Seria F3X- · nr. 43” la deschiderea emiterii; după schimbarea datei, „F3X”: aceeași formă în amândouă."""
    s = _js("ecrane/emitere_ecran.js")
    assert "Seria <b>${esc(num.serie)}</b>" not in s and s.count('Seria <b>${esc(numarCuSerie(n') == 2


def test_AC784_1_titlul_listei_apare_o_singura_data():
    s = (RAD / "static/js/ecrane/firme.js").read_text(encoding="utf-8")
    zona = s[s.index("async function ecranAccesClient("):s.index("function randeazaFormular()", s.index("async function ecranAccesClient("))]
    m = re.search(r'id="ac-lista"[^>]*data-titlu="([^"]+)"', zona)
    assert m and m.group(1) != "Conturi client" and zona.count("Conturi client") == 1


# ── AC1008: comodatul restituit se alege din bunurile primite ────────────────────────────────────────────────
def test_AC1008_bunurile_in_comodat_nerestituite(firma):
    from core import extrabilant, repo_operatiuni
    conn, schema = firma
    with conn.cursor() as c:
        for zi, sens, suma, doc in (("2026-09-01", "D", 1000, "Utilaj 7"), ("2026-09-02", "D", 500, "Laptop"), ("2026-09-03", "C", 400, "Utilaj 7"),
                                    ("2026-09-04", "C", 500, "Laptop"), ("2026-09-05", "D", 50, None)):
            extrabilant.scrie(c, schema, zi, "8038", sens, suma, "proba", document=doc)
        r = [(d, s) for d, s, _zi in repo_operatiuni.bunuri_in_comodat(c, schema)]
    assert r == [("Utilaj 7", Decimal("600.00")), ("", Decimal("50.00"))]


def test_AC1008_bunul_se_scrie_la_primire_si_se_alege_la_restituire():
    s = _js("ecrane/operatiuni_ecran.js")
    assert re.search(r'C\("bun_primit", "Bunul primit", "text", .*val: "primire"', s)
    assert re.search(r'C\("bun_restituit", "Bunul restituit", "bun_comodat", .*val: "restituire"', s)


def test_AC452_1_borderoul_are_butoanele_lui():
    s = _js("ecrane/facturi_ecran.js")
    assert '? "Șterge borderoul" : "Șterge factura"' in s
    assert 'opt.client || emisa || !eFactura ? "" : `<button data-actiune="POST /tenants/{tenant_id}/facturi/{factura_id}/corectie-tva"' in s


# ── AC1009: vânzarea din turism cu explicația contabilului rămâne în jurnalul marjei ─────────────────────────
@pytest.mark.parametrize("text", [None, "", "Pachet Grecia, familia Pop", "x" * 300, "Pachet (art. 311)"])
def test_AC1009_explicatia_poarta_articolul(text):
    from core.uc_tenants import descriere_turism
    d = descriere_turism(text, "marja")
    assert "art. 311" in d and len(d) <= 200 and d.count("art. 311") == 1
    if text and len(text) < 100:
        assert d.startswith(text)


# ── AC1011: adresa partenerului cu fișă se poate corecta ─────────────────────────────────────────────────────
def test_AC1011_adresa_se_editeaza_si_la_fisa_existenta():
    s = _js("ecrane/clienti_ecran.js")
    assert '${felNou ? `<label class="camp"><span class="camp-eticheta">Adresa' not in s and 'id="pp-e-adresa"' in s
    assert 'const date = { nume, adresa: q("adresa").value.trim()' in s


def test_AC1011_adresa_se_scrie_si_se_goleste(firma):
    from core import clienti_api
    conn, schema = firma
    fid = clienti_api.creeaza_furnizor(conn, nume="Furnizor Test SRL", cui="14399840", adresa="Str. Veche 1", oras="Cluj-Napoca", judet="CJ")["furnizor_id"]
    for noua in ("Str. Nouă 2", ""):
        assert clienti_api.actualizeaza_furnizor(conn, fid, nume="Furnizor Test SRL", adresa=noua)["ok"]
        with conn.cursor() as c:
            c.execute("SELECT COALESCE(adresa, '') FROM furnizori WHERE id = %s", (fid,))
            assert c.fetchone()[0] == noua


def test_AC868_1_taxele_si_transferul_raman_ca_la_import():
    from core.reconciliere_api import propunere_la_zi
    taxe = {"debit": "4315", "credit": "5121", "suma": "500", "sigur": True, "repartizare_taxe": {"4315": "300", "4316": "200"}}
    l = {"status": "nou", "tip": "plata", "suma": Decimal(500), "descriere": "Contributii si impozit salarii 11/2026 cont unic 5503"}
    from datetime import date
    assert propunere_la_zi(dict(l, nota_propusa=taxe), {})["sigur"] is False
    context = {"miscari_taxe": [("4315", date(2026, 10, 31), 300, 0), ("4316", date(2026, 10, 31), 200, 0)]}
    recitita = propunere_la_zi(dict(l, data=date(2026, 11, 25), nota_propusa=taxe), context)
    assert recitita["sigur"] and recitita["repartizare_taxe"] == {"4315": "300.00", "4316": "200.00"}
    intern = {"debit": "581", "credit": "5121", "suma": "500", "sigur": True}
    assert propunere_la_zi(dict(l, descriere="Transfer intern", nota_propusa=intern), {}) is intern


# ── AC1013–AC1015: găsite la retestul lotului 17.5-Z22 ─────────────────────────────────────────────────────
def _avans(conn, schema, **k):
    from core import casa_api
    op = dict({"data": "2026-12-10", "categorie": "incasare_client", "suma": "150", "partener": "Client Proba", "cui": "123456"}, **k)
    return casa_api.semnale(conn, schema, op)["avans"]["mesaj"]


def test_AC1013_avansul_din_casa_nu_cere_a_doua_factura(firma):
    conn, schema = firma
    with conn.cursor() as c:
        _profil(c)
        fid = _factura(c, "1", "2026-12-01", 100)
    for m in (_avans(conn, schema, avans=True), _avans(conn, schema, facturi=[{"factura_id": fid, "suma": "100"}])):
        assert "aplicația emite factura de avans" in m and "nu o emite separat" in m and "Emite factura" not in m, m
    fara = _avans(conn, schema)   # fără bifă nu se emite nimic singur: mesajul spune ce se bifează și termenul
    assert "Bifează «Avans, fără factură»" in fara and "15.01.2027" in fara, fara


def test_AC1013_dupa_salvare_mesajul_numeste_factura_emisa(monkeypatch):
    from core import avans_bancar, casa_api, uc_tenants
    op = {"id": 4, "avans": True, "factura_id": None, "suma": "150.00"}
    monkeypatch.setattr(casa_api, "adauga", lambda *a: {"operatiuni": [op], "avans": {"suma": "150.00", "mesaj": "înainte"}})
    monkeypatch.setattr(avans_bancar, "documenteaza_numerar",
                        lambda conn, schema, corp, i: i.update(factura_id=44, factura_avans={"id": 44, "serie": "RT", "numar": "122"}))
    monkeypatch.setattr(uc_tenants, "chitante_pe_incasare", lambda *a: [])

    class Cx:
        autocommit = False
        def cursor(self): return self
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, *a): return None
    m = uc_tenants._scrie_casa_cu_documente(Cx(), "s", {}, "CH")["avans"]["mesaj"]
    assert m.startswith("Factura de avans RT nr. 122 a fost emisă pentru 150,00 lei"), m


@pytest.mark.parametrize("tip,cuvant", [("proforma", "Proforma nu e factură"), ("aviz", "Avizul nu e factură")])
def test_AC1014_proforma_si_avizul_nu_se_storneaza(firma, tip, cuvant):
    from core import facturi_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c)
        fid = _factura(c, "2", "2026-12-01", 242, tip=tip, serie="PF")
        with pytest.raises(ValueError) as e:
            facturi_api.storneaza(conn, fid)
        assert cuvant in str(e.value)
        c.execute("SELECT count(*) FROM facturi")
        assert c.fetchone() == (1,)


def test_AC1014_ecranul_nu_ofera_stornarea_si_nici_de_preluat():
    s = _js("ecrane/facturi_ecran.js")
    buton = next(r for r in s.splitlines() if 'id="fd-storno"' in r)
    assert 'f.tip === "proforma" || f.tip === "aviz" ? ""' in buton
    assert '"-ul."' not in s
    stare = s[s.index("const statusTxt"):s.index("const stornata")]
    assert stare.index('f.tip === "proforma"') < stare.index("STATUS_ETICHETA[f.status]")


@pytest.mark.parametrize("modul,antet,rand,necitita", [
    ("salariati", "Nume,Prenume,CNP,Data angajare,Culoare preferata", "Pop,Ana,2900101410013,2026-01-05,verde", "Culoare preferata"),
    ("articole", "Denumire,UM,Cantitate,Pret,Cont stoc,Raft", "Surub,buc,1,2,371,R1", "Raft"),
    ("mijloace_fixe", "Denumire,Valoare,Durata,Data PIF,Gestionar", "Masina,10000,60,2024-01-05,Popa", "Gestionar"),
    ("retete", "Reteta,Pret,Ingredient,Cantitate,Bucatar", "Supa,10,Apa,1,Ion", "Bucatar"),
    ("istoric_declaratii", "Tip,An,Luna,Data depunere,Operator", "D300,2026,5,2026-06-20,Ion", "Operator"),
])
def test_AC1015_importul_spune_coloanele_necitite(modul, antet, rand, necitita):
    import importlib
    m = importlib.import_module("core.%s_import_api" % modul)
    necitite = []
    assert m.extrage(("%s\n%s\n" % (antet, rand)).encode(), "a.csv", necitite=necitite)
    assert necitite == [necitita]


def test_AC1015_registrul_si_partenerii_spun_coloanele_necitite():
    from core import rip_migrare_api, solduri_parteneri_api
    a, b = [], []
    assert rip_migrare_api.extrage(b"Data,Tip,Explicatie,Suma,Casier\n2026-01-05,incasare,vanzare,10,Ion\n", "a.csv", necitite=a)
    assert solduri_parteneri_api.extrage(b"Cont,CUI,Denumire,Debit,Credit,Agent\n4111,14399840,Dante,10,0,Ion\n", "a.csv", necitite=b)
    assert (a, b) == (["Casier"], ["Agent"])


def test_AC1015_fiecare_previzualizare_le_arata():
    s = _js("ecrane/migrare.js")
    corp = s[s.index("function _casetaInlocuire"):]
    assert "_casetaNecitite(date)" in corp[:200]
    fara = [r.strip() for r in s.splitlines() if "${_casetaFirma(date)}" in r and "_casetaInlocuire(date)" not in r and "_casetaNecitite(date)" not in r]
    assert fara == []
    for f in ("core/uc_tenants.py", "main.py"):
        assert '"coloane_necitite": necitite' in (RAD / f).read_text(encoding="utf-8")


# ── AC1016: Planul de conturi ținea pagina blocată 18 s, iar două observatoare se chemau la nesfârșit ──────────
def _pagina_aplicatiei(pagina):
    """Navigatorul, cadrul și piesele reale, pe o pagină goală; nicio cerere nu pleacă din calculator."""
    tip = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}

    def raspunde(route):
        cale = route.request.url.split("//", 1)[1].split("/", 1)[1].split("?")[0].split("#")[0]
        f = RAD / cale
        if cale == "":
            return route.fulfill(content_type="text/html", body='<!doctype html><link rel="stylesheet" href="/static/stil.css"><div id="app"></div>')
        if cale.startswith("static/") and f.is_file():
            return route.fulfill(content_type=tip.get(f.suffix, "application/octet-stream"), body=f.read_bytes())
        if cale.endswith("/plan-conturi"):
            conturi = [{"simbol": str(1000 + i), "denumire": "Contul de probă numărul %d" % i, "sintetic": None, "folosit": i % 9 == 0} for i in range(583)]
            return route.fulfill(content_type="application/json", body=json.dumps({"conturi": conturi}))
        return route.fulfill(status=200, content_type="application/json", body="{}")
    pagina.route("**/*", raspunde)
    pagina.goto("http://proba.test/")


def test_AC1016_planul_de_conturi_nu_blocheaza_pagina(pagina):
    _pagina_aplicatiei(pagina)
    r = pagina.evaluate("""async () => {
      const { creeazaNavigator } = await import('/static/js/navigator.js');
      const { deschideFirma } = await import('/static/js/ecrane/firme.js');
      const nav = window._navGlobal = creeazaNavigator(document.querySelector('#app'), (z) => { z.innerHTML = '<p>acasă</p>'; });
      const pauza = (n) => new Promise((g) => setTimeout(g, n));
      deschideFirma({ id: 1, nume: 'Proba SRL', cui: '14399840', regim_contabil: 'dubla', tip_firma: 'srl' }, nav);
      await pauza(800);
      const apasa = (t) => { const b = [...document.querySelectorAll('button')].find((x) => x.textContent.trim().startsWith(t)); b.click(); };
      if (![...document.querySelectorAll('button')].some((x) => x.offsetParent && x.textContent.trim().startsWith('Plan de conturi'))) { apasa('Contabilitate'); await pauza(300); }
      const t0 = performance.now();
      apasa('Plan de conturi');
      while (!document.querySelector('#pcf-lista .pf-frand, #pcf-lista [data-sterge]') && performance.now() - t0 < 60000) await pauza(20);
      const corp = document.querySelector('#pcf-lista').closest('.fereastra-corp');
      const cadru = () => new Promise((g) => requestAnimationFrame(() => requestAnimationFrame(g)));
      for (let i = 0; i < 6; i++) await cadru();
      const ms = performance.now() - t0;
      let schimbari = 0;
      const o = new MutationObserver((l) => { schimbari += l.length; });
      o.observe(corp, { childList: true, subtree: true, attributes: true });
      await new Promise((g) => setTimeout(g, 700));
      o.disconnect();
      return { ms, schimbari, randuri: corp.querySelectorAll('[data-sterge]').length };
    }""")
    assert r["randuri"] == 583
    assert r["ms"] < 4000, r          # înainte: 18 s pe iconta.eu, câte o dispunere pe fiecare rând
    assert r["schimbari"] == 0, r     # înainte: cadrul și navigatorul se chemau la fiecare cadru


def test_AC1016_ce_sta_in_detalii_inchise_e_ascuns_summary_nu(pagina):
    f = _functie("ds_piese.js", "inDetaliiInchise")
    pagina.set_content('<details id="a"><summary><b id="s">x</b></summary><button id="b">y</button><details open><summary id="i">z</summary></details></details>'
                       '<details open><summary>x</summary><button id="d">y</button></details>')
    assert pagina.evaluate("() => {%s\nreturn ['s','b','i','d'].map((x) => inDetaliiInchise(document.getElementById(x)));}" % f) == [False, True, True, False]


@pytest.mark.parametrize("refuz_initial", [False, True])
def test_AC1017_propunerea_cotei_se_cere_o_singura_data(pagina, refuz_initial):
    _pagina_aplicatiei(pagina)
    cereri = []
    def propune(route):
        cereri.append(1)
        if refuz_initial and len(cereri) == 1:
            return route.fulfill(status=503, content_type="application/json", body="{}")
        return route.fulfill(content_type="application/json", body=json.dumps({"ok": True, "cota": 21, "justificare": "proba"}))

    pagina.route("**/produse/potriveste", propune)
    pagina.route("**/tenants/1/produse", lambda r: r.fulfill(content_type="application/json", body=json.dumps(
        {"produse": [{"id": None, "articol_id": 7, "denumire": "Marfa X", "um": "buc", "din_stoc": True, "cota_tva": None}], "categorii_tva": [], "categorii_331": []})))
    pagina.evaluate("""async () => { localStorage.setItem('iconta_user', JSON.stringify({ rol: 'administrator' }));
      const m = await import('/static/js/ecrane/produse_ecran.js'); const c = document.createElement('div'); document.body.append(c);
      for (let i = 0; i < 3; i++) { await m.randeazaProduse(c, { inapoi() {} }, 1); await new Promise((g) => setTimeout(g, 150)); }
      window._text = c.innerText; }""")
    assert len(cereri) == (2 if refuz_initial else 1), len(cereri)
    assert "Cota propusă automat" in pagina.evaluate("() => window._text")


def test_AC1018_registrul_fiscal_se_deschide_pe_anul_cu_date(pagina):
    _pagina_aplicatiei(pagina)
    ani = []

    def registru(r):
        an = re.search(r"an=(\d+)", r.request.url)[1]
        ani.append(int(an))
        if len(ani) == 1 or int(an) < ani[0] + 1:
            return r.fulfill(status=422, content_type="application/json", body=json.dumps({"detail": {"motiv": "rulajele anului nu sunt acoperite"}}))
        return r.fulfill(content_type="application/json", body=json.dumps({"an": int(an), "temei": "t", "temei_completitudine": "t", "corp": {"sectiuni": []}}))
    pagina.route("**/registru-evidenta-fiscala?*", registru)
    text = pagina.evaluate("""async () => {
      const { creeazaNavigator } = await import('/static/js/navigator.js');
      const { deschideFirma } = await import('/static/js/ecrane/firme.js');
      const nav = window._navGlobal = creeazaNavigator(document.querySelector('#app'), (z) => { z.innerHTML = '<p>acasă</p>'; });
      const pauza = (n) => new Promise((g) => setTimeout(g, n));
      deschideFirma({ id: 1, nume: 'Proba SRL', cui: '14399840', regim_contabil: 'dubla', tip_firma: 'srl' }, nav);
      await pauza(800);
      const b = (t) => [...document.querySelectorAll('button')].find((x) => x.offsetParent && x.textContent.trim().startsWith(t));
      if (!b('Registrul de evidență fiscală')) { b('Registre').click(); await pauza(300); }
      b('Registrul de evidență fiscală').click(); await pauza(900);
      const an = document.querySelector('#rf-an').value, t = document.querySelector('.fereastra-overlay').innerText;
      const c = document.querySelector('#rf-an'); c.value = String(Number(an) - 1); c.dispatchEvent(new Event('change')); await pauza(900);
      return { an, refuz: t.includes('Nu s-a putut întocmi'), dupa: document.querySelector('#rf-an').value, refuzDupa: document.querySelector('.fereastra-overlay').innerText.includes('Nu s-a putut întocmi') };
    }""")
    assert ani[1] == ani[0] + 1 and text["an"] == str(ani[1]) and not text["refuz"], (ani, text)
    assert text["dupa"] == str(ani[0]) and text["refuzDupa"], (ani, text)   # anul ales de contabil rămâne, cu refuzul lui


@pytest.mark.parametrize("corp_refolosit", [False, True])
def test_AC1019_raspunsul_intarziat_al_declaratiei_parasite_nu_se_deseneaza(pagina, corp_refolosit):
    _pagina_aplicatiei(pagina)
    erori, tinute = [], []
    pagina.on("pageerror", lambda e: erori.append(str(e)))
    pagina.route("**/declaratii/tipuri?*", lambda r: r.fulfill(content_type="application/json", body=json.dumps(
        {"tipuri": ["d300", "d394"], "periodicitate": {"d300": "lunar", "d394": "lunar"}, "datorate": []})))
    pagina.route("**/valideaza", lambda r: tinute.append(r))
    r = pagina.evaluate("""async (refolosit) => {
      const m = await import('/static/js/ecrane/declaratii.js');
      const corp = window._corp = () => { const c = document.createElement('div'); document.body.append(c); return c; };
      const nav = { mergi(t, f) { f(window._a, nav); }, inapoi() {}, deschide(t, f) { f(corp(), nav); }, setInapoi() {} };
      const firma = { tenant_id: 1, nume: 'Proba SRL' }, pauza = (n) => new Promise((g) => setTimeout(g, n));
      const a = window._a = corp();
      await m.randeazaDeclaratii(a, nav, firma, { tenant_id: 1, tip: 'd300', an: 2026, luna: 10 });
      await pauza(200);
      const tip = [...a.querySelectorAll('select')].find((x) => [...x.options].some((o) => /d300/i.test(o.value)));
      tip.value = 'd300'; tip.dispatchEvent(new Event('change', { bubbles: true })); await pauza(200);
      a.querySelector('#dec-continua').click();
      await pauza(200);
      const inZbor = a.innerText.includes('Se generează D300');
      if (refolosit) {
        a.textContent = "Înapoi la alegerea perioadei";
        window._b = a; window._inainte = a.innerHTML;
        return inZbor;
      }
      a.remove();   // contabilul iese și deschide altă declarație
      const b = window._b = corp(); await m.randeazaDeclaratii(b, nav, firma, { tenant_id: 1, tip: 'd394', an: 2026, luna: 10 });
      await pauza(200);
      window._inainte = b.innerHTML;
      return inZbor || a.innerText.slice(0, 900);
    }""", corp_refolosit)
    assert r is True and len(tinute) == 1, (r, len(tinute))
    tinute[0].fulfill(content_type="application/json", body=json.dumps({"stare": "valid", "avertismente": []}))
    pagina.wait_for_timeout(300)
    assert pagina.evaluate("() => window._b.innerHTML === window._inainte")
    assert erori == [], erori


def test_AC1021_refuzul_bonului_numeste_factura_ca_in_istoric(firma):
    from core import facturi_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c)
        fid = _factura(c, "F1A13", "2026-10-22", 121, serie="F1A")
        c.execute("UPDATE facturi SET bon_fiscal_nr='0002', bon_fiscal_data='2026-10-22' WHERE id=%s", (fid,))
    with pytest.raises(ValueError) as e:
        facturi_api._verifica_bon_unic(conn, "0002", date(2026, 10, 22), False)
    assert "are deja factura F1A nr. 13." in str(e.value), str(e.value)


def test_AC1022_inventarul_intreaba_de_plata_nelegata_de_aceeasi_suma(firma):
    from core import rip_api
    from core.test_regresii_17_5_Z20 import _rip
    conn, schema = firma
    with conn.cursor() as c:
        _factura(c, "MF-P5", "2026-10-15", 4800, directie="primita", serie=None)
        _factura(c, "F-13", "2026-12-01", 1800, directie="primita", serie=None)
        _rip(c, "2026-10-15", "plata", 4800, "EX-010")
        _rip(c, "2026-11-01", "plata", 1800, "EX-011")   # înaintea facturii F-13: nu e plata ei
        r = {x["document"]: x for x in rip_api._documente_nestinse(c, schema, "primita", date(2026, 12, 31))}
    assert r["MF-P5"]["posibila"] == {"data": "2026-10-15", "document": "EX-010"} and r["MF-P5"]["rest"] == 4800   # restul nu se schimbă singur
    assert "posibila" not in r["F-13"]
    assert "x.posibila" in _js("ecrane/rip_ecran.js")
