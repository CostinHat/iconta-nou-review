# -*- coding: utf-8 -*-
"""[17.5-Z6, AC927, AC928] Asistentul AI al cabinetului, pe un PostgreSQL de unică folosință (scrieri concurente, commituri): identitatea și izolarea
(C1), drepturile (C2), acordul (C3), incertitudinea (C5), oprirea și generația (C6), nivelurile și termenul (C7), prețul (C8), comutatorul și
plafonul (C9). Fiecare test are cazul negativ și controlul pozitiv; în cazurile refuzate, adaptorul simulat are zero apeluri."""
import datetime as dt
import threading

import psycopg2
import psycopg2.extras as E
import pytest

from core import asistent_ai as AI
from core import asistent_ai_furnizor as AF
from core import asistent_ai_job as J
from core import asistent_ai_pret as P
from core import erori
from core import migrare_asistent_ai as M
from core.test_pg_de_unica_folosinta import dsn

FUS = AI.FUS
BAZA = """DROP SCHEMA IF EXISTS public CASCADE; DROP SCHEMA IF EXISTS t1 CASCADE; DROP SCHEMA IF EXISTS t2 CASCADE; CREATE SCHEMA public;
CREATE TABLE accounting_firms(id serial primary key, nume text, cui text, activ boolean NOT NULL default true, de_test boolean NOT NULL default false,
  creat_la timestamptz NOT NULL default now());
CREATE TABLE tenants(id serial primary key, nume text, schema_name text, accounting_firm_id int REFERENCES accounting_firms(id), activ boolean NOT NULL default true,
  creat_la timestamptz NOT NULL default now());
CREATE TABLE users(id serial primary key, email varchar(255) NOT NULL UNIQUE, password_hash varchar(255) NOT NULL, nume varchar(255), prenume text, functie text,
  rol varchar(20) NOT NULL default 'angajat', accounting_firm_id int REFERENCES accounting_firms(id), activ boolean NOT NULL default true,
  parola_schimbata boolean NOT NULL default false, poate_pregati boolean NOT NULL default false, poate_valida boolean NOT NULL default false,
  poate_depune boolean NOT NULL default false, creat_la timestamptz NOT NULL default now(), sesiuni_valide_de timestamptz, telefon text,
  telefon_confirmat_la timestamptz, canal_notificari text NOT NULL default 'email', acord_whatsapp_la timestamptz, notificari_tipuri jsonb);
CREATE TABLE user_tenants(user_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE, tenant_id int NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  creat_la timestamptz NOT NULL default now(), PRIMARY KEY (user_id, tenant_id));
CREATE SEQUENCE operator_cod_seq START 100;
CREATE TABLE operatori(cod bigint primary key, cont_id int UNIQUE REFERENCES users(id) ON DELETE SET NULL, atribuit_la timestamptz NOT NULL default now());
CREATE FUNCTION operatori_la_cont_nou() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN INSERT INTO operatori (cod, cont_id) VALUES (nextval('operator_cod_seq'), NEW.id); RETURN NEW; END $$;
CREATE TRIGGER operatori_la_cont_nou AFTER INSERT ON users FOR EACH ROW EXECUTE FUNCTION operatori_la_cont_nou();
CREATE TABLE consum_ai(apel text primary key, tenant_id int, document uuid, operatie text, model text, tokeni jsonb, tarife jsonb, tarif_din date, usd numeric,
  moment timestamptz NOT NULL default now());
CREATE TABLE notificari(id serial primary key, user_id int, tip text, text text, link text, de_livrat boolean, creat_la timestamptz default now());
CREATE TABLE gratuitati_cabinet(id serial primary key, cabinet_id int, de_la date, pana_la date, documente_gratuite boolean, retras_la timestamptz);
CREATE SCHEMA t1; CREATE SCHEMA t2;
CREATE TABLE t1.extras_linii(id serial primary key, data date, suma numeric(12,2), tip text, status text NOT NULL default 'nou', descriere text,
  creat_la timestamptz NOT NULL default now());
CREATE TABLE t2.extras_linii (LIKE t1.extras_linii INCLUDING ALL);"""


@pytest.fixture
def proba(monkeypatch, tmp_path):
    """Mediul de probă dovedit (furnizorul simulat): singurul în care versiunea fictivă a acordului e admisă."""
    monkeypatch.setattr(AI, "mediu_proba", lambda: True)
    return tmp_path


@pytest.fixture
def c():
    k = psycopg2.connect(dsn())
    k.cursor().execute(BAZA)
    M.aplica(k)
    M.aplica(k)        # idempotentă
    assert M.verifica(k)
    k.commit()
    yield k
    k.rollback()
    k.close()


def q(c, s, *a):
    cur = c.cursor(cursor_factory=E.RealDictCursor)
    cur.execute(s, a)
    return cur.fetchall() if cur.description else None


