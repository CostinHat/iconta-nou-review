# -*- coding: utf-8 -*-
"""[17.5-Z6, AC927 C1, C4, C5, C6] Pe copia de test (schema reală a firmelor), într-o singură tranzacție anulată la capăt:
  · C1 — contul asistentului AI nu se autentifică pe nicio cale (parolă, link magic, resetare în ambele etape, sesiune, token vechi), nu primește
    mesaje și nu-și dezvăluie existența; controlul pozitiv pe om;
  · C4 — aceeași intrare pregătită pe copii independente, de om și de asistent, dă aceleași conturi, sume, partener, legătură și stare; autorul
    ciornei e asistentul AI, ciorna intră în De validat, unitatea și jurnalul se scriu în aceeași tranzacție;
  · C5 — partenerul incert lasă o singură lucrare omului, fără ciornă și fără unitate; preluarea de către om nu e suprascrisă; luna închisă
    refuză fără fragmente."""
import contextlib

import psycopg2.extras as E
import pytest

from core import asistent_ai as AI
from core import asistent_ai_furnizor as AF
from core import auth_api, db, notificari_api, observare, reset_parola, repo_utilizatori


def _baza_ok():
    try:
        db.init_pool()
        with db.get_conn() as c, c.cursor() as cur:
            cur.execute("SELECT to_regclass('public.ai_lucrari') IS NOT NULL AND to_regclass('tenant_003.extras_linii') IS NOT NULL "
                        "AND EXISTS (SELECT 1 FROM public.users WHERE id = 1968 AND rol = 'admin_firma')")
            return cur.fetchone()[0]
    except Exception:   # noqa: BLE001
        return False


CAB, SEF = 1968, 1968
T003, T004, T001 = 4838, 4839, 4784


@pytest.fixture()
def conn(monkeypatch):
    if not _baza_ok():
        pytest.skip("copia de test cu schema 17.5-Z6 nu e disponibilă")
    monkeypatch.setattr(AI, "mediu_proba", lambda: True)
    with db.get_conn() as c:
        yield c
        c.rollback()


def q(c, s, *a):
    cur = c.cursor(cursor_factory=E.RealDictCursor)
    cur.execute(s, a)
    return cur.fetchall() if cur.description else None


def _ai(c, *firme):
    q(c, "UPDATE public.users SET activ = false WHERE este_ai AND accounting_firm_id = %s AND false", CAB)
    a = AI.creeaza(c, CAB, SEF)
    v = AI.versiunea_aplicabila()
    for t in firme:
        AI.aloca(c, CAB, SEF, t)
        AI.accepta_acord(c, CAB, SEF, t, v[1], v[3])
    return a


def _linii(c, schema, nota_id):
    return sorted((r["cont_debit"], r["cont_credit"], str(r["suma"])) for r in q(
        c, 'SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s' % schema, nota_id))


def _pregateste(c, tid, tip, doc, comportament=None):
    l = AI.primeste(c, CAB, tid, tip, doc)
    e = AI.expediaza(c, l["id"], "rapid")
    assert "cerere" in e, e
    r = AF.AdaptorSimulat(comportament).apeleaza(e["cerere"])
    AI.masoara(c, r, q(c, "SELECT * FROM public.ai_lucrari WHERE id = %s", l["id"])[0], "rapid")
    return l, AI.finalizeaza(c, l["id"], e["generatie"], r, "rapid")


@contextlib.contextmanager
def _ca_om(c, uid):
    cur = c.cursor()
    cur.execute("SAVEPOINT om")
    cur.execute("SELECT set_config('iconta.utilizator', %s, true)", (str(uid),))
    try:
        yield
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT om")


