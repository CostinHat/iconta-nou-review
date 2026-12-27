"""Probele lotului 17.5-Z20: fiecare poziție are o probă care pică pe E (codul de dinainte) și trece după reparație."""
import json
import os
import re
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg2
import pytest

from core import db, tenant_provisioning

RAD = Path(__file__).resolve().parents[1]
JS = RAD / "static" / "js"


@pytest.fixture
def firma():
    schema = "z20_test_" + uuid4().hex[:20]
    conn = psycopg2.connect(db.dsn_din_config(db.config_din_env()), connect_timeout=5)
    try:
        with conn.cursor() as c:
            c.execute("SELECT current_database()")
            assert c.fetchone() == ("iconta_test",)
            c.execute(tenant_provisioning.parametrizeaza_template((RAD / "tenant_template.sql").read_text(), schema))
            c.execute(f"SET LOCAL search_path TO {schema}, public")
        yield conn, schema
    finally:
        conn.rollback()
        conn.close()


def _nota(c, zi, linii, status="validata", sursa="manual"):
    c.execute("INSERT INTO inregistrari(data, descriere, sursa, status, document_ref) VALUES (%s,'proba',%s,'ciorna','DOC 1') RETURNING id", (zi, sursa))
    nid = c.fetchone()[0]
    for d, cr, s in linii:
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s,%s,%s,%s)", (nid, d, cr, s))
    if status == "validata":
        c.execute("UPDATE inregistrari SET status='validata' WHERE id=%s", (nid,))
    return nid


def _sold(c, cont, d, cr, zi, rul=None):
    c.execute("INSERT INTO solduri_initiale(cont, sold_debitor, sold_creditor, data_referinta) VALUES (%s,%s,%s,%s) RETURNING id", (cont, d, cr, zi))
    i = c.fetchone()[0]
    if rul:
        c.execute("UPDATE solduri_initiale SET si_an_debit=0, si_an_credit=0, rulaj_an_debit=%s, rulaj_an_credit=%s WHERE id=%s", (*rul, i))


def _profil(c, **k):
    c.execute("SELECT 1 FROM firma_profil WHERE id=1")
    if not c.fetchone():
        c.execute("INSERT INTO firma_profil(id, nume, cui) VALUES (1, 'Proba SRL', '14399840')")
    for col, v in k.items():
        c.execute(f"UPDATE firma_profil SET {col}=%s WHERE id=1", (v,))


def _factura(c, numar, zi, total, directie="emisa", tip="factura", serie="F", cui="123456"):
    c.execute("INSERT INTO facturi(serie, numar, data_emitere, total, tva, total_lei, tva_lei, moneda, directie, tip, status, tert_nume, tert_cui) "
              "VALUES (%s,%s,%s,%s,0,%s,0,'RON',%s,%s,'emisa','Client Proba',%s) RETURNING id", (serie, numar, zi, total, total, directie, tip, cui))
    return c.fetchone()[0]


def _node(modul_text):
    """Rulează un modul Node (funcția luată din fișierul ecranului) și întoarce ieșirea JSON."""
    r = subprocess.run([shutil.which("node"), "--input-type=module", "-e", modul_text], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _functie(fisier, nume):
    s = (JS / fisier).read_text(encoding="utf-8")
    i = re.search(r"(?:export )?(?:async )?function %s\(" % nume, s).start()
    j = s.index("\n}\n", i) + 2
    return s[i:j].replace("export ", "", 1)


# ── cifre ──────────────────────────────────────────────────────────────────────────────────────────────
def test_AC848_1_plafonul_cuprinde_rulajele_preluate(firma):
    from core import facturi_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c, platitor_tva=False)
        _sold(c, "704", 0, 0, "2026-10-31", (0, 300000))
        _sold(c, "758", 0, 0, "2026-10-31", (0, 9999))
        _sold(c, "5121", 100, 0, "2026-10-31", (100, 0))
        _factura(c, "1", "2026-10-15", 5000)    # înaintea preluării: e deja în rulaj
        _factura(c, "2", "2026-11-05", 94000)
    p = facturi_api.plafon_scutire_la(conn, date(2026, 11, 20))
    assert p["baza"] == "394000.00" and "31.10.2026" in p["sursa"] and p["lipsa"] is None
    assert facturi_api.plafon_scutire_la(conn, date(2026, 10, 20))["baza"] == "5000.00"


