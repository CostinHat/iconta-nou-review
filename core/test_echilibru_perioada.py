# -*- coding: utf-8 -*-
"""core/test_echilibru_perioada.py — GARD C3 (integritate in timp): partida dubla pe perioada + orfani."""
import ast
import inspect
from decimal import Decimal
from core.echilibru_perioada import echilibru_perioada, orfani
from core import echilibru_perioada as _mod


def test_echilibru_verde_pe_partida_dubla():
    linii = [{"cont_debit": "4111", "cont_credit": "707", "suma": 1000},
             {"cont_debit": "607", "cont_credit": "401", "suma": 600}]
    sd, sc, ok = echilibru_perioada(linii)
    assert ok and sd == sc == Decimal(1600), (sd, sc)


def test_echilibru_prinde_dezechilibru_MUTATIE():
    """MUTATIE: o linie cu cont_credit LIPSA (parte rupta - editare/import stricat) -> suma intra doar pe debit ->
    Sigma debit != Sigma credit. Exact clasa pe care DUK NU o prinde (accepta GL structural valid dar dezechilibrat)."""
    linii = [{"cont_debit": "4111", "cont_credit": "707", "suma": 1000},
             {"cont_debit": "607", "cont_credit": None, "suma": 600}]   # <- credit lipsa
    sd, sc, ok = echilibru_perioada(linii)
    assert not ok, "dezechilibrul (o parte lipsa) trebuie prins"
    assert sd - sc == Decimal(600), (sd, sc)


def test_orfani_prinde_referinta_rupta():
    linii = [{"inregistrare_id": 1, "suma": 10}, {"inregistrare_id": 99, "suma": 20}]
    orf = orfani(linii, {1, 2, 3})
    assert len(orf) == 1 and orf[0]["inregistrare_id"] == 99


def test_echilibru_e_invariant_pur_nu_recalcul_NON_TAUTOLOGIE():
    """[non-tautologie C3] echilibru_perioada/orfani sunt invarianti CONTABILI pe ledger (Sigma debit=Sigma credit,
    referinta), NU recalcul al vreunui generator - nu apeleaza calcul_salariu / genereaza / d1XX. Verificat pe AST.
    E o proba de INTEGRITATE (o proprietate care trebuie sa tina), nu o confruntare generator-vs-el-insusi."""
    interzis = {"calcul_salariu", "taxe_cm", "genereaza", "calcul_d100", "calcul_d112", "pull"}
    for fn in (echilibru_perioada, orfani, _mod.echilibru_perioada_db):
        t = ast.parse(inspect.getsource(fn))
        nume = {n.id for n in ast.walk(t) if isinstance(n, ast.Name)}
        attrs = {n.attr for n in ast.walk(t) if isinstance(n, ast.Attribute)}
        assert not (nume | attrs) & interzis, "%s recalculeaza un generator - nu e invariant pur" % fn.__name__


# ---------------------------------------------------------------------------------------------------------------------------------------------
# [17.5-U756, AC708] controlul nocturn (scripts/audit_nocturn_contabil.py::controleaza) pe două firme sintetice și două perioade (2099), cu
# schemele create și desfăcute în aceeași tranzacție (ROLLBACK): partida dublă și orfanii pe firmă și perioadă; eroarea de citire e distinctă.
# ---------------------------------------------------------------------------------------------------------------------------------------------
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import audit_nocturn_contabil as AN  # noqa: E402

DDL_PROBA = """CREATE SCHEMA {s};
CREATE TABLE {s}.inregistrari (id integer PRIMARY KEY, data date NOT NULL, status text NOT NULL);
CREATE TABLE {s}.inregistrari_linii (id serial PRIMARY KEY, inregistrare_id integer, cont_debit varchar, cont_credit varchar, suma numeric);"""


class _Aceeasi:
    """Aceeași conexiune pentru fiecare «conectare» a controlului: schemele sintetice rămân în tranzacția testului (închiderea și rollback-ul
    controlului devin savepoint-uri), iar la sfârșit testul desface tot."""
    def __init__(self, conn):
        self.conn, self.n = conn, 0

    def __call__(self):
        self.n += 1
        self.conn.cursor().execute("SAVEPOINT an_%d" % self.n)
        return self

    def cursor(self):
        return self.conn.cursor()

    def set_session(self, **k):
        pass

    def rollback(self):
        self.conn.cursor().execute("ROLLBACK TO SAVEPOINT an_%d" % self.n)

    def close(self):
        pass


@pytest.fixture
def doua_firme():
    from core import db
    db.init_pool()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            for s in ("u756_firma_a", "u756_firma_b"):
                cur.execute(DDL_PROBA.format(s=s))
                for luna, id_ in ((1, 1), (2, 2)):
                    cur.execute("INSERT INTO %s.inregistrari VALUES (%%s, %%s, 'validata')" % s, (id_, "2099-%02d-15" % luna))
                    cur.execute("INSERT INTO %s.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES "
                                "(%%s, '4111', '707', 1190.00), (%%s, '607', '401', 300.50)" % s, (id_, id_))
        try:
            yield conn
        finally:
            conn.rollback()


def _rezultate(conn, firme):
    return {(r["firma"], r["perioada"]): r for r in AN.controleaza(_Aceeasi(conn), firme=firme, perioade=[(2099, 1), (2099, 2)])}


def test_ac708_n1_doua_firme_doua_perioade_echilibrate(doua_firme):
    rez = _rezultate(doua_firme, ["u756_firma_a", "u756_firma_b"])
    assert sorted(rez) == [(f, p) for f in ("u756_firma_a", "u756_firma_b") for p in ("2099-01", "2099-02")]
    for r in rez.values():
        assert (r["stare"], r["sigma_debit"], r["sigma_credit"], r["diferenta"], r["orfani"]) == ("ok", "1490.50", "1490.50", "0.00", 0), r


def test_ac708_n2_dezechilibru_orfan_si_firma_indisponibila(doua_firme):
    with doua_firme.cursor() as cur:
        cur.execute("INSERT INTO u756_firma_a.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (1, '628', NULL, 45.00)")
        cur.execute("INSERT INTO u756_firma_b.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (999, '6022', '401', 12.00)")
    rez = _rezultate(doua_firme, ["u756_firma_a", "u756_firma_b", "u756_firma_absenta"])
    a1, a2 = rez[("u756_firma_a", "2099-01")], rez[("u756_firma_a", "2099-02")]
    assert (a1["stare"], a1["diferenta"], a1["orfani"]) == ("abatere", "45.00", 0), "dezechilibrul numai în firma A, perioada 01"
    assert (a2["stare"], a2["diferenta"], a2["orfani"]) == ("ok", "0.00", 0)
    for p in ("2099-01", "2099-02"):
        b = rez[("u756_firma_b", p)]
        assert (b["stare"], b["diferenta"], b["orfani"]) == ("abatere", "0.00", 1), "orfanul numai în firma B"
        x = rez[("u756_firma_absenta", p)]
        assert x["stare"] == "eroare_citire" and x["orfani"] is None and "u756_firma_absenta" in x["eroare"], "eroarea de citire nu e verde"
