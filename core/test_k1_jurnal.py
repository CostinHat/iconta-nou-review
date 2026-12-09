# -*- coding: utf-8 -*-
"""core/test_k1_jurnal.py — testele de serviciu 17.5-K1 pentru AC528 (validarea ciornelor filtrate) și AC530 (închiderea lunară 6xx/7xx pe 121).

Firma de probă se scrie într-o schemă efemeră din șablon, pe o singură conexiune, iar `db.get_conn` o primește prin proxy: totul se anulează
la sfârșit (lună fixă, încheiată, în schema efemeră; R10). Sumele: 600 lei pe 6xx și 1.000 lei pe 7xx, ca în comandă.
"""
import contextlib
import datetime
import io
from decimal import Decimal

import pytest
from psycopg2.extras import RealDictCursor

from core import db as _db
from core import tenant_provisioning as _tprov

SCH, SCH2 = "efemer_k1_jurnal", "efemer_k1_jurnal_b"
AN, LUNA = 2001, 3   # lună încheiată, fixă (schema e efemeră, nu partajată): controalele închiderii cer luna trecută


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
def firma(monkeypatch):
    """Două firme ale aceluiași cabinet (SRL, partidă dublă), un administrator și un al doilea autor; get_conn -> conexiunea testului."""
    _db.init_pool()
    c = _db.pool().getconn()
    try:
        with c.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("INSERT INTO public.accounting_firms (nume) VALUES ('EF K1 jurnal') RETURNING id"); fid = cur.fetchone()["id"]
            uid = []
            for em in ("ef_k1_jurnal_a@invalid", "ef_k1_jurnal_b@invalid"):
                cur.execute("INSERT INTO public.users (email,password_hash,nume,prenume,rol,accounting_firm_id,activ,poate_valida) "
                            "VALUES (%s,'x','N','N','admin_firma',%s,true,true) RETURNING id", (em, fid)); uid.append(cur.fetchone()["id"])
            tid = []
            for s, nume in ((SCH, "F1 Jurnal SRL"), (SCH2, "F2 Jurnal SRL")):
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % s)
                cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), s))
                cur.execute("SET search_path TO public")
                cur.execute("INSERT INTO public.tenants (schema_name,nume,cui,accounting_firm_id,activ) VALUES (%s,%s,'9010105',%s,true) "
                            "RETURNING id", (s, nume, fid)); tid.append(cur.fetchone()["id"])
                for u in uid:
                    cur.execute("INSERT INTO public.user_tenants (user_id,tenant_id) VALUES (%s,%s)", (u, tid[-1]))
                cur.execute('INSERT INTO "%s".firma_profil (id,nume,cui,platitor_tva,tip_firma) VALUES (1,%%s,%%s,true,%%s)' % s,
                            (nume, "RO9010105", "srl"))

        @contextlib.contextmanager
        def _fake(schema=None):
            with c.cursor() as cc:
                cc.execute('SET search_path TO "%s", public' % schema if schema else "SET search_path TO public")
            yield _ConnProxy(c)
        monkeypatch.setattr(_db, "get_conn", _fake)
        yield {"c": c, "uid": uid, "tid": tid, "ctx": {"uid": uid[0], "rol": "admin_firma", "accounting_firm_id": fid}}
    finally:
        c.rollback()
        _db.pool().putconn(c)


def _nota(c, schema, zi, linii, status="validata", autor=None, document="NC 1", sursa="manual"):
    with c.cursor() as cur:
        cur.execute(f"INSERT INTO {schema}.inregistrari (data,descriere,sursa,status,creat_de_id,document_ref) "
                    "VALUES (%s,'probă K1',%s,'ciorna',%s,%s) RETURNING id", (zi, sursa, autor, document))
        nid = cur.fetchone()[0]
        for d, cr, s in linii:
            cur.execute(f"INSERT INTO {schema}.inregistrari_linii (inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)",
                        (nid, d, cr, Decimal(s)))
        if status == "validata":
            cur.execute(f"UPDATE {schema}.inregistrari SET status='validata' WHERE id=%s", (nid,))
    return nid


def _status(c, schema, ids):
    with c.cursor() as cur:
        cur.execute(f"SELECT id, status FROM {schema}.inregistrari WHERE id = ANY(%s) ORDER BY id", (list(ids),))
        return dict(cur.fetchall())


def _sold(c, schema, cont, zi):
    from core import bilant_api as _ba
    with c.cursor(cursor_factory=RealDictCursor) as cur:
        d, cr = (_ba.sold_la(cur, schema, zi) or {}).get(cont, (Decimal("0"), Decimal("0")))
    return d - cr   # pozitiv = debitor


