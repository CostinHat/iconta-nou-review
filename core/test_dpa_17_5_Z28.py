# -*- coding: utf-8 -*-
"""[17.5-Z28, P8 (AC1057), P18 (AC1031, migrarea), P19 (AC1049)] Acordul de prelucrare încheiat în aplicație, garda serverului, migrarea lotului
și expirarea jurnalului acțiunilor, pe un Postgres de unică folosință (fără date reale). Pică pe E: `core.dpa` și `core.migrare_17_5_z28`
nu există acolo."""
import ast
import hashlib
import os
import re
import threading
from datetime import datetime, timedelta, timezone

import psycopg2
import psycopg2.extras as E
import pytest

from core import dpa as D, erori as _erori, migrare_17_5_z28 as M28, migrare_facturare_cabinete as MF
from core.test_pg_de_unica_folosinta import dsn

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAZA = """DROP SCHEMA public CASCADE; CREATE SCHEMA public;
CREATE TABLE accounting_firms(id serial primary key, nume text, cui text, activ boolean default true, de_test boolean default false,
    creat_la timestamptz default now());
CREATE TABLE tenants(id serial primary key, nume text, accounting_firm_id int, activ boolean default true, creat_la timestamptz default now());
CREATE TABLE consum_ai(apel text primary key, tenant_id int, document uuid, operatie text, moment timestamptz);
CREATE TABLE users(id serial primary key, accounting_firm_id int, rol text, activ boolean default true, email text, nume text, prenume text);
CREATE TABLE livrari_tranzactionale(id serial primary key, furnizor text, stare text, cerere text unique, creat_la timestamptz default now());
CREATE TABLE notificari_jurnal(id serial primary key, user_id int, tip text, canal text, stare text);
CREATE TABLE jurnal_actiuni(id bigserial primary key, moment timestamptz NOT NULL DEFAULT clock_timestamp(), descriere text NOT NULL);
CREATE OR REPLACE FUNCTION jurnal_actiuni_numai_adaugare() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN RAISE EXCEPTION 'jurnalul acțiunilor permite numai adăugare' USING ERRCODE = 'insufficient_privilege'; END $f$;
CREATE TRIGGER jurnal_actiuni_numai_adaugare BEFORE UPDATE OR DELETE ON jurnal_actiuni FOR EACH ROW EXECUTE FUNCTION jurnal_actiuni_numai_adaugare();
"""


@pytest.fixture(scope="module")
def _dsn():
    return dsn()


@pytest.fixture
def c(_dsn):
    k = psycopg2.connect(_dsn, cursor_factory=E.RealDictCursor)
    cur = k.cursor()
    cur.execute(BAZA)
    MF.aplica(k)
    cur.execute("INSERT INTO accounting_firms(nume, cui) VALUES ('Cabinet Vechi SRL', 'RO1') RETURNING id")
    vechi = cur.fetchone()["id"]
    cur.execute("INSERT INTO abonament_cabinet(cabinet_id, cod_plata, denumire, cui, adresa, oras, judet) "
                "VALUES (%s, 'IC000011', 'Cabinet Vechi SRL', 'RO1', 'Str. 1', 'Cluj-Napoca', 'Cluj')", (vechi,))
    k.commit()
    yield k
    k.rollback()
    k.close()


def q(c, s, *a):
    cur = c.cursor()
    cur.execute(s, a)
    return cur.fetchall() if cur.description else None


def _om(c, cab, rol, email):
    return q(c, "INSERT INTO users(accounting_firm_id, rol, email, nume, prenume) VALUES (%s,%s,%s,'Pop','Ana') RETURNING id", cab, rol, email)[0]["id"]


def _ctx(uid, cab, rol):
    return {"uid": uid, "firm": cab, "rol": rol}


def test_migrarea_e_idempotenta_si_porneste_din_starea_initiala(c):
    cur = c.cursor()
    assert M28.lipsuri(cur) == M28.toate_lipsurile()
    M28.aplica(c)
    M28.aplica(c)
    assert M28.verifica(c) and M28.lipsuri(cur) == []
    # cabinetul de dinainte de migrare e «existent»; o a doua rulare nu-l mai atinge pe cel creat după
    assert [r["dpa_cerut"] for r in q(c, "SELECT dpa_cerut FROM accounting_firms ORDER BY id")] == ["existent"]
    q(c, "INSERT INTO accounting_firms(nume, dpa_cerut) VALUES ('Nou', 'nou')")
    M28.aplica(c)
    assert [r["dpa_cerut"] for r in q(c, "SELECT dpa_cerut FROM accounting_firms ORDER BY id")] == ["existent", "nou"]
    assert q(c, "SELECT count(*) AS n FROM dpa_acceptari")[0]["n"] == 0      # fără acceptare retroactivă


