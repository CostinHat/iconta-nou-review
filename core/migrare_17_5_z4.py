"""Migrare nominală, aditivă, atomică, fără conversia datelor existente."""
from psycopg2 import sql
from core import db

STRUCTURI = {
    'rip_inchideri': "tenant_id integer NOT NULL, an integer NOT NULL, luna integer NOT NULL CHECK(luna BETWEEN 1 AND 12), nr_eveniment bigint GENERATED ALWAYS AS IDENTITY, stare text NOT NULL CHECK(stare IN ('inchisa','redeschisa')), utilizator_id integer NOT NULL, moment timestamptz NOT NULL DEFAULT now(), motiv text NOT NULL, PRIMARY KEY(tenant_id,an,luna,nr_eveniment)",
    'pfa_titulari': "tenant_id integer PRIMARY KEY, nume text NOT NULL, prenume text NOT NULL, cnp varchar(13) NOT NULL CHECK(cnp ~ '^[0-9]{13}$')",
    'cm_avize': "tenant_id integer NOT NULL, concediu_id integer NOT NULL, numar text NOT NULL CHECK(btrim(numar)<>''), data_aviz date NOT NULL, urgenta boolean NOT NULL, utilizator_id integer NOT NULL, moment timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,concediu_id)",
}

def semnatura(c, relatie):
    c.execute("""SELECT a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attidentity,
                 pg_get_expr(d.adbin,d.adrelid) FROM pg_attribute a LEFT JOIN pg_attrdef d
                 ON d.adrelid=a.attrelid AND d.adnum=a.attnum
                 WHERE a.attrelid=to_regclass(%s) AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum""",(relatie,))
    coloane=c.fetchall()
    c.execute("""SELECT contype,pg_get_constraintdef(oid),convalidated FROM pg_constraint
                 WHERE conrelid=to_regclass(%s) AND contype <> 'f' ORDER BY 1,2""",(relatie,))
    return coloane,c.fetchall()


def prezente(c):
    c.execute("SELECT n FROM unnest(%s::text[]) n WHERE to_regclass('public.' || n) IS NOT NULL", (list(STRUCTURI),))
    return {r[0] for r in c.fetchall()}


def verifica(c):
    c.execute("SELECT current_setting('search_path')")
    cale=c.fetchone()[0]
    c.execute("SET LOCAL search_path TO public, pg_temp")
    if prezente(c) != set(STRUCTURI):
        raise RuntimeError("Set incomplet de tabele")
    for nume, coloane in STRUCTURI.items():
        c.execute(sql.SQL("CREATE TEMP TABLE reper_nominal ({})").format(sql.SQL(coloane)))
        try:
            if semnatura(c,'public.'+nume) != semnatura(c,'pg_temp.reper_nominal'):
                raise RuntimeError("Structură discordantă: "+nume)
            c.execute("""SELECT pg_get_constraintdef(oid),convalidated FROM pg_constraint
                         WHERE conrelid=to_regclass(%s) AND contype='f' ORDER BY 1""",('public.'+nume,))
            asteptate=["FOREIGN KEY (tenant_id) REFERENCES tenants(id)"]
            obtinute=[(d.replace('public.',''), valid) for d,valid in c.fetchall()]
            if sorted(obtinute)!=sorted((v,True) for v in asteptate):
                raise RuntimeError("Legături discordante: "+nume)
        finally:
            c.execute("DROP TABLE pg_temp.reper_nominal")
    c.execute("SELECT set_config('search_path',%s,true)",(cale,))


def aplica(conn):
    with conn.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(__name__,))
        if not prezente(c):
            for nume, coloane in STRUCTURI.items():
                supliment=", FOREIGN KEY(tenant_id) REFERENCES public.tenants(id)"
                c.execute(sql.SQL("CREATE TABLE public.{} ({})").format(sql.Identifier(nume),sql.SQL(coloane+supliment)))
        verifica(c)


if __name__ == "__main__":
    db.init_pool()
    with db.get_conn() as conexiune:
        aplica(conexiune)
