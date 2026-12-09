# -*- coding: utf-8 -*-
"""core/test_k1_raportari.py — testele de serviciu 17.5-K1 pentru Panou Admin › Raportări: AC514 (sesizarea escaladată rămâne și la
utilizatori), AC516 (un rând pe fir), AC524 (alerta unică la escaladare), AC529 (firul nerăspuns și legarea răspunsului dat în alt fir).

Cabinetele, utilizatorii și firele se scriu pe o singură conexiune, anulată la sfârșit; `db.get_conn` o primește prin proxy. Momentele
mesajelor se scriu explicit (o tranzacție are un singur `now()`).
"""
import contextlib
import datetime

import pytest
from psycopg2.extras import RealDictCursor

from core import db as _db

T0 = datetime.datetime(2026, 11, 2, 9, 0, tzinfo=datetime.timezone.utc)


def _db_ok():
    try:
        _db.init_pool()
        with _db.get_conn():
            return True
    except Exception:
        return False


class _ConnProxy:
    def __init__(self, real): object.__setattr__(self, "_real", real)
    def __getattr__(self, n): return getattr(self._real, n)
    def commit(self): pass
    def rollback(self): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False


@pytest.fixture
def lume(monkeypatch):
    """Un cabinet real (nemarcat de test), unul de test și un al doilea cabinet real, fiecare cu un utilizator."""
    _db.init_pool()
    c = _db.pool().getconn()
    try:
        cab, usr = {}, {}
        with c.cursor(cursor_factory=RealDictCursor) as cur:
            for k, de_test in (("real", False), ("test", True), ("altul", False)):
                cur.execute("INSERT INTO public.accounting_firms (nume, de_test) VALUES (%s, %s) RETURNING id", ("Cabinet K1 %s" % k, de_test))
                cab[k] = cur.fetchone()["id"]
                cur.execute("INSERT INTO public.users (email,password_hash,nume,prenume,rol,accounting_firm_id,activ) "
                            "VALUES (%s,'x','N','N','admin_firma',%s,true) RETURNING id", ("k1_rap_%s@invalid" % k, cab[k]))
                usr[k] = cur.fetchone()["id"]

        @contextlib.contextmanager
        def _fake(schema=None):
            yield _ConnProxy(c)
        monkeypatch.setattr(_db, "get_conn", _fake)
        yield {"c": c, "cab": cab, "usr": usr}
    finally:
        c.rollback()
        _db.pool().putconn(c)


def _fir(c, autor, cabinet, mesaje, subiect="Probă K1", decizie=None, pentru_admin=False):
    """mesaje = [(rol_autor, minute după T0)]."""
    with c.cursor() as cur:
        cur.execute("INSERT INTO public.raportari (autor_id, cabinet_id, subiect, tip, triaj_decizie, pentru_admin) "
                    "VALUES (%s,%s,%s,'sesizare',%s,%s) RETURNING id", (autor, cabinet, subiect, decizie, pentru_admin))
        rid = cur.fetchone()[0]
        for rol, minute in mesaje:
            cur.execute("INSERT INTO public.raportari_mesaje (raportare_id, autor_id, rol_autor, text, creat_la) VALUES (%s,%s,%s,'text',%s)",
                        (rid, autor if rol == "utilizator" else None, rol, T0 + datetime.timedelta(minutes=minute)))
    return rid


def _lista(c):
    from core import raportari_api as ra
    return {r["id"]: r for r in ra.toate_raportarile(c)["raportari"]}