def test_AC848_1_fara_rulaje_se_spune(firma):
    from core import facturi_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c, platitor_tva=False)
        _sold(c, "5121", 100, 0, "2026-10-31")
        _factura(c, "2", "2026-11-05", 94000)
    p = facturi_api.plafon_scutire_la(conn, date(2026, 11, 20))
    assert p["baza"] == "94000.00" and "31.10.2026" in p["lipsa"]
    js = (JS / "ecrane/emitere_ecran.js").read_text(encoding="utf-8")
    assert "plafonScutire.lipsa" in js


def _rip(c, zi, tip, suma, numar=None, banca=None, casa=None, status="validata", metoda="banca"):
    c.execute("INSERT INTO rip_operatiuni(data_operatiune, tip, document_numar, explicatie, suma, metoda, banca_linie_id, casa_operatiune_id, categorie, "
              "deductibilitate, status) VALUES (%s,%s,%s,'x',%s,%s,%s,%s,%s,%s,%s)",
              (zi, tip, numar, suma, metoda, banca, casa, "activitate" if tip == "incasare" else "cheltuiala_deductibila",
               None if tip == "incasare" else "integral", status))


def _linie_extras(c, zi, suma, alocari, status="contat"):
    c.execute("INSERT INTO extras_linii(data, descriere, suma, tip, status, alocari, referinta) VALUES (%s,'op',%s,'incasare',%s,%s,'REF') RETURNING id",
              (zi, suma, status, json.dumps({"alocari": alocari})))
    return c.fetchone()[0]


def test_AC874_1_incasarea_din_banca_stinge_factura(firma):
    from core import rip_api
    conn, schema = firma
    with conn.cursor() as c:
        a, b, d = _factura(c, "101", "2026-11-02", 1000), _factura(c, "102", "2026-11-03", 500), _factura(c, "103", "2026-11-04", 300)
        lin = _linie_extras(c, "2026-11-10", 1200, [{"factura_id": a, "suma": 1000}, {"factura_id": b, "suma": 200}])
        _rip(c, "2026-11-10", "incasare", 1200, "101", banca=lin)          # numărul coincide cu F101: nu se numără a doua oară
        _rip(c, "2026-11-11", "incasare", 100, "103")                       # scrisă de mână, după numărul facturii
        g = _factura(c, "104", "2026-11-05", 400)
        c.execute(
            "INSERT INTO inregistrari(data, descriere, sursa, status, document_ref, factura_id) VALUES ('2026-11-12','x','casa','ciorna','DI 1',%s) RETURNING id", (g,))
        nid = c.fetchone()[0]
        c.execute("INSERT INTO casa_operatiuni(data, tip, categorie, document, suma, inregistrare_id) VALUES ('2026-11-12','incasare','incasare_client','DI 1',150,%s) RETURNING id", (nid,))
        _rip(c, "2026-11-12", "incasare", 150, "104", casa=c.fetchone()[0], metoda="numerar")   # legată din Casă; numărul coincide, se scade o dată
        rest = {x["factura_id"] if "factura_id" in x else x.get("id"): Decimal(str(x["rest"]))
                for x in rip_api._documente_nestinse(c, schema, "emisa", date(2026, 12, 31))}
    assert sorted(rest.values()) == [Decimal("200"), Decimal("250"), Decimal("300")], rest


def test_AC901_1_AC998_cash_din_registru(firma):
    from core import uc_cabinet
    conn, schema = firma
    with conn.cursor() as c:
        _profil(c, tip_firma="pfa")
        _rip(c, "2025-12-20", "incasare", 1000)
        _rip(c, "2026-11-05", "incasare", 5000)
        _rip(c, "2026-11-30", "plata", 800)
        _rip(c, "2026-11-30", "incasare", 77, status="ciorna")
        _rip(c, "2026-12-01", "incasare", 9)
    k = uc_cabinet._kpi_rjip(conn, schema, 2026, 11)
    assert k["cash"] == 5200.0 and k["venit_net"] == 4200.0


