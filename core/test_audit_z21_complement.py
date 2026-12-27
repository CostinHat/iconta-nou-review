"""Verificări de recepție pe date sintetice, anulate la ieșirea din test."""
from decimal import Decimal
import pytest
from core.common import Perioada
from core.test_regresii_17_5_Z20 import _nota, _profil, firma  # noqa: F401
from core.test_regresii_17_5_Z21 import _micro, _d100, _linie, VECHI


def test_AC948_intervale_disjuncte_si_balanta(firma):
    from core import control_incrucisat, d100
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
        _nota(c, "2026-08-31", [("4111", "707", 4400)])
        _nota(c, "2026-09-01", [("4111", "707", 500)])
    _, res = _d100(conn, schema, {"venituri_evidenta_veche": VECHI})
    assert res.obligatii[0].suma_dat == 205
    assert any("cont 707" in x and "10.500,00" in x for x in res.sinteza)
    raport = control_incrucisat._thunk_d100(conn, schema, 2026, 9)()
    assert raport["acoperit"] is False and "evidența veche" in raport["neacoperit"]["motiv"]
    with pytest.raises(ValueError, match="evidența veche"):
        d100.obligatii_perioada(conn, schema, Perioada(2026, trim=3))


def test_AC948_T1_rulaje_preluate_nesegmentate(firma):
    from core import d100
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
        c.execute("UPDATE solduri_initiale SET data_referinta='2026-02-28',si_an_debit=0,si_an_credit=0,rulaj_an_debit=1000,rulaj_an_credit=1000")
        _nota(c, "2026-03-01", [("4111", "707", 10000)])
    with pytest.raises(ValueError) as err:
        d100.genereaza(conn, schema, Perioada(2026, trim=1))
    assert err.value.detaliu()["luni"] == [1, 2]


@pytest.mark.parametrize("date", [["document"], {"document": 18, "luni": VECHI["luni"]}, {"document": "B", "luni": ["7", "8"]}])
def test_AC948_corp_invalid_refuz_motivat(firma, date):
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
    with pytest.raises(ValueError) as err:
        _d100(conn, schema, {"venituri_evidenta_veche": date})
    assert err.value.detaliu()["cod"] == "D100_VENITURI_EVIDENTA_VECHE"


def test_AC948_D710_initialul_din_depunere_si_corectul_din_trimestru(firma):
    from core import d710
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
    _, res = _d100(conn, schema, {"venituri_evidenta_veche": VECHI})
    with conn.cursor() as c:
        c.execute("INSERT INTO public.tenants(schema_name,nume) VALUES (%s,'Audit Z21') RETURNING id", (schema,))
        tid = c.fetchone()[0]
        c.execute("INSERT INTO public.declaratii_depuse(tenant_id,an,luna,tip,randuri) VALUES (%s,2026,9,'d100',%s)",
                  (tid, '{"obligatii":[{"cod_oblig":"121","suma_dat":100}]}'))
    per = Perioada(2026, trim=3)
    obligatie = {"cod_oblig": "121", "suma_dat_i": 100, "suma_dat_c": int(res.obligatii[0].suma_dat), "cota": "1"}
    manual = {"obligatii": [obligatie]}
    assert d710.poarta_initiala(conn, schema, per, manual) == {"121": 100}
    xml, _ = d710.genereaza(conn, schema, per, manual)
    import xml.etree.ElementTree as ET
    row = next(e for e in ET.fromstring(xml).iter() if e.get("cod_oblig") == "121")
    assert (row.get("suma_dat_I"), row.get("suma_dat_C")) == ("100", "200")
    with pytest.raises(ValueError, match="inițială"):
        d710.poarta_initiala(conn, schema, per, {"obligatii": [dict(obligatie, suma_dat_i=200)]})