# ─────────────────────────────── C1: autentificarea și mesajele ───────────────────────────────
def test_C1_contul_ai_nu_se_autentifica_nu_primeste_mesaje_si_nu_se_dezvaluie(conn, monkeypatch):
    a = _ai(conn, T003)
    u = q(conn, "SELECT * FROM public.users WHERE id = %s", a["user_id"])[0]
    assert auth_api.login(conn, u["email"], "orice") == {"ok": False, "cod": "AUTH_ESEC", "mesaj": "Email sau parolă greșite."}
    assert auth_api.sesiune_pentru_user(conn, a["user_id"])["cod"] == "AUTH_ESEC"                    # link magic consumat / reînnoire
    with pytest.raises(ValueError):
        auth_api.emite_token(dict(u))
    cur = conn.cursor()
    assert repo_utilizatori.id_cont_activ_dupa_email(cur, u["email"]) is None                       # solicitarea linkului magic
    assert repo_utilizatori.contul_dupa_email(cur, u["email"]) is None
    assert reset_parola.cere_reset(conn, u["email"]) == (None, None)                                # resetarea, etapa 1
    cur.execute("INSERT INTO public.reset_parola_token (user_id, token_hash, expira) VALUES (%s, %s, now() + interval '1 hour')",
                (a["user_id"], reset_parola._hash("tok-ai")))
    with pytest.raises(ValueError):                                                                  # etapa 2, cu un token strecurat
        reset_parola.seteaza(conn, "tok-ai", "ParolaNoua-123!")
    assert notificari_api.adauga(conn, a["user_id"], "test", "x")["cod"] == "ASISTENT_AI"            # niciun canal de notificări
    assert notificari_api.adauga_multi(conn, [a["user_id"], SEF], "test", "x")["trimise"] == 1
    assert observare.trimite_email_html(u["email"], "s", "<p>x</p>") is False
    # tokenul vechi ori emis pe ocolite: verificarea la cerere refuză contul AI (aceeași conexiune, ca să vadă contul necomis)
    monkeypatch.setattr(db, "get_conn", contextlib.contextmanager(lambda: (yield conn)))
    tok = auth_api.nucleu.creeaza_token({"uid": a["user_id"], "rol": "angajat", "firm": CAB, "jti": "x"}, auth_api.cfg_secret("JWT_SECRET"), durata_sec=60)
    assert auth_api.context_din_token(tok)["ok"] is False
    # controlul pozitiv: omul activ al cabinetului își cere resetarea și primește sesiune
    om = q(conn, "SELECT id, email FROM public.users WHERE accounting_firm_id = %s AND rol = 'angajat' AND activ AND NOT este_ai ORDER BY id LIMIT 1", CAB)
    if om:
        assert reset_parola.cere_reset(conn, om[0]["email"])[0]
        tok_om = auth_api.nucleu.creeaza_token({"uid": om[0]["id"], "rol": "angajat", "firm": CAB, "jti": "y"}, auth_api.cfg_secret("JWT_SECRET"), durata_sec=60)
        assert auth_api.context_din_token(tok_om)["ok"] is True


def test_C1_ai_exclus_din_locurile_umane_si_pastrat_in_gestionare(conn):
    from core import asistenti_api, coada_api
    a = _ai(conn, T003)
    actori = asistenti_api.lista_actori(conn, CAB)
    ai = [x for x in actori if x["id"] == a["user_id"]]
    assert ai and ai[0]["este_ai"] and ai[0]["email"] is None                                        # în gestionare, fără adresă expusă
    assert asistenti_api.sumar(conn, CAB)["asistenti"] == len([x for x in actori if x["rol"] == "angajat" and not x["este_ai"]])
    assert a["user_id"] not in coada_api.validatori_activi(conn, CAB)
    assert asistenti_api.set_permisiuni(conn, CAB, a["user_id"], True, True, True)["cod"] == "asistent_ai"
    assert asistenti_api.set_competente_proprii(conn, a["user_id"], True, True, True)["cod"] == "asistent_ai"
    assert asistenti_api.dezactiveaza(conn, CAB, a["user_id"], SEF)["cod"] == "asistent_ai"
    assert asistenti_api.atribuie_firma(conn, CAB, a["user_id"], T004)["cod"] == "asistent_ai"
    assert all(x["id"] != a["user_id"] for x in asistenti_api.semafor_echipa(conn, CAB)["asistenti"])
    from core import capacitate_api
    cap = capacitate_api.capacitate(conn, CAB) if hasattr(capacitate_api, "capacitate") else None
    if cap:
        assert all(x["id"] != a["user_id"] for x in cap["asistenti"]) and cap["asistent_ai"]["nume"].startswith("asistent AI (OP-")


