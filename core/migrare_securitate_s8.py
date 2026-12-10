"""17.5-S8. O singură migrare publică, fără rescrierea conturilor existente."""
from core import db

DDL = """
CREATE TABLE IF NOT EXISTS public.factor_cabinet (
    user_id bigint PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    secret_sigilat text,
    generatie text NOT NULL,
    ultim_pas bigint NOT NULL,
    rezerve text[] NOT NULL
);
CREATE TABLE IF NOT EXISTS public.livrari_tranzactionale (
    id bigserial PRIMARY KEY,
    furnizor text NOT NULL,
    referinta text,
    cerere text UNIQUE,
    stare text NOT NULL,
    continut bytea,
    creat_la timestamptz NOT NULL DEFAULT now(),
    control_la timestamptz NOT NULL DEFAULT now(),
    UNIQUE(furnizor, referinta)
);
CREATE INDEX IF NOT EXISTS ix_livrari_control ON public.livrari_tranzactionale (control_la);
"""

def aplica(conn):
    with conn.cursor() as cur:
        cur.execute(DDL)


if __name__ == "__main__":
    db.init_pool()
    with db.get_conn() as conn:
        aplica(conn)
