# -*- coding: utf-8 -*-
from decimal import Decimal
import pytest
from core import ong as m

def test_cotizatie():
    r = m.nota_venit(500)
    assert r["linii"] == [("5311", "731", Decimal("500.00"))]

def test_donatie_banca():
    r = m.nota_venit(10000, "donatie", "banca")
    assert r["linii"] == [("5121", "733", Decimal("10000.00"))]

def test_ocazional():
    # [17.5-T] actualizat la AC860 (core/ong.py::CONT_VENIT): acțiunile ocazionale sunt 737 în planul OMFP 3103/2017; 738 e grupa «alte venituri»
    assert m.nota_venit(2000, "ocazional")["cont_venit"] == "737"

def test_fel_gresit():
    # [17.5-T] stabilizat: aserțiune proprie cerută de control_assert_diff_17_5_Z14.py (același refuz, mesajul numește felul)
    with pytest.raises(ValueError, match="fel") as refuz:
        m.nota_venit(1, "altceva")
    assert "fel" in str(refuz.value)

def test_scutire_sub_plafon():
    r = m.scutire_economica(50000, 1000000, 5)
    assert r["plafon"] == Decimal("75000.00")
    assert r["scutit"] == Decimal("50000.00")
    assert r["impozabil"] == Decimal("0.00")

def test_scutire_peste_plafon():
    # [17.5-T] actualizat la AC862 (core/ong.py::scutire_economica): estimarea impozitului cere cheltuielile aferente declarate (aici zero)
    r = m.scutire_economica(100000, 1000000, 5, 0)
    assert r["scutit"] == Decimal("75000.00")
    assert r["impozabil"] == Decimal("25000.00")
    assert r["impozit_estimat"] == Decimal("4000.00")

def test_plafon_10pct_mai_mic():
    r = m.scutire_economica(20000, 100000, 5)
    assert r["plafon"] == Decimal("10000.00")
    assert r["impozabil"] == Decimal("10000.00")