def test_AC978_inventarul_fara_venituri_si_cheltuieli(firma):
    from core import registru_inventar
    conn, schema = firma
    with conn.cursor() as c:
        _nota(c, "2026-11-05", [("4111", "704", 1000), ("628", "401", 300)])
    r = registru_inventar.solduri_de_pornire(conn, schema, 2026, 12)
    conturi = re.findall(r"'cont': '(\d+)'", repr(r)) or re.findall(r"\b(4111|704|628|401)\b", repr(r))
    assert "4111" in conturi and "401" in conturi and "704" not in conturi and "628" not in conturi


def test_AC989_soldurile_verificarilor_fara_ciorne(firma):
    from core import repo_main
    conn, schema = firma
    with conn.cursor() as c:
        _nota(c, "2026-11-05", [("5311", "707", 928)])
        _nota(c, "2026-11-06", [("401", "5311", 2011.33)], status="ciorna")
        randuri = repo_main.select_inregistrari_linii(c, schema, date(2026, 12, 1))
    assert [(x[0], x[1], str(x[2])) for x in randuri] == [("5311", "707", "928.00")]


def test_AC991_sporul_sub_75_refuzat():
    from core import elemente_salariale as es
    def mesaje(spor):
        r = es.valideaza({"tip": "ore_suplimentare", "ore": "8", "spor_procent": spor})
        return [x["mesaj"] for x in r[1] if x["camp"] == "spor"]
    assert "75%" in mesaje("50")[0] and "50%" in mesaje("50")[0]
    assert "74,99%" in mesaje("74.99")[0]
    assert mesaje("75") == [] and mesaje("100") == []


def test_AC999_partida_simpla_fara_comparatie_de_amortizare(firma):
    from core import control_incrucisat
    conn, schema = firma
    with conn.cursor() as c:
        _profil(c, tip_firma="srl")
        c.execute("INSERT INTO mijloace_fixe(cod, denumire, valoare, dnf_luni, data_pif) VALUES ('1','Laptop',6000,36,'2026-08-10')")
        assert control_incrucisat._pereche_amortizare(conn, schema, 2026, 11), "la partida dublă diferența se spune"
        _profil(c, tip_firma="pfa")
    assert control_incrucisat._pereche_amortizare(conn, schema, 2026, 11) == []


def test_AC979_AC981_garzile_trec():
    # [17.5-T] stabilizat: garda spune ce a rulat; fără aserțiuni proprii poarta o clasifică «test nou fără aserțiuni» (17.5-Z22, poarta 1 pe 066f4373)
    from core import test_refuz_generator_422, test_rotunjire_explicita
    rulate = {}
    for m in (test_rotunjire_explicita, test_refuz_generator_422):
        for n in dir(m):
            f = getattr(m, n)
            if n.startswith("test_") and callable(f) and not f.__code__.co_argcount and not getattr(f, "pytestmark", None):
                f()
                rulate.setdefault(m.__name__, []).append(n)
    assert "test_niciun_quantize_fara_mod_de_rotunjire" in rulate.get(test_rotunjire_explicita.__name__, []), rulate   # AC979
    assert "test_generatoarele_care_refuza_nu_dau_500" in rulate.get(test_refuz_generator_422.__name__, []), rulate   # AC981


def test_AC981_refuzul_emiterii_e_spus(monkeypatch):
    from core import avans_bancar, erori, facturi_api
    def cade(*a, **k):
        raise ValueError("Firma nu are serie de facturi.")
    monkeypatch.setattr(facturi_api, "emite_factura", cade)
    with pytest.raises(erori.DateInvalide) as e:
        avans_bancar._emite(None, [], platitor_tva=True)
    assert "încasarea nu s-a înregistrat" in str(e.value.detaliu) and "serie de facturi" in str(e.value.detaliu)


@pytest.mark.parametrize("fisier,functii", [
    ("avans_bancar.py", ["incaseaza_avans", "documenteaza_numerar"]), ("conturi_bancare.py", ["_asigura_analitic", "salveaza"]),
    ("deducere_vehicul.py", ["corecteaza"]), ("facturi_api.py", ["storneaza"]), ("plan_omfp.py", ["asigura_plan_ong"]),
    ("stocuri_cv_api.py", ["_nir_din_factura", "retur_partial_la_stornare"]), ("vector_fiscal_perioade.py", ["salveaza"])])
