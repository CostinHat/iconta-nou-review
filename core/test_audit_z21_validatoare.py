"""Verificări cu resursele ANAF și nomenclatorul PostgreSQL instalate în mediul de recepție."""
import os
from datetime import date
from pathlib import Path
import pytest
from core import duk
from core.common import Perioada
from core.test_regresii_17_5_Z20 import firma, _nota, _profil  # noqa: F401
from core.test_regresii_17_5_Z21 import _micro, _d100, VECHI


@pytest.fixture
def valideaza(monkeypatch):
    locatie = os.environ.get("ICONTA_Z21_DUK")
    dist = duk.DIST
    if locatie:
        baza = Path(locatie)
        dist = str(baza / "duk_gpt" / "dist")
        saft = baza / "saft" / "dist"
        monkeypatch.setattr(duk, "DIST_SAFT", str(saft))
        monkeypatch.setattr(duk, "JAR_SAFT", str(saft / "DUKIntegrator_AnLunaUI.jar"))
        monkeypatch.setattr(duk, "JAVA_SAFT", str(baza / "jre8" / "bin" / "java"))
        monkeypatch.setattr(duk, "_DECVALIDATION_NOU", str(baza / "duk_gpt" / "decvalidation_nou" / "DecValidation.jar"))
    def valideaza_xml(xml, tip, luna):
        rezultat = duk.valideaza(xml, tip, dist=dist, an=2026, luna=luna)
        if rezultat["stare"] == "gri":
            pytest.skip(rezultat["temei"])
        return rezultat
    return valideaza_xml


@pytest.mark.parametrize("tip", ["d100", "d710", "d300", "d406_stocuri", "d406_active"])
def test_declaratie_generata_cu_validatorul_anaf(firma, valideaza, tip):
    from core import d300, d406_active, d406_stocuri, d710
    from core.test_d406_active_duk import _mf
    conn, schema = firma
    with conn.cursor() as c:
        _micro(c, schema)
        _profil(c, iban="RO59BTRLRONCRT0C69TEST01", platitor_tva=True, tip_decont="L")
    luna = 9
    if tip == "d100":
        xml, _ = _d100(conn, schema, {"venituri_evidenta_veche": VECHI})
    elif tip == "d710":
        xml, _ = d710.genereaza(conn, schema, Perioada(2026, trim=3), {"obligatii":[{"cod_oblig":"121","suma_dat_i":100,"suma_dat_c":200,"cota":"1"}]})
    elif tip == "d300":
        with conn.cursor() as c:
            _nota(c, "2026-10-31", [("4427", "4423", 1200)])
        luna = 11
        xml, _ = d300.genereaza(conn, schema, Perioada(2026, luna=luna))
    else:
        from psycopg2.extras import RealDictCursor
        with conn.cursor(cursor_factory=RealDictCursor) as c:
            c.execute("SELECT * FROM firma_profil WHERE id=1")
            prof = dict(c.fetchone())
        if tip == "d406_active":
            luna = 12
            xml = d406_active.xml_d406_anual_active(prof, [_mf("liniara")], 2026)
        else:
            art = {"id": 7, "cont_stoc":"371","denumire":"Articol test","um":"buc"}
            miscari = [{"data":date(2026,9,1), "tip":"intrare", "cantitate":3, "valoare":30}]
            xml = d406_stocuri.xml_d406_stocuri_cerere(prof, [(art,miscari)], date(2026,9,1), date(2026,9,30), prof["cui"])
        tip = "d406"
    rezultat = valideaza(xml, tip, luna)
    assert rezultat["stare"] == "valid", rezultat


def test_cod_cor_din_registrul_incarcat(firma):
    from core import cor_api
    conn, _ = firma
    assert cor_api.exista(conn, "251202")
    denumire = cor_api.denumire(conn,"251202")
    assert "programator" in denumire.lower()
    assert any(r["cod"] == "251202" for r in cor_api.cauta(conn, "251202"))
    assert not cor_api.exista(conn, "000000")