def test_calea_libera_e_numai_cea_numita():
    for cale in ("/auth/login", "/public/termeni", "/cabinet/dpa", "/cabinet/dpa/accepta", "/gdpr/export-cabinet", "/cabinet/suport",
                 "/eu/drepturi", "/eu/inceput", "/notificari/contor", "/"):
        assert D.cale_libera(cale), cale
    for cale in ("/tenants", "/tenants/5/facturi", "/eu/ciorne", "/eu/cautare", "/coada", "/declaratii/x", "/cabinet/asistent-ai"):
        assert not D.cale_libera(cale), cale


def test_garda_pe_roluri_si_regim(c):
    M28.aplica(c)
    c.commit()
    vechi = q(c, "SELECT id FROM accounting_firms")[0]["id"]
    sef, asistent = _om(c, vechi, "admin_firma", "sef@vechi.ro"), _om(c, vechi, "angajat", "a@vechi.ro")
    nou = q(c, "INSERT INTO accounting_firms(nume, dpa_cerut) VALUES ('Cabinet Nou', 'nou') RETURNING id")[0]["id"]
    sef_nou, asistent_nou = _om(c, nou, "admin_firma", "sef@nou.ro"), _om(c, nou, "angajat", "a@nou.ro")
    fara = q(c, "INSERT INTO accounting_firms(nume) VALUES ('Fixture') RETURNING id")[0]["id"]
    sef_fara = _om(c, fara, "admin_firma", "sef@fixture.ro")
    cur = c.cursor()
    assert D.refuz_pentru(cur, _ctx(sef, vechi, "admin_firma")) == D.MESAJ_SEF
    assert D.refuz_pentru(cur, _ctx(asistent, vechi, "angajat")) is None            # cabinet existent: echipa lucrează mai departe
    assert D.refuz_pentru(cur, _ctx(sef_nou, nou, "admin_firma")) == D.MESAJ_SEF
    assert D.refuz_pentru(cur, _ctx(asistent_nou, nou, "angajat")) == D.MESAJ_ECHIPA   # cabinet nou: nimeni înainte de acceptare
    assert D.refuz_pentru(cur, _ctx(sef_fara, fara, "admin_firma")) is None
    q(c, "UPDATE accounting_firms SET de_test = true WHERE id = %s", vechi)
    assert D.refuz_pentru(c.cursor(), _ctx(sef, vechi, "admin_firma")) is None and not D.stare(c.cursor(), _ctx(sef, vechi, "admin_firma"))["cerut"]
    q(c, "UPDATE accounting_firms SET de_test = false WHERE id = %s", vechi)
    assert D.refuz_pentru(cur, {"uid": 999, "firm": None, "rol": "superadmin"}) is None
    assert D.refuz_pentru(cur, {"uid": 998, "firm": None, "rol": "client"}) is None
    D.accepta(c, _ctx(sef_nou, nou, "admin_firma"), D.VERSIUNE, D.previzualizare(cur, _ctx(sef_nou, nou, "admin_firma"))["model_sha256"],
              "administrator", True)
    assert D.refuz_pentru(c.cursor(), _ctx(asistent_nou, nou, "angajat")) is None
    assert D.refuz_pentru(c.cursor(), _ctx(sef_nou, nou, "admin_firma")) is None
    assert D.refuz_pentru(c.cursor(), _ctx(sef, vechi, "admin_firma")) == D.MESAJ_SEF   # acceptarea altui cabinet nu-l deblochează


def test_textul_completat_cu_datele_cabinetului(c):
    M28.aplica(c)
    c.commit()
    vechi = q(c, "SELECT id FROM accounting_firms")[0]["id"]
    sef = _om(c, vechi, "admin_firma", "sef@vechi.ro")
    p = D.previzualizare(c.cursor(), _ctx(sef, vechi, "admin_firma"))
    assert p["versiune"] == "1.0" and p["persoana"] == "Ana Pop"
    assert "cabinetul de contabilitate Cabinet Vechi SRL, CUI RO1, cu sediul în Str. 1, Cluj-Napoca, Cluj, reprezentat de Ana Pop" in p["text"]
    assert "……" not in p["text"].split("## 2.")[0] and p["text"].startswith("## 1. Părțile")
    assert p["model_sha256"] == hashlib.sha256(p["text"].encode("utf-8")).hexdigest()


