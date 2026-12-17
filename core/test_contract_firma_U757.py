# -*- coding: utf-8 -*-
"""core/test_contract_firma_U757.py — AC710 (GARZI, izolarea firmei indicate în query și în corp), prima tranșă.

Contracte de autorizare pe fixturi locale: două firme fictive A și B, drepturi declarate pe utilizator, adaptoare de persistență și de
transport simulate (nicio bază, niciun ANAF, niciun validator). Fiecare cerere trece prin ruta reală din `main.app` (dependența reală:
`cere_client` pe portal, `cere_drept(PREGATI)` pe corp) și prin handlerul real (`uc_portal`, `uc_coada`, `uc_declaratii`), care
rezolvă firma prin punctul unic de acces (`uc_comun._tenant_client` → `auth_api.tenantii_userului` pe portal,
`uc_comun._schema_sau_404` → `auth_api.schema_tenant` pe corp). Simulate sunt numai: contextul autentificat (`cere_context`),
politica de acces a fixturii (cine vede ce firmă), conexiunea (`db.get_conn` înregistrează schema deschisă și orice SQL) și adaptoarele
de date / coadă / transport.

Pentru fiecare intrare: cazul legitim selectează A și arată valoarea lui A (nu a lui B); cazul fără drept pe B e refuzat de
dependență / punctul de acces, iar adaptorul de date al lui B nu e apelat și nimic nu se înregistrează pe B. Cererile negative au corp
complet și valid (refuzul nu e 422 și nu vine dintr-un corp gol).
"""
import contextlib

import pytest
from fastapi.testclient import TestClient

import main
from core import (auth_api, coada_api, db, declaratii_api, documente_api, duk, facturi_api, portal_api, repo_contabilitate, repo_portal,
                  uc_coada, uc_comun, uc_declaratii, uc_portal)
from core import d216 as _d216
from core.d100 import calcul_d100, build_xml as xml_d100

A, B = 97101, 97102
SCHEMA = {A: "ztest_u757_firma_a", B: "ztest_u757_firma_b"}
DENUMIRE = {A: "PROBA U757 FIRMA A SRL", B: "PROBA U757 FIRMA B SRL"}
CASH = {A: 1234.0, B: 9876.0}
FACTURA = {A: "U757-A-0001", B: "U757-B-0001"}

# Politica fixturii (drepturi declarate). Clientul A are numai firma A; contabilul (admin_firma, cabinetul 77) are numai firmele
# cabinetului lui (A); B e a cabinetului 78. Superadminul: pe portal, aceeași selecție prin `user_tenants` (n-are nicio firmă de client);
# pe corp, politica `auth_api.schema_tenant`: numai firmele fără cabinet (A și B au cabinet) — deci nici A, nici B.
CLIENT_A = {"ok": True, "uid": 501, "rol": "client", "firm": None}
CONTABIL_A = {"ok": True, "uid": 502, "rol": "admin_firma", "firm": 77}
SUPERADMIN = {"ok": True, "uid": 503, "rol": "superadmin", "firm": None}
USER_TENANTS = {501: [A], 502: [], 503: []}
CABINET = {A: 77, B: 78}


def _schema_tenant(uid, rol, firm, tid):
    if rol == "superadmin":
        return SCHEMA[tid] if CABINET.get(tid) is None else None
    if rol == "admin_firma":
        return SCHEMA[tid] if CABINET.get(tid) == firm else None
    return SCHEMA[tid] if tid in USER_TENANTS.get(uid, []) else None


class Jurnal:
    def __init__(self):
        self.conexiuni = []     # schema cu care s-a deschis fiecare conexiune
        self.sql = []           # orice SQL ajuns la cursor (nu trebuie să existe)
        self.adaptoare = []     # (adaptor, schema)
        self.coada = {A: [], B: []}

    def schemele_atinse(self):
        return {s for _a, s in self.adaptoare}


class _Cur:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, q, p=None):
        self.conn.j.sql.append((self.conn.schema, q))

    def fetchone(self):
        return None

    def fetchall(self):
        return []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Conn:
    def __init__(self, j, schema):
        self.j, self.schema = j, schema

    def cursor(self, *a, **k):
        return _Cur(self)

    def commit(self):
        pass

    def rollback(self):
        pass


