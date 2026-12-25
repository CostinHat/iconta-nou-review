"""Poartă scurtă: aceeași firmă, de la operațiile RJIP până la XML D212."""
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree

import psycopg2

from core import d212, db, rip_api, tenant_provisioning
from core.common import Perioada


def test_pfa_simpla_incasare_plata_si_xml_d212():
    schema = "z5_pfa_" + uuid4().hex
    conn = psycopg2.connect(db.dsn_din_config(db.config_din_env()), connect_timeout=5)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone() == ("iconta_test",)
            template = Path(__file__).resolve().parents[1] / "tenant_template.sql"
            cur.execute(tenant_provisioning.parametrizeaza_template(template.read_text(), schema))
            cur.execute(f"SET LOCAL search_path TO {schema}, public")
            cur.execute("INSERT INTO firma_profil(id,nume,cui,tip_firma) VALUES (1,'PFA test','403005055','pfa')")
        for tip, suma, categorie in [
            ("incasare", 30000, "activitate"), ("plata", 10000, "cheltuiala_deductibila"),
        ]:
            op = dict(tip=tip, suma=suma, categorie=categorie, metoda="banca",
                      explicatie="Document sintetic", data_operatiune="2025-11-07")
            if tip == "plata":
                op["deductibilitate"] = "integrala"
            nou = rip_api.adauga(conn, schema, op)
            assert nou["status"] == "ciorna"
            assert rip_api.valideaza(conn, schema, nou["id"])["status"] == "validata"
        reg = rip_api.lista(conn, schema, 2025, 11, status="validata")
        assert len(reg["operatiuni"]) == 2
        assert [Decimal(reg[k]) for k in ("total_incasari", "total_plati", "sold")] == [30000, 10000, 20000]
        xml, _ = d212.genereaza(conn, schema, Perioada(an=2025), {
            "din_rip": True, "cif": "1800101221144", "nume_c": "TITULAR TEST", "adresa_c": "Bucuresti",
        })
        oblig = ElementTree.fromstring(xml).find("{*}oblig_realizat")
        assert oblig is not None
        assert [oblig.get(k) for k in ("cass_total_ven_ai", "cass_plus", "oblimpoz_real_total", "dif_de_plata")] == [
            "20000", "2430", "1800", "4230"]
    finally:
        conn.rollback()
        conn.close()
