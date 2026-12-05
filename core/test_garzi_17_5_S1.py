"""Contracte S1 pe baza izolată a porții."""
from datetime import date
from decimal import Decimal
import hashlib

import pytest


def test_iesire_individuala_si_expirare():
    from fastapi.testclient import TestClient
    from core import auth_api, db
    from main import app

    db.init_pool()
    client = TestClient(app)
    user = {"id": 71507, "rol": "admin_firma", "accounting_firm_id": 48765}
    prima, alta = (auth_api.emite_token(user) for _ in range(2))
    assert prima != alta
    def antet(s):
        return {"Authorization": "Bearer " + s}
    expirata = hashlib.sha256(("expirat-" + prima).encode()).hexdigest()
    digeste = [expirata, auth_api.amprenta_token(prima)]
    try:
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO public.sesiuni_revocate VALUES (%s, now() - interval '1 minute')", (expirata,))
        for cale in ("/eu/inceput", "/tenants"):
            assert client.get(cale, headers=antet(prima)).status_code == 200
        assert client.post("/auth/iesire", headers=antet(prima)).status_code == 200
        for cale in ("/eu/inceput", "/tenants"):
            assert client.get(cale, headers=antet(prima)).status_code == 401
            assert client.get(cale, headers=antet(alta)).status_code == 200
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT amprenta FROM public.sesiuni_revocate WHERE amprenta=ANY(%s) AND expira_la>now()", (digeste,))
            assert cur.fetchall() == [(digeste[1],)]
            cur.execute("SELECT count(*) FROM public.sesiuni_revocate WHERE amprenta=%s", (expirata,))
            assert cur.fetchone() == (0,)
    finally:
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.sesiuni_revocate WHERE amprenta=ANY(%s)", (digeste,))


def test_absenta_registrului_avertizeaza(monkeypatch, caplog):
    from core import auth_api, db
    from main import app
    from fastapi.testclient import TestClient
    # Numai răspunsul catalogului este simulat. Rutele și autorizarea sunt cele ale aplicației.
    class CatalogAbsent:
        def execute(self, q):
            assert q == "SELECT to_regclass('public.sesiuni_revocate')"
        def fetchone(self):
            return (None,)
    db.init_pool()
    token = auth_api.emite_token({"id": 71507, "rol": "admin_firma", "accounting_firm_id": 48765})
    original = auth_api._revocare_activa
    monkeypatch.setattr(auth_api, "_revocare_activa", lambda cur, digest: original(CatalogAbsent(), digest))
    r = TestClient(app).get("/tenants", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 200
    assert "public.sesiuni_revocate lipsește" in caplog.text and token not in caplog.text


def test_plafon_zi_bon():
    from core import db, facturi_api
    db.init_pool()
    zi = date(2026, 10, 22)
    with db.get_conn("tenant_9049") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_schema()")
            assert cur.fetchone() == ("iconta_test", "tenant_9049")
        # Z 352,00; factura F1A13 110,00. Aceeași cale de verificare ca înainte de INSERT.
        verifica = facturi_api._verifica_plafon_bon
        verifica(conn, zi, Decimal("242.00"))
        for suma in ("242.01", "1210.00"):
            with pytest.raises(ValueError, match="depășește încasarea Z") as err:
                verifica(conn, zi, Decimal(suma))
            assert "352,00" in str(err.value) and "110,00" in str(err.value)
        verifica(conn, zi, Decimal("-1210.00"))
        verifica(conn, date(2000, 1, 1), Decimal("1210.00"))
        conn.rollback()


def test_schema_publica_si_plan():
    from types import SimpleNamespace
    from core import db, migrari_registru as reg
    db.init_pool()
    plan = SimpleNamespace(fisier="core/migrare_sesiuni_revocate.py", tabel="sesiuni_revocate", coloana="amprenta", digest="a"*64, e="1"*40)
    with db.get_conn() as conn, conn.cursor() as cur:
        assert reg._schema_revocari(cur) == []
    ev = dict(lipsa=[(plan.fisier,plan.digest)], drift={}, schema=["public.sesiuni_revocate lipsește"], randuri=[])
    assert reg.decizie_plan(ev,plan)[0] == "asteapta_migrare"
    assert reg.decizie_plan(dict(ev,schema=["cheie incorectă"]),plan)[0] == "refuz"
    assert reg.decizie_plan(dict(ev,lipsa=[],schema=[],randuri=[(plan.fisier,plan.digest,"rulata",plan.e)]),plan)[0] == "pregatit"
