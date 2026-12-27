# -*- coding: utf-8 -*-
"""17.5-L2 — jurnalul acțiunilor și codul operatorului (contractul J1: AC456, AC457), identificatorul românesc (AC574), subiectul listei de
sesizări (AC437). Regulile pure și, pe baza de test (care are migrarea `core/migrare_17_5_l2.py`), integritatea jurnalului: rolul aplicației
nu poate modifica sau șterge un eveniment, poate adăuga; codul nu se schimbă; redenumirea păstrează numele istoric; o tranzacție anulată nu
lasă nici efectul, nici evenimentul."""
import pytest

from core import identitate, jurnal_actiuni as J, raportari_api


# ---------------------------------------------------------------- AC456: codul permanent
def test_codul_se_afiseaza_cu_cel_putin_sase_cifre_si_creste_fara_sa_schimbe_codurile_vechi():
    assert J.cod_afisat(1) == "OP-000001"
    assert J.cod_afisat(724) == "OP-000724"
    assert J.cod_afisat(1234567) == "OP-1234567"
    assert J.cod_afisat(None) is None


def test_vederea_arata_codul_cu_numele_de_atunci_sau_numai_codul_si_distinge_sistemul_si_asistentul_ai():
    om = {"autor": "om", "operator": "OP-000007", "nume_operator": "Ana Pop"}
    assert J.autor_afisat(om) == "OP-000007 (Ana Pop)"
    assert J.autor_afisat(dict(om, nume_operator=None)) == "OP-000007"   # după ștergerea contului: numai codul
    assert J.autor_afisat({"autor": "sistem", "operator": None}) == "sistem"
    assert J.autor_afisat(dict(om, autor="asistent_ai")) == "asistent AI, în numele OP-000007 (Ana Pop)"


# ---------------------------------------------------------------- AC457: ce se înregistrează
def test_descrierea_spune_actiunea_si_documentul_fara_date_personale():
    assert J.descriere_din_ruta("POST", "/tenants/{tenant_id}/note/{nota_id}/valideaza", {"tenant_id": 3, "nota_id": 12}) == "a validat note nr. 12"
    assert J.descriere_din_ruta("PUT", "/tenants/{tenant_id}/clienti/{client_id}", {"tenant_id": 3, "client_id": 7}) == "a modificat clientul nr. 7"
    assert J.descriere_din_ruta("POST", "/auth/iesire", {}) == "a ieșit din cont"
    assert J.document_din_ruta("/tenants/{tenant_id}/facturi/{factura_id}/storneaza", {"tenant_id": 1, "factura_id": 55}) == ("facturi", "55")
    assert J.document_din_ruta("/tenants/{tenant_id}/clienti", {"tenant_id": 1}) == (None, None)


def test_clasa_i_si_reinnoirea_sesiunii_nu_produc_evenimente_iar_exporturile_da():
    for cheie in [("POST", "/notificari/citit"), ("PUT", "/tenants/{tenant_id}/ciorne-formular/{formular}"),
                  ("POST", "/tenants/{tenant_id}/rapoarte-salvate"), ("POST", "/auth/reinnoieste"), ("POST", "/eu/anunturi/{aid}/confirma")]:
        assert cheie in J.CLASA_I, cheie
    for cheie in [("GET", "/gdpr/export-cabinet"), ("POST", "/tenants/{tenant_id}/plata-salarii-fisier"),
                  ("POST", "/tenants/{tenant_id}/facturi/export-saga"), ("POST", "/tenants/{tenant_id}/facturi/export-winmentor")]:
        assert cheie in J.EXPORTURI_A, cheie


def test_filtrele_vederii_se_combina_si_operatorul_se_citeste_din_cod():
    cond, val = J.filtre_sql({"de_la": "2026-11-01", "pana_la": "2026-11-30", "operator": "OP-000724", "fel": "validat"})
    assert len(cond) == 4 and 724 in val and "2026-11-01" in val and "%validat%" in val
    cond, val = J.filtre_sql({"operator": "nu e un cod"})
    assert val == [-1]   # un operator necunoscut nu întoarce nimic, nu „toți”
    assert J.filtre_sql({}) == ([], [])