# ─────────────────────────────── C4: aceeași intrare, copii independente om / AI ───────────────────────────────
def test_C4_linia_de_extras_pregatita_de_ai_e_identica_cu_a_omului_si_e_a_asistentului(conn):
    a = _ai(conn, T003)
    with _ca_om(conn, SEF):
        from core import reconciliere_api as RA
        om = RA.conteaza(conn, "tenant_003", 4)
        linii_om = _linii(conn, "tenant_003", om["inregistrari"][0])
        stare_om = q(conn, "SELECT status FROM tenant_003.extras_linii WHERE id = 4")[0]["status"]
    l, rez = _pregateste(conn, T003, "extras_linie", 4)
    assert rez["stare"] == "pregatita", rez
    nota = q(conn, "SELECT status, creat_de_id FROM tenant_003.inregistrari WHERE id = %s", rez["nota_id"])[0]
    assert (nota["status"], nota["creat_de_id"]) == ("ciorna", a["user_id"])                       # autorul = asistentul AI
    assert _linii(conn, "tenant_003", rez["nota_id"]) == linii_om                                    # conturi, sume
    assert q(conn, "SELECT status FROM tenant_003.extras_linii WHERE id = 4")[0]["status"] == stare_om   # legătura și starea
    coada = q(conn, "SELECT stare, creat_de_id FROM public.declaratii_coada WHERE tenant_id = %s AND creat_de_id = %s", T003, a["user_id"])
    assert [(x["stare"], x["creat_de_id"]) for x in coada] == [("la_senior", a["user_id"])]         # în De validat, la un om
    u = q(conn, "SELECT * FROM public.ai_unitati WHERE lucrare_id = %s", l["id"])[0]
    assert u["politica"] == "z25" and u["numarata"] is False and u["proba"] is True                  # comutatorul oprit: nefacturabilă
    j = q(conn, "SELECT autor, cod_operator FROM public.jurnal_actiuni WHERE document_ref = %s AND firma_id = %s ORDER BY id DESC LIMIT 1",
          str(rez["nota_id"]), T003)[0]
    assert j["autor"] == "asistent_ai" and "OP-%06d" % j["cod_operator"] == a["cod_operator"]
    assert AI.finalizeaza(conn, l["id"], 1, None, "lot")["stare"] == "pregatita"                     # răspunsul pierdut după commit: fără dublură
    assert q(conn, "SELECT count(*) n FROM public.ai_unitati WHERE sursa_id = %s", l["sursa_id"])[0]["n"] == 1


@pytest.mark.parametrize("tid,schema,fid", [(T003, "tenant_003", 26), (T004, "tenant_004", 10)])   # contată de regulă / refuzată de regulă
def test_C4_factura_primita_pregatita_de_ai_e_identica_cu_contarea_omului(conn, tid, schema, fid):
    from core import contare_facturi as CF
    _ai(conn, tid)
    with _ca_om(conn, SEF):
        cur = conn.cursor(cursor_factory=E.RealDictCursor)
        try:
            om = CF.contabilizeaza(cur, schema, fid, True)
            linii_om, refuz_om = _linii(conn, schema, om["inregistrare_id"]), None
        except CF.RefuzContare as e:          # regula refuză și omului: asistentul nu inventează contarea
            linii_om, refuz_om = None, e.mesaj
    l, rez = _pregateste(conn, tid, "factura_primita", fid)
    if linii_om is None:
        assert rez["stare"] == "la_om" and rez["motiv"] == refuz_om
        assert q(conn, 'SELECT count(*) n FROM "%s".inregistrari WHERE factura_id = %%s' % schema, fid)[0]["n"] == 0
        return
    assert rez["stare"] == "pregatita" and _linii(conn, schema, rez["nota_id"]) == linii_om
    assert q(conn, 'SELECT factura_id FROM "%s".inregistrari WHERE id = %%s' % schema, rez["nota_id"])[0]["factura_id"] == fid


# ─────────────────────────────── C5: incertitudinea, preluarea, luna închisă ───────────────────────────────
def test_C5_partenerul_incert_lasa_o_singura_lucrare_omului_fara_ciorna_si_fara_unitate(conn):
    _ai(conn, T003)
    l, rez = _pregateste(conn, T003, "extras_linie", 3)                 # 401 = 5121 fără factură deschisă: partenerul nu e cert
    assert rez["stare"] == "la_om" and rez["motiv"]
    assert q(conn, "SELECT count(*) n FROM tenant_003.inregistrari WHERE creat_de_id = %s", l["actor_id"])[0]["n"] == 0
    assert q(conn, "SELECT count(*) n FROM public.ai_unitati WHERE lucrare_id = %s", l["id"])[0]["n"] == 0
    assert q(conn, "SELECT stare FROM public.ai_rezervari WHERE lucrare_id = %s", l["id"])[0]["stare"] == "eliberata"
    assert AI.primeste(conn, CAB, T003, "extras_linie", 3).get("existenta")                         # repetarea nu dublează coada
    coada = AI.coada_om(conn.cursor(cursor_factory=E.RealDictCursor), T003)
    assert [x["id"] for x in coada].count(l["id"]) == 1 and AI.coada_om(conn.cursor(cursor_factory=E.RealDictCursor), T004) == []
    from core import asistent_ai_job as J, reconciliere_api as RA
    assert J.preluate_de_om(conn) == 0                                    # omul n-a lucrat încă linia: lucrarea rămâne a lui
    RA.conteaza(conn, "tenant_003", 3, cont="401", partener={"cui": "14889201", "nume": "Furnizor"})
    assert J.preluate_de_om(conn) == 1                                    # omul a contat-o: lucrarea se închide singură
    assert q(conn, "SELECT stare FROM public.ai_lucrari WHERE id = %s", l["id"])[0]["stare"] == "preluata_om"


