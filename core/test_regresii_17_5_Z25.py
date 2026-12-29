# -*- coding: utf-8 -*-
"""Regresiile lotului 17.5-Z25, pe baza de test, în tranzacții anulate."""
import pytest

from core import erori, jurnal_api
from core.test_regresii_17_5_Z5 import firma_z5  # noqa: F401


def test_AC1063_repartizarea_ong_refuzata_in_luna_inchisa(firma_z5):  # noqa: F811
    """[GPT, N027] cheltuiala din octombrie, repartizată AFSP; după închiderea lunii nu mai trece la «economic»."""
    conn, schema = firma_z5
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM public.tenants t WHERE NOT EXISTS (SELECT 1 FROM public.ong_repartizari r WHERE r.tenant_id = t.id) LIMIT 1")
        tid = cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari (data, numar, descriere, sursa, status) VALUES ('2026-10-10', 'AC1063', 'probă', 'manual', 'ciorna') RETURNING id")
        nota = cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s, '607', '371', 100) RETURNING id", (nota,))
        linie = cur.fetchone()[0]
        assert jurnal_api.salveaza_repartizare(conn, schema, tid, linie, "AFSP")["activitate"] == "AFSP"
        cur.execute("INSERT INTO perioade_blocate (an, luna) VALUES (2026, 10)")
        with pytest.raises(erori.Blocat):
            jurnal_api.salveaza_repartizare(conn, schema, tid, linie, "economic")
        cur.execute("SELECT activitate FROM public.ong_repartizari WHERE tenant_id = %s AND linie_id = %s", (tid, linie))
        assert cur.fetchall() == [("AFSP",)]


# ---------------------------------------------------------------- AC1064: monitorul legislativ nu raportează reușită peste surse căzute
@pytest.mark.parametrize("cade", [True, False])
def test_AC1064_sursa_cazuta_face_rularea_nereusita(monkeypatch, cade):
    from contextlib import nullcontext
    from core import db, monitor_fiscal as m
    chemate = []
    intervale = []

    def acte(emitent, de, pana, pagini=20):
        chemate.append(emitent)
        intervale.append((de, pana))
        if cade and emitent == "3":
            raise RuntimeError("500")
        return []
    monkeypatch.setattr(m, "acte_portal", acte)
    monkeypatch.setattr(m, "emite_alerte_programate", lambda conn: 0)
    monkeypatch.setattr(db, "init_pool", lambda: None)
    monkeypatch.setattr(db, "get_conn", lambda *a: nullcontext(None))
    monkeypatch.setattr("sys.argv", ["x", "--doar-emitere"])
    if cade:
        with pytest.raises(RuntimeError, match="Guvernul"):
            m._main()
    else:
        m._main()
    from datetime import timedelta
    assert chemate == list(m.PORTAL_EMITENTI) * 2
    inceput, sfarsit = intervale[0][0], intervale[-1][1]
    assert sfarsit - inceput == timedelta(days=m.PORTAL_ZILE)
    assert intervale == ([(inceput, inceput)] * len(m.PORTAL_EMITENTI)
                         + [(inceput + timedelta(days=1), sfarsit)] * len(m.PORTAL_EMITENTI))


# ---------------------------------------------------------------- AC1042: OUG 54/2026, art. 60
@pytest.mark.parametrize("brut, an, luna, facilitate, net", [(4325, 2027, 1, 200, 2699), (4325, 2027, 6, 200, 2699), (4325, 2027, 7, 100, 2658),
                                                              (4325, 2027, 12, 100, 2658), (4325, 2028, 1, 0, 2616), (10000, 2027, 1, 0, 5850)])
def test_AC1042_facilitatea_pe_2027(brut, an, luna, facilitate, net):
    from datetime import date
    from core.salarizare import calcul_salariu
    r = calcul_salariu(brut, la_data=date(an, luna, 1))
    assert (int(r["facilitate"]), int(r["net"])) == (facilitate, net)


def test_AC1060_contul_bancar_se_cere_numai_unde_serverul_il_foloseste():
    """Lista din ecranul Operațiuni = operațiunile a căror funcție de pe server trece prin `conturi_bancare.linii_operatiune`."""
    import io
    import os
    import re
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    uc, ruta, js = (io.open(os.path.join(rad, *c), encoding="utf-8").read() for c in (("core", "uc_tenants.py"), ("main.py",), ("static", "js", "ecrane", "operatiuni_ecran.js")))
    fn = {m.group(1): "linii_operatiune" in m.group(0) for m in re.finditer(r"^def (\w+)\(.*?(?=^def |\Z)", uc, flags=re.M | re.S)}
    pe_server = set()
    ops = re.findall(r'cheie: "(\w+)", titlu: "[^"]+", ruta: "([^"]+)"', js)
    for cheie, r in ops:
        m = re.search(r'"/tenants/\{tenant_id\}/%s"\)\s*\n(?:async )?def \w+.*?_uc_tenants\.(\w+)\(' % re.escape(r), ruta, flags=re.S)
        if fn.get(m.group(1)):
            pe_server.add(cheie)
    in_ecran = set(re.findall(r'"(\w+)"', re.search(r"const cuContBancar = \[(.*?)\]", js).group(1)))
    assert len(ops) >= 30 and in_ecran == pe_server


def test_AC1065_registrul_cu_ciorne_nu_se_inchide(monkeypatch):
    """[C039 la PFA] O ciornă închisă înăuntru nu se mai poate valida și nu mai intră în sold: luna se închide numai fără ciorne."""
    from core import rip_api
    raspunsuri = []

    class C:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql, *a): self.sql = sql
        def fetchone(self): return (raspunsuri[0],) if "rip_operatiuni" in self.sql else (7,)

    class Con:
        def cursor(self, **k): return C()
    monkeypatch.setattr(rip_api, "_are_inchideri", lambda c: True)
    monkeypatch.setattr(rip_api, "_tenant_schemei", lambda c, s: 1)
    monkeypatch.setattr(rip_api, "luni_inchise", lambda c, s: set())
    raspunsuri[:] = [1]
    assert "are 1 operațiune nevalidată" in rip_api.inchide_luna(Con(), "tenant_1", 2026, 12, 1)["eroare"]
    raspunsuri[:] = [0]
    assert rip_api.inchide_luna(Con(), "tenant_1", 2026, 12, 1)["stare"] == "inchisa"


# ---------------------------------------------------------------- AC1064: paginarea instabilă a portalului
def test_AC1064_paginare_instabila_nu_pierde_acte(monkeypatch):
    """MUTAȚIE: oprire la prima trecere fără nimic nou -> lipsește actul 2."""
    from datetime import date
    from types import SimpleNamespace
    from core import monitor_fiscal as m
    treceri = [[["1"], ["3"]], [["1"], ["3"]], [["1"], ["2"]], [["2"], ["3"]]]
    n = {"t": -1}

    def ia(url, params=None):
        if params["page"] == 1:
            n["t"] += 1
        pagini = treceri[min(n["t"], 3)]
        return SimpleNamespace(text=pagini[params["page"] - 1] if params["page"] <= len(pagini) else [])
    monkeypatch.setattr(m, "_ia", ia)
    monkeypatch.setattr(m, "acte_din_pagina", lambda t: [(i, "") for i in t])
    zi = date(2026, 12, 29)
    assert sorted(i for i, _ in m.acte_portal("3", zi, zi)) == ["1", "2", "3"]
    assert n["t"] == 4