def test_AC980_cheia_dublata_are_refuzul_ei(fisier, functii):
    from core import test_lot10_c73_chei_unice as g
    scrieri = g.scrieri_pe_chei((RAD / "core" / fisier).read_text(encoding="utf-8"), "core/" + fisier, g.catalog_unice())
    rele = [x for x in scrieri if x[1] in functii and not x[4]]
    assert {x[1] for x in scrieri} >= set(functii) and not rele, rele


def test_AC980_doua_salvari_simultane_ale_vectorului(firma, monkeypatch):
    """A doua salvare a citit înaintea primei: baza o oprește, iar contabilul primește refuzul numit, nu o eroare internă."""
    from core import erori, vector_fiscal_perioade as v
    conn, schema = firma
    rand = [{"obligatie": "tva", "periodicitate": "lunar", "de_la": "2026-01-01", "pana_la": "2026-06-30"}]
    v.salveaza(conn, schema, rand, "manual")
    monkeypatch.setattr(v, "_se_suprapun", lambda a, b: False)
    with pytest.raises(erori.Conflict) as e:
        v.salveaza(conn, schema, [dict(rand[0], pana_la="2026-07-31")], "manual")
    assert "01.01.2026" in str(e.value.detaliu)
    with conn.cursor() as c:   # tranzacția rămâne utilizabilă
        c.execute("SELECT count(*) FROM vector_fiscal_perioade")
        assert c.fetchone()[0] == 1


# ── refuzuri și date de intrare ────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("iban,bun", [("RO49AAAA1B31007593840000", True), ("RO49 AAAA 1B31 0075 9384 0000", True), ("RO12", False),
                                      ("RO00BTRL0000000000000099", False), ("RO49AAAA1B3100759384000", False), ("DE89370400440532013000", True)])
def test_AC956_iban(iban, bun):
    from core import conturi_bancare
    assert conturi_bancare.iban_corect(iban) is bun


def test_AC956_date_firma_refuza_ibanul_gresit(firma):
    from core import erori, firma_profil_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c, iban="RO12")
    def salveaza(**k):
        try:
            return firma_profil_api.salveaza_date(conn, k, user_id=1)
        except erori.EroareDeDomeniu as e:
            return {"ok": False, "refuz": str(e.detaliu)}
    r = salveaza(iban="RO00BTRL0000000000000099")
    assert not r["ok"] and "IBAN" in str(r)
    assert "IBAN" not in str(salveaza(iban="RO12", telefon="0712345678"))     # cel deja salvat nu oprește celelalte câmpuri


def test_AC958_data_inceperii_si_coloanele_necitite():
    from core import asociati_import_api, salariati_import_api
    csv = "Nume;Prenume;CNP;Data contract;Data inceput;Salariu brut\nPop;Ana;2900101410019;30.10.2026;02.11.2026;5000\n".encode()
    r, = salariati_import_api.extrage(csv, "s.csv")
    assert "2026-11-02" in str(r) and "2026-10-30" not in str(r)
    doar = "Nume;Prenume;CNP;Data contract;Salariu brut\nPop;Ana;2900101410019;30.10.2026;5000\n".encode()
    assert "2026-10-30" in str(salariati_import_api.extrage(doar, "s.csv")[0])
    aso = "Nume;CNP;Cota;Data intrarii\nPop Ana;2900101410019;100;01.03.2024\n".encode()
    assert asociati_import_api.coloane_necitite(aso, "a.csv") == ["Data intrarii"]


def test_AC959_luna_dinaintea_preluarii(firma):
    from core import documente_api
    conn, schema = firma
    with conn.cursor() as c:
        _sold(c, "5121", 100, 0, "2026-10-31")
        _sold(c, "1012", 0, 100, "2026-10-31")
    a, = documente_api.avertismente_balanta(conn, schema, 2026, 9)
    assert a["tip"] == "inainte_de_preluare" and "31.10.2026" in a["motiv"] and "09/2026" in a["motiv"]
    b, = documente_api.avertismente_balanta(conn, schema, 2025, 9)
    assert b["tip"] == "inainte_de_preluare"
    assert [x["tip"] for x in documente_api.avertismente_balanta(conn, schema, 2026, 11)] == ["rulaje_preluare"]


def test_AC960_validarea_in_bloc_in_ordinea_datei():
    from core import uc_tenants
    import inspect
    s = inspect.getsource(uc_tenants.jurnal_valideaza_ciorne)
    assert "ORDER BY data, id" in s and "ids = list(gasite)" in s