def test_acceptarea_refuzurile_si_dovada(c):
    M28.aplica(c)
    c.commit()
    vechi = q(c, "SELECT id FROM accounting_firms")[0]["id"]
    sef, asistent = _om(c, vechi, "admin_firma", "sef@vechi.ro"), _om(c, vechi, "angajat", "a@vechi.ro")
    c.commit()
    cs, ca = _ctx(sef, vechi, "admin_firma"), _ctx(asistent, vechi, "angajat")
    sha = D.previzualizare(c.cursor(), cs)["model_sha256"]
    with pytest.raises(_erori.FaraDrept):
        D.accepta(c, ca, D.VERSIUNE, sha, "asistent", True)
    with pytest.raises(_erori.DateInvalide):
        D.accepta(c, cs, D.VERSIUNE, sha, "administrator", False)
    with pytest.raises(_erori.DateInvalide):
        D.accepta(c, cs, D.VERSIUNE, sha, "   ", True)
    with pytest.raises(_erori.Conflict):
        D.accepta(c, cs, "1.1", sha, "administrator", True)                         # versiune schimbată între afișare și trimitere
    with pytest.raises(_erori.Conflict):
        D.accepta(c, cs, D.VERSIUNE, "0" * 64, "administrator", True)              # alt text decât cel afișat
    c.rollback()
    assert q(c, "SELECT count(*) AS n FROM dpa_acceptari")[0]["n"] == 0
    r = D.accepta(c, cs, D.VERSIUNE, sha, "administrator", True)
    assert (r["versiune"], r["persoana"], r["functie"], r["email"], r["deja"]) == ("1.0", "Ana Pop", "administrator", "sef@vechi.ro", False)
    rand = q(c, "SELECT * FROM dpa_acceptari")[0]
    pdf = bytes(rand["pdf"])
    assert pdf.startswith(b"%PDF") and hashlib.sha256(pdf).hexdigest() == rand["pdf_sha256"] == r["pdf_sha256"]
    assert rand["model_sha256"] == sha and rand["user_id"] == sef
    nume, octeti = D.pdf_acceptare(c.cursor(), vechi)
    assert octeti == pdf and nume == "acord_prelucrare_v1.0_cabinet_%s.pdf" % vechi
    a2 = D.accepta(c, cs, D.VERSIUNE, sha, "administrator", True)                  # reîncercare: aceeași acceptare, fără a doua
    assert a2["deja"] and a2["id"] == r["id"] and q(c, "SELECT count(*) AS n FROM dpa_acceptari")[0]["n"] == 1
    with pytest.raises(psycopg2.Error):
        q(c, "UPDATE dpa_acceptari SET persoana = 'Altcineva'")                      # dovada nu se rescrie
    c.rollback()
    q(c, "DELETE FROM users WHERE id = %s", sef)                                      # contul se poate șterge: legătura se rupe, dovada rămâne
    r2 = q(c, "SELECT user_id, persoana, pdf_sha256 FROM dpa_acceptari")[0]
    assert r2["user_id"] is None and r2["persoana"] == "Ana Pop" and r2["pdf_sha256"] == rand["pdf_sha256"]
    c.rollback()
    persoana, valoare = D.fapt_fisa(c.cursor(), vechi)[0], D.fapt_fisa(c.cursor(), vechi)[1]
    assert valoare and persoana.startswith("versiunea 1.0, acceptat la ") and "Ana Pop (administrator)" in persoana


def test_doua_sesiuni_simultane_dau_o_singura_acceptare(c, _dsn):
    M28.aplica(c)
    c.commit()
    vechi = q(c, "SELECT id FROM accounting_firms")[0]["id"]
    sef = _om(c, vechi, "admin_firma", "sef@vechi.ro")
    c.commit()
    cs = _ctx(sef, vechi, "admin_firma")
    sha = D.previzualizare(c.cursor(), cs)["model_sha256"]
    rez = []

    def lucru():
        k = psycopg2.connect(_dsn, cursor_factory=E.RealDictCursor)
        try:
            rez.append(D.accepta(k, cs, D.VERSIUNE, sha, "administrator", True))
        finally:
            k.close()
    fire = [threading.Thread(target=lucru) for _ in range(2)]
    [f.start() for f in fire]
    [f.join() for f in fire]
    assert sorted(x["deja"] for x in rez) == [False, True] and len({x["id"] for x in rez}) == 1
    assert q(c, "SELECT count(*) AS n FROM dpa_acceptari")[0]["n"] == 1


