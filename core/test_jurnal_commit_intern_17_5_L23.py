# -*- coding: utf-8 -*-
"""17.5-L23, AC760 (C356) — evenimentul jurnalului acțiunilor și efectul cererii sunt atomice și când use-case-ul își confirmă singur tranzacția
în interiorul conexiunii (`conn.commit()`, ca «Adaugă cont» din Plan de conturi). Martorul L22: efectul confirmat, zero evenimente (jurnalul se
scria numai la ieșirea din `db.get_conn`, pe o tranzacție nouă, goală).

Proba lucrează pe baza de test fără urme: efectul e un tabel temporar, iar scrierea evenimentului (`jurnal_actiuni.inregistreaza`) e înlocuită
cu un martor care notează tranzacția în care a fost chemat (jurnalul real e numai-adăugare: o probă care l-ar confirma ar rămâne în bază)."""
import types

import pytest

from core import jurnal_actiuni as J

RUTA = "/tenants/{tenant_id}/plan-conturi"


def _baza():
    from core import db
    try:
        db.pool()
    except RuntimeError:
        db.init_pool()
    return db


@pytest.fixture
def cerere(monkeypatch):
    """O cerere autentificată POST pe ruta «Adaugă cont»; martorul notează (tranzacția, descrierea) fiecărui eveniment cerut."""
    scrise = []

    def martor(cur, **k):
        cur.execute("SELECT pg_current_xact_id_if_assigned()::text")
        scrise.append((cur.fetchone()[0], k["felul"], k.get("tenant_id")))
        return len(scrise)

    monkeypatch.setattr(J, "inregistreaza", martor)
    scope = {"method": "POST", "route": types.SimpleNamespace(path=RUTA), "path_params": {"tenant_id": 1}}
    jeton = J.porneste(scope, {"uid": 1, "rol": "admin_firma", "firm": 1})
    yield scrise
    J.opreste(jeton)


def _xact(cur):
    cur.execute("SELECT pg_current_xact_id_if_assigned()::text")
    return cur.fetchone()[0]


def test_commitul_din_interiorul_conexiunii_scrie_evenimentul_in_aceeasi_tranzactie_cu_efectul(cerere):
    db = _baza()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE l23_efect (x int) ON COMMIT DROP")
            cur.execute("INSERT INTO l23_efect VALUES (1)")
            tranzactia = _xact(cur)
        conn.commit()   # use-case-ul își confirmă singur efectul
    assert [(t, f) for t, f, _ in cerere] == [(tranzactia, "POST " + RUTA)], cerere
    assert cerere[0][2] == 1   # firma din ruta cererii


def test_fara_commit_intern_evenimentul_se_scrie_o_singura_data_la_iesire(cerere):
    db = _baza()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE l23_efect (x int) ON COMMIT DROP")
            tranzactia = _xact(cur)
    assert [t for t, _f, _ in cerere] == [tranzactia]


def test_doua_commituri_cu_scrieri_in_aceeasi_cerere_dau_un_singur_eveniment(cerere):
    db = _baza()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE l23_efect (x int) ON COMMIT DROP")
            prima = _xact(cur)
        conn.commit()
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE l23_efect2 (x int) ON COMMIT DROP")
    assert [t for t, _f, _ in cerere] == [prima]


def test_eroarea_inainte_de_confirmare_nu_lasa_nici_efectul_nici_evenimentul(cerere):
    db = _baza()
    with pytest.raises(ZeroDivisionError):
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE TEMP TABLE l23_efect (x int) ON COMMIT DROP")
            raise ZeroDivisionError("refuz înaintea confirmării")
    assert cerere == []


def test_jurnalul_care_nu_se_poate_scrie_opreste_confirmarea_efectului(monkeypatch):
    db = _baza()

    def cade(cur, **k):
        raise RuntimeError("jurnalul nu s-a putut scrie")

    monkeypatch.setattr(J, "inregistreaza", cade)
    scope = {"method": "POST", "route": types.SimpleNamespace(path=RUTA), "path_params": {"tenant_id": 1}}
    jeton = J.porneste(scope, {"uid": 1, "rol": "admin_firma", "firm": 1})
    try:
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE TEMP TABLE IF NOT EXISTS l23_martor (x int)")
            J.opreste(jeton)
            conn.commit()   # tabelul martor, fără cerere: nicio scriere în jurnal
            jeton = J.porneste(scope, {"uid": 1, "rol": "admin_firma", "firm": 1})
            with conn.cursor() as cur:
                cur.execute("INSERT INTO l23_martor VALUES (7)")
            with pytest.raises(RuntimeError):
                conn.commit()   # efectul nu rămâne confirmat singur
            conn.rollback()
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM l23_martor")
                assert cur.fetchone()[0] == 0
                cur.execute("DROP TABLE l23_martor")
            J.opreste(jeton)
            jeton = None
            conn.commit()
    finally:
        if jeton is not None:
            J.opreste(jeton)


def test_confirmarea_in_afara_unei_cereri_nu_scrie_niciun_eveniment(monkeypatch):
    db = _baza()
    scrise = []
    monkeypatch.setattr(J, "inregistreaza", lambda cur, **k: scrise.append(k))
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE l23_efect (x int) ON COMMIT DROP")
        conn.commit()
    assert scrise == []