def test_C5_raspunsul_invalid_al_furnizorului_lasa_documentul_omului(conn):
    _ai(conn, T003)
    l, rez = _pregateste(conn, T003, "extras_linie", 4, comportament=lambda c: None)
    assert rez["stare"] == "la_om" and "propunere validă" in rez["motiv"]


def test_C4_preluarea_de_catre_om_nu_e_suprascrisa(conn):
    from core import reconciliere_api as RA
    _ai(conn, T003)
    l = AI.primeste(conn, CAB, T003, "extras_linie", 4)
    e = AI.expediaza(conn, l["id"], "rapid")
    r = AF.AdaptorSimulat().apeleaza(e["cerere"])
    RA.conteaza(conn, "tenant_003", 4)                                   # omul o contează între timp
    assert AI.finalizeaza(conn, l["id"], e["generatie"], r, "rapid")["stare"] == "preluata_om"
    assert q(conn, "SELECT count(*) n FROM public.ai_unitati WHERE lucrare_id = %s", l["id"])[0]["n"] == 0


def test_C4_luna_inchisa_intre_expediere_si_salvare_nu_lasa_fragmente(conn):
    _ai(conn, T003)
    l = AI.primeste(conn, CAB, T003, "extras_linie", 4)
    e = AI.expediaza(conn, l["id"], "rapid")
    r = AF.AdaptorSimulat().apeleaza(e["cerere"])
    q(conn, "INSERT INTO tenant_003.perioade_blocate (an, luna) VALUES (2026, 7) ON CONFLICT DO NOTHING")
    rez = AI.finalizeaza(conn, l["id"], e["generatie"], r, "rapid")
    assert rez["stare"] == "la_om"
    assert q(conn, "SELECT count(*) n FROM tenant_003.inregistrari WHERE creat_de_id = %s", l["actor_id"])[0]["n"] == 0
    assert q(conn, "SELECT status FROM tenant_003.extras_linii WHERE id = 4")[0]["status"] == "nou"


def test_C4_bonul_pregatit_de_ai_e_identic_cu_al_omului_si_contul_strain_planului_e_refuzat(conn):
    from core import uc_tenants as UT
    _ai(conn, T001)
    b = q(conn, "SELECT * FROM tenant_001.bonuri WHERE id = 2")[0]
    with _ca_om(conn, SEF):
        try:
            iid = UT.scrie_nota_bon(conn, None, "tenant_001", 2, b["data"], b["comerciant"], float(b["total"]), [("628", float(b["total"]))], 0.0)[0]
            linii_om = _linii(conn, "tenant_001", iid)
        except Exception as e:   # noqa: BLE001 — aceeași regulă refuză și omului (de exemplu luna închisă)
            linii_om = type(e).__name__
    l, rez = _pregateste(conn, T001, "bon", 2, comportament=lambda c: {"accepta": True, "conturi": ["628"]})
    if isinstance(linii_om, str):
        assert rez["stare"] == "la_om"
    else:
        assert rez["stare"] == "pregatita" and _linii(conn, "tenant_001", rez["nota_id"]) == linii_om
        assert q(conn, "SELECT inregistrare_id FROM tenant_001.bonuri WHERE id = 2")[0]["inregistrare_id"] == rez["nota_id"]


def test_C4_bonul_cu_cont_care_nu_e_in_plan_ramane_omului(conn):
    _ai(conn, T001)
    l, rez = _pregateste(conn, T001, "bon", 2, comportament=lambda c: {"accepta": True, "conturi": ["9999.99"]})
    assert rez["stare"] == "la_om" and q(conn, "SELECT inregistrare_id FROM tenant_001.bonuri WHERE id = 2")[0]["inregistrare_id"] is None


def test_C5_chitanta_fara_factura_potrivita_ramane_omului_fara_plata_alocata(conn):
    _ai(conn, T003)
    bid = q(conn, "INSERT INTO tenant_003.bonuri (comerciant, cui, data, total, tip, numar_document) VALUES ('Furnizor X', '18547290', '2026-07-09', "
                  "777.77, 'chitanta', 'CH-1') RETURNING id")[0]["id"]
    l, rez = _pregateste(conn, T003, "chitanta", bid)
    assert rez["stare"] == "la_om" and "factură" in rez["motiv"]
    assert q(conn, "SELECT count(*) n FROM tenant_003.casa_operatiuni WHERE suma = 777.77")[0]["n"] == 0
