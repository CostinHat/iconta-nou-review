"""C271. Migrarea vechii fișe păstrează țările necunoscute și cele deja confirmate."""
from pathlib import Path

from core import db, migrare_tara_partener, tenant_provisioning

def test_ac326_schema_noua_si_migrare_repetata():
    db.init_pool()
    schema = "test_f155_tara_partener"
    with db.get_conn() as conn:
        try:
            tenant_provisioning.creeaza_schema(conn, schema, (Path(__file__).resolve().parents[1]/"tenant_template.sql").read_text())
            with conn.cursor() as cur:
                cur.execute(f"SELECT tara FROM {schema}.clienti LIMIT 0")
                cur.execute(f"ALTER TABLE {schema}.clienti DROP COLUMN tara")
                cur.execute(f"INSERT INTO {schema}.clienti(nume) VALUES ('Martor vechi F155')")
                migrare_tara_partener.aplica(conn, schema)
                cur.execute(f"SELECT tara FROM {schema}.clienti WHERE nume='Martor vechi F155'")
                assert cur.fetchone() == (None,)
                cur.execute(f"UPDATE {schema}.clienti SET tara='DE' WHERE nume='Martor vechi F155'")
                migrare_tara_partener.aplica(conn, schema)
                cur.execute(f"SELECT tara FROM {schema}.clienti WHERE nume='Martor vechi F155'")
                assert cur.fetchone() == ("DE",)
        finally:
            conn.rollback()