# ── AC528 · «Validează toate ciornele filtrate» ─────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac528_numaratoarea_inainte_de_confirmare_nu_scrie_nimic(firma):
    from core import uc_tenants
    c, (u1, u2), (t1, _t2) = firma["c"], firma["uid"], firma["tid"]
    zi = datetime.date(AN, LUNA, 10)
    proprii = [_nota(c, SCH, zi, [("6022", "401", "10")], status="ciorna", autor=u1) for _ in range(3)]
    alta = _nota(c, SCH, zi, [("6022", "401", "10")], status="ciorna", autor=u2)
    r = uc_tenants.jurnal_valideaza_ciorne(t1, {"nota_ids": proprii + [alta]}, firma["ctx"])
    assert r["numar"] == 3 and r["eligibile"] == sorted(proprii)
    assert [x["id"] for x in r["neatinse"]] == [alta] and "altui autor" in r["neatinse"][0]["motiv"]
    assert set(_status(c, SCH, proprii + [alta]).values()) == {"ciorna"}          # nimic validat fără confirmare


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac528_valideaza_exact_o_data_toate_ciornele_proprii_din_filtru_si_lasa_restul(firma):
    from core import uc_tenants
    c, (u1, u2), (t1, _t2) = firma["c"], firma["uid"], firma["tid"]
    zi = datetime.date(AN, LUNA, 10)
    proprii = [_nota(c, SCH, zi, [("6022", "401", "%d" % (i + 1))], status="ciorna", autor=u1) for i in range(63)]
    in_afara_filtrului = _nota(c, SCH, zi, [("6022", "401", "5")], status="ciorna", autor=u1)
    alta = _nota(c, SCH, zi, [("6022", "401", "7")], status="ciorna", autor=u2)
    alta_firma = _nota(c, SCH2, zi, [("6022", "401", "9")], status="ciorna", autor=u1)
    r0 = uc_tenants.jurnal_valideaza_ciorne(t1, {"nota_ids": proprii + [alta, alta_firma]}, firma["ctx"])
    assert r0["numar"] == 63
    r = uc_tenants.jurnal_valideaza_ciorne(t1, {"nota_ids": r0["eligibile"], "confirmat": True}, firma["ctx"])
    assert r["validate"] == 63 and r["refuzate"] == []
    assert set(_status(c, SCH, proprii).values()) == {"validata"}
    assert _status(c, SCH, [in_afara_filtrului, alta]) == {in_afara_filtrului: "ciorna", alta: "ciorna"}
    assert _status(c, SCH2, [alta_firma]) == {alta_firma: "ciorna"}
    # a doua cerere (dublu clic, a doua sesiune): nicio notă validată a doua oară
    r2 = uc_tenants.jurnal_valideaza_ciorne(t1, {"nota_ids": r0["eligibile"], "confirmat": True}, firma["ctx"])
    assert r2["validate"] == 0 and r2["refuzate"] == []


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac528_refuzul_unei_note_se_explica_pe_ea_iar_celelalte_se_valideaza(firma):
    from core import uc_tenants
    c, (u1, _u2), (t1, _t2) = firma["c"], firma["uid"], firma["tid"]
    zi = datetime.date(AN, LUNA, 10)
    buna = _nota(c, SCH, zi, [("6022", "401", "10")], status="ciorna", autor=u1)
    fara_doc = _nota(c, SCH, zi, [("6022", "401", "11")], status="ciorna", autor=u1, document=None)
    r = uc_tenants.jurnal_valideaza_ciorne(t1, {"nota_ids": [buna, fara_doc], "confirmat": True}, firma["ctx"])
    assert r["validate"] == 1 and [x["id"] for x in r["refuzate"]] == [fara_doc]
    assert "document" in r["refuzate"][0]["motiv"]
    assert _status(c, SCH, [buna, fara_doc]) == {buna: "validata", fara_doc: "ciorna"}


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac528_luna_inchisa_refuza_fiecare_nota_cu_motivul_perioadei(firma):
    from core import repo_contabilitate, uc_tenants
    c, (u1, _u2), (t1, _t2) = firma["c"], firma["uid"], firma["tid"]
    nid = _nota(c, SCH, datetime.date(AN, LUNA, 10), [("6022", "401", "10")], status="ciorna", autor=u1)
    with c.cursor() as cur:
        repo_contabilitate.blocheaza_perioada(cur, SCH, AN, LUNA, u1)
    r = uc_tenants.jurnal_valideaza_ciorne(t1, {"nota_ids": [nid], "confirmat": True}, firma["ctx"])
    assert r["validate"] == 0 and [x["id"] for x in r["refuzate"]] == [nid]
    assert _status(c, SCH, [nid]) == {nid: "ciorna"}


