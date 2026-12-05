"""Revocări individuale până la expirarea tokenului semnat."""
from core import db


def aplica(conn):
    with conn.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS public.sesiuni_revocate "
                    "(amprenta text PRIMARY KEY, expira_la timestamptz NOT NULL)")
        cur.execute("CREATE INDEX IF NOT EXISTS ix_sesiuni_revocate_expira ON public.sesiuni_revocate (expira_la)")


if __name__ == "__main__":
    db.init_pool()
    with db.get_conn() as conn:
        aplica(conn)
