# -*- coding: utf-8 -*-
"""core/migrare_17_5_z28.py — [17.5-Z28] migrarea lotului, numai în `public`, idempotentă:
  * AC1031 (P18): codul de plată al cabinetului ajunge la 10 cifre de identificator și una de control (`^IC[0-9]{6,11}$`);
  * AC1057 (P8): `accounting_firms.dpa_cerut` (NULL / «existent» / «nou») și `dpa_acceptari` — acordul de prelucrare acceptat în aplicație,
    cu versiunea, persoana, data serverului, amprenta textului și PDF-ul; cabinetele existente la migrare primesc «existent», o singură
    dată (la adăugarea coloanei), fără nicio acceptare scrisă în locul lor (fără acceptare retroactivă);
  * AC1049 (P19): jurnalul acțiunilor rămâne numai-adăugare, cu o singură excepție: rândurile mai vechi de 12 luni se șterg, numai cu
    marcajul tranzacției `iconta.jurnal_expirare = 'da'`, pus numai de funcția `public.jurnal_actiuni_expira(12)` (jobul
    `core/jurnal_actiuni_expirare.py`), ca promisiunea din Termeni §8; dreptul de ștergere există numai în tranzacția funcției.
Se aplică prin `python -m core.migrari_registru ruleaza [--productie] core/migrare_17_5_z28.py`."""

DDL_COD_PLATA = r"""
ALTER TABLE public.abonament_cabinet DROP CONSTRAINT IF EXISTS abonament_cabinet_cod_plata_check;
ALTER TABLE public.abonament_cabinet ADD CONSTRAINT abonament_cabinet_cod_plata_check CHECK (cod_plata ~ '^IC[0-9]{6,11}$');
"""

DDL_DPA = r"""
CREATE TABLE IF NOT EXISTS public.dpa_acceptari (
    id bigserial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    user_id integer REFERENCES public.users(id) ON DELETE SET NULL,
    persoana text NOT NULL CHECK (btrim(persoana) <> ''),
    email text NOT NULL,
    functie text NOT NULL CHECK (btrim(functie) <> ''),
    versiune text NOT NULL,
    model_sha256 text NOT NULL CHECK (model_sha256 ~ '^[0-9a-f]{64}$'),
    pdf bytea NOT NULL,
    pdf_sha256 text NOT NULL CHECK (pdf_sha256 ~ '^[0-9a-f]{64}$'),
    acceptat_la timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT dpa_acceptari_una_pe_versiune UNIQUE (cabinet_id, versiune)
);

CREATE OR REPLACE FUNCTION public.dpa_acceptari_neschimbate() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
    -- singura schimbare admisă: legătura cu contul se rupe când contul se șterge (ON DELETE SET NULL); dovada rămâne neschimbată
    IF NEW.user_id IS NULL AND (NEW.id, NEW.cabinet_id, NEW.persoana, NEW.email, NEW.functie, NEW.versiune, NEW.model_sha256, NEW.pdf_sha256,
            NEW.acceptat_la) IS NOT DISTINCT FROM (OLD.id, OLD.cabinet_id, OLD.persoana, OLD.email, OLD.functie, OLD.versiune, OLD.model_sha256,
            OLD.pdf_sha256, OLD.acceptat_la) AND NEW.pdf = OLD.pdf THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'acceptarea acordului de prelucrare nu se modifică' USING ERRCODE = 'insufficient_privilege';
END
$f$;
DROP TRIGGER IF EXISTS dpa_acceptari_neschimbate ON public.dpa_acceptari;
CREATE TRIGGER dpa_acceptari_neschimbate BEFORE UPDATE ON public.dpa_acceptari
    FOR EACH ROW EXECUTE FUNCTION public.dpa_acceptari_neschimbate();
"""

