# -*- coding: utf-8 -*-
"""core/test_mutant_zero_U757.py — AC709 (GARZI cat.9, «mutant zero pe generatoare»), prima tranșă: D100, D101, D300.

Pentru fiecare generator: o fixtură sintetică validă cu o sumă nenulă cunoscută independent (calculată de mână în
docstring, nu de generator), apoi VALOAREA EMISĂ în XML de generatorul real, citită din atributul câmpului pertinent.
Garda nu se mulțumește cu prezența elementului: compară valoarea. Proba negativă: același XML real, cu câmpul pertinent
pus pe zero, trebuie refuzat de aceeași citire (`valoare_emisa` + comparația). Cazul legitim fără activitate rămâne
valid conform formularului (D300: rândul 12 nu se emite, citit ca zero).

Secvența verde / roșu / verde (mutația locală a generatorului care pune valoarea pe zero) e consemnată în
docs/dovezi/17_5_U757/AC709/. D112 și D205 rămân gardate separat în core/test_mutant_zero.py (controale de continuitate).
"""
import xml.etree.ElementTree as ET

import pytest

from core.common import Perioada
from core.d100 import calcul_d100, build_xml as xml_d100
from core.d300 import calcul_d300, build_xml as xml_d300
from core import d101 as _d101


class CampLipsa(AssertionError):
    """Câmpul pertinent nu există în XML-ul emis."""


def valoare_emisa(xml, camp):
    """Valoarea întreagă a atributului `camp` din XML-ul emis (rădăcina sau primul element care îl poartă).
    Un câmp absent ridică CampLipsa: absența nu e citită tacit ca zero aici (decizia e a apelantului)."""
    rad = ET.fromstring(xml.encode("utf-8"))
    for el in rad.iter():
        if camp in el.attrib:
            return int(el.attrib[camp])
    raise CampLipsa("câmpul %s lipsește din XML-ul emis" % camp)


def cere_valoare(xml, camp, asteptat):
    """Garda mutant zero: valoarea emisă în `camp` este exact `asteptat` (nenul, cunoscut independent)."""
    assert asteptat != 0, "fixtura trebuie să producă o sumă nenulă cunoscută"
    citit = valoare_emisa(xml, camp)
    assert citit == asteptat, "%s emis %r, așteptat %r" % (camp, citit, asteptat)
    return citit


def _zero_in(xml, camp):
    """Proba negativă: același XML real, cu atributul `camp` pus pe 0 (prezența elementului rămâne)."""
    ant = '%s="' % camp
    i = xml.index(ant) + len(ant)
    j = xml.index('"', i)
    return xml[:i] + "0" + xml[j:]


# ── D100: o obligație 103 de 2.400 lei, suma_plata = suma_dat; totalPlata_A = 2 × 2.400 = 4.800 (regula DUK R11b) ──

def _xml_d100():
    return xml_d100(calcul_d100({"cui": "14399840", "nume": "DANTE INTERNATIONAL SA", "adresa": "X"},
                                2026, 6, [{"cod_oblig": "103", "suma_dat": 2400}]))


def test_d100_totalPlata_A_emis_4800():
    assert cere_valoare(_xml_d100(), "totalPlata_A", 4800) == 4800


def test_d100_totalPlata_A_zero_e_prins():
    xml = _zero_in(_xml_d100(), "totalPlata_A")
    assert 'totalPlata_A="0"' in xml
    with pytest.raises(AssertionError, match="totalPlata_A emis 0, așteptat 4800"):
        cere_valoare(xml, "totalPlata_A", 4800)


# ── D300: o factură primită cu taxare inversă, bază 1.000 lei, cota 21 % → TVA 210 lei pe rd.12 (colectat) și rd.25 ──

def _prof_d300():
    return {"cui": "14399840", "nume": "X", "banca": "BCR", "iban": "RO1", "caen": "4711",
            "tip_decont": "L", "pro_rata": 100}