@pytest.fixture
def j(monkeypatch):
    jr = Jurnal()

    @contextlib.contextmanager
    def get_conn(schema=None, *a, **k):
        jr.conexiuni.append(schema)
        yield _Conn(jr, schema)

    monkeypatch.setattr(db, "get_conn", get_conn)
    ctx_curent = {}
    main.app.dependency_overrides[main.cere_context] = lambda: dict(ctx_curent["ctx"])

    # punctul unic de acces, pe politica fixturii
    monkeypatch.setattr(auth_api, "tenantii_userului", lambda conn, uid: [
        {"id": t, "schema_name": SCHEMA[t], "nume": DENUMIRE[t]} for t in USER_TENANTS.get(uid, [])])
    monkeypatch.setattr(auth_api, "schema_tenant", lambda conn, uid, tid: _schema_tenant(
        uid, ctx_curent["ctx"]["rol"], ctx_curent["ctx"]["firm"], int(tid)))
    # cabinetul activ, fără bază (cere_cabinet)
    monkeypatch.setattr(main._repo, "select_u", lambda cur, ctx: (True, None))
    monkeypatch.setattr(uc_comun._repo, "select_public_13", lambda cur, flag, ctx: (True,))

    def _tid(schema):
        return next(t for t, s in SCHEMA.items() if s == schema)

    # adaptoarele de date (înregistrează schema cerută)
    def date_firma(conn, schema):
        jr.adaptoare.append(("portal_api.date_firma", schema))
        return {"denumire": DENUMIRE[_tid(schema)]}

    def balanta(conn, schema, an, luna):
        jr.adaptoare.append(("documente_api.balanta", schema))
        return [{"cont": "5121", "sf_d": CASH[_tid(schema)], "sf_c": 0.0}]

    def facturi_deschise(cur, directie):
        jr.adaptoare.append(("repo_portal.facturi_deschise", cur.conn.schema))
        return []

    def lista_facturi(conn, an, luna, *a):
        jr.adaptoare.append(("facturi_api.lista_facturi", conn.schema))
        return [{"numar": FACTURA[_tid(conn.schema)]}]

    monkeypatch.setattr(portal_api, "date_firma", date_firma)
    monkeypatch.setattr(documente_api, "balanta", balanta)
    monkeypatch.setattr(documente_api, "ciorne_balanta", lambda conn, schema, an, luna: {"luna": 0})
    monkeypatch.setattr(repo_contabilitate, "perioade_blocate", lambda cur, schema: [])
    monkeypatch.setattr(repo_portal, "facturi_deschise_validate", facturi_deschise)
    monkeypatch.setattr(repo_portal, "facturi_deschise_nevalidate", facturi_deschise)
    monkeypatch.setattr(uc_portal, "_preluare", lambda cur: None)
    from core import rulaje_preluate
    monkeypatch.setattr(rulaje_preluate, "are_rulaje", lambda cur, schema, an: False)
    monkeypatch.setattr(facturi_api, "lista_facturi", lista_facturi)

    # coada: generarea, sursele, validatorul și înscrierea, simulate
    xml = xml_d100(calcul_d100({"cui": "14399840", "nume": "PROBA U757", "adresa": "X"}, 2026, 6,
                               [{"cod_oblig": "103", "suma_dat": 2400}]))
    jr.xml = xml

    def genereaza(conn, schema, tip, body):
        jr.adaptoare.append(("declaratii_api.genereaza", schema))
        return xml, []

    def adauga_in_coada(conn, firm, tenant_id, tip, an, payload, **k):
        jr.adaptoare.append(("coada_api.adauga_in_coada", SCHEMA[tenant_id]))
        jr.coada[tenant_id].append({"tip": tip, "an": an, "amprenta": coada_api.amprenta_xml(payload["xml"])})
        return {"ok": True, "coada_id": 1000 + len(jr.coada[tenant_id])}

    monkeypatch.setattr(uc_declaratii, "aduce_localitati_parteneri", lambda schema, tip: jr.adaptoare.append(("anaf.localitati", schema)))
    monkeypatch.setattr(uc_declaratii, "poarta_cererii", lambda *a, **k: None)
    monkeypatch.setattr(declaratii_api, "genereaza", genereaza)
    monkeypatch.setattr(uc_coada, "surse_declaratiei", lambda schema, tip, an, luna, trim: {
        "de_la": "2026-04-01", "pana_la": "2026-06-30", "amprenta": "x", "note": [], "facturi": [], "documente_nevalidate": None})
    monkeypatch.setattr(duk, "valideaza", lambda x, tip, **k: {"stare": "valid", "erori": "", "severitate": None, "temei": "", "limita": ""})
    monkeypatch.setattr(duk, "versiune_validator", lambda tip: "simulat")
    monkeypatch.setattr(coada_api, "adauga_in_coada", adauga_in_coada)
    monkeypatch.setattr(coada_api, "scrie_verdict", lambda *a, **k: None)
    monkeypatch.setattr(uc_coada, "pas_urmator", lambda conn, ctx: {})
    monkeypatch.setattr(uc_coada, "_anunta_validatorii", lambda r, date, ctx: None)

    def previzualizare(manual, an):
        jr.adaptoare.append(("d216.previzualizare", "fara schema"))
        return _d216_orig(manual, an)

    _d216_orig = _d216.previzualizare
    monkeypatch.setattr(declaratii_api.d216, "previzualizare", previzualizare)

    jr.ctx = ctx_curent
    yield jr
    main.app.dependency_overrides.pop(main.cere_context, None)