def test_AC962_luna_preluarii_in_casa(firma):
    from core import casa_api
    conn, schema = firma
    with conn.cursor() as c:
        _sold(c, "5311", 500, 0, "2026-10-31")
        _sold(c, "1012", 0, 500, "2026-10-31")
        _nota(c, "2026-11-04", [("5311", "707", 100)])
    r = casa_api.registru(conn, schema, 2026, 10)
    assert (Decimal(r["sold_final"]), Decimal(r["sold_final_validat"]), r["preluat_la"]) == (500, 500, "2026-10-31")
    n = casa_api.registru(conn, schema, 2026, 11)
    assert (Decimal(n["sold_initial"]), Decimal(n["sold_final"]), n["preluat_la"]) == (500, 600, None)
    assert Decimal(casa_api.registru(conn, schema, 2026, 9)["sold_final"]) == 0


XML = """<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"><cbc:ID>FZ 1</cbc:ID><cbc:IssueDate>2026-11-05</cbc:IssueDate>
<cbc:DocumentCurrencyCode>RON</cbc:DocumentCurrencyCode><cac:AccountingSupplierParty><cac:Party><cac:PostalAddress><cbc:StreetName>Str. Lungă 5</cbc:StreetName>
<cbc:CityName>Turda</cbc:CityName><cbc:CountrySubentity>%s</cbc:CountrySubentity><cac:Country><cbc:IdentificationCode>%s</cbc:IdentificationCode></cac:Country></cac:PostalAddress>
<cac:PartyTaxScheme><cbc:CompanyID>RO14399840</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
<cac:PartyLegalEntity><cbc:RegistrationName>Furnizor SRL</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>
<cac:AccountingCustomerParty><cac:Party><cac:PartyLegalEntity><cbc:RegistrationName>Noi SRL</cbc:RegistrationName><cbc:CompanyID>123456</cbc:CompanyID></cac:PartyLegalEntity></cac:Party></cac:AccountingCustomerParty>
<cac:TaxTotal><cbc:TaxAmount currencyID="RON">21</cbc:TaxAmount></cac:TaxTotal><cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount>100</cbc:TaxExclusiveAmount><cbc:TaxInclusiveAmount>121</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal>
<cac:InvoiceLine><cbc:ID>1</cbc:ID><cbc:InvoicedQuantity unitCode="C62">1</cbc:InvoicedQuantity><cbc:LineExtensionAmount>100</cbc:LineExtensionAmount>
<cac:Item><cbc:Name>Serviciu</cbc:Name><cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>21</cbc:Percent></cac:ClassifiedTaxCategory></cac:Item><cac:Price><cbc:PriceAmount>100</cbc:PriceAmount></cac:Price></cac:InvoiceLine></Invoice>"""


@pytest.mark.parametrize("judet,tara,asteptat", [("RO-CJ", "RO", "CJ"), ("Cluj", "RO", "CJ"), ("ZZ", "RO", None), ("Bayern", "DE", None)])
def test_AC965_adresa_furnizorului_din_xml(firma, judet, tara, asteptat):
    from core import clienti_api, efactura_import, repo_main
    conn, schema = firma
    f = efactura_import.parseaza_xml((XML % (judet, tara)).encode(), "123456")
    assert (f["directie"], f["tert_adresa"], f["tert_oras"], f["tert_judet"]) == ("primita", "Str. Lungă 5", "Turda", asteptat)
    with conn.cursor() as c:
        fid = repo_main.insert_facturi(c, schema, "importata", f)[0]
        c.execute("SELECT tert_adresa, tert_oras, tert_judet FROM facturi WHERE id=%s", (fid,))
        assert c.fetchone() == ("Str. Lungă 5", "Turda", asteptat)
        # [17.5-Z5, AC912] prima factură creează fișa furnizorului, cu adresa din XML; lista celor fără fișă rămâne goală
        c.execute("SELECT adresa, oras, judet FROM furnizori WHERE cui='14399840'")
        assert c.fetchall() == [("Str. Lungă 5", "Turda", asteptat)]
    assert clienti_api.parteneri_fara_fisa(conn, "furnizori") == []


