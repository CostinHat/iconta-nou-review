# -*- coding: utf-8 -*-
"""AC1031, AC1048: prețul din Termeni §11, pe exemplele publicate și pe reperele hotărâte la 27.12.2026."""
from datetime import date
from decimal import Decimal as D

import pytest

from core import abonament as a

T = a.GRILE[0].trepte
L = lambda an, luna: date(an, luna, 1)
VECHI = date(2026, 12, 8)


@pytest.mark.parametrize("firme,lei", [(0, 0), (1, 10), (10, 100), (20, 200), (21, 208), (30, 280), (50, 440), (51, 446), (100, 740)])
def test_trepte_progresive(firme, lei):
    assert a.suma_trepte(firme, T) == lei


@pytest.mark.parametrize("doc,peste", [({}, 0), ({1: 30}, 0), ({1: 31, 2: 29}, 1), ({1: 45, 2: 10}, 15), ({1: 30, 2: 30}, 0)])
def test_documentele_nu_trec_intre_firme(doc, peste):
    assert a.documente_peste(doc) == peste


def test_exemplul_din_termeni_12_firme_si_40_de_documente():
    r = a.factura(L(2027, 9), VECHI, 12, {1: 70})
    assert [(x["fel"], x["luna"], x["suma"]) for x in r] == [("abonament", L(2027, 9), D("120.00")),
                                                          ("documente peste limită", L(2027, 8), D("8.00"))]
    assert a.total(r) == D("128.00")


def test_luna_inscrierii_fara_abonament_dar_cu_documente():
    i = date(2026, 7, 5)
    assert a.factura(L(2026, 7), i, 10, {}) == []
    assert a.total(a.factura(L(2026, 8), i, 10, {1: 31, 2: 29})) == D("100.20")
    assert a.factura(L(2026, 8), L(2026, 8), 10, {}) == []          # înscris chiar pe 1
    assert a.total(a.factura(L(2026, 9), L(2026, 8), 10, {})) == 100


def test_cabinetul_fara_firme_si_cel_de_test_nu_primesc_factura():
    assert a.factura(L(2027, 1), VECHI, 0, {}) == []
    assert a.factura(L(2027, 1), VECHI, 30, {1: 99}, de_test=True) == []


def test_gratuitatea_pana_la_sfarsitul_lui_martie():
    g = [a.Gratuitate(date(2026, 12, 27), date(2027, 3, 31), True)]
    assert [a.total(a.factura(L(2027, m), VECHI, 10, {}, gratuitati=g)) for m in (1, 2, 3, 4)] == [0, 0, 0, 100]


def test_gratuitatea_la_mijlocul_lunii_acopera_luna_intreaga():
    g = [a.Gratuitate(date(2026, 12, 27), date(2027, 3, 15), True)]
    assert [a.total(a.factura(L(2027, m), VECHI, 10, {}, gratuitati=g)) for m in (3, 4)] == [0, 100]


def test_gratuitatea_fara_termen_si_documentele_taxate():
    doc = {1: 45}
    cu = [a.Gratuitate(date(2026, 12, 27), None, True)]
    fara = [a.Gratuitate(date(2026, 12, 27), None, False)]
    assert a.factura(L(2030, 5), VECHI, 10, doc, gratuitati=cu) == []
    assert a.total(a.factura(L(2030, 5), VECHI, 10, doc, gratuitati=fara)) == D("3.00")


def test_documentele_din_ultima_luna_gratuita_nu_apar_pe_prima_factura():
    g = [a.Gratuitate(date(2026, 12, 27), date(2027, 3, 31), True)]
    assert a.total(a.factura(L(2027, 4), VECHI, 10, {1: 45}, gratuitati=g)) == 100
    assert a.total(a.factura(L(2027, 5), VECHI, 10, {1: 45}, gratuitati=g)) == 103


def test_tariful_propriu_de_la_data_lui_si_sub_gratuitate():
    p = a.Trepte(L(2027, 3), ((None, D(5)),))
    assert a.total(a.factura(L(2027, 2), VECHI, 10, {}, propriu=p)) == 100
    assert a.total(a.factura(L(2027, 3), VECHI, 10, {}, propriu=p)) == 50
    g = [a.Gratuitate(L(2027, 3), date(2027, 3, 31), True)]
    assert a.factura(L(2027, 3), VECHI, 10, {}, propriu=p, gratuitati=g) == []


def test_stabilitatea_12_luni_si_24_la_primele_20():
    noua = a.GRILE + (a.Trepte(L(2027, 2), ((None, D(12)),)),)
    i = date(2027, 1, 15)
    f = lambda luna, loc: a.total(a.factura(luna, i, 10, {}, loc=loc, grile=noua))
    assert (f(L(2028, 1), 21), f(L(2028, 2), 21)) == (100, 120)
    assert (f(L(2028, 2), 20), f(L(2029, 1), 20), f(L(2029, 2), 20)) == (100, 100, 120)


def test_indexarea_se_aplica_si_tarifului_protejat():
    ix = ((L(2028, 1), D("0.05")),)
    assert a.total(a.factura(L(2027, 12), VECHI, 10, {}, loc=1, indexari=ix)) == 100
    assert a.total(a.factura(L(2028, 1), VECHI, 10, {}, loc=1, indexari=ix)) == 105
    assert a.INDEXARI == ()                                             # 2027 rămâne neindexat


def test_plata_anuala_si_firmele_adaugate():
    assert a.plata_anuala(10, T) == D("1020.00")
    an = a.PlataAnuala(L(2027, 1), 10)
    assert a.factura(L(2027, 5), VECHI, 10, {}, anual=an) == []
    assert a.factura(L(2027, 5), VECHI, 8, {}, anual=an) == []         # firma scoasă nu produce o sumă negativă
    r = a.factura(L(2027, 5), VECHI, 25, {}, anual=an)
    assert (r[0]["fel"], a.total(r)) == ("firme adăugate în anul plătit", 140)
    assert a.total(a.factura(L(2028, 1), VECHI, 10, {}, anual=an)) == 100


@pytest.mark.parametrize("luni,lei", [(0, 1020), (1, 920), (4, 620), (10, 20), (11, 0), (12, 0)])
def test_restituirea_platii_anuale(luni, lei):
    assert a.restituire_anuala(D(1020), luni, 10, T) == lei


def test_sfarsitul_de_luna_la_stabilitate():
    assert a.plus_luni(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert a.plus_luni(date(2028, 2, 29), 12) == date(2029, 2, 28)