def _cere(j, ctx, metoda, cale, **k):
    j.ctx["ctx"] = ctx
    return TestClient(main.app, raise_server_exceptions=True).request(metoda, cale, headers={"Authorization": "Bearer proba"}, **k)


# ── cazurile primei tranșe: cheie metodă + cale + sursă ──

QUERY = [("GET", "/portal/firma", "query"), ("GET", "/portal/kpi", "query"), ("GET", "/portal/cashflow", "query"),
         ("GET", "/portal/facturi", "query")]
CORP = [("POST", "/coada", "corp"), ("POST", "/declaratii/d216/previzualizare", "corp")]
HANDLER = {"/portal/firma": "portal_firma", "/portal/kpi": "portal_kpi", "/portal/cashflow": "portal_cashflow",
           "/portal/facturi": "portal_facturi", "/coada": "coada_adauga", "/declaratii/d216/previzualizare": "previzualizare_d216"}
DEPENDENTA = {"query": "cere_client", "corp": "cere_drept"}


def _ruta(metoda, cale):
    return next(r for r in main.app.routes if getattr(r, "path", None) == cale and metoda in getattr(r, "methods", ()))


@pytest.mark.parametrize("metoda,cale,sursa", QUERY + CORP)
def test_cazul_e_legat_de_ruta_si_dependenta_reale(metoda, cale, sursa):
    r = _ruta(metoda, cale)
    assert r.endpoint.__name__ == HANDLER[cale]
    deps = [d.call for d in r.dependant.dependencies]
    nume = [getattr(c, "__qualname__", getattr(c, "__name__", "")) for c in deps]
    assert any(n.startswith(DEPENDENTA[sursa]) for n in nume), nume
    if sursa == "query":
        assert "tenant_id" in {p.name for p in r.dependant.query_params}
    else:
        corp = r.dependant.body_params[0].field_info.annotation
        assert "tenant_id" in corp.model_fields and corp.model_fields["tenant_id"].is_required()


def test_contorul_primei_transe():
    chei = {(m, c, s) for m, c, s in QUERY + CORP}
    assert (sum(s == "query" for _m, _c, s in chei), sum(s == "corp" for _m, _c, s in chei)) == (4, 2)


# ── query: /portal/* — dependența cere_client, selecția prin user_tenants ──