def test_AC875_1_redeschiderea_cere_motiv(monkeypatch):
    from core import rip_api
    class C:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, *a): self.sql = a[0]
        def fetchone(self): return (2,)
    class Con:
        def cursor(self, **k): return C()
    monkeypatch.setattr(rip_api, "_are_inchideri", lambda c: True)
    monkeypatch.setattr(rip_api, "_tenant_schemei", lambda c, s: 1)
    monkeypatch.setattr(rip_api, "luni_inchise", lambda c, s: {(2026, 10)})
    r = rip_api.inchide_luna(Con(), "s", 2026, 10, 1, "  ", redeschide=True)
    assert "motivul redeschiderii" in r["eroare"]
    assert rip_api.inchide_luna(Con(), "s", 2026, 10, 1, "corectez plata", redeschide=True)["motiv"] == "corectez plata"


# ── texte și ecrane ────────────────────────────────────────────────────────────────────────────────────────
def test_AC929_1_inversa_numeste_toate_originalele(monkeypatch):
    from core import eticheta_nota, jurnal_api
    rel = [{"original": o, "storno": 32, "fel": "pereche", "motiv": "m", "la": None, "user_id": 1} for o in (30, 31)]
    monkeypatch.setattr(jurnal_api, "_relatii_storno", lambda *a: rel)
    monkeypatch.setattr(jurnal_api, "_stari", lambda *a: {30: "validata", 31: "validata", 32: "validata"})
    monkeypatch.setattr(eticheta_nota, "lista", lambda cur, s, ids: ", ".join("nr. crt. %d" % i for i in ids))
    class C:
        def execute(self, *a): pass
        def fetchone(self): return None
    s = jurnal_api.stare_storno(C(), "s", 1, 32)
    assert s["eticheta"] == "nr. crt. 30, nr. crt. 31" and s["numar"] == 2
    assert jurnal_api.stare_storno(C(), "s", 1, 30)["eticheta"] == "nr. crt. 32"


@pytest.mark.parametrize("conturi,contine,fara", [
    ({"4427": "-1486.18", "4426": "0"}, ["de plată 1486.18", "neînregistrată în 4423"], ["regularizat"]),
    ({"4427": "0", "4426": "0", "4423": "-184"}, ["Sold final 4423", "regularizat"], ["neînregistrată"]),
    ({"4427": "-100", "4426": "250"}, ["de recuperat 150", "4424"], ["regularizat"])])
def test_AC930_rezumatul_tva_din_soldurile_tabelului(conturi, contine, fara):
    t = {"rezultat": "de_plata", "cont": "4423", "suma": 1677.69,
         "reconciliere": {"sfarsit": "2026-11-30", "conturi": [{"cont": k, "sold_final": v, "note": [{"contrapartida": "4423"}] if k == "4427" and "4423" in conturi else []} for k, v in conturi.items()]}}
    r = _node("const esc=(x)=>String(x), bani=(x)=>String(Number(x)), dataRo=(x)=>x;\n" + _functie("ecrane/firme.js", "textTvaRezumat")
              + "\nconsole.log(JSON.stringify(textTvaRezumat(%s)));" % json.dumps(t))
    assert all(x in r for x in contine) and not any(x in r for x in fara) and "1677" not in r, r


def test_AC995_factura_emisa_dar_necontata():
    f = _functie("ecrane/emitere_ecran.js", "textNecontata")
    r = _node(f + "\nconsole.log(JSON.stringify([textNecontata({stare:'refuzata',afirmatie:{motiv:'altă notă are același total.'}}),"
              "textNecontata({stare:'contata'}),textNecontata({stare:'neaplicabil'}),textNecontata(null)]));")
    assert "necontată: altă notă are același total. Verifică" in r[0][0] and r[1:] == [[], [], []]


def test_AC992_proforma_si_avizul_numite_si_necontate():
    e, l = ((JS / "ecrane" / x).read_text(encoding="utf-8") for x in ("emitere_ecran.js", "facturi_ecran.js"))
    assert 'proforma: ["Proforma", "emisă"], aviz: ["Avizul", "emis"]' in e and "✓ Factura <b>" not in e
    assert 'proforma: "Proformă", aviz: "Aviz de însoțire"' in l
    for id_buton in ('class="btn-link fac-cont"', 'id="fd-conteaza"'):
        rand = next(x for x in l.splitlines() if id_buton in x)
        assert "poateContaFactura(f, opt) ?" in rand
    predicat = _functie("ecrane/facturi_ecran.js", "poateContaFactura")
    valori = _node(predicat + '\nconsole.log(JSON.stringify(["factura","proforma","aviz"].map(tip => '
                   '[null,{respinsa:true}].map(nota_contare => poateContaFactura({tip,nota_contare},{})))));')
    assert valori == [[True, True], [False, False], [False, False]]