def test_ac528_ruta_cere_dreptul_de_validare():
    """Fără „Poate valida” ruta refuză (aceeași poartă ca validarea unei note)."""
    import main
    r = next(x for x in main.app.routes if getattr(x, "path", "") == "/tenants/{tenant_id}/jurnal/valideaza-ciorne")
    deps = [d.call for d in r.dependant.dependencies]
    jur = next(x for x in main.app.routes if getattr(x, "path", "") == "/tenants/{tenant_id}/jurnal/{nota_id}/valideaza")
    assert [getattr(d, "__qualname__", "") for d in deps] == [getattr(d.call, "__qualname__", "") for d in jur.dependant.dependencies]


# ── AC530 · «Închidere lunară 6xx/7xx pe 121» ───────────────────────────────────────────────────────────────────────────────────────────────
def _activeaza(c, schema, da=True):
    with c.cursor() as cur:
        cur.execute(f"UPDATE {schema}.firma_profil SET inchidere_lunara_121 = %s WHERE id = 1", (da,))


def _luna_cu_600_si_1000(c, schema, an=AN, luna=LUNA):
    _nota(c, schema, datetime.date(an, luna, 5), [("6022", "401", "600")])
    _nota(c, schema, datetime.date(an, luna, 6), [("4111", "707", "1000")])


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_optiunea_oprita_blocheaza_luna_ca_pana_acum(firma):
    from core import uc_tenants
    c, (t1, _t2) = firma["c"], firma["tid"]
    _luna_cu_600_si_1000(c, SCH)
    r = uc_tenants.perioada_blocheaza(t1, AN, LUNA, firma["ctx"], confirma_amortizare=True)
    assert "inchidere_121" not in r                                            # răspunsul blocării, ca înainte
    sf = datetime.date(AN, LUNA, 31)
    assert (_sold(c, SCH, "6022", sf), _sold(c, SCH, "707", sf), _sold(c, SCH, "121", sf)) == (Decimal("600"), Decimal("-1000"), Decimal("0"))


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_inchiderea_scrie_o_nota_echilibrata_si_redeschiderea_o_storneaza(firma):
    from core import uc_tenants
    c, (t1, _t2) = firma["c"], firma["tid"]
    _activeaza(c, SCH)
    _luna_cu_600_si_1000(c, SCH)
    sf = datetime.date(AN, LUNA, 31)
    r = uc_tenants.perioada_blocheaza(t1, AN, LUNA, firma["ctx"], confirma_amortizare=True)
    n = r["inchidere_121"]
    assert sorted((x["debit"], x["credit"], Decimal(x["suma"])) for x in n["linii"]) == [("121", "6022", Decimal("600")),
                                                                                          ("707", "121", Decimal("1000"))]
    assert (_sold(c, SCH, "6022", sf), _sold(c, SCH, "707", sf), _sold(c, SCH, "121", sf)) == (Decimal("0"), Decimal("0"), Decimal("-400"))
    with c.cursor() as cur:
        cur.execute(f"SELECT status, data, sursa FROM {SCH}.inregistrari WHERE id = %s", (n["nota_id"],))
        assert cur.fetchone() == ("validata", sf, "inchidere_luna")
        cur.execute(f"SELECT nota_inchidere_id FROM {SCH}.perioade_inchideri WHERE actiune = 'inchisa'")
        assert cur.fetchall() == [(n["nota_id"],)]
    d = uc_tenants.perioada_deblocheaza(t1, AN, LUNA, "corectură de probă", firma["ctx"])
    assert d["storno_121"]["nota_inchidere_id"] == n["nota_id"]
    assert (_sold(c, SCH, "6022", sf), _sold(c, SCH, "707", sf), _sold(c, SCH, "121", sf)) == (Decimal("600"), Decimal("-1000"), Decimal("0"))
    with c.cursor() as cur:
        cur.execute(f"SELECT nota_inchidere_id, nota_storno_id FROM {SCH}.perioade_inchideri WHERE actiune = 'redeschisa'")
        assert cur.fetchall() == [(n["nota_id"], d["storno_121"]["nota_storno_id"])]
    # corectura după redeschidere, apoi reînchiderea: valorile noi
    _nota(c, SCH, datetime.date(AN, LUNA, 20), [("6022", "401", "50")])
    r2 = uc_tenants.perioada_blocheaza(t1, AN, LUNA, firma["ctx"], confirma_amortizare=True)
    assert sorted((x["debit"], x["credit"], Decimal(x["suma"])) for x in r2["inchidere_121"]["linii"]) == [
        ("121", "6022", Decimal("650")), ("707", "121", Decimal("1000"))]
    assert _sold(c, SCH, "121", sf) == Decimal("-350")


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_pierderea_si_soldurile_inverse(firma):
    from core import inchidere_lunara as il
    c = firma["c"]
    _activeaza(c, SCH)
    _nota(c, SCH, datetime.date(AN, LUNA, 5), [("6022", "401", "1500")])
    _nota(c, SCH, datetime.date(AN, LUNA, 6), [("4111", "707", "1000")])
    _nota(c, SCH, datetime.date(AN, LUNA, 7), [("401", "609", "40")])       # 609: sold creditor
    _nota(c, SCH, datetime.date(AN, LUNA, 8), [("709", "4111", "30")])      # 709: sold debitor
    r = il.inchide(c, SCH, AN, LUNA)
    assert sorted((x["debit"], x["credit"], Decimal(x["suma"])) for x in r["linii"]) == [
        ("121", "6022", Decimal("1500")), ("121", "709", Decimal("30")), ("609", "121", Decimal("40")), ("707", "121", Decimal("1000"))]
    sf = datetime.date(AN, LUNA, 31)
    assert _sold(c, SCH, "121", sf) == Decimal("490")                         # pierdere: 1500 + 30 − 1000 − 40, pe debit
    assert all(_sold(c, SCH, x, sf) == 0 for x in ("6022", "609", "707", "709"))


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_repetarea_cererii_si_alta_firma_nu_scriu_a_doua_nota(firma):
    from core import inchidere_lunara as il
    c = firma["c"]
    _activeaza(c, SCH)
    _luna_cu_600_si_1000(c, SCH)
    _luna_cu_600_si_1000(c, SCH2)                                              # a doua firmă: opțiunea oprită
    assert il.inchide(c, SCH, AN, LUNA) is not None
    assert il.inchide(c, SCH, AN, LUNA) is None                                # clasele 6 / 7 deja la zero
    assert il.inchide(c, SCH2, AN, LUNA) is None
    sf = datetime.date(AN, LUNA, 31)
    assert _sold(c, SCH2, "6022", sf) == Decimal("600") and _sold(c, SCH2, "121", sf) == 0


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_decembrie_nu_se_dubleaza_cu_inchiderea_anului(firma):
    from core import inchidere_an as ia, inchidere_lunara as il
    c = firma["c"]
    _activeaza(c, SCH)
    _luna_cu_600_si_1000(c, SCH, AN - 1, 12)
    assert il.inchide(c, SCH, AN - 1, 12) is not None
    with c.cursor(cursor_factory=RealDictCursor) as cur:
        p = ia.propune(cur, SCH, AN - 1)
    assert all(not any(str(x).startswith(("6", "7")) for x in (l[0], l[1])) for n in p["note"] for l in n["linii"])
    assert _sold(c, SCH, "121", datetime.date(AN - 1, 12, 31)) == Decimal("-400")


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_partida_simpla_refuza_optiunea(firma):
    from core import firma_profil_api as fp
    c = firma["c"]
    with c.cursor() as cur:
        cur.execute(f"UPDATE {SCH}.firma_profil SET tip_firma = 'pfa' WHERE id = 1")
        cur.execute('SET search_path TO "%s", public' % SCH)
    r = fp.salveaza_date(c, {"inchidere_lunara_121": "true"}, tenant_id=firma["tid"][0], user_id=firma["uid"][0])
    assert not r.get("ok") and any(e["camp"] == "inchidere_lunara_121" for e in r.get("erori_campuri") or [{"camp": r.get("camp")}])


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_ac530_cumulul_anului_si_rezultatul_dividendelor_nu_numara_inchiderea(firma):
    """Cititorii cumulului (indicatorii clientului, cash-flow) și rezultatul interimar al dividendelor scot închiderea în 121 (C15)."""
    from core import documente_api as da, hotarare_dividende as hd, inchidere_lunara as il, kpi_client as kc
    c = firma["c"]
    _activeaza(c, SCH)
    with c.cursor() as cur:   # soldurile de preluare la 31.12 al anului dinainte: evidența anului e întreagă în aplicație
        cur.execute(f"INSERT INTO {SCH}.solduri_initiale (cont, sold_debitor, sold_creditor, data_referinta) VALUES ('1012', 0, 1000, %s)",
                    (datetime.date(AN - 1, 12, 31),))
    _luna_cu_600_si_1000(c, SCH)
    il.inchide(c, SCH, AN, LUNA)
    k = kc.kpi_din_balanta(da.balanta(c, SCH, AN, LUNA))
    assert (k["venituri"], k["cheltuieli"], k["profit"]) == (1000.0, 600.0, 400.0)
    with c.cursor(cursor_factory=RealDictCursor) as cur:
        assert hd._rulaje_an(cur, SCH, AN, datetime.date(AN, LUNA, 31)) == Decimal("400")