def test_portal_firma_selecteaza_A(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/firma", params={"tenant_id": A})
    assert r.status_code == 200 and r.json()["tenant_id"] == A and r.json()["firma"]["denumire"] == DENUMIRE[A]
    assert j.schemele_atinse() == {SCHEMA[A]}


def test_portal_firma_B_refuzata_fara_apel(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/firma", params={"tenant_id": B})
    assert r.status_code == 404 and DENUMIRE[B] not in r.text
    assert j.adaptoare == [] and SCHEMA[B] not in j.conexiuni


def test_portal_kpi_valoarea_lui_A(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/kpi", params={"tenant_id": A, "an": 2026, "luna": 6})
    assert r.status_code == 200 and r.json()["kpi"]["cash"] == CASH[A]
    assert j.schemele_atinse() == {SCHEMA[A]}


def test_portal_kpi_B_refuzata_fara_apel(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/kpi", params={"tenant_id": B, "an": 2026, "luna": 6})
    assert r.status_code == 404 and str(CASH[B]) not in r.text
    assert j.adaptoare == [] and SCHEMA[B] not in j.conexiuni


def test_portal_cashflow_seria_lui_A(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/cashflow", params={"tenant_id": A})
    assert r.status_code == 200 and r.json()["cash"] == CASH[A]
    assert j.schemele_atinse() == {SCHEMA[A]}


def test_portal_cashflow_B_refuzata_fara_apel(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/cashflow", params={"tenant_id": B})
    assert r.status_code == 404
    assert j.adaptoare == [] and SCHEMA[B] not in j.conexiuni


def test_portal_facturi_factura_lui_A(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/facturi", params={"tenant_id": A})
    assert r.status_code == 200 and [f["numar"] for f in r.json()["facturi"]] == [FACTURA[A]]
    assert j.schemele_atinse() == {SCHEMA[A]}


def test_portal_facturi_B_refuzata_fara_apel(j):
    r = _cere(j, CLIENT_A, "GET", "/portal/facturi", params={"tenant_id": B})
    assert r.status_code == 404 and FACTURA[B] not in r.text
    assert j.adaptoare == [] and SCHEMA[B] not in j.conexiuni


@pytest.mark.parametrize("cale", [c for _m, c, _s in QUERY])
def test_portal_rol_global_dupa_politica_lui(j, cale):
    """Superadminul trece de `cere_client` (politica explicită), dar selecția rămâne cea din `user_tenants`: fără firmă de client, B nu
    se selectează și nu se citește."""
    r = _cere(j, SUPERADMIN, "GET", cale, params={"tenant_id": B})
    assert r.status_code == 404
    assert j.adaptoare == [] and SCHEMA[B] not in j.conexiuni


@pytest.mark.parametrize("cale", [c for _m, c, _s in QUERY])
def test_portal_contabilul_e_refuzat_de_dependenta(j, cale):
    r = _cere(j, CONTABIL_A, "GET", cale, params={"tenant_id": A})
    assert r.status_code == 403 and "Portalul e numai pentru clienții firmelor" in r.json()["detail"]
    assert j.adaptoare == [] and j.conexiuni == []


# ── corp: POST /coada (CoadaIn.tenant_id) și POST /declaratii/d216/previzualizare (DeclaratieIn.tenant_id) ──

def _corp_coada(j, tid):
    return {"tenant_id": tid, "tip": "d100", "an": 2026, "trim": 2, "amprenta_validata": coada_api.amprenta_xml(j.xml)}


def test_coada_A_intra_o_singura_data_in_coada_lui_A(j):
    r = _cere(j, CONTABIL_A, "POST", "/coada", json=_corp_coada(j, A))
    assert r.status_code == 200, r.text
    assert r.json()["ok"] and r.json()["verdict"]["stare"] == "valid"
    assert [e["tip"] for e in j.coada[A]] == ["d100"] and j.coada[A][0]["amprenta"] == coada_api.amprenta_xml(j.xml)
    assert j.coada[B] == [] and j.schemele_atinse() == {SCHEMA[A]}


def test_coada_B_refuzata_fara_generare_si_fara_inscriere(j):
    r = _cere(j, CONTABIL_A, "POST", "/coada", json=_corp_coada(j, B))
    assert r.status_code == 404 and "nu ai acces" in r.json()["detail"]
    assert j.coada == {A: [], B: []}
    assert j.adaptoare == [] and SCHEMA[B] not in j.conexiuni and j.sql == []


def test_coada_rol_global_dupa_politica_lui(j):
    """Superadminul trece de dreptul de pregătire, dar politica `schema_tenant` îi dă numai firmele fără cabinet: B are cabinet."""
    r = _cere(j, SUPERADMIN, "POST", "/coada", json=_corp_coada(j, B))
    assert r.status_code == 404
    assert j.coada == {A: [], B: []} and j.adaptoare == []


_MANUAL_D216 = {"nume": "POPESCU ION", "cif": "99868423", "domiciliuFiscal": "JUD BOTOSANI MUN BOTOSANI",
                "nume_intocmit": "IONESCU MARIA", "functia_intocmit": "CONTABIL", "d_rec": 0,
                "imobile": [{"judet_imobil": "BOTOSANI", "cod_judet_imobil": "7", "localitate_imobil": "BOTOSANI",
                             "cod_localitate_imobil": "1", "strada_imobil": "STR PRIMAVERII", "cod_strada_imobil": "1",
                             "nr_cadastral": "12345", "valoare_impozabila_imobil": 3000000, "cota": 0.3, "plafon_imobil": 2500000}],
                "mobile": [{"an_detinere": 2023, "niv": 5, "valoare_impozabila_mobil": 400000, "plafon_mobil": 375000}]}


def test_previzualizare_d216_A_225_fara_scrieri(j):
    r = _cere(j, CONTABIL_A, "POST", "/declaratii/d216/previzualizare", json={"tenant_id": A, "an": 2026, "manual": _MANUAL_D216})
    assert r.status_code == 200, r.text
    assert r.json()["mobile"] == [225]
    assert set(j.conexiuni) == {None} and j.sql == []   # numai conexiuni pe public (dreptul, accesul), nicio schemă de firmă, niciun SQL
    assert [a for a, _s in j.adaptoare] == ["d216.previzualizare"]


def test_previzualizare_d216_B_refuzata_fara_calcul(j):
    r = _cere(j, CONTABIL_A, "POST", "/declaratii/d216/previzualizare", json={"tenant_id": B, "an": 2026, "manual": _MANUAL_D216})
    assert r.status_code == 404 and "225" not in r.text
    assert j.adaptoare == [] and j.sql == []