def cabinet(c, nume="Cab A"):
    cab = q(c, "INSERT INTO accounting_firms(nume) VALUES (%s) RETURNING id", nume)[0]["id"]
    sef = q(c, "INSERT INTO users(email, password_hash, nume, rol, accounting_firm_id) VALUES (%s, 'h', 'Șef', 'admin_firma', %s) RETURNING id",
            "sef%s@cab.ro" % cab, cab)[0]["id"]
    om = q(c, "INSERT INTO users(email, password_hash, nume, rol, accounting_firm_id, poate_pregati) VALUES (%s, 'h', 'Om', 'angajat', %s, true) RETURNING id",
           "om%s@cab.ro" % cab, cab)[0]["id"]
    t = [q(c, "INSERT INTO tenants(nume, schema_name, accounting_firm_id) VALUES (%s, %s, %s) RETURNING id", "Firma %s%s" % (nume, i), s, cab)[0]["id"]
         for i, s in ((1, "t1"), (2, "t2"))]
    c.commit()
    return {"cab": cab, "sef": sef, "om": om, "t": t}


def cu_ai(c, k, firme=1, acord=True):
    a = AI.creeaza(c, k["cab"], k["sef"])
    for tid in k["t"][:firme]:
        AI.aloca(c, k["cab"], k["sef"], tid)
        if acord:
            v = AI.versiunea_aplicabila()
            AI.accepta_acord(c, k["cab"], k["sef"], tid, v[1], v[3])
    c.commit()
    return a


def linie(c, schema="t1", suma="100.00"):
    r = q(c, "INSERT INTO %s.extras_linii(data, suma, tip, descriere) VALUES ('2099-01-10', %%s, 'plata', 'x') RETURNING id" % schema, suma)
    c.commit()
    return r[0]["id"]


def LA(an, luna, zi, h, m=0):
    return dt.datetime(an, luna, zi, h, m, tzinfo=FUS)


# ─────────────────────────────── C1 ───────────────────────────────
def test_C1_asistentul_ai_e_cont_tehnic_fara_acces_cu_cod_propriu(c, proba):
    k = cabinet(c)
    a = cu_ai(c, k, acord=False)
    u = q(c, "SELECT * FROM users WHERE id = %s", a["user_id"])[0]
    assert u["este_ai"] and u["rol"] == "angajat" and u["accounting_firm_id"] == k["cab"]
    assert u["password_hash"] == "!" and u["email"].endswith("@asistent-ai.invalid") and u["telefon"] is None
    assert (u["poate_pregati"], u["poate_valida"], u["poate_depune"]) == (True, False, False)
    assert u["nume"] == "asistent AI (%s)" % a["cod_operator"] and a["cod_operator"].startswith("OP-")
    # controlul pozitiv: oamenii existenți au este_ai fals, implicit
    assert [r["este_ai"] for r in q(c, "SELECT este_ai FROM users WHERE NOT email LIKE '%%.invalid' ORDER BY id")] == [False, False]
    # numai șeful creează; omul (angajat) e refuzat
    k2 = cabinet(c, "Cab B")
    with pytest.raises(erori.FaraDrept):
        AI.creeaza(c, k2["cab"], k2["om"])
    c.rollback()
    with pytest.raises(erori.FaraDrept):          # șeful lui A nu gestionează cabinetul B
        AI.creeaza(c, k2["cab"], k["sef"])
    c.rollback()


def test_C1_un_singur_ai_activ_pe_cabinet_si_la_doua_activari_simultane(c, proba):
    k, k2 = cabinet(c), cabinet(c, "Cab B")
    rez, bariera = [], threading.Barrier(2)

    def lucru():
        conn = psycopg2.connect(dsn())
        try:
            bariera.wait()
            AI.creeaza(conn, k["cab"], k["sef"])
            conn.commit()
            rez.append("ok")
        except AI.Refuz as e:
            conn.rollback()
            rez.append(str(e))
        finally:
            conn.close()
    fire = [threading.Thread(target=lucru) for _ in range(2)]
    [f.start() for f in fire]
    [f.join() for f in fire]
    assert sorted(rez) == ["Cabinetul are deja un asistent AI activ.", "ok"]
    assert q(c, "SELECT count(*) n FROM users WHERE este_ai AND activ AND accounting_firm_id = %s", k["cab"])[0]["n"] == 1
    AI.creeaza(c, k2["cab"], k2["sef"])          # controlul pozitiv: alt cabinet are al lui
    c.commit()
    with pytest.raises(psycopg2.errors.UniqueViolation):   # unicitatea e a bazei, nu a codului
        q(c, "INSERT INTO users(email, password_hash, nume, rol, accounting_firm_id, este_ai, poate_pregati, notificari_tipuri) "
             "VALUES ('ai-x-1@asistent-ai.invalid', '!', 'x', 'angajat', %s, true, true, '[]')", k["cab"])
    c.rollback()


@pytest.mark.parametrize("schimbare", [
    "este_ai = false", "email = 'a@b.ro'", "password_hash = 'altul'", "accounting_firm_id = NULL", "rol = 'admin_firma'", "nume = 'Ion'",
    "activ = false", "sesiuni_valide_de = now()"])
def test_C1_identitatea_tipul_si_cabinetul_nu_se_schimba_prin_editare_generica(c, proba, schimbare):
    k = cabinet(c)
    a = cu_ai(c, k, acord=False)
    with pytest.raises(psycopg2.Error):
        q(c, "UPDATE users SET %s WHERE id = %%s" % schimbare, a["user_id"])
    c.rollback()


