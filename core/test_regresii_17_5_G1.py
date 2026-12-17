"""Contracte G1. Folosește exclusiv o bază sintetică."""
from datetime import date
import os
import pytest
from core import db, facturi_api, taxare_inversa
from core.mediu_test import verifica
from core.test_search_console_404 import EXPORT_404_20261018, INCHISE, permis
from fastapi.testclient import TestClient

@pytest.fixture(scope="module", autouse=True)
def mediu():
    verifica(os.environ)
    db.init_pool()

def test_AC642_exportul_si_limita_googlebot():
    from main import app
    with TestClient(app) as c:
        rules = c.get("/robots.txt").text
        assert len(EXPORT_404_20261018) == 17 and len(INCHISE) == 11
        for path in EXPORT_404_20261018:
            assert c.get(path, follow_redirects=False).status_code == 410 and permis(rules, path), path
        assert all(not permis(rules, path) for path in INCHISE)

def test_AC662_recipisa_si_raspuns_neasteptat():
    from core.spv_poll import clasifica_stare
    ok = '<header xmlns="mfp:anaf:dgti:efactura:stareMesajFactura:v1" stare="ok" id_descarcare="4001"/>'
    assert clasifica_stare(ok, vechime_zile=0) == ("ok", "ok", "4001")
    decizie, _, descarcare = clasifica_stare("<html><body>500</body></html>", vechime_zile=0)
    assert decizie == "neasteptat" and not descarcare

def test_AC672_al_doilea_exemplar_pastreaza_primul(monkeypatch):
    from core import stat_plata_emis as stat
    rand = {"id": 7, "nume": "Salariat sintetic", "brut": 5000, "net": 3000}
    monkeypatch.setattr(stat, "_randuri", lambda *args: [dict(rand)])
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("""CREATE TEMP TABLE state_plata (
                    id serial PRIMARY KEY, salariat_id integer, luna date,
                    venit_brut numeric, zile_lucrate integer) ON COMMIT DROP""")
            stat.aplica(conn, "pg_temp")
            args = (conn, "pg_temp", 2026, 10)
            stat.emite(*args, de_cine="G4")
            primul, = stat.citeste(*args)
            rand["net"] += 100
            assert stat.verifica(*args)[0]["exemplar_id"] == primul["id"]
            stat.corectie(conn, "pg_temp", 7, 2026, 10, de_cine="G4")
            vechi, nou = stat.citeste(*args)
            assert vechi == primul
            assert (nou["exemplar"], nou["corectie_la"]) == (2, primul["id"])
            assert nou["date"]["net"] == 3100 and vechi["date"]["net"] == 3000
            assert nou["amprenta"] != primul["amprenta"] and stat.verifica(*args) == []
        finally:
            conn.rollback()


def test_AC688_calibrarea_detectorului():
    import scan_r97_livrat_tacut as s
    probe=s.calibrare_sintetica()
    assert len(probe)>=7 and all(ok for _,ok in probe),probe

def test_AC690_lipsa_evidentei_nu_devine_zero(monkeypatch):
    from core import tenant_stergere as stergere
    from psycopg2 import sql
    from uuid import uuid4
    schema = "g2_evidenta_" + uuid4().hex
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
                for tabel, _ in stergere.EVIDENTA_SCHEMA:
                    cur.execute(sql.SQL("CREATE TABLE {} (id integer)").format(sql.Identifier(schema, tabel)))
            monkeypatch.setattr(stergere, "_firma", lambda *a: {"schema_name": schema})
            goala = stergere.evidenta(conn, -1, schema)
            assert not goala["are"] and goala["detalii"]["facturi"] == 0
            with conn.cursor() as cur:
                cur.execute(sql.SQL("DROP TABLE {}").format(sql.Identifier(schema, "facturi")))
            incompleta = stergere.evidenta(conn, -1, schema)
            assert incompleta["are"] and "facturi" in incompleta["nedecis"]
            assert incompleta["detalii"].get("facturi") is None
            assert any("facturi" in motiv for motiv in incompleta["motive"])
        finally:
            conn.rollback()

@pytest.mark.parametrize("data,cote", [(date(2025,7,1),[19,9,5,0]),(date(2026,10,14),[21,11,0])])
def test_AC695_sursa_pe_data(data,cote):
    valori,_=facturi_api._cote_tva_in_vigoare(data)
    assert sorted(map(float,valori))==sorted(cote)

@pytest.mark.parametrize("furnizor,beneficiar,parti",[(False,True,("furnizor",)),(True,False,("firm",)),(False,False,("firm","furnizor"))])
def test_AC718_refuzul_numeste_partile_si_drumul(furnizor,beneficiar,parti):
    with pytest.raises(ValueError) as err:
        taxare_inversa.se_aplica("deseuri",1000,furnizor,beneficiar,date(2026,10,14))
    text=str(err.value).casefold()
    assert all(p in text for p in parti) and "facturi primite" in text, text

def test_AC718_ambii_inregistrati():
    assert taxare_inversa.se_aplica("deseuri",1000,True,True,date(2026,10,14))[0] is True
