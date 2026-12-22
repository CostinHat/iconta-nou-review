"""Migrare nominală, aditivă, atomică, fără conversia datelor existente."""
from psycopg2 import sql
from core import db

STRUCTURI = {
    'audit_fise': 'tenant_id integer NOT NULL, exercitiu integer NOT NULL CHECK(exercitiu BETWEEN 1900 AND 2200), auditor text NOT NULL, nr_aspaas text NOT NULL, contract text NOT NULL, termen_raport date, depus_la date, PRIMARY KEY(tenant_id, exercitiu)',
    'audit_cereri': "tenant_id integer NOT NULL, exercitiu integer NOT NULL, id_cerere uuid NOT NULL, obiect text NOT NULL, termen date NOT NULL, stare text NOT NULL CHECK(stare IN ('de trimis','trimis','închis')), PRIMARY KEY(tenant_id, exercitiu, id_cerere)",
    'ong_repartizari': "tenant_id integer NOT NULL, linie_id integer NOT NULL, activitate text NOT NULL CHECK(activitate IN ('AFSP','economic','comun')), procent_afsp numeric(5,2) NOT NULL, temei text NOT NULL CHECK(btrim(temei) <> ''), PRIMARY KEY(tenant_id,linie_id), CHECK((activitate='AFSP' AND procent_afsp=100) OR (activitate='economic' AND procent_afsp=0) OR (activitate='comun' AND procent_afsp>0 AND procent_afsp<100))",
    'productie_legaturi': "tenant_id integer NOT NULL, operatie_tip text NOT NULL, operatie_id integer NOT NULL, sursa_tip text NOT NULL CHECK(sursa_tip IN ('consum','reteta','manopera','energie','nir','factura','obtinere')), sursa_id integer NOT NULL, cost numeric(16,2) NOT NULL, explicatie text NOT NULL, PRIMARY KEY(tenant_id,operatie_tip,operatie_id,sursa_tip,sursa_id)",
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
            if nume=='audit_cereri':
                asteptate.append("FOREIGN KEY (tenant_id, exercitiu) REFERENCES audit_fise(tenant_id, exercitiu)")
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
                if nume=='audit_cereri':
                    supliment+=", FOREIGN KEY(tenant_id,exercitiu) REFERENCES public.audit_fise(tenant_id,exercitiu)"
                c.execute(sql.SQL("CREATE TABLE public.{} ({})").format(sql.Identifier(nume),sql.SQL(coloane+supliment)))
        verifica(c)


if __name__ == "__main__":
    db.init_pool()
    with db.get_conn() as conexiune:
        aplica(conexiune)
