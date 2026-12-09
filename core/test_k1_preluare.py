# -*- coding: utf-8 -*-
"""core/test_k1_preluare.py — testele de serviciu 17.5-K1 pentru preluare: AC500 (data soldurilor din antetul balanței), AC501 (TVA-ul
soldurilor pe parteneri la cota istorică; suma în coloana «TVA la încasare»), AC502 (cota de capital și cota de beneficii/pierderi, separate),
AC511 (vectorul fiscal pe perioade, D112). Vectorul se scrie într-o schemă efemeră, anulată la sfârșit.
"""
import datetime
import io
from decimal import Decimal

import psycopg2
import pytest

from core import tenant_provisioning as _tprov


# ── AC500 · data din antetul coloanei de sold final ────────────────────────────────────────────────────────────────────────────────────────
def test_ac500_data_soldului_final_din_antet():
    from core import solduri_api as sa
    antet = [["Balanta de verificare SAGA", "", ""], ["Cont", "Sold initial 01.01.2026", "Rulaje", "Sold final 31.10.2026"]]
    assert sa.data_din_antet(antet) == {"data": "2026-10-31", "text": "Sold final 31.10.2026"}


def test_ac500_antete_contradictorii_cer_alegere_iar_fara_data_nu_se_propune_nimic():
    from core import solduri_api as sa
    r = sa.data_din_antet([["Sold final 31.10.2026", "Solduri finale la 30.09.2026"]])
    assert r["contradictii"] == ["2026-09-30", "2026-10-31"] and "data" not in r
    assert sa.data_din_antet([["Cont", "Sold initial 01.01.2026", "Sold final"]]) is None   # data soldului inițial nu e a soldului final


# ── AC501 · TVA la cota istorică; suma în coloana indicatorului ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("zi, total, tva", [(datetime.date(2025, 6, 27), "119", "19.00"), (datetime.date(2025, 7, 31), "119", "19.00"),
                                            (datetime.date(2025, 8, 1), "121", "21.00")])
def test_ac501_tva_din_total_la_cota_din_ziua_facturii(zi, total, tva):
    from core import common as c, tva_calcul as tc
    cota = int(c.cota("tva_standard", zi)[0] * 100)
    assert tc.tva_din_total(Decimal(total), cota) == Decimal(tva)


def test_ac501_suma_in_coloana_tva_la_incasare_e_tva_neexigibil_nu_indicator():
    from core import solduri_parteneri_api as sp
    assert sp.e_suma_tva("45,60") and sp.e_suma_tva("1.234,56") and sp.e_suma_tva("19")
    assert not sp.e_suma_tva("da") and not sp.e_suma_tva("1") and not sp.e_suma_tva("0") and not sp.e_suma_tva("")


# ── AC502 · cota de capital și cota de beneficii / pierderi ─────────────────────────────────────────────────────────────────────────────────
CSV_ASOCIATI = ("Nume;CNP;Cota capital;Cota beneficii/pierderi\n"
                "Popescu Ion;1800101221144;60;70\n"
                "Ionescu Ana;2850202221135;40;30\n")


def test_ac502_cele_doua_cote_se_citesc_separat_si_fiecare_da_100():
    from core import asociati_import_api as ai
    r = ai.extrage(CSV_ASOCIATI.encode("utf-8"), "asociati.csv")
    assert [(x["cota"], x["cota_beneficii"]) for x in r] == [(60.0, 70.0), (40.0, 30.0)]
    co = ai.coerenta_cote(r)
    assert (co["total"], co["coincide"], co["total_beneficii"], co["coincide_beneficii"]) == (100.0, True, 100.0, True)
    gresit = [dict(r[0], cota_beneficii=80.0), r[1]]
    assert ai.coerenta_cote(gresit)["coincide_beneficii"] is False