def test_jurnalul_expira_numai_peste_12_luni_si_numai_din_job(c):
    from core import jurnal_actiuni_expirare as J
    M28.aplica(c)
    c.commit()
    vechi = datetime.now(timezone.utc) - timedelta(days=380)
    q(c, "INSERT INTO jurnal_actiuni(moment, descriere) VALUES (%s, 'vechi'), (now() - interval '11 months', 'recent'), (now(), 'azi')", vechi)
    with pytest.raises(psycopg2.Error):
        q(c, "DELETE FROM jurnal_actiuni WHERE descriere = 'vechi'")                 # fără marcajul jobului: refuz
    c.rollback()
    q(c, "INSERT INTO jurnal_actiuni(moment, descriere) VALUES (%s, 'vechi'), (now() - interval '11 months', 'recent'), (now(), 'azi')", vechi)
    assert J.ruleaza(c) == {"sterse": 1}
    assert q(c, "SELECT current_setting('iconta.jurnal_expirare', true) AS v")[0]["v"] in ("", None)   # marcajul nu rămâne în tranzacție
    with pytest.raises(psycopg2.Error):
        q(c, "SELECT public.jurnal_actiuni_expira(6)")                                # sub 12 luni: refuz
    c.rollback()
    q(c, "INSERT INTO jurnal_actiuni(moment, descriere) VALUES (%s, 'vechi'), (now() - interval '11 months', 'recent'), (now(), 'azi')", vechi)
    assert J.ruleaza(c) == {"sterse": 1}
    assert [r["descriere"] for r in q(c, "SELECT descriere FROM jurnal_actiuni ORDER BY id")] == ["recent", "azi"]
    with pytest.raises(psycopg2.Error):
        q(c, "SELECT set_config('iconta.jurnal_expirare', 'da', true)"); q(c, "DELETE FROM jurnal_actiuni WHERE descriere = 'recent'")
    c.rollback()


def test_singura_creare_de_cabinet_din_aplicatie_cere_acordul():
    """Garda limitei declarate în core/dpa.py: în codul aplicației (în afara testelor și a migrărilor) un cabinet se creează numai prin
    `auth_api.inregistreaza_cabinet`, iar fiecare apel al lui din aplicație (înregistrarea prin invitație și confirmarea înregistrării libere)
    cere acordul (`dpa_cerut="nou"`); NULL rămâne numai cabinetelor create direct de teste."""
    gasite = []
    for f in sorted(os.listdir(os.path.join(RAD, "core"))) + ["../main.py"]:
        if not f.endswith(".py") or os.path.basename(f).startswith(("test_", "migrare_")):
            continue
        txt = open(os.path.join(RAD, "core", f), encoding="utf-8").read()
        for m in re.finditer(r"INSERT INTO (?:public\.)?accounting_firms\s*\(([^)]*)\)", txt):
            gasite.append((os.path.basename(f), m.group(1).replace(" ", "")))
    assert gasite == [("auth_api.py", "nume,dpa_cerut")], gasite
    apeluri = []
    for f in sorted(os.listdir(os.path.join(RAD, "core"))) + ["../main.py"]:
        if not f.endswith(".py") or os.path.basename(f).startswith("test_"):
            continue
        txt = open(os.path.join(RAD, "core", f), encoding="utf-8").read()
        apeluri += [(os.path.basename(f), "dpa_cerut=\"nou\"" in txt[m.start():m.start() + 400])
                    for m in re.finditer(r"auth_api\.inregistreaza_cabinet\(", txt)]
    assert apeluri == [("uc_auth.py", True), ("uc_auth.py", True)], apeluri


def test_garda_serverului_e_in_aplicatie_si_inaintea_rutelor():
    arb = ast.parse(open(os.path.join(RAD, "main.py"), encoding="utf-8").read())
    mw = [n.name for n in arb.body if isinstance(n, ast.AsyncFunctionDef)
          and any(isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "middleware" for d in n.decorator_list)]
    assert "_garda_dpa" in mw
    src = open(os.path.join(RAD, "main.py"), encoding="utf-8").read()
    assert '"cod": "DPA_NEACCEPTAT"' in src and "status_code=403" in src


def test_garda_tine_minte_numai_sesiunile_libere(monkeypatch):
    from core import uc_dpa as U
    raspunsuri = iter([D.MESAJ_SEF, None, "nu trebuie citit a treia oară"])
    citiri = []

    def refuz_pentru(cur, ctx):
        citiri.append(ctx["iat"])
        return next(raspunsuri)

    class _Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self, **k):
            return self

        def rollback(self):
            pass
    monkeypatch.setattr(U.D, "refuz_pentru", refuz_pentru)
    monkeypatch.setattr(U.db, "get_conn", lambda: _Conn())
    monkeypatch.setattr(U, "_LIBERE", {})
    ctx = {"uid": 7, "rol": "admin_firma", "iat": 100}
    assert U.refuz(ctx) == D.MESAJ_SEF          # refuzul nu se ține minte
    assert U.refuz(ctx) is None                  # după acceptare: liber
    assert U.refuz(ctx) is None and citiri == [100, 100]   # a treia cerere nu mai citește baza
    assert U.refuz(dict(ctx, iat=101)) == "nu trebuie citit a treia oară"   # altă sesiune: citită din nou

