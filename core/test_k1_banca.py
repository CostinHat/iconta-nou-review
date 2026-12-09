# -*- coding: utf-8 -*-
"""core/test_k1_banca.py — testele de serviciu 17.5-K1 pentru Bancă: AC505 (numărul întreg al facturii în descriere), AC506 (contul ales la
import), AC507 (soldurile din soldul intermediar), AC508 (card -> 542 cu titular, pachet -> 627), AC509 (împrumutul fără sursă cere creditorul),
AC525 (sugestiile contului corespondent), AC527 (fiecare IBAN pe analiticul lui). Conturile bancare se scriu într-o schemă efemeră, anulată.
IBAN-urile sunt sintetice (cifra de control verificată).
"""
import io
import os

import psycopg2
import pytest

from core import tenant_provisioning as _tprov

IBAN_1, IBAN_2 = "RO08TEST0000000000000001", "RO78TEST0000000000000002"


# ── AC505 · numărul facturii în descriere ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac505_numarul_intreg_cu_spatii_si_separatori():
    from core import reconciliere as rc
    assert rc.numar_complet_in_descriere("TEST", "00427", "Plat factura TEST 00427")
    assert rc.numar_complet_in_descriere("", "TEST00427", "OP plata TEST-00427 conform")
    assert not rc.numar_complet_in_descriere("TEST", "00427", "Plat factura TEST 427")        # zerourile sunt ale numărului
    assert not rc.numar_complet_in_descriere("TEST", "00427", "Plat factura TEST 004271")     # alt număr, mai lung
    assert not rc.numar_complet_in_descriere("", "427", "Plata 427")                          # prea scurt, fără serie


# ── AC507 · soldurile din soldul intermediar ────────────────────────────────────────────────────────────────────────────────────────────────
def _tx(data, suma, sold):
    return {"data": data, "suma": suma, "sold": sold, "detalii": "probă"}


@pytest.mark.parametrize("ordine", ["cronologica", "inversa"])
def test_ac507_deschidere_si_inchidere_in_ambele_ordini(ordine):
    from core import banca_parser as bp
    tx = [_tx("03.11.2026", 200.0, 1200.0), _tx("05.11.2026", -50.0, 1150.0)]
    r = bp.solduri_din_intermediar(tx if ordine == "cronologica" else list(reversed(tx)))
    assert (r["sold_initial"]["suma"], r["sold_final"]["suma"], r["abateri_sold"]) == (1000.0, 1150.0, [])


def test_ac507_diferenta_de_un_ban_se_localizeaza():
    from core import banca_parser as bp
    r = bp.solduri_din_intermediar([_tx("03.11.2026", 200.0, 1200.0), _tx("05.11.2026", -50.0, 1150.01)])
    assert [(a["data"], a["diferenta"]) for a in r["abateri_sold"]] == [("2026-11-05", 0.01)]


# ── AC508 / AC509 / AC525 · contul propus ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac508_plata_cu_cardul_pe_542_cu_titular_si_pachetul_pe_627():
    from core import banca
    r = banca.regula_cont({"sens": "debit", "suma": 120, "descriere": "Plata POS card 4111; titular POPESCU ION"})
    assert (r["nota"]["debit"], r["nota"]["credit"], r["nota"]["titular"]) == ("542", "5121", "Popescu Ion")
    assert r["sigur"] is True
    p = banca.regula_cont({"sens": "debit", "suma": 25, "descriere": "Taxa lunara pachet ING FIX"})
    assert (p["nota"]["debit"], p["nota"]["credit"], p["sigur"]) == ("627", "5121", True)


def test_ac509_imprumutul_fara_sursa_cere_creditorul():
    from core import banca
    r = banca.regula_cont({"sens": "credit", "suma": 5000, "descriere": "Imprumut firma conform contract"})
    assert r["nota"] is None and r["sigur"] is False and "4551" in r["cere"] and "5191" in r["cere"]


def test_ac525_partenerul_presupus_nu_se_conteaza_fara_alegere_si_sugestiile_sunt_ale_comenzii():
    from core import banca
    r = banca.regula_cont({"sens": "debit", "suma": 300, "descriere": "OP diverse"})
    assert r["sigur"] is False
    assert [s[0] for s in banca.SUGESTII_CONT][:5] == ["627", "581", "542", "473", "4551"]


# ── AC506 / AC527 · conturile bancare ale firmei ────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def schema():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("fără DATABASE_URL")
    try:
        c = psycopg2.connect(url)
    except Exception as e:   # noqa: BLE001
        pytest.skip("baza de test indisponibilă: %s" % e)
    s = "efemer_k1_banca"
    try:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % s)
            cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), s))
            cur.execute('SET search_path TO "%s", public' % s)
        yield c, s
    finally:
        c.rollback()
        c.close()


def test_ac527_fiecare_iban_pe_analiticul_lui_fara_dubluri(schema):
    from core import conturi_bancare as cb, erori
    c, s = schema
    a = cb.salveaza(c, s, IBAN_1, "5121.01", banca="Banca Test")
    b = cb.salveaza(c, s, IBAN_2, "5121.02", banca="Banca Test")
    assert (a["cont"], b["cont"]) == ("5121.01", "5121.02")
    with pytest.raises(erori.Conflict):
        cb.salveaza(c, s, "RO49AAAA1B31007593840000", "5121.01")              # același analitic pe alt IBAN
    with pytest.raises(erori.DateInvalide):
        cb.salveaza(c, s, IBAN_1, "5124.01", valuta="RON")                     # lei pe 5124
    assert cb.salveaza(c, s, IBAN_1, "5121.01")["id"] == a["id"]             # din nou: același rând
    assert len(cb.lista(c, s)) == 2


def test_ac506_contul_ales_la_import_si_refuzul_iban_ului_incompatibil(schema):
    from core import conturi_bancare as cb
    c, s = schema
    a = cb.salveaza(c, s, IBAN_1, "5121.01", banca="Banca Test")
    b = cb.salveaza(c, s, IBAN_2, "5121.02", banca="Banca Test")
    assert cb.cont_pentru_import(c, s, None, None) == (None, None, True)      # două conturi, extras fără IBAN: se cere alegerea
    ales, motiv, cere = cb.cont_pentru_import(c, s, None, b["id"])
    assert (ales["cont"], motiv, cere) == ("5121.02", None, False)
    _a, motiv, cere = cb.cont_pentru_import(c, s, IBAN_1, b["id"])            # fișierul e al lui 5121.01: alegerea 5121.02 se refuză
    assert _a is None and "5121.01" in motiv and cere is True
    assert cb.cont_pentru_import(c, s, IBAN_1, None)[0]["id"] == a["id"]      # IBAN-ul recunoscut hotărăște