# ---------------------------------------------------------------- AC574: identificatorul românesc
@pytest.mark.parametrize("cod,tara,refuz", [
    ("40571236", None, True), ("40571235", None, False), ("RO40510008", "RO", True), ("RO40510009", "RO", False),
    ("1900615400071", None, True), ("1900615400076", None, False), ("DE123456789", None, False), ("40571236", "DE", False),
    ("", None, False), (None, None, False),
])
def test_codul_romanesc_invalid_primeste_motiv_iar_codul_strain_si_lipsa_lui_nu(cod, tara, refuz):
    m = identitate.motiv_cod_romanesc(cod, tara)
    assert bool(m) is refuz, (cod, tara, m)
    if refuz:
        assert "cifra de control" in m


def test_variatia_tipografica_a_denumirii_nu_e_neconcordanta():
    from core.uc_tenants import _acelasi_titular
    assert _acelasi_titular("SC Alfa Comert S.R.L.", "ALFA COMERT SRL")
    assert _acelasi_titular("Alfa Comerț", "ALFA COMERT S.R.L.")
    assert not _acelasi_titular("Client Test F172 SRL", "F5 COMERT SRL")


# ---------------------------------------------------------------- AC437: subiectul din listă
def test_subiectul_generat_nu_poarta_denumirea_si_cui_ul_firmei_client_iar_cel_scris_ramane_intreg():
    firme = [("Client Test F172 SRL", "40510009")]
    gen = raportari_api.subiect_lista(None, "La Client Test F172 SRL (CUI RO40510009) nu merge D300\nalt rând", firme)
    assert "F172" not in gen and "40510009" not in gen and "D300" in gen, gen
    assert raportari_api.subiect_lista("Întrebare despre CUI 40510009", "orice", firme) == "Întrebare despre CUI 40510009"
    assert raportari_api.subiect_lista(None, "  ", firme) == raportari_api.SUBIECT_FARA_TEXT


# ---------------------------------------------------------------- pe baza de test: integritatea (J1 pct.3) și codurile (AC456)
def _baza():
    from core import db
    try:
        db.pool()
    except RuntimeError:
        db.init_pool()
    return db


def test_rolul_aplicatiei_adauga_evenimente_dar_nu_le_modifica_si_nu_le_sterge():
    db = _baza()
    import psycopg2
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.jurnal_actiuni')")
            if cur.fetchone()[0] is None:
                pytest.fail("baza de test n-are migrarea 17.5-L2 (snapshotul lotului)")
            eid = J.inregistreaza(cur, felul="proba", descriere="eveniment de probă 17.5-L2", autor="sistem")
            cur.execute("SAVEPOINT s1")
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                cur.execute("UPDATE public.jurnal_actiuni SET descriere = 'x' WHERE id = %s", (eid,))
            cur.execute("ROLLBACK TO SAVEPOINT s1")
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                cur.execute("DELETE FROM public.jurnal_actiuni WHERE id = %s", (eid,))
            cur.execute("ROLLBACK TO SAVEPOINT s1")
            cur.execute("SELECT descriere, autor, cod_operator, nivel FROM public.jurnal_actiuni WHERE id = %s", (eid,))
            assert cur.fetchone() == ("eveniment de probă 17.5-L2", "sistem", None, "platforma")
        conn.rollback()


def test_codul_nu_se_editeaza_redenumirea_pastreaza_numele_istoric_si_stergerea_lasa_numai_codul():
    db = _baza()
    import psycopg2
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT o.cod, u.id FROM public.operatori o JOIN public.users u ON u.id = o.cont_id "
                        "WHERE u.rol = 'angajat' ORDER BY o.cod LIMIT 1")
            r = cur.fetchone()
            if r is None:
                pytest.fail("baza de test n-are niciun asistent cu cod")
            cod, uid = r
            cur.execute("SAVEPOINT s1")
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                cur.execute("UPDATE public.operatori SET cod = cod + 1000000 WHERE cod = %s", (cod,))
            cur.execute("ROLLBACK TO SAVEPOINT s1")
            eid = J.inregistreaza(cur, felul="proba", descriere="înainte de redenumire", uid=uid, rol="angajat")
            cur.execute("UPDATE public.users SET prenume = 'Redenumit', nume = 'Probă' WHERE id = %s", (uid,))
            cur.execute(J._SELECT + " WHERE j.id = %s", (eid,))
            vechi = cur.fetchone()
            assert vechi[-1] != "Redenumit Probă", vechi   # numele valabil la momentul evenimentului
            cur.execute("SELECT count(*) FROM public.operator_nume WHERE cod = %s AND valabil_pana_la IS NULL AND nume = 'Redenumit Probă'", (cod,))
            assert cur.fetchone()[0] == 1
            cur.execute("SAVEPOINT s2")
            try:
                cur.execute("DELETE FROM public.users WHERE id = %s", (uid,))
            except psycopg2.Error:
                cur.execute("ROLLBACK TO SAVEPOINT s2")   # un cont cu documente nu se șterge pe copie: proba ștergerii e în migrare
            else:
                cur.execute("SELECT cont_id FROM public.operatori WHERE cod = %s", (cod,))
                assert cur.fetchone() == (None,)   # codul rămâne rezervat
                cur.execute("SELECT count(*) FROM public.operator_nume WHERE cod = %s", (cod,))
                assert cur.fetchone()[0] == 0   # nicio asociere cod → nume
                cur.execute("SELECT descriere FROM public.jurnal_actiuni WHERE id = %s", (eid,))
                assert cur.fetchone() == ("înainte de redenumire",)   # evenimentul neatins
        conn.rollback()


