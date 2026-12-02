"""AC326. Coloana opțională pentru țara declarată în fișa clientului."""
from core import db

TABEL = "clienti"
COLOANA = "tara"

def aplica(conn, schema):
    if not db.schema_valida(schema):
        raise ValueError(f"Schemă invalidă: {schema!r}")
    with conn.cursor() as cur:
        cur.execute(f'ALTER TABLE "{schema}".clienti ADD COLUMN IF NOT EXISTS tara text')
        cur.execute("SELECT data_type, is_nullable, column_default FROM information_schema.columns "
                    "WHERE table_schema=%s AND table_name=%s AND column_name=%s", (schema,TABEL,COLOANA))
        if cur.fetchone() != ("text","YES",None):
            raise ValueError(f"Coloana {schema}.clienti.tara are altă definiție")

def main():
    db.init_pool()
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name ~ '^tenant_[0-9]+$' ORDER BY schema_name")
        scheme = [r[0] for r in cur.fetchall()]
        for schema in scheme:
            aplica(conn, schema)
    print(f"Fișa clientului: coloana tara verificată în {len(scheme)} scheme.")

if __name__ == "__main__":
    main()
