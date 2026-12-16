# -*- coding: utf-8 -*-
import pytest
from decimal import Decimal
from core import tva_aur as m

def test_lingou_ok():
    # [17.5-A5, AC740] actualizat la condițiile cumulative art. 313 alin. (1) lit. a): peste 1 g și acceptat/cotat
    assert m.este_aur_investitii("lingou", 995, greutate_g=100, cotat=True) == (True, None)
    assert m.este_aur_investitii("plancheta", 999.9, greutate_g=5, cotat=True) == (True, None)


def test_lingou_1g_sau_fara_cotare_refuzat():
    """[17.5-A5, AC740] CF art. 313 alin. (1) lit. a): „cu excepția lingourilor sau plachetelor cu greutatea de cel mult 1 g”;
    „acceptate/cotate pe piețele de metale prețioase”. Lingou 1 g / 999‰ exclus; greutatea sau cotarea nedeclarate = refuz cu motiv."""
    for kw, frag in ((dict(greutate_g=1, cotat=True), "1 g"), (dict(cotat=True), "Greutatea"), (dict(greutate_g=100), "cotat"),
                     (dict(greutate_g=100, cotat=False), "cotat")):
        ok, motiv = m.este_aur_investitii("lingou", 999, **kw)
        assert not ok and frag in motiv, (kw, motiv)
    assert m.este_aur_investitii("lingou", 999, greutate_g=Decimal("1.01"), cotat=True) == (True, None)
    ok, motiv = m.este_aur_investitii("lingou", 994, greutate_g=100, cotat=True)
    assert not ok and "995" in motiv

def test_lingou_puritate_mica():
    ok, motiv = m.este_aur_investitii("lingou", 990)
    assert not ok and "995" in motiv

def test_moneda_ok():
    # [17.5-A5, AC740] actualizat la art. 313 alin. (1) lit. b) pct. 3: monedă legală de schimb în statul de origine
    assert m.este_aur_investitii("moneda", 900, 1900, 1000, 600, curs_legal=True) == (True, None)


def test_moneda_fara_curs_legal_refuzata():
    """[17.5-A5, AC740] Monedă 990‰, 2020, preț 110 / aur 100: fără curs legal declarat = refuz; cu curs legal = eligibilă; 181/100 = refuz."""
    ok, motiv = m.este_aur_investitii("moneda", 990, 2020, 110, 100)
    assert not ok and "legală de schimb" in motiv
    ok, motiv = m.este_aur_investitii("moneda", 990, 2020, 110, 100, curs_legal=False)
    assert not ok and "legală de schimb" in motiv
    assert m.este_aur_investitii("moneda", 990, 2020, 110, 100, curs_legal=True) == (True, None)
    ok, motiv = m.este_aur_investitii("moneda", 990, 2020, 181, 100, curs_legal=True)
    assert not ok and "80%" in motiv

def test_moneda_puritate():
    ok, motiv = m.este_aur_investitii("moneda", 850, 1900, 1000, 600)
    assert not ok and "900" in motiv

def test_moneda_an():
    ok, motiv = m.este_aur_investitii("moneda", 916, 1800, 1000, 600)
    assert not ok and "1800" in motiv

def test_moneda_pret_peste_80():
    ok, motiv = m.este_aur_investitii("moneda", 916, 1900, 1100, 600, curs_legal=True)
    assert not ok and "80%" in motiv

def test_moneda_limita_exacta():
    assert m.este_aur_investitii("moneda", 916, 1900, 1080, 600, curs_legal=True) == (True, None)

def test_tip_necunoscut():
    ok, motiv = m.este_aur_investitii("inel", 999)
    assert not ok

def test_livrare_scutita():
    assert m.livrare_aur(False, "PF", "Popescu Ion, CNP 1...") == "scutit"
    assert m.livrare_aur(False, "PJ", "SC X SRL, CUI 123") == "scutit"

def test_livrare_taxare_inversa():
    assert m.livrare_aur(True, "PJ", "SC X SRL, CUI 123") == "taxare_inversa"

def test_optiune_catre_pf_interzisa():
    with pytest.raises(ValueError, match="al. 4-5"):
        m.livrare_aur(True, "PF", "Popescu Ion")

def test_client_neidentificat():
    with pytest.raises(ValueError, match=r"alin\. \(10\)"):
        m.livrare_aur(False, "PF", "")
