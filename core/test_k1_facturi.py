# -*- coding: utf-8 -*-
"""core/test_k1_facturi.py — testele de serviciu 17.5-K1 pentru facturile primite: AC503 (contul de cheltuială propus după linii),
AC504 (opțiunea «Deducere 50% – vehicul»: 400 + 84 -> 4426 42, 6022 442, 401 484), AC510 (perioada TVA după vector), AC522 (aceeași
avertizare la bon și la factură, numai pe linia de carburant, fără schimbarea deducerii), AC523 (corecția TVA a unei facturi validate).
"""
from decimal import Decimal

import pytest


# ── AC503 · contul propus ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("descriere, cont", [("Servicii medicina muncii noiembrie", "628"), ("Servicii SSM lunare", "628"),
                                             ("Reinnoire domeniu .ro firma-test.ro", "628"), ("Motorina standard", "6022")])
def test_ac503_contul_propus_dupa_denumirea_liniei(descriere, cont):
    from core import contare_facturi as cf
    c, motiv = cf.cont_dupa_linii([{"descriere": descriere}])
    assert c == cont and motiv.startswith("propus după denumirea liniei")


def test_ac503_fara_potrivire_nu_se_propune_nimic():
    from core import contare_facturi as cf
    assert cf.cont_dupa_linii([{"descriere": "Marfa A"}]) is None


# ── AC504 · «Deducere 50% – vehicul» ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _note(linii, limitare=True):
    from core import contare_facturi as cf
    return [(n["debit"], n["credit"], n["suma"]) for n in cf._note_pe_cote(
        linii, Decimal("1"), lambda c, s: (c, "401", s), lambda s: ("4426", "401", s), limitare_298=limitare)]


def test_ac504_combustibil_400_plus_84_deduce_42():
    from core import deducere_vehicul as dv
    linii = [{"cont": "6022", "cota_tva": "21", "cantitate": Decimal("1"), "pret_unitar": Decimal("400"), "destinatie_tva": dv.VEHICUL}]
    note = _note(linii)
    pe = {}
    for d, c, s in note:
        pe[d] = pe.get(d, Decimal(0)) + s
    assert pe == {"6022": Decimal("442.00"), "4426": Decimal("42.00")}
    assert sum(s for _d, _c, s in note) == Decimal("484.00")                       # 401 pe credit, totalul facturii


def test_ac504_fara_optiune_deducerea_ramane_integrala():
    linii = [{"cont": "6022", "cota_tva": "21", "cantitate": Decimal("1"), "pret_unitar": Decimal("400"), "destinatie_tva": "taxabil"}]
    assert sorted(_note(linii)) == [("4426", "401", Decimal("84.00")), ("6022", "401", Decimal("400.00"))]


def test_ac504_jumatatea_nedeductibila_se_rotunjeste_half_up():
    from core import deducere_vehicul as dv
    assert dv.nedeductibil(Decimal("84")) == Decimal("42.00") and dv.nedeductibil(Decimal("43.75")) == Decimal("21.88")


def test_ac504_optiunea_e_distincta_de_prorata_si_e_in_destinatii():
    from core import deducere_vehicul as dv
    assert dv.VEHICUL in dv.DESTINATII                                                 # aceeași listă validează factura (repo_facturi)
    assert dv.VEHICUL != "prorata"


# ── AC522 · avertizarea ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac522_avertizarea_apare_la_carburant_si_e_aceeasi_ca_la_bon():
    from core import bon_tva_deductibil as bt, deducere_vehicul as dv
    a = dv.avertizare([{"descriere": "Servicii contabilitate"}, {"descriere": "Motorina standard"}])
    assert a and a.startswith(bt.nota_cont("6022")) and "Deducere 50%" in a
    assert dv.avertizare([{"descriere": "Servicii contabilitate"}]) is None


def test_ac522_avertizarea_nu_schimba_deducerea():
    """Linia de carburant fără opțiunea aleasă rămâne cu deducerea integrală (regimul nu se deduce din denumire)."""
    linii = [{"cont": "6022", "cota_tva": "21", "cantitate": Decimal("1"), "pret_unitar": Decimal("400"), "destinatie_tva": "taxabil",
              "descriere": "Motorina"}]
    assert ("4426", "401", Decimal("84.00")) in _note(linii)


# ── AC510 · perioada TVA după vector (pur: alegerea perioadei) ──────────────────────────────────────────────────────────────────────────────
def test_ac510_luna_dintr_un_trimestru_se_compara_cu_trimestrul_ei():
    import datetime
    from core.common import Perioada, fereastra_tva
    inc, sf = fereastra_tva(Perioada(2026, luna=11), "T")
    assert (inc, sf) == (datetime.date(2026, 10, 1), datetime.date(2027, 1, 1))     # noiembrie -> T4/2026, nu T3
