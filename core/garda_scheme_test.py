"""Proveniența schemelor create de probe, pe o singură bază de test. Nicio măturare după prefix."""
from psycopg2 import sql


def inventar(cur):
    cur.execute("SELECT current_database()")
    if cur.fetchone()[0] != "iconta_test":
        raise RuntimeError("Inventarul C252 cere iconta_test.")
    cur.execute("SELECT n.oid, n.nspname, EXISTS (SELECT 1 FROM public.tenants t WHERE t.schema_name = n.nspname) "
                "FROM pg_namespace n WHERE n.nspname ~ '^tenant_[0-9]+$'")
    return {(oid, nume): alocata for oid, nume, alocata in cur.fetchall()}


def incheie(cur, initial, create):
    cur.execute("LOCK TABLE public.tenants IN SHARE ROW EXCLUSIVE MODE")
    acum = inventar(cur)
    noi = {k for k in acum if not acum[k] and (k not in initial or initial[k])}
    pastrate = noi - {k for k in create if k not in initial}
    for _, nume in sorted(noi - pastrate):
        cur.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(nume)))
    return sorted(pastrate)
