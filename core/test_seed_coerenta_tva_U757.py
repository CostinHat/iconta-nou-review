# -*- coding: utf-8 -*-
"""core/test_seed_coerenta_tva_U757.py — AC696 (CONFORMITATE R32): TVA-ul de pe antet și cel din linii în fixturile COER.

Populația: facturile seriei COER din `date_test/seed/transa2_coerenta_tva.py`, pe toate firmele copiei de test. Recalculul din linii
(Σ cantitate × preț × cota / 100, rotunjit la leu) se confruntă cu antetul; mulțimea divergențelor găsite trebuie să fie EXACT mulțimea
declarată în seed (`DIVERGENTE_INTENTIONATE`), pe identitate — CUI-ul firmei, seria, numărul, sensul — și pe valori. O numărătoare nu
apără identitatea: o a patra divergență sau o cheie schimbată cu numărul păstrat (trei) se refuză. Martorul curat: COER-T6 emisă de
P2 (taxare inversă, fără TVA), 0 / 0.
"""
import importlib.util
import os

import pytest

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _seed():
    spec = importlib.util.spec_from_file_location("transa2_coerenta_tva", os.path.join(RAD, "date_test", "seed", "transa2_coerenta_tva.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S = _seed()
CUI = dict({k: cui for k, _n, cui, *_r in S.FIRME}, S4=S.S4_CUI)


def declarate():
    """{(cui, serie, numar, sens): (antet, linii)} din seed."""
    return {(CUI[firma], S.SERIE, "%s-%s" % (S.SERIE, k), sens): (antet, linii)
            for (k, sens), (firma, antet, linii, _motiv) in S.DIVERGENTE_INTENTIONATE.items()}


def confrunta(gasite, decl):
    """Refuzurile: divergență nedeclarată, declarată dar negăsită, sau cu alte valori."""
    rele = []
    for cheie in sorted(set(gasite) - set(decl)):
        rele.append(("nedeclarată", cheie, gasite[cheie]))
    for cheie in sorted(set(decl) - set(gasite)):
        rele.append(("declarată, negăsită", cheie, decl[cheie]))
    for cheie in sorted(set(decl) & set(gasite)):
        if tuple(decl[cheie]) != tuple(gasite[cheie]):
            rele.append(("alte valori", cheie, (decl[cheie], gasite[cheie])))
    return rele


def test_divergentele_declarate_sunt_cele_trei_din_R32_cu_motiv():
    d = declarate()
    assert sorted((c[0], c[2], c[3], v) for c, v in d.items()) == sorted([
        (CUI["P1"], "COER-T5", "primita", (2000, 0)), (CUI["S3"], "COER-T5", "emisa", (2000, 0)), (CUI["S1"], "COER-T6", "primita", (0, 8400))])
    assert all(len(m) > 40 for (_f, _a, _l, m) in S.DIVERGENTE_INTENTIONATE.values())


def test_antetul_se_deriva_din_linii_in_afara_exceptiilor():
    assert S.tva_antet("T1", "emisa", 50000, 10500, 21) == 10500
    assert S.tva_antet("T6", "emisa", 40000, 0, 0) == 0                   # martorul curat
    assert S.tva_antet("T6", "primita", 40000, 0, 21) == 0                # excepția declarată păstrează antetul scenariului
    assert S.tva_antet("T2", "primita", 80000, 99999, 21) == 16800        # o valoare de scenariu greșită nu ajunge pe antet


def test_a_patra_divergenta_e_refuzata():
    gasite = dict(declarate())
    gasite[(CUI["P2"], "COER", "COER-T2", "primita")] = (16801, 16800)
    assert confrunta(gasite, declarate()) == [("nedeclarată", (CUI["P2"], "COER", "COER-T2", "primita"), (16801, 16800))]


def test_cheie_schimbata_cu_numarul_pastrat_e_refuzata():
    gasite = dict(declarate())
    v = gasite.pop((CUI["S3"], "COER", "COER-T5", "emisa"))
    gasite[(CUI["P2"], "COER", "COER-T5", "emisa")] = v
    assert len(gasite) == 3
    assert [r[0] for r in confrunta(gasite, declarate())] == ["nedeclarată", "declarată, negăsită"]


# ── pe copia de test: populația COER, confruntată cu baza ──
from core import db  # noqa: E402


def _db_ok():
    try:
        db.init_pool()
        with db.get_conn():
            return True
    except Exception:
        return False


def divergente_coer_din_baza():
    """({(cui, serie, numar, sens): (antet, linii)} divergente, {aceeași cheie: (antet, linii)} toate facturile COER)."""
    toate = {}
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT schema_name, cui FROM public.tenants WHERE schema_name ~ '^tenant_[0-9]+$' ORDER BY schema_name")
        for schema, cui in cur.fetchall():
            cur.execute("SELECT to_regclass(%s)", ("%s.facturi" % schema,))
            if cur.fetchone()[0] is None:
                continue
            cur.execute('SELECT f.serie, f.numar, f.directie, f.tva, COALESCE((SELECT ROUND(SUM(l.cantitate * l.pret_unitar * l.cota_tva / 100)) '
                        'FROM "%s".factura_linii l WHERE l.factura_id = f.id), 0) FROM "%s".facturi f WHERE f.serie = %%s' % (schema, schema),
                        (S.SERIE,))
            for serie, numar, sens, antet, linii in cur.fetchall():
                toate[(cui, serie, numar, sens)] = (int(round(antet)), int(linii))
        conn.rollback()
    return {k: v for k, v in toate.items() if abs(v[0] - v[1]) > 0}, toate


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_populatia_COER_din_copia_de_test_are_exact_divergentele_declarate():
    div, toate = divergente_coer_din_baza()
    assert len(toate) >= 15, "anti-vacuu: %d facturi COER pe copie" % len(toate)
    assert confrunta(div, declarate()) == []
    assert toate[(CUI["P2"], "COER", "COER-T6", "emisa")] == (0, 0)        # martorul curat