def test_ac502_importul_vechi_cu_o_singura_cota_ramane_valabil():
    from core import asociati_import_api as ai
    r = ai.extrage("Nume;CNP;Cota\nPopescu Ion;1800101221144;100\n".encode("utf-8"), "asociati.csv")
    assert r[0]["cota"] == 100.0 and r[0]["cota_beneficii"] is None
    assert "total_beneficii" not in ai.coerenta_cote(r)


# ── AC511 · vectorul fiscal pe perioade ─────────────────────────────────────────────────────────────────────────────────────────────────────
TEXT_VECTOR = """VECTOR FISCAL
Taxa pe valoarea adaugata      lunar        01.04.2024   01.04.2026
Taxa pe valoarea adaugata      trimestrial  12.11.2026
412 Contributia de asigurari sociale  lunar  23.11.2026
432 Contributia asiguratorie pentru munca  lunar  23.11.2026
480 Contributia de asigurari sociale de sanatate  lunar  23.11.2026
602 Impozit pe veniturile din salarii  lunar  23.11.2026
"""


def test_ac511_pdf_ul_vectorului_da_perioadele_tva_cu_pauza_si_obligatiile_salariale():
    from core import vector_fiscal_perioade as vf
    r = vf.din_text(TEXT_VECTOR)
    assert [(x["obligatie"], x["periodicitate"], x["de_la"], x["pana_la"]) for x in r] == [
        ("tva", "lunar", "2024-04-01", "2026-04-01"), ("tva", "trimestrial", "2026-11-12", None),
        ("412", "lunar", "2026-11-23", None), ("432", "lunar", "2026-11-23", None),
        ("480", "lunar", "2026-11-23", None), ("602", "lunar", "2026-11-23", None)]


@pytest.fixture
def schema():
    import os
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("fără DATABASE_URL")
    try:
        c = psycopg2.connect(url)
    except Exception as e:   # noqa: BLE001
        pytest.skip("baza de test indisponibilă: %s" % e)
    s = "efemer_k1_preluare"
    try:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % s)
            cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), s))
            cur.execute('SET search_path TO "%s", public' % s)
        yield c, s
    finally:
        c.rollback()
        c.close()


def test_ac511_perioadele_se_salveaza_fara_dubluri_si_refuza_suprapunerea(schema):
    from core import erori, vector_fiscal_perioade as vf
    c, s = schema
    randuri = vf.din_text(TEXT_VECTOR)
    r1 = vf.salveaza(c, s, randuri, "pdf")
    assert r1["adaugate"] == 6
    r2 = vf.salveaza(c, s, randuri, "pdf")                     # reimportul aceluiași PDF
    assert (r2["adaugate"], r2["deja"]) == (0, 6)
    with pytest.raises(erori.Conflict, match="se suprapune"):
        vf.salveaza(c, s, [{"obligatie": "tva", "periodicitate": "lunar", "de_la": "2025-01-01", "pana_la": "2025-12-31"}], "manual")
    with c.cursor() as cur:
        cur.execute("SELECT count(*) FROM %s.vector_fiscal_perioade" % s)
        assert cur.fetchone()[0] == 6                           # refuzul n-a scris nimic


def test_ac511_periodicitatea_lunii_dupa_vector_si_d112(schema):
    from core import vector_fiscal_perioade as vf
    c, s = schema
    vf.salveaza(c, s, vf.din_text(TEXT_VECTOR), "pdf")
    with c.cursor() as cur:
        assert vf.periodicitate_la(cur, s, "tva", 2025, 3)[0] == "lunar"
        assert vf.periodicitate_la(cur, s, "tva", 2026, 7) == ("pauza", None)
        assert vf.periodicitate_la(cur, s, "tva", 2026, 11)[0] == "trimestrial"
        assert vf.periodicitate_la(cur, s, "412", 2026, 11)[0] == "lunar"
        assert vf.periodicitate_la(cur, s, "101", 2026, 11) is None   # obligație fără perioade: rămâne profilul firmei
    d = vf.d112(c, s)
    assert d["periodicitate"] == "lunar" and d["obligatii"] == ["412", "432", "480", "602"] and str(d["de_la"]) == "2026-11-23"