DDL_JURNAL = r"""
CREATE OR REPLACE FUNCTION public.jurnal_actiuni_numai_adaugare() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
    -- [17.5-Z28, AC1049] expirarea la 12 luni (Termeni §8): numai rândurile mai vechi de 12 luni, numai din jobul de expirare
    IF TG_OP = 'DELETE' AND coalesce(current_setting('iconta.jurnal_expirare', true), '') = 'da'
            AND OLD.moment < now() - interval '12 months' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'jurnalul acțiunilor permite numai adăugare' USING ERRCODE = 'insufficient_privilege';
END
$f$;

-- expirarea: dreptul de ștergere există numai în tranzacția funcției (dat, folosit, retras); în repaus rolul aplicației rămâne numai-adăugare (17.5-L2)
CREATE OR REPLACE FUNCTION public.jurnal_actiuni_expira(luni integer) RETURNS bigint LANGUAGE plpgsql AS $f$
DECLARE n bigint;
BEGIN
    IF luni IS NULL OR luni < 12 THEN
        RAISE EXCEPTION 'jurnalul acțiunilor se păstrează 12 luni' USING ERRCODE = 'insufficient_privilege';
    END IF;
    PERFORM set_config('iconta.jurnal_expirare', 'da', true);
    EXECUTE format('GRANT DELETE ON public.jurnal_actiuni TO %I', current_user);
    DELETE FROM public.jurnal_actiuni WHERE moment < now() - make_interval(months => luni);
    GET DIAGNOSTICS n = ROW_COUNT;
    EXECUTE format('REVOKE DELETE ON public.jurnal_actiuni FROM %I', current_user);
    PERFORM set_config('iconta.jurnal_expirare', '', true);
    RETURN n;
END
$f$;
"""

TABELE = ("dpa_acceptari",)


def _prima(r):
    """Prima coloană a rândului, pe orice fel de cursor (tuplu sau dicționar)."""
    if r is None:
        return None
    return next(iter(r.values())) if isinstance(r, dict) else r[0]


def aplica_cod_plata(conn):
    with conn.cursor() as c:
        if not verifica_cod_plata(conn):
            c.execute(DDL_COD_PLATA)


def verifica_cod_plata(conn):
    with conn.cursor() as c:
        c.execute("""SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'public.abonament_cabinet'::regclass
                     AND conname = 'abonament_cabinet_cod_plata_check' AND convalidated""")
        r = _prima(c.fetchone())
        return bool(r and "^IC[0-9]{6,11}$" in r)


def aplica(conn):
    aplica_cod_plata(conn)
    with conn.cursor() as c:
        c.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'accounting_firms' "
                  "AND column_name = 'dpa_cerut'")
        if c.fetchone() is None:
            c.execute("ALTER TABLE public.accounting_firms ADD COLUMN dpa_cerut text CHECK (dpa_cerut IN ('existent', 'nou'))")
            c.execute("UPDATE public.accounting_firms SET dpa_cerut = 'existent'")
        c.execute(DDL_DPA)
        c.execute(DDL_JURNAL)


def lipsuri(cur):
    """Ce lipsește din migrare: [] = migrarea e întreagă."""
    erori = []
    cur.execute("""SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'public.abonament_cabinet'::regclass
                   AND conname = 'abonament_cabinet_cod_plata_check' AND convalidated""")
    r = _prima(cur.fetchone())
    if not (r and "^IC[0-9]{6,11}$" in r):
        erori.append("public.abonament_cabinet abonament_cabinet_cod_plata_check vechi")
    cur.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'accounting_firms' "
                "AND column_name = 'dpa_cerut'")
    if cur.fetchone() is None:
        erori.append("public.accounting_firms.dpa_cerut lipsește")
    for nume in TABELE:
        cur.execute("SELECT to_regclass(%s)", ("public." + nume,))
        if _prima(cur.fetchone()) is None:
            erori.append("public.%s lipsește" % nume)
    cur.execute("SELECT 1 FROM pg_proc WHERE proname = 'jurnal_actiuni_numai_adaugare' AND prosrc LIKE '%iconta.jurnal_expirare%'")
    trigger = cur.fetchone() is not None
    cur.execute("SELECT 1 FROM pg_proc WHERE proname = 'jurnal_actiuni_expira'")
    if not (trigger and cur.fetchone() is not None):
        erori.append("public.jurnal_actiuni fără expirarea la 12 luni")
    return erori


def toate_lipsurile():
    """Ce spune `lipsuri` pe o bază fără nimic din migrare: starea inițială pe care o cere publicarea în doi timpi."""
    return (["public.abonament_cabinet abonament_cabinet_cod_plata_check vechi", "public.accounting_firms.dpa_cerut lipsește"]
            + ["public.%s lipsește" % n for n in TABELE] + ["public.jurnal_actiuni fără expirarea la 12 luni"])


def verifica(conn):
    with conn.cursor() as cur:
        return not lipsuri(cur)


def _main():
    from core import db
    db.init_pool()
    with db.get_conn() as conn:
        aplica(conn)
        conn.commit()
        print("migrare_17_5_z28: %s" % ("aplicată" if verifica(conn) else "INCOMPLETĂ"))


if __name__ == "__main__":
    _main()