def test_AC1002_portalul_nu_cere_rutele_cabinetului():
    e, l = ((JS / "ecrane" / x).read_text(encoding="utf-8") for x in ("emitere_ecran.js", "facturi_ecran.js"))
    corp = e[e.index("export async function randeazaEmitere"):e.index("// ---------- CONFIGURARE NUMEROTARE")]
    for ruta in ("/vector`", "/stocuri/articole`", "centreActive(tenantId)"):
        linie = next(i for i, x in enumerate(corp.splitlines()) if ruta in x and "import" not in x)
        assert any("eClient" in x for x in corp.splitlines()[max(0, linie - 2):linie + 1]), ruta
    assert "client: !!opt.client" in l[l.index("export function emiteFactura"):][:300]


def _obl(tip, luna, termen, an=2026):
    return {"tip": tip, "an": an, "luna": luna, "termen": termen, "perioada": "%02d/%d" % (luna, an)}


def test_AC1005_restantele_de_plata_in_portal():
    from core import uc_portal
    solduri = {(2026, 10): {"4423": (100, 0)}, (2026, 11): {"4423": (300, 0), "431": (700, 0), "444": (50, 0)},
               (2026, 12): {"4423": (250, 50), "431": (900, 0), "444": (50, 0)}}   # (sold creditor, debitul lunii)
    def bal(luni):
        return lambda a, l: [{"cont": k, "sf_c": v[0], "rul_d": v[1]} for k, v in luni.get((a, l), {}).items()]
    def plati(luni):
        return lambda start, stop, conturi: [(k, "5121", v[1]) for k, v in luni[2026, 12].items() if k.startswith(conturi) and v[1]]
    rez = {"lipsa": [_obl("d300", 10, "2026-11-25"), _obl("d300", 11, "2026-12-21"), _obl("d112", 11, "2026-12-21"), _obl("d394", 11, "2026-12-21")],
           "urmarit": [_obl("d300", 12, "2027-01-25"), _obl("d112", 12, "2027-01-25")], "confirmate": []}
    r = uc_portal.de_platit(rez, bal(solduri), "micro", date(2026, 12, 24), plati(solduri))
    v = [(x["ce"][:3], x["perioada"], x["suma"], x["restant"]) for x in r]
    assert v == [("Con", "11/2026", "750", True), ("TVA", "11/2026", "250", True), ("Con", "12/2026", "200", False), ("TVA", "12/2026", None, False)], v
    # plătit în decembrie, cu salariile lui decembrie deja înregistrate: nicio restanță falsă
    platit = {**solduri, (2026, 12): {"4423": (0, 300), "431": (900, 700), "444": (50, 50)}}
    assert [x["restant"] for x in uc_portal.de_platit(rez, bal(platit), "micro", date(2026, 12, 24), plati(platit))] == [False, False]


def test_AC1003_scadentarul_spune_facturile_neinregistrate(monkeypatch):
    from core import repo_portal, uc_comun, uc_portal
    from contextlib import contextmanager
    class C:
        def __enter__(self): return self
        def __exit__(self, *a): return False
    class Con:
        def cursor(self): return C()
    @contextmanager
    def con(*a):
        yield Con()
    monkeypatch.setattr(uc_portal.db, "get_conn", con)
    monkeypatch.setattr(uc_comun, "_tenant_client", lambda *a: {"schema_name": "s"})
    monkeypatch.setattr(repo_portal, "facturi_deschise_validate", lambda *a: [])
    monkeypatch.setattr(repo_portal, "facturi_deschise_nevalidate", lambda *a: [{"moneda": "RON", "rest": "100", "rest_lei": "100"}, {"moneda": "EUR", "rest": "5", "rest_lei": "25"}])
    n = uc_portal.scadentar_client(1, {})["neinregistrate"]
    assert n == {"nr": 2, "pe_moneda": [{"moneda": "RON", "suma": "100"}, {"moneda": "EUR", "suma": "5"}]}
    assert "sc-neinregistrate" in (JS / "ecrane/facturi_ecran.js").read_text(encoding="utf-8")