def _xml_d300(facturi):
    return xml_d300(calcul_d300(_prof_d300(), Perioada(2026, luna=8), facturi))


_FACT_TI = [{"directie": "primita", "taxare_inversa": True, "linii": [(1, 1000, 21)]}]


def test_d300_R12_2_emis_210():
    xml = _xml_d300(_FACT_TI)
    assert cere_valoare(xml, "R12_2", 210) == 210
    assert valoare_emisa(xml, "R25_2") == 210


def test_d300_R12_2_zero_e_prins():
    xml = _zero_in(_xml_d300(_FACT_TI), "R12_2")
    with pytest.raises(AssertionError, match="R12_2 emis 0, așteptat 210"):
        cere_valoare(xml, "R12_2", 210)


def test_d300_fara_activitate_ramane_valid():
    """Cazul legitim: nicio factură în lună — decontul se emite, rândul 12 nu apare (zero conform formularului)."""
    xml = _xml_d300([])
    assert ET.fromstring(xml.encode("utf-8")).tag.endswith("declaratie300")
    with pytest.raises(CampLipsa):
        valoare_emisa(xml, "R12_2")


# ── D101: firmă sintetică 2026 cu note validate 1.000 (707), 400 (607), 50 (766), 20 (666) → P1 = 1.000 ──

from core import db as _db, tenant_provisioning as _tp   # noqa: E402

_SCHEMA = "test_mz_d101_u757"


def _db_ok():
    try:
        _db.init_pool()
        with _db.get_conn():
            return True
    except Exception:
        return False


def _nota(cur, data, cd, cc, suma):
    cur.execute("INSERT INTO inregistrari (data, descriere, status) VALUES (%s,'n','validata') RETURNING id", (data,))
    nid = cur.fetchone()[0]
    cur.execute("INSERT INTO inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s,%s,%s,%s)",
                (nid, cd, cc, suma))


@pytest.fixture
def conn_d101():
    _db.init_pool()
    with _db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % _SCHEMA)
                cur.execute(_tp.parametrizeaza_template(open("tenant_template.sql", encoding="utf-8").read(), _SCHEMA))
                cur.execute("SET search_path TO %s, public" % _SCHEMA)
                cur.execute("INSERT INTO firma_profil (id,nume,cui,adresa,oras,judet,caen,platitor_tva,tip_decont,regim_fiscal,"
                            "declarant_nume,declarant_prenume,declarant_functie) VALUES (1,'TEST SRL','14399840','Str 1','Buc','B',"
                            "'6920',true,'L','real','Popescu','Ion','ADMINISTRATOR')")
                cur.execute("UPDATE firma_profil SET luna_preluare = '2020-01-01' WHERE id = 1")
                _nota(cur, '2026-03-05', '4111', '707', 1000)
                _nota(cur, '2026-04-10', '607', '401', 400)
                _nota(cur, '2026-05-12', '5121', '766', 50)
                _nota(cur, '2026-06-12', '666', '5121', 20)
            yield conn
        finally:
            conn.rollback()


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_d101_P1_emis_1000(conn_d101):
    xml, _res = _d101.genereaza(conn_d101, _SCHEMA, Perioada(2026))
    assert cere_valoare(xml, "P1", 1000) == 1000
    assert (valoare_emisa(xml, "P2"), valoare_emisa(xml, "P4"), valoare_emisa(xml, "P5")) == (400, 50, 20)


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_d101_P1_zero_e_prins(conn_d101):
    xml, _res = _d101.genereaza(conn_d101, _SCHEMA, Perioada(2026))
    with pytest.raises(AssertionError, match="P1 emis 0, așteptat 1000"):
        cere_valoare(_zero_in(xml, "P1"), "P1", 1000)


def test_camp_lipsa_nu_e_citit_ca_zero():
    """Un XML fără câmpul pertinent nu trece garda prin prezența altor elemente."""
    with pytest.raises(CampLipsa):
        cere_valoare('<?xml version="1.0"?><d a="1"><x b="2"/></d>', "totalPlata_A", 4800)