# ── AC529 · nerăspuns ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac529_nerasp_e_mesajul_utilizatorului_mai_nou_decat_raspunsul_si_legarea():
    from core import raportari_api as ra
    t = lambda m: T0 + datetime.timedelta(minutes=m)   # noqa: E731
    assert ra.nerasp(t(5), None, None) is True
    assert ra.nerasp(t(5), t(6), None) is False                  # răspuns după mesaj
    assert ra.nerasp(t(7), t(6), None) is True                   # mesaj nou după răspuns
    assert ra.nerasp(t(5), None, t(6)) is False                  # legat de răspunsul din alt fir
    assert ra.nerasp(t(7), None, t(6)) is True                   # mesaj nou după legare
    assert ra.nerasp(None, None, None) is False


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac529_raspunsul_asistentului_ai_nu_stinge_firul_si_legarea_il_scoate_din_nerasp(lume):
    from core import raportari_api as ra
    c, u, cab = lume["c"], lume["usr"], lume["cab"]
    a = _fir(c, u["real"], cab["real"], [("utilizator", 0), ("ai", 1)])          # numai confirmarea automată
    b = _fir(c, u["real"], cab["real"], [("utilizator", 2), ("admin", 3)])        # răspunsul echipei, dat aici
    l0 = _lista(c)
    assert (l0[a]["nerasp"], l0[b]["nerasp"]) == (True, False)
    assert ra.acopera(c, a, b, None)["ok"] is True
    l1 = _lista(c)
    assert l1[a]["nerasp"] is False and l1[a]["acoperita_de"] == b
    # un mesaj nou al utilizatorului în firul legat îl readuce în «Nerăspunse»
    with c.cursor() as cur:
        cur.execute("INSERT INTO public.raportari_mesaje (raportare_id, autor_id, rol_autor, text, creat_la) VALUES (%s,%s,'utilizator','iar',"
                    "now() + interval '1 minute')", (a, u["real"]))
    assert _lista(c)[a]["nerasp"] is True


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac529_legarea_refuza_alt_cabinet_acelasi_fir_si_firul_fara_raspuns(lume):
    from core import raportari_api as ra
    c, u, cab = lume["c"], lume["usr"], lume["cab"]
    a = _fir(c, u["real"], cab["real"], [("utilizator", 0)])
    fara = _fir(c, u["real"], cab["real"], [("utilizator", 1)])
    strain = _fir(c, u["altul"], cab["altul"], [("utilizator", 2), ("admin", 3)])
    assert ra.acopera(c, a, strain, None)["cod"] == "ALT_CABINET"
    assert ra.acopera(c, a, a, None)["cod"] == "ACELASI_FIR"
    assert ra.acopera(c, a, fara, None)["cod"] == "FARA_RASPUNS"
    assert ra.acopera(c, a, 10 ** 9, None)["cod"] == "INEXISTENT"
    assert _lista(c)[a]["acoperita_de"] is None


# ── AC514 / AC516 · fire și file ────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac514_ac516_firul_escaladat_apare_o_singura_data_cu_acelasi_id(lume):
    c, u, cab = lume["c"], lume["usr"], lume["cab"]
    e = _fir(c, u["real"], cab["real"], [("utilizator", 0), ("ai", 1), ("utilizator", 2), ("utilizator", 3)],
             decizie="escaladare", pentru_admin=True)
    toate = [r for r in _lista(c).values() if r["id"] == e]
    assert len(toate) == 1                                                           # un rând pe fir, oricâte mesaje
    r = toate[0]
    assert r["pentru_admin"] is True and r["triaj_decizie"] == "escaladare" and r["nerasp"] is True


# ── AC524 · alerta unică la escaladare ──────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac524_o_singura_alerta_fara_continut_numai_pentru_cabinetul_real(lume, monkeypatch):
    from core import common, raportari_ai as rai
    c, u, cab = lume["c"], lume["usr"], lume["cab"]
    monkeypatch.setattr(common, "cfg", lambda k, implicit=None: "0700000000" if k == "ALERTA_WA_CATRE" else implicit)
    trimise = []
    transport = lambda catre, eticheta, cheie: trimise.append((catre, eticheta, cheie))   # noqa: E731
    real = _fir(c, u["real"], cab["real"], [("utilizator", 0)], subiect="Subiect confidențial", decizie="escaladare")
    de_test = _fir(c, u["test"], cab["test"], [("utilizator", 0)], decizie="escaladare")
    neescaladat = _fir(c, u["real"], cab["real"], [("utilizator", 0)], decizie="raspuns")
    assert rai.alerta_escaladare(real, transport) is not None
    assert rai.alerta_escaladare(real, transport) is None                           # reprocesarea nu mai trimite
    assert rai.alerta_escaladare(de_test, transport) is None
    assert rai.alerta_escaladare(neescaladat, transport) is None
    assert len(trimise) == 1
    catre, eticheta, cheie = trimise[0]
    assert catre == "+40700000000" and cheie == "raportari"
    assert "Cabinet K1 real" in eticheta and "confidențial" not in eticheta and "text" not in eticheta
    with c.cursor() as cur:
        cur.execute("SELECT id, alerta_escaladare_la IS NOT NULL FROM public.raportari WHERE id = ANY(%s) ORDER BY id",
                    ([real, de_test, neescaladat],))
        assert cur.fetchall() == [(real, True), (de_test, False), (neescaladat, False)]


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac524_transportul_cazut_nu_reia_trimiterea(lume, monkeypatch):
    from core import common, raportari_ai as rai
    c, u, cab = lume["c"], lume["usr"], lume["cab"]
    monkeypatch.setattr(common, "cfg", lambda k, implicit=None: "0700000000" if k == "ALERTA_WA_CATRE" else implicit)
    def _cade(*a):
        raise RuntimeError("Meta indisponibil")
    rid = _fir(c, u["real"], cab["real"], [("utilizator", 0)], decizie="escaladare")
    assert rai.alerta_escaladare(rid, _cade) is None
    trimise = []
    assert rai.alerta_escaladare(rid, lambda *a: trimise.append(a)) is None          # revendicată o dată: nicio a doua alertă
    assert trimise == []
