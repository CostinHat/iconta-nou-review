"""17.5-Z5. Apelantul decide commitul după verificările întregii tranzacții."""
from pathlib import Path
from psycopg2 import sql
from core import audit_schema, db

LOT = "17.5-Z5"
PUBLIC = """
CREATE TABLE IF NOT EXISTS public.consum_ai (
    apel text PRIMARY KEY,
    tenant_id integer REFERENCES public.tenants(id) ON DELETE CASCADE,
    document uuid,
    operatie text NOT NULL,
    moment timestamptz NOT NULL DEFAULT now(),
    model text NOT NULL,
    tokeni jsonb NOT NULL,
    tarife jsonb,
    tarif_din date,
    moneda text NOT NULL DEFAULT 'USD' CHECK (moneda = 'USD'),
    usd numeric CHECK (usd >= 0)
);
CREATE INDEX IF NOT EXISTS consum_ai_firma_moment ON public.consum_ai(tenant_id,moment)
"""
def structura_firma():
    text = (Path(__file__).resolve().parents[1] / "tenant_template.sql").read_text()
    import hashlib
    sectiune = text.split("-- 17.5-Z5: începutul structurii folosite și la actualizarea firmelor existente.\n", 1)[1].split("-- 17.5-Z5: sfârșitul structurii firmelor.", 1)[0]
    if hashlib.sha256(sectiune.encode()).hexdigest() != "55936a9e2ff443b14b86540068a69e802d274d0ef1f901b01574cd2a39303fe5":
        raise ValueError("Definiția SQL pentru migrarea Z5 diferă de cea aprobată.")
    return sectiune


TABELE = ("lichidare_etape",)
TRIGGERE = ("facturi.z5_fisa_din_factura", "solduri_parteneri.z5_fisa_din_sold")
FUNCTII = ("z5_fisa_partener",)


def verifica_public(cur):
    from core.migrare_17_5_z3 import semnatura
    cur.execute("SAVEPOINT z5_public")
    try:
        # Structura de referință, inclusiv valoarea implicită, PK, verificarea sumei și FK.
        cur.execute(PUBLIC.split(";")[0].replace("IF NOT EXISTS public.consum_ai", "pg_temp.z5_consum_etalon")
                    .replace(" REFERENCES public.tenants(id) ON DELETE CASCADE", "")
                    .replace("CREATE TABLE", "CREATE TEMP TABLE", 1))
        if semnatura(cur, "public.consum_ai") != semnatura(cur, "pg_temp.z5_consum_etalon"):
            raise ValueError("Structura jurnalului AI diferă de planul Z5.")
        cur.execute("SELECT convalidated,pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='public.consum_ai'::regclass AND contype='f'")
        fk = cur.fetchall()
        if len(fk) != 1 or not fk[0][0] or fk[0][1].replace("public.","") != "FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE":
            raise ValueError("Legătura consumului cu firma diferă de planul Z5.")
        cur.execute("SELECT indexdef FROM pg_indexes WHERE schemaname='public' AND indexname='consum_ai_firma_moment'")
        indice = cur.fetchone()
        if not indice or not indice[0].endswith("USING btree (tenant_id, moment)"):
            raise ValueError("Indexul consumului lunar diferă de planul Z5.")
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT z5_public")
        cur.execute("RELEASE SAVEPOINT z5_public")


def aplica(conn, scheme=None):
    with conn.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (LOT,))
        c.execute(PUBLIC)
        verifica_public(c)
        for schema in audit_schema._schemele_tenant(c) if scheme is None else scheme:
            s = sql.Identifier(schema)
            c.execute(structura_firma().replace("TENANT_PLACEHOLDER",s.as_string(conn)))


def revino(conn, scheme=None):
    with conn.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (LOT,))
        c.execute("LOCK TABLE public.consum_ai IN ACCESS EXCLUSIVE MODE")
        c.execute("SELECT EXISTS(SELECT 1 FROM public.consum_ai)")
        if c.fetchone()[0]:
            raise ValueError("Jurnalul de consum are date. Revenirea cere copia de dinaintea migrării.")
        for schema in audit_schema._schemele_tenant(c) if scheme is None else scheme:
            s = sql.Identifier(schema)
            c.execute(sql.SQL("LOCK TABLE {}.lichidare_etape IN ACCESS EXCLUSIVE MODE").format(s))
            c.execute(sql.SQL("SELECT EXISTS(SELECT 1 FROM {}.lichidare_etape)").format(s))
            if c.fetchone()[0]:
                raise ValueError(f"{schema}: etape de lichidare înregistrate; revino pe copia verificată.")
            for tabel, trig in (("facturi","z5_fisa_din_factura"),("solduri_parteneri","z5_fisa_din_sold")):
                c.execute(sql.SQL("DROP TRIGGER {} ON {}.{}").format(sql.Identifier(trig),s,sql.Identifier(tabel)))
            c.execute(sql.SQL("DROP FUNCTION {}.z5_fisa_partener(); DROP TABLE {}.lichidare_etape").format(s,s))
        c.execute("DROP TABLE public.consum_ai")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Aplică migrarea Z5 sau revine tranzacțional.")
    parser.add_argument("--revenire", action="store_true")
    argumente = parser.parse_args()
    db.init_pool()
    with db.get_conn() as conexiune:
        (revino if argumente.revenire else aplica)(conexiune)
        conexiune.commit()