def test_AC957_AC963_texte():
    from core import metoda_stoc
    assert "registrul de restanțe" not in metoda_stoc.MESAJ_NESUPORTATA
    s = (RAD / "core/uc_comun.py").read_text(encoding="utf-8")
    assert '"rămâne închisă" if ciorne == 1 else "rămân închise"' in s


# ── ecran, în browser (Chromium din ICONTA_CHROMIUM sau cel al lui playwright) ──────────────────────────────────
@pytest.fixture
def pagina():
    sync = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync() as pw:
        cale = os.environ.get("ICONTA_CHROMIUM")
        br = pw.chromium.launch(args=["--no-sandbox"], **({"executable_path": cale} if cale else {}))
        try:
            yield br.new_page(viewport={"width": 1366, "height": 768})
        finally:
            br.close()


def test_AC429_1_bifa_facturii_stinge_cerinta(pagina):
    s = (JS / "cadru.js").read_text(encoding="utf-8")
    functii = "\n".join(_functie("cadru.js", n) for n in ("_controlEtichetei", "_lipsuri"))
    aj = "const _vizibil=()=>true, _normalizeaza=(t)=>String(t||'').replace(/\\*/g,'').replace(/\\s+/g,' ').trim();"
    assert "FIELDSET" in s
    pagina.set_content('<div class="camp" id="f"><label class="camp-eticheta" for="fc">Facturile de cost<span class="oblig">*</span></label>'
                       '<fieldset id="fc"><input type="checkbox" id="b1"><input type="checkbox"></fieldset></div>')
    citeste = "() => {%s\n%s\nreturn _lipsuri(document.body);}" % (aj, functii)
    assert pagina.evaluate(citeste) == ["Facturile de cost"]
    pagina.check("#b1")
    assert pagina.evaluate(citeste) == []


def test_AC429_1_data_in_forma_romaneasca():
    s = (JS / "ecrane/operatiuni_ecran.js").read_text(encoding="utf-8")
    rand = next(x for x in s.splitlines() if "op-factura-cost" in x)
    assert "dataRo(f.data)" in rand


@pytest.mark.parametrize("lunar,asteptat", [(True, "10/2026"), (False, "T4/2026")])
def test_AC881_1_AC977_perioada_lunara_in_pasul_2(lunar, asteptat):
    d = "ecrane/declaratii.js"
    r = _node("const LUNI_TRIM=['ian–mar','apr–iun','iul–sep','oct–dec'], LUNI=['','ian','feb','mar','apr','mai','iun','iul','aug','sep','octombrie'];"
              "const dataRo=(x)=>x.slice(5,7)+'/'+x.slice(0,4);"
              "const S={tip:'d100',an:2026,luna:10,trim:4,d100Lunar:%s,periodicitate:{d100:'trimestrial'}};\n" % json.dumps(lunar)
              + _functie(d, "periodicitateAleasa") + _functie(d, "etPerioada") + "\nconsole.log(JSON.stringify(etPerioada()));")
    assert asteptat in r, r


# ── AC1010: avansul care nu se împarte exact în bază și TVA ──────────────────────────────────────────────────
@pytest.mark.parametrize("suma, cota, asteptat", [
    (100, 21, ("82.64", "17.35", "0.01")), (300, 21, ("247.93", "52.07", "0.00")), (1210, 21, ("1000.00", "210.00", "0.00")),
    (50, 0, ("50.00", "0.00", "0.00")), (111, 11, ("100.00", "11.00", "0.00"))])
def test_AC1010_impartirea_pe_factura(suma, cota, asteptat):
    from core.avans_bancar import imparte_pe_factura
    assert tuple(str(x) for x in imparte_pe_factura(suma, cota)) == asteptat


def test_AC1010_orice_suma_se_inchide():
    from core.avans_bancar import imparte_pe_factura
    from core.tva_calcul import tva_din_baza
    for cota in (11, 21):
        for bani in range(1, 60000, 7):
            s = Decimal(bani) / 100
            b, t, r = imparte_pe_factura(s, cota)
            assert b + t + r == s and t == tva_din_baza(b, cota) and Decimal(0) <= r <= Decimal("0.01"), (s, cota)