@pytest.mark.parametrize("luna, veche", [(6, True), (9, False), (12, False)])
def test_AC951_1_calendar_si_generator_aceeasi_perioada(firma, luna, veche):
    from core import control_fiscal_api as control, declaratii_api as decl
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
    vector = {"perioada_tva": "trimestrial", "platitor_tva": True}
    cerere = {"tip":"d300", "an":2026, "luna":luna}
    lipsa, _, vechi = control.separa_inainte_de_evidenta(conn, schema, vector, [cerere], [])
    assert bool(vechi) == veche and bool(lipsa) != veche
    if veche:
        with pytest.raises(ValueError):
            decl._acoperire_preluare(conn, schema, "d300", cerere, "trimestrial")
    else:
        avertisment = decl._acoperire_preluare(conn, schema, "d300", cerere, "trimestrial")
        assert bool(avertisment) == (luna == 9)


def test_AC864_1_consumul_foloseste_numai_analitic_din_plan(firma):
    from core import stocuri_cv_api as cv
    conn, schema = firma
    with conn.cursor() as c:
        _profil(c, metoda_stoc="cantitativ_valoric")
        c.execute("INSERT INTO articole(denumire,um,cont_stoc,cont_cheltuiala) VALUES ('Test','kg','301','607') RETURNING id")
        aid = c.fetchone()[0]
        c.execute("INSERT INTO plan_conturi(simbol,denumire) VALUES ('601.01','Materiale de probă')")
    cv.intrare(conn, schema, {"data":"2026-09-01","articol_id":aid,"cantitate":3,"pret_unitar":"12","document":"NIR"})
    ies = {"data":"2026-09-02","articol_id":aid,"cantitate":1,"document":"BC 1"}
    prima = cv.iesire(conn, schema, ies)["inregistrare_id"]
    assert "eroare" in cv.set_cont_cheltuiala(conn, schema, aid, "601.99")
    assert cv.set_cont_cheltuiala(conn, schema, aid, "601.01")["inainte"] == "607"
    a_doua = cv.iesire(conn, schema, dict(ies, data="2026-09-03", document="BC 2"))["inregistrare_id"]
    with conn.cursor() as c:
        c.execute("SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id IN (%s,%s) ORDER BY inregistrare_id", (prima,a_doua))
        assert c.fetchall() == [("607","301",Decimal(12)),("601.01","301",Decimal(12))]


@pytest.mark.parametrize("credit", ["581", "4551.01", "5191"])
def test_AC868_1_propunerea_cu_informatie_de_la_import_are_prioritate(credit):
    from core.reconciliere_api import propunere_la_zi
    linie = _linie(nota_propusa={"debit": "5121", "credit": credit, "sigur": True})
    assert propunere_la_zi(linie, {}) == linie["nota_propusa"]


def test_AC948_luna_preluarii_impartita_la_zi(firma):
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
        c.execute("UPDATE solduri_initiale SET data_referinta='2026-08-15'")
        _nota(c, "2026-08-15", [("4111", "707", 4000)])
        _nota(c, "2026-08-16", [("4111", "707", 800)])
    with pytest.raises(ValueError) as err:
        _d100(conn, schema)
    assert err.value.detaliu()["pana_la"] == "2026-08-15"
    _, res = _d100(conn, schema, {"venituri_evidenta_veche":VECHI})
    assert res.obligatii[0].suma_dat == 208


def test_AC868_1_nota_scrisa_si_propunerea_de_la_import(firma):
    import json
    from core import reconciliere_api as rec
    conn, schema = firma
    with conn.cursor() as c:
        _profil(c, platitor_tva=True)
        c.execute("INSERT INTO extras_linii(data,descriere,suma,tip,nota_propusa,alocari) VALUES('2026-09-10','Decontare POS raport Z 7',340,'incasare',%s,%s) RETURNING id",
                  (json.dumps({"debit":"5121","credit":"542","sigur":True}),json.dumps({"alocari":[]})))
        lid = c.fetchone()[0]
    assert rec.lista(conn, schema)[0]["nota_propusa"]["credit"] == "5125"
    rezultat = rec.conteaza(conn, schema, lid)
    assert "eroare" not in rezultat, rezultat
    with conn.cursor() as c:
        c.execute("SELECT l.cont_debit,l.cont_credit,l.suma FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.sursa='banca'")
        assert c.fetchall() == [("5121","5125",Decimal(340))]
        c.execute("SELECT nota_propusa->>'credit',status FROM extras_linii WHERE id=%s", (lid,))
        assert c.fetchone() == ("542","contat")