def test_fiecare_cont_are_un_cod_unic_atribuit_in_ordinea_crearii():
    db = _baza()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.users u WHERE NOT EXISTS (SELECT 1 FROM public.operatori o WHERE o.cont_id = u.id)")
            assert cur.fetchone()[0] == 0
            cur.execute("SELECT count(*), count(DISTINCT cod) FROM public.operatori")
            n, distincte = cur.fetchone()
            assert n == distincte
        conn.rollback()


def test_tranzactia_anulata_nu_lasa_nici_efectul_nici_evenimentul():
    db = _baza()
    import psycopg2
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.jurnal_actiuni")
            inainte = cur.fetchone()[0]
        conn.rollback()
    with pytest.raises(psycopg2.Error):
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                J.inregistreaza(cur, felul="proba", descriere="anulat", autor="sistem")
                cur.execute("SELECT 1/0")
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.jurnal_actiuni")
            assert cur.fetchone()[0] == inainte
        conn.rollback()


# ---------------------------------------------------------------- migrarea declarată (J1 pct.8): așteptarea, refuzurile, confirmarea
def test_planul_migrarii_refuza_starea_partiala_digestul_diferit_si_schema_incompleta():
    import json
    import os
    import sys
    from core import migrari_registru as M
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(rad, "scripts"))
    import reguli_publicare_migrare as R
    d = json.load(open(os.path.join(rad, "docs", "dovezi", "17_5_L2", "migrare_asteptata.json"), encoding="utf-8"))
    e = "fb860fd4377309683bf3e52149e791dcfdd5961e"
    plan = R.Plan(lot=d["lot"], c=e, e=e, fisier=d["fisier"], digest=d["digest"], tabel=d["tabel"], coloana=d["coloana"])
    assert M._plan_l2(plan)
    toate = ["public.%s lipsește" % t for t in M._TABELE_L2]
    ev = lambda **k: dict(dict(lipsa=[], drift={}, schema=[], randuri=[]), **k)   # noqa: E731
    assert M.decizie_plan(ev(lipsa=[(plan.fisier, plan.digest)], schema=toate), plan) == ("asteapta_migrare", "")
    assert M.decizie_plan(ev(lipsa=[(plan.fisier, plan.digest)], schema=toate[1:]), plan)[0] == "refuz"
    assert M.decizie_plan(ev(lipsa=[(plan.fisier, "0" * 64)], schema=toate), plan)[0] == "refuz"
    assert M.decizie_plan(ev(randuri=[(plan.fisier, plan.digest, "rulata", e)]), plan) == ("pregatit", "")
    assert M.decizie_plan(ev(schema=["public.jurnal_activare lipsește"], randuri=[(plan.fisier, plan.digest, "rulata", e)]), plan)[0] == "refuz"
    assert M.decizie_plan(ev(randuri=[(plan.fisier, "1" * 64, "rulata", e)]), plan)[0] == "refuz"
    assert d["digest"] == M.amprenta(open(os.path.join(rad, d["fisier"]), encoding="utf-8").read())


def test_schema_dupa_migrare_e_completa_pe_baza_de_test():
    db = _baza()
    from core import migrari_registru as M
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            assert M._schema_l2(cur) == []
        conn.rollback()
