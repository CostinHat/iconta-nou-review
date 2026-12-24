"""[17.5-Z19] Adaptorul nominal al migrării: starea dinainte, starea de după și refuzurile, pe o firmă creată din șablon, într-o tranzacție
anulată la sfârșit."""
import hashlib
from pathlib import Path
from uuid import uuid4

import pytest

from core import audit_schema, db
from core import migrare_17_5_z19 as z19
from core import migrari_registru as mr

RAD = Path(__file__).resolve().parents[1]
FISIER = "core/migrare_17_5_z19.py"
DIGEST = hashlib.sha256((RAD / FISIER).read_bytes()).hexdigest()
E = "e" * 40


@pytest.fixture
def firma(monkeypatch):
    from core.tenant_provisioning import parametrizeaza_template
    sablon = (RAD / "tenant_template.sql").read_text(encoding="utf-8")
    schema = "tenant_9%09d" % (uuid4().int % 10**9)
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(parametrizeaza_template(sablon, schema))
                cur.execute("SET LOCAL search_path TO public")
                cur.execute("CREATE TABLE IF NOT EXISTS public.migrari_rulate (fisier text, amprenta text, fel text, commit text)")
            z19.revino(conn, [schema])
            monkeypatch.setattr(audit_schema, "_schemele_tenant", lambda cur: [schema])
            monkeypatch.setattr(mr, "_git", lambda *a: sablon)
            yield conn, schema
        finally:
            conn.rollback()


def _stare(conn, monkeypatch, lipsa, randuri=(), lot="17.5-Z19"):
    plan = mr._reguli().Plan(lot=lot, c="c" * 40, e=E, fisier=FISIER, digest=DIGEST, tabel="avansuri_numerar", coloana="casa_id")
    monkeypatch.setattr(mr, "nerulate", lambda cur, m: list(lipsa))
    monkeypatch.setattr(mr, "migrari_la_commit", lambda sha: {})

    class Fara:   # `evalueaza` anulează la sfârșit; firma testului trebuie să rămână pentru pasul următor
        def __getattr__(self, n):
            return getattr(conn, n)

        def rollback(self):
            pass
    ev = mr.evalueaza(E, Fara(), plan)
    ev["randuri"] = list(randuri)
    return mr.decizie_plan(ev, plan)


RAND = [(FISIER, DIGEST, "rulata", E)]


def test_asteapta_apoi_pregatit(firma, monkeypatch):
    conn, schema = firma
    assert _stare(conn, monkeypatch, [(FISIER, DIGEST)]) == ("asteapta_migrare", "")
    z19.aplica(conn, [schema])
    assert _stare(conn, monkeypatch, [], RAND) == ("pregatit", "")
    assert _stare(conn, monkeypatch, [], [])[0] == "refuz"


def test_refuzuri_inainte_de_migrare(firma, monkeypatch):
    conn, schema = firma
    assert _stare(conn, monkeypatch, [(FISIER, DIGEST), ("core/migrare_alta.py", "a" * 64)])[0] == "refuz"
    assert _stare(conn, monkeypatch, [(FISIER, DIGEST)], lot="17.5-Z18")[0] == "refuz"
    with conn.cursor() as cur:
        cur.execute("CREATE TABLE %s.avansuri_numerar (x int)" % schema)
    stare, motiv = _stare(conn, monkeypatch, [(FISIER, DIGEST)])
    assert stare == "refuz" and "parțială" in motiv


def test_contorul_nelamurit_opreste_inaintea_scrierii(firma, monkeypatch):
    conn, schema = firma
    monkeypatch.setattr(z19, "verifica", lambda c, s: [(schema, 4, 7, 5)])
    stare, motiv = _stare(conn, monkeypatch, [(FISIER, DIGEST)])
    assert stare == "refuz" and "liniei 4" in motiv


@pytest.mark.parametrize("strica", [
    "ALTER TABLE {s}.ajustari_fiscale DROP CONSTRAINT ajustari_fiscale_suma_check",
    "DROP TRIGGER retineri_contract_la_validare ON {s}.inregistrari",
    "ALTER TABLE {s}.contracte_speciale_persoane DROP COLUMN pensionar",
    "ALTER TABLE {s}.inregistrari ALTER COLUMN baza_cam_stat TYPE integer"])
def test_structura_incompleta_dupa_migrare_refuzata(firma, monkeypatch, strica):
    conn, schema = firma
    z19.aplica(conn, [schema])
    with conn.cursor() as cur:
        cur.execute(strica.format(s=schema))
    assert _stare(conn, monkeypatch, [], RAND)[0] == "refuz"
