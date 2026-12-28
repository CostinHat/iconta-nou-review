# -*- coding: utf-8 -*-
"""core/migrare_facturare_cabinete.py — [17.5-Z25, AC1031, AC1048] tabelele facturării cabinetelor. Numai în `public`; idempotentă, fără date.
Se aplică prin `python -m core.migrari_registru ruleaza [--productie] core/migrare_facturare_cabinete.py`."""

DDL = """
CREATE TABLE IF NOT EXISTS public.abonament_cabinet (
    cabinet_id integer PRIMARY KEY REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    cod_plata text NOT NULL UNIQUE CHECK (cod_plata ~ '^IC[0-9]{6,9}$'),
    denumire text, cui text, adresa text, oras text, judet text,
    email_facturi text, date_confirmate_la timestamptz, date_confirmate_de integer,
    trepte_proprii jsonb, trepte_de_la date,
    modificat_de integer, modificat_la timestamptz NOT NULL DEFAULT now(),
    CHECK ((trepte_proprii IS NULL) = (trepte_de_la IS NULL)),
    CHECK (trepte_de_la IS NULL OR extract(day FROM trepte_de_la) = 1)
);
CREATE TABLE IF NOT EXISTS public.gratuitati_cabinet (
    id serial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    de_la date NOT NULL, pana_la date,
    documente_gratuite boolean NOT NULL,
    motiv text NOT NULL CHECK (btrim(motiv) <> ''),
    acordat_de integer NOT NULL, acordat_la timestamptz NOT NULL DEFAULT now(),
    retras_de integer, retras_la timestamptz,
    anuntat_30 timestamptz, anuntat_7 timestamptz,
    CHECK (pana_la IS NULL OR pana_la >= de_la),
    CHECK ((retras_de IS NULL) = (retras_la IS NULL))
);
CREATE INDEX IF NOT EXISTS gratuitati_cabinet_activ ON public.gratuitati_cabinet (cabinet_id) WHERE retras_la IS NULL;
CREATE TABLE IF NOT EXISTS public.facturi_cabinet (
    id serial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE RESTRICT,
    fel text NOT NULL CHECK (fel IN ('lunara', 'anuala', 'restituire')),
    luna date NOT NULL CHECK (extract(day FROM luna) = 1),
    firme integer NOT NULL CHECK (firme >= 0),
    randuri jsonb NOT NULL,
    total numeric(12,2) NOT NULL,
    stare text NOT NULL CHECK (stare IN ('pregatita', 'de_completat', 'emisa', 'anulata')),
    motiv text,
    tenant_id integer, factura_id integer, serie text, numar text,
    scadenta date, scadenta_initiala date,
    incasat numeric(12,2) NOT NULL DEFAULT 0 CHECK (incasat >= 0),
    creata_la timestamptz NOT NULL DEFAULT now(),
    emisa_de integer, emisa_la timestamptz,
    mesaj_scadenta timestamptz, mesaj_15 timestamptz, mesaj_30 timestamptz,
    CHECK ((stare = 'emisa') = (factura_id IS NOT NULL)),
    CHECK (stare <> 'emisa' OR (scadenta IS NOT NULL AND emisa_la IS NOT NULL)),
    CHECK (fel = 'restituire' OR total > 0)
);
CREATE UNIQUE INDEX IF NOT EXISTS facturi_cabinet_una_pe_luna ON public.facturi_cabinet (cabinet_id, luna, fel) WHERE stare <> 'anulata';
CREATE TABLE IF NOT EXISTS public.plati_cabinet (
    id serial PRIMARY KEY,
    tenant_id integer NOT NULL, extras_linie_id integer NOT NULL,
    data date NOT NULL, suma numeric(12,2) NOT NULL CHECK (suma > 0),
    platitor text, detalii text,
    cabinet_id integer REFERENCES public.accounting_firms(id) ON DELETE RESTRICT,
    stare text NOT NULL CHECK (stare IN ('de_lamurit', 'repartizata', 'respinsa')),
    motiv text, lamurit_de integer, lamurit_la timestamptz,
    creata_la timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, extras_linie_id),
    CHECK (stare <> 'repartizata' OR cabinet_id IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS public.plati_cabinet_facturi (
    plata_id integer NOT NULL REFERENCES public.plati_cabinet(id) ON DELETE CASCADE,
    factura_cabinet_id integer NOT NULL REFERENCES public.facturi_cabinet(id) ON DELETE RESTRICT,
    suma numeric(12,2) NOT NULL CHECK (suma > 0),
    PRIMARY KEY (plata_id, factura_cabinet_id)
);
CREATE TABLE IF NOT EXISTS public.note_cabinet (
    id serial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    text text NOT NULL CHECK (btrim(text) <> ''),
    scrisa_de integer NOT NULL, scrisa_la timestamptz NOT NULL DEFAULT now()
);
"""
TABELE = ("abonament_cabinet", "gratuitati_cabinet", "facturi_cabinet", "plati_cabinet", "plati_cabinet_facturi", "note_cabinet", "acces_suport")


def aplica(conn):
    from core import acces_suport
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(acces_suport.DDL)


def verifica(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM unnest(%s::text[]) t WHERE to_regclass('public.' || t) IS NOT NULL", (list(TABELE),))
        return cur.fetchone()[0] == len(TABELE)


def _main():
    from core import db
    db.init_pool()
    with db.get_conn() as conn:
        aplica(conn)
        conn.commit()
        print("migrare_facturare_cabinete: %s" % ("aplicată" if verifica(conn) else "INCOMPLETĂ"))


if __name__ == "__main__":
    _main()