def test_C1_un_om_nu_devine_ai_si_contul_ai_nu_poate_avea_parola_sau_adresa(c, proba):
    k = cabinet(c)
    with pytest.raises(psycopg2.Error):
        q(c, "UPDATE users SET este_ai = true WHERE id = %s", k["om"])
    c.rollback()
    with pytest.raises(psycopg2.errors.CheckViolation):
        q(c, "INSERT INTO users(email, password_hash, rol, accounting_firm_id, este_ai, poate_pregati, notificari_tipuri) "
             "VALUES ('ai@cab.ro', 'hash', 'angajat', %s, true, true, '[]')", k["cab"])
    c.rollback()
    q(c, "UPDATE users SET nume = 'Ion Pop' WHERE id = %s", k["om"])   # controlul pozitiv: omul își poate schimba numele
    c.commit()


# ─────────────────────────────── C2 ───────────────────────────────
@pytest.mark.parametrize("bife", ["poate_valida = true", "poate_depune = true", "poate_pregati = false", "rol = 'client'"])
def test_C2_drepturile_ai_sunt_fixe_in_baza(c, proba, bife):
    k = cabinet(c)
    a = cu_ai(c, k, acord=False)
    c.cursor().execute("SELECT set_config('iconta.asistent_ai', 'da', false)")
    with pytest.raises(psycopg2.Error):
        q(c, "UPDATE users SET %s WHERE id = %%s" % bife, a["user_id"])
    c.rollback()


def test_C2_drepturile_ai_refuza_null(c):
    k = cabinet(c)
    with pytest.raises(psycopg2.Error):
        q(c, "INSERT INTO users(email, password_hash, rol, accounting_firm_id, este_ai, poate_pregati, poate_valida, notificari_tipuri) "
             "VALUES ('ai-1-x@asistent-ai.invalid', '!', 'angajat', %s, true, true, NULL, '[]')", k["cab"])
    c.rollback()


def test_C2_ultima_dezalocare_opreste_fara_a_goli_bifele_si_realocarea_nu_reporneste_oprirea_explicita(c, proba):
    k = cabinet(c)
    a = cu_ai(c, k, firme=2, acord=False)
    AI.dezaloca(c, k["cab"], k["sef"], k["t"][0])
    assert q(c, "SELECT activ FROM users WHERE id = %s", a["user_id"])[0]["activ"] is True
    AI.dezaloca(c, k["cab"], k["sef"], k["t"][1])
    c.commit()
    u = q(c, "SELECT activ, poate_pregati, poate_valida, poate_depune FROM users WHERE id = %s", a["user_id"])[0]
    assert (u["activ"], u["poate_pregati"], u["poate_valida"], u["poate_depune"]) == (False, True, False, False)
    assert [r["actiune"] for r in q(c, "SELECT actiune FROM ai_actori_istoric WHERE user_id = %s ORDER BY id", a["user_id"])][-1] == "oprit_fara_firme"
    AI.aloca(c, k["cab"], k["sef"], k["t"][0])      # oprit din lipsă de firme: realocarea îl repornește
    c.commit()
    assert q(c, "SELECT activ FROM users WHERE id = %s", a["user_id"])[0]["activ"] is True
    AI.opreste(c, k["cab"], k["sef"])
    AI.aloca(c, k["cab"], k["sef"], k["t"][1])      # oprit explicit: realocarea NU îl repornește
    c.commit()
    assert q(c, "SELECT activ FROM users WHERE id = %s", a["user_id"])[0]["activ"] is False


def test_C2_identitatea_vine_din_lucrare_si_firma_schimbata_e_refuzata_fara_apel(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    c.commit()
    ad = AF.AdaptorSimulat()
    AI.dezaloca(c, k["cab"], k["sef"], k["t"][0])     # firma iese din alocare înaintea expedierii
    c.commit()
    assert AI.expediaza(c, l["id"], "rapid").get("refuz")
    assert ad.apeluri == []
    # lucrarea nu poate fi «mutată» pe altă firmă din afara ei: cererea nu poartă firma, nici autorul
    k2 = cabinet(c, "Cab B")
    cu_ai(c, k2)
    l2 = AI.primeste(c, k2["cab"], k2["t"][0], "extras_linie", linie(c, "t1"))
    c.commit()
    e = AI.expediaza(c, l2["id"], "rapid")
    c.commit()
    assert set(e["cerere"]) == {"id_cerere", "tip", "date"} and "tenant" not in str(e["cerere"]) and "Cab B" not in str(e["cerere"])


# ─────────────────────────────── C3 ───────────────────────────────
def test_C3_fara_versiune_aprobata_nicio_transmitere_si_motivul_e_explicit(c, monkeypatch):
    monkeypatch.setattr(AI, "mediu_proba", lambda: False)
    k = cabinet(c)
    AI.creeaza(c, k["cab"], k["sef"])
    AI.aloca(c, k["cab"], k["sef"], k["t"][0])
    c.commit()
    assert AI.versiunea_aplicabila() is None and AI.VERSIUNE_REALA is None
    with pytest.raises(AI.Refuz, match="jurist"):
        AI.accepta_acord(c, k["cab"], k["sef"], k["t"][0], AI.VERSIUNE_PROBA, "0" * 64)
    assert AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))["refuz"] == AI.MOTIV_FARA_VERSIUNE
    assert q(c, "SELECT count(*) n FROM ai_lucrari")[0]["n"] == 0


def test_C3_acordul_pe_A_nu_acopera_B_si_inlocuirea_versiunii_il_expira(c, proba, monkeypatch):
    k = cabinet(c)
    cu_ai(c, k, firme=2, acord=False)
    v = AI.versiunea_aplicabila()
    AI.accepta_acord(c, k["cab"], k["sef"], k["t"][0], v[1], v[3])
    c.commit()
    assert AI.primeste(c, k["cab"], k["t"][1], "extras_linie", linie(c, "t2")).get("refuz")      # B fără acord
    assert AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))["stare"] == "asteapta"   # A, controlul pozitiv
    c.commit()
    with pytest.raises(AI.Refuz):                                                                  # textul schimbat între afișare și accept
        AI.accepta_acord(c, k["cab"], k["sef"], k["t"][1], v[1], "f" * 64)
    monkeypatch.setattr(AI, "VERSIUNE_PROBA", "proba-ac927-v2")                                   # furnizorul / versiunea se schimbă
    assert AI.acord_aplicabil(c.cursor(cursor_factory=E.RealDictCursor), k["cab"], k["t"][0]) is None
    assert AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c)).get("refuz")
    assert q(c, "SELECT count(*) n FROM ai_acorduri WHERE retras_la IS NULL")[0]["n"] == 1      # istoricul rămâne


def test_C3_retras_intre_programare_si_expediere_zero_apeluri_si_raspunsul_intarziat_ignorat(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    ad = AF.AdaptorSimulat()
    l1 = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    l2 = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    c.commit()
    e2 = AI.expediaza(c, l2["id"], "rapid")          # l2 e deja expediată (transmisă)
    c.commit()
    r2 = ad.apeleaza(e2["cerere"])
    AI.retrage_acord(c, k["cab"], k["sef"], k["t"][0])
    c.commit()
    assert AI.expediaza(c, l1["id"], "rapid").get("refuz")    # l1, programată înainte, nu mai pleacă
    c.commit()
    assert [x[0] for x in ad.apeluri] == ["rapid"]            # numai apelul de dinainte de retragere
    assert AI.finalizeaza(c, l2["id"], e2["generatie"], r2, "rapid").get("ignorat")     # rezultatul tardiv e ignorat
    c.commit()
    st = {r["id"]: r for r in q(c, "SELECT id, stare FROM ai_lucrari")}
    assert st[l1["id"]]["stare"] == "anulata" and st[l2["id"]]["stare"] == "anulata"
    assert q(c, "SELECT count(*) n FROM ai_rezervari WHERE stare = 'activa'")[0]["n"] == 0
    assert q(c, "SELECT count(*) n FROM ai_acorduri WHERE retras_la IS NOT NULL")[0]["n"] == 1


def test_C3_cererea_minima_fara_identificatori_personali_in_metadate(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    q(c, "UPDATE t1.extras_linii SET descriere = 'plata furnizor'")
    l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    e = AI.expediaza(c, l["id"], "rapid")
    c.commit()
    assert set(e["cerere"]["date"]) == {"data", "suma", "sens", "descriere"}
    text = str(e["cerere"])
    for interzis in ("sef", "@", "Firma", "Cab A", "user", "tenant", "cabinet"):
        assert interzis not in text
    import re
    assert re.fullmatch(r"[0-9a-f]{24}", e["cerere"]["id_cerere"])     # identificatorul cererii e opac


# ─────────────────────────────── C4 (identitatea sursei, unicitatea revendicării) ───────────────────────────────
def test_C4_doua_declansari_simultane_dau_o_singura_lucrare_si_doua_linii_identice_raman_doua_surse(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    lid, rez, bariera = linie(c), [], threading.Barrier(3)

    def lucru():
        conn = psycopg2.connect(dsn())
        try:
            bariera.wait()
            rez.append(AI.primeste(conn, k["cab"], k["t"][0], "extras_linie", lid)["id"])
            conn.commit()
        finally:
            conn.close()
    fire = [threading.Thread(target=lucru) for _ in range(3)]
    [f.start() for f in fire]
    [f.join() for f in fire]
    assert len(set(rez)) == 1
    assert AI.primeste(c, k["cab"], k["t"][0], "extras_linie", lid).get("existenta")    # importul repetat nu dublează
    alta = linie(c)                                     # aceeași sumă, aceeași dată: altă linie legitimă
    assert AI.primeste(c, k["cab"], k["t"][0], "extras_linie", alta)["id"] not in rez
    assert AI.cheie_factura("RO123", "FA ", "0012", "2099-01-02") == AI.cheie_factura("123", "fa", "0012", "2099-01-02")
    assert AI.cheie_factura(None, "FA", "1", "2099-01-02") is None                      # identitatea incertă


def test_C4_firma_nealocata_nu_produce_cerere_ciorna_ori_consum(c, proba):
    k = cabinet(c)
    cu_ai(c, k, firme=1)
    assert AI.primeste(c, k["cab"], k["t"][1], "extras_linie", linie(c, "t2")).get("refuz")
    assert q(c, "SELECT count(*) n FROM ai_lucrari")[0]["n"] == 0 and q(c, "SELECT count(*) n FROM consum_ai")[0]["n"] == 0


# ─────────────────────────────── C5 / C6 ───────────────────────────────
def test_C5_rezolvarea_umana_inchide_lucrarea_si_invalideaza_rezultatul_concurent(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    ad = AF.AdaptorSimulat()
    l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    e = AI.expediaza(c, l["id"], "rapid")
    c.commit()
    r = ad.apeleaza(e["cerere"])
    assert AI.rezolva_om(c, l["id"], k["om"], k["t"][0])["rezolvata"]
    c.commit()
    assert AI.finalizeaza(c, l["id"], e["generatie"], r, "rapid").get("ignorat")
    assert q(c, "SELECT stare FROM ai_lucrari WHERE id = %s", l["id"])[0]["stare"] == "rezolvata_om"
    with pytest.raises(erori.Inexistent):            # documentul e accesibil numai firmei lui
        AI.rezolva_om(c, l["id"], k["om"], k["t"][1])


@pytest.mark.parametrize("moment", ["inainte", "in_timpul", "la_commit"])
def test_C6_oprirea_invalideaza_generatia_inainte_in_timpul_si_la_commit(c, proba, moment):
    k = cabinet(c)
    cu_ai(c, k)
    ad = AF.AdaptorSimulat()
    l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    c.commit()
    if moment == "inainte":
        AI.opreste(c, k["cab"], k["sef"])
        c.commit()
        assert AI.expediaza(c, l["id"], "rapid").get("refuz") and ad.apeluri == []
        return
    e = AI.expediaza(c, l["id"], "rapid")
    c.commit()
    r = ad.apeleaza(e["cerere"])
    if moment == "in_timpul":
        AI.opreste(c, k["cab"], k["sef"])
        AI.reactiveaza(c, k["cab"], k["sef"])       # reactivat: generația nouă nu salvează lucrul vechi
        c.commit()
        assert AI.finalizeaza(c, l["id"], e["generatie"], r, "rapid").get("ignorat")
    else:   # oprirea așteaptă finalizarea care a luat rândul actorului (aceeași ordine a blocărilor)
        k2 = psycopg2.connect(dsn())
        cur = k2.cursor()
        cur.execute("SELECT 1 FROM ai_actori WHERE user_id = %s FOR SHARE", (l["actor_id"],))
        oprire = threading.Thread(target=lambda: (AI.opreste(c, k["cab"], k["sef"]), c.commit()))
        oprire.start()
        oprire.join(1.0)
        assert oprire.is_alive()                     # blocată în spatele finalizării
        k2.rollback(); k2.close()
        oprire.join(10)
        assert AI.finalizeaza(c, l["id"], e["generatie"], r, "rapid").get("ignorat")
    assert q(c, "SELECT count(*) n FROM ai_rezervari WHERE stare = 'activa'")[0]["n"] == 0
    assert q(c, "SELECT count(*) n FROM ai_unitati")[0]["n"] == 0


def test_AC928_fiecare_apel_distinct_repetarea_deduplicata_costul_necunoscut_explicit(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
    e = AI.expediaza(c, l["id"], "rapid")
    c.commit()
    lc = q(c, "SELECT * FROM ai_lucrari WHERE id = %s", l["id"])[0]
    r1, r2 = AF.AdaptorSimulat().apeleaza(e["cerere"]), AF.AdaptorSimulat(model="model-necunoscut").apeleaza(e["cerere"])
    for r, cale in ((r1, "rapid"), (r1, "rapid"), (r2, "lot")):
        AI.masoara(c, r, lc, cale)
    c.commit()
    rows = q(c, "SELECT apel, operatie, model, usd, proba, cale, lucrare_id, tokeni FROM consum_ai ORDER BY cale")
    assert len(rows) == 2 and {x["operatie"] for x in rows} == {AI.OPERATIE} and all(x["proba"] and x["lucrare_id"] == l["id"] for x in rows)
    cunoscut = [x for x in rows if x["model"] == AF.MODEL_SIMULAT][0]
    assert cunoscut["usd"] is not None and cunoscut["tokeni"] == {"input_tokens": 120, "output_tokens": 40, "cache_read_input_tokens": 0, "cache_5m": 0, "cache_1h": 0}
    assert [x for x in rows if x["model"] == "model-necunoscut"][0]["usd"] is None       # necunoscut, nu zero
    assert "document_portal" not in {x["operatie"] for x in rows}                          # C9: nu se etichetează drept documente foto Z25


# ─────────────────────────────── C7 ───────────────────────────────
@pytest.mark.parametrize("primita,asteptat", [
    (LA(2026, 12, 19, 19, 59), LA(2026, 12, 20, 7)), (LA(2026, 12, 19, 20, 0), LA(2026, 12, 20, 7)), (LA(2026, 12, 19, 20, 1), LA(2026, 12, 21, 7)),
    (LA(2026, 12, 31, 21, 0), LA(2027, 1, 2, 7)), (LA(2027, 2, 28, 20, 30), LA(2027, 3, 2, 7)),
    (LA(2027, 3, 27, 22, 0), LA(2027, 3, 29, 7)), (LA(2027, 10, 30, 23, 0), LA(2027, 11, 1, 7))])
def test_C7_termenul_in_timp_civil_ora_romaniei(primita, asteptat):
    t = AI.termen(primita.astimezone(dt.timezone.utc))
    assert t == asteptat and t.astimezone(FUS).hour == 7


def test_C7_orele_configurate_nu_muta_termenul_promis_si_calea_rapida_o_data_in_dimineata_scadentei(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    primita = LA(2099, 1, 9, 21, 0)                  # după prag: scadența 11.01.2099 07:00
    l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c), acum=primita)
    c.commit()
    assert l["termen"] == LA(2099, 1, 11, 7)
    AI.seteaza_ore(c, k["sef"], dt.time(18, 0), dt.time(9, 0), dt.time(6, 0))
    AI.seteaza_ore(c, k["sef"], dt.time(20, 0), dt.time(7, 0), dt.time(5, 0))
    c.commit()
    assert q(c, "SELECT termen FROM ai_lucrari WHERE id = %s", l["id"])[0]["termen"] == LA(2099, 1, 11, 7)
    assert J.de_rapid_la_cinci(c, LA(2099, 1, 10, 5, 30)) == []          # nu în dimineața de dinainte
    assert J.de_rapid_la_cinci(c, LA(2099, 1, 11, 4, 59)) == []          # nu înainte de 05:00
    assert J.de_rapid_la_cinci(c, LA(2099, 1, 11, 6, 40)) == [l["id"]]   # jobul întârziat (ori repornit) tot o prinde
    AI.expediaza(c, l["id"], "rapid", LA(2099, 1, 11, 6, 40))
    c.commit()
    assert J.de_rapid_la_cinci(c, LA(2099, 1, 11, 6, 45)) == []          # o singură dată (rapid_la persistat)
    r = q(c, "SELECT nivel, intarziata, cale FROM ai_lucrari WHERE id = %s", l["id"])[0]
    assert (r["nivel"], r["intarziata"], r["cale"]) == ("noapte", True, "rapid")   # nivelul comercial rămâne
    assert J.termene_depasite(c, LA(2099, 1, 11, 7, 1)) == 1                       # indisponibil la termen: predat omului
    c.commit()
    r = q(c, "SELECT stare, motiv FROM ai_lucrari WHERE id = %s", l["id"])[0]
    assert r["stare"] == "la_om" and "Termenul" in r["motiv"]


def test_C7_lotul_si_calea_rapida_concureaza_pentru_aceeasi_finalizare_in_ambele_ordini(c, proba, monkeypatch):
    k = cabinet(c)
    cu_ai(c, k)
    salvate = []
    monkeypatch.setattr(AI, "_scrie_ciorna", lambda conn, cur, l, p: salvate.append(l["id"]) or 1)
    monkeypatch.setattr(AI, "_in_coada", lambda cur, l, n: None)
    monkeypatch.setattr(AI, "_amprenta", lambda cur, s, n: "a")
    monkeypatch.setattr(AI, "_preluata", lambda cur, l: False)
    import core.jurnal_actiuni as JA
    monkeypatch.setattr(JA, "inregistreaza", lambda cur, **k: 1)
    ad = AF.AdaptorSimulat()
    for ordine in (("lot", "rapid"), ("rapid", "lot")):
        l = AI.primeste(c, k["cab"], k["t"][0], "extras_linie", linie(c))
        c.commit()
        e = AI.expediaza(c, l["id"], "lot")
        c.commit()
        e2 = AI.expediaza(c, l["id"], "rapid")       # calea rapidă pe aceeași lucrare: aceeași rezervare, nu a doua
        c.commit()
        assert q(c, "SELECT count(*) n FROM ai_rezervari WHERE lucrare_id = %s", l["id"])[0]["n"] == 1
        r = ad.apeleaza(e["cerere"])
        rez = [AI.finalizeaza(c, l["id"], e2["generatie"], r, cale) for cale in ordine]
        c.commit()
        assert rez[0]["stare"] == "pregatita" and rez[1].get("deja")
    assert len(salvate) == 2 and q(c, "SELECT count(*) n FROM ai_unitati")[0]["n"] == 2


# ─────────────────────────────── C8 ───────────────────────────────
@pytest.mark.parametrize("n,i,lei", [(30, 0, "0.00"), (29, 1, "0.20"), (30, 1, "0.40"), (0, 30, "6.00"), (0, 31, "6.40"), (31, 0, "0.20"), (0, 0, "0.00")])
def test_C8_reperele_de_pret(n, i, lei):
    assert str(P.lei(P.calcul(n, i)["total"])) == lei


def test_C8_unitatile_30_31_relansare_doua_firme_si_gratuitatea_o_data():
    assert (P.cost_urmatoarei(29, 0, "noapte"), P.cost_urmatoarei(30, 0, "noapte")) == (0, 20)
    assert P.lei(P.cabinet({1: (31, 0), 2: (29, 0)})["total"]) == P.lei(20)
    assert P.calcul(40, 5, gratuit=True)["total"] == 0
    with pytest.raises(ValueError):
        P.calcul(1, 0, versiune="alta")
    assert P.bani_din_lei("0,20") == 20
    with pytest.raises(ValueError):
        P.bani_din_lei("0.205")


# ─────────────────────────────── C9 ───────────────────────────────
def test_C9_comutatorul_implicit_oprit_pornit_numai_in_proba_si_luna_fixata_nu_se_recalculeaza(c, monkeypatch):
    k = cabinet(c)
    cur = c.cursor(cursor_factory=E.RealDictCursor)
    assert AI.comutator(cur) is None and AI.politica(cur, k["cab"], dt.date(2099, 1, 1)) == ("z25", P.VERSIUNE)
    monkeypatch.setattr(AI, "mediu_proba", lambda: False)
    with pytest.raises(AI.Refuz):
        AI.seteaza_comutator(c, 1, True, "lansare")
    monkeypatch.setattr(AI, "mediu_proba", lambda: True)
    AI.politica(cur, k["cab"], dt.date(2099, 1, 1), fixeaza=True)        # ianuarie fixat pe regimul vechi
    AI.seteaza_comutator(c, 1, True, "probă")
    q(c, "INSERT INTO ai_informari (cabinet_id, informat_la, versiune_termeni) VALUES (%s, '2098-01-01', 'v')", k["cab"])
    c.commit()
    assert AI.politica(cur, k["cab"], dt.date(2099, 1, 1))[0] == "z25"    # luna trecută nu folosește setarea de azi
    k2 = cabinet(c, "Neinformat")
    assert AI.politica(cur, k2["cab"], dt.date(2099, 2, 1))[0] == "z25"   # cabinetul neinformat rămâne pe regimul vechi
    q(c, "INSERT INTO ai_informari (cabinet_id, informat_la, versiune_termeni, protejat_pana) VALUES (%s, '2098-01-01', 'v', '2099-06-30')", k2["cab"])
    assert AI.politica(cur, k2["cab"], dt.date(2099, 2, 1))[0] == "z25"   # protejat
    assert AI.politica(cur, k["cab"], dt.date(2099, 2, 1))[0] == "ai_v1"  # informat, luna nouă


def _lucrare_directa(c, k, nivel, n=1, tid=None):
    tid = tid or k["t"][0]
    ids = []
    for _ in range(n):
        l = AI.primeste(c, k["cab"], tid, "extras_linie", linie(c, "t1" if tid == k["t"][0] else "t2"))
        if nivel == "imediat":
            q(c, "UPDATE ai_lucrari SET nivel = 'imediat' WHERE id = %s", l["id"])
        ids.append(l["id"])
    c.commit()
    return ids


def test_C9_plafonul_zero_permite_cele_30_gratuite_refuza_primul_adaos_si_anunta_o_data(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    luna = AI.luna_ro(dt.datetime.now(dt.timezone.utc))
    ids = _lucrare_directa(c, k, "noapte", 31)
    rez = [AI.expediaza(c, i, "lot") for i in ids]
    c.commit()
    assert all("cerere" in r for r in rez[:30]) and "Plafonul" in rez[30]["refuz"]
    imediat = _lucrare_directa(c, k, "imediat", 1)
    assert "Plafonul" in AI.expediaza(c, imediat[0], "rapid")["refuz"]
    c.commit()
    assert q(c, "SELECT count(*) n FROM ai_anunturi WHERE fel = 'plafon' AND tenant_id = %s AND luna = %s", k["t"][0], luna)[0]["n"] == 1
    assert q(c, "SELECT count(*) n FROM notificari WHERE user_id = %s", k["sef"])[0]["n"] == 1
    assert AI.ocupate(c.cursor(cursor_factory=E.RealDictCursor), k["t"][1], luna) == (0, 0)       # firma B neatinsă


def test_C9_doua_cereri_cu_numai_020_disponibili_concurenta_pe_ultimul_loc_gratuit_si_040_refuzat(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    luna = AI.luna_ro(dt.datetime.now(dt.timezone.utc))
    AI.seteaza_plafon(c, k["cab"], k["sef"], k["t"][0], luna, "0.20")
    ids = _lucrare_directa(c, k, "noapte", 29)
    for i in ids:
        AI.expediaza(c, i, "lot")
    c.commit()
    concurente = _lucrare_directa(c, k, "noapte", 3)      # locul 30 (gratuit), locul 31 (0,20), locul 32 (0,40 > plafon)
    rez, bariera = {}, threading.Barrier(3)

    def lucru(i):
        conn = psycopg2.connect(dsn())
        try:
            bariera.wait()
            rez[i] = AI.expediaza(conn, i, "lot")
            conn.commit()
        finally:
            conn.close()
    fire = [threading.Thread(target=lucru, args=(i,)) for i in concurente]
    [f.start() for f in fire]
    [f.join() for f in fire]
    assert sorted("cerere" in r for r in rez.values()) == [False, True, True]
    cur = c.cursor(cursor_factory=E.RealDictCursor)
    assert AI.ocupate(cur, k["t"][0], luna) == (31, 0)
    assert P.calcul(*AI.ocupate(cur, k["t"][0], luna))["total"] == 20      # totalul proiectat = plafonul
    imediat = _lucrare_directa(c, k, "imediat", 1)
    assert AI.expediaza(c, imediat[0], "rapid").get("refuz")              # 0,40 când rămân 0
    c.commit()
    assert q(c, "SELECT count(*) n FROM ai_anunturi WHERE fel = 'plafon'")[0]["n"] == 1


def test_C9_rezervarea_nu_se_dubleaza_la_reluare_si_cea_abandonata_se_inchide(c, proba):
    k = cabinet(c)
    cu_ai(c, k)
    l = _lucrare_directa(c, k, "noapte", 1)[0]
    AI.expediaza(c, l, "lot")
    c.commit()
    AI.expediaza(c, l, "rapid")
    c.commit()
    assert q(c, "SELECT count(*) n FROM ai_rezervari WHERE lucrare_id = %s AND stare = 'activa'", l)[0]["n"] == 1
    J.termene_depasite(c, dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=5))
    c.commit()
    assert q(c, "SELECT stare FROM ai_rezervari WHERE lucrare_id = %s", l)[0]["stare"] == "eliberata"


def test_C9_jobul_e_declarat_supravegheat_si_programarea_e_pregatita():
    import os
    from core import cron
    assert cron.DE_PROGRAMAT["asistent_ai_job"] >= 1 and "asistent_ai_job" not in cron.RITMURI
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(rad, "docs", "dovezi", "17_5_Z6", "crontab_asistent_ai.txt"), encoding="utf-8") as f:
        assert "-m core.asistent_ai_job" in f.read()


# ─────────────────────────────── C8: factura cabinetului, PDF / e-Factura (liniile) ───────────────────────────────
def _unitati(c, k, tid, luna, noapte, imediat, politica="ai_v1"):
    for nivel, n in (("noapte", noapte), ("imediat", imediat)):
        for _ in range(n):
            s = q(c, "INSERT INTO ai_surse (cabinet_id, tenant_id, tip, cheie) VALUES (%s, %s, 'extras_linie', gen_random_uuid()::text) RETURNING id",
                  k["cab"], tid)[0]["id"]
            lid = q(c, "INSERT INTO ai_lucrari (cabinet_id, tenant_id, sursa_id, actor_id, nivel, termen, stare, gen_actor, nota_id, amprenta_initiala, "
                       "pregatita_la) VALUES (%s, %s, %s, %s, %s, now(), 'pregatita', 1, 1, 'a', now()) RETURNING id",
                    k["cab"], tid, s, k["om"], nivel)[0]["id"]
            q(c, "INSERT INTO ai_unitati (lucrare_id, sursa_id, cabinet_id, tenant_id, luna, nivel, politica, versiune_calcul, proba, numarata) "
                 "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, false, true)", lid, s, k["cab"], tid, luna, nivel, politica, P.VERSIUNE)


@pytest.mark.parametrize("pe_firma,total,rand", [
    ({0: (31, 1), 1: (29, 0)}, "0.60", True),     # firma 1: bază 0,40 + adaos 0,20; firma 2: 0 — agregat după calculul pe firmă
    ({0: (0, 1)}, "0.20", True),                  # adaos fără depășire
    ({0: (30, 0)}, None, False)])                 # la zero: niciun rând, nicio factură suplimentară
def test_C8_un_singur_rand_ai_pe_factura_cu_nivelurile_si_ambele_subtotaluri(c, proba, pe_firma, total, rand):
    import json
    from core import facturare_cabinete as F, facturare_emitere as FE, migrare_facturare_cabinete as MF
    MF.aplica(c)
    k = cabinet(c)
    q(c, "UPDATE accounting_firms SET creat_la = '2098-01-01'")
    q(c, "UPDATE tenants SET creat_la = '2098-01-01'")
    cur = c.cursor(cursor_factory=E.RealDictCursor)
    F.asigura_abonament(cur, k["cab"])
    q(c, "UPDATE abonament_cabinet SET adresa = 'Str. 1', oras = 'Buc', judet = 'B'")
    q(c, "INSERT INTO ai_comutator (pornit, versiune, motiv, proba, setat_de, setat_la) VALUES (true, %s, 'probă', true, 1, '2098-12-01')", P.VERSIUNE)
    q(c, "INSERT INTO ai_informari (cabinet_id, informat_la, versiune_termeni) VALUES (%s, '2098-01-01', 'v')", k["cab"])
    ian = dt.date(2099, 1, 1)
    for i, (n, im) in pe_firma.items():
        _unitati(c, k, k["t"][i], ian, n, im)
    fara = F.calcul(cur, dict(F._cabinete(cur, k["cab"])[0]), dt.date(2099, 2, 1))[2]
    randuri = [r for r in fara if r["fel"] == "documente pregătite de AI"]
    assert bool(randuri) == rand and [r for r in fara if r["fel"] == "abonament"]       # abonamentul neschimbat
    if not rand:
        return
    r = randuri[0]
    assert str(r["suma"]) == total and len(randuri) == 1
    assert (r["noapte"], r["imediat"]) == (sum(n for n, _ in pe_firma.values()), sum(i for _, i in pe_firma.values()))
    linii = FE.linii(json.loads(F._json(fara)), "IC000015")
    ai = [l for l in linii if l["descriere"].startswith("Documente pregătite de AI")]
    assert len(ai) == 1 and ai[0]["pret_unitar"] == total and "bază" in ai[0]["descriere"] and "adaos imediat" in ai[0]["descriere"]
    with pytest.raises(F.Refuz):      # rândul păstrat se verifică din nou cu funcția versionată (contorul, plafonul și factura: aceeași)
        FE.linii(json.loads(F._json([dict(r, suma=P.lei(1))])), "IC000015")
