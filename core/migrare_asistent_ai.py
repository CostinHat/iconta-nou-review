# -*- coding: utf-8 -*-
"""core/migrare_asistent_ai.py — [17.5-Z6, AC927, AC928] asistentul AI al cabinetului: identitatea, drepturile fixe, acordul de prelucrare, sursele
economice, lucrările, unitățile, rezervările, plafonul, comutatorul comercial și orele nivelurilor. Numai în `public`; idempotentă, fără date.
Se aplică prin `python -m core.migrari_registru ruleaza [--productie] core/migrare_asistent_ai.py`."""

DDL = r"""
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS este_ai boolean NOT NULL DEFAULT false;
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_ai_drepturi;
ALTER TABLE public.users ADD CONSTRAINT users_ai_drepturi CHECK (NOT este_ai OR (rol = 'angajat' AND accounting_firm_id IS NOT NULL
    AND poate_pregati IS TRUE AND poate_valida IS FALSE AND poate_depune IS FALSE));
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_ai_fara_acces;
ALTER TABLE public.users ADD CONSTRAINT users_ai_fara_acces CHECK (NOT este_ai OR (password_hash = '!' AND email LIKE 'ai-%@asistent-ai.invalid'
    AND telefon IS NULL AND telefon_confirmat_la IS NULL AND acord_whatsapp_la IS NULL AND canal_notificari = 'email'
    AND notificari_tipuri = '[]'::jsonb));
CREATE UNIQUE INDEX IF NOT EXISTS users_ai_activ_unic ON public.users (accounting_firm_id) WHERE este_ai AND activ;

CREATE OR REPLACE FUNCTION public.users_ai_identitate() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
    IF NEW.este_ai IS DISTINCT FROM OLD.este_ai THEN
        RAISE EXCEPTION 'ASISTENT_AI: un cont de om nu devine asistent AI și nici invers.';
    END IF;
    IF OLD.este_ai AND (NEW.accounting_firm_id IS DISTINCT FROM OLD.accounting_firm_id OR NEW.email IS DISTINCT FROM OLD.email
            OR NEW.password_hash IS DISTINCT FROM OLD.password_hash OR NEW.rol IS DISTINCT FROM OLD.rol
            OR NEW.poate_pregati IS DISTINCT FROM OLD.poate_pregati OR NEW.poate_valida IS DISTINCT FROM OLD.poate_valida
            OR NEW.poate_depune IS DISTINCT FROM OLD.poate_depune OR NEW.sesiuni_valide_de IS DISTINCT FROM OLD.sesiuni_valide_de
            OR ((NEW.nume IS DISTINCT FROM OLD.nume OR NEW.prenume IS DISTINCT FROM OLD.prenume OR NEW.activ IS DISTINCT FROM OLD.activ)
                AND coalesce(current_setting('iconta.asistent_ai', true), '') <> 'da')) THEN
        RAISE EXCEPTION 'ASISTENT_AI: identitatea, cabinetul, drepturile și starea asistentului AI se schimbă numai din secțiunea «Asistent AI».';
    END IF;
    RETURN NEW;
END $f$;
DROP TRIGGER IF EXISTS users_ai_identitate ON public.users;
CREATE TRIGGER users_ai_identitate BEFORE UPDATE ON public.users FOR EACH ROW EXECUTE FUNCTION public.users_ai_identitate();

ALTER TABLE public.consum_ai ADD COLUMN IF NOT EXISTS proba boolean NOT NULL DEFAULT false;
ALTER TABLE public.consum_ai ADD COLUMN IF NOT EXISTS lucrare_id bigint;
ALTER TABLE public.consum_ai ADD COLUMN IF NOT EXISTS cale text;
ALTER TABLE public.consum_ai ADD COLUMN IF NOT EXISTS raspuns_sha256 text;

CREATE TABLE IF NOT EXISTS public.ai_actori (
    user_id integer PRIMARY KEY REFERENCES public.users(id) ON DELETE RESTRICT,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    generatie integer NOT NULL DEFAULT 1 CHECK (generatie > 0),
    oprit_explicit boolean NOT NULL DEFAULT false,
    creat_de integer NOT NULL, creat_la timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.ai_actori_istoric (
    id bigserial PRIMARY KEY,
    user_id integer NOT NULL REFERENCES public.ai_actori(user_id) ON DELETE CASCADE,
    actiune text NOT NULL CHECK (actiune IN ('creat', 'alocat', 'dezalocat', 'oprit', 'reactivat', 'oprit_fara_firme')),
    tenant_id integer, facut_de integer NOT NULL, facut_la timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.ai_acorduri (
    id serial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    tenant_id integer NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    furnizor text NOT NULL CHECK (btrim(furnizor) <> ''), versiune text NOT NULL CHECK (btrim(versiune) <> ''),
    text_acord text NOT NULL CHECK (btrim(text_acord) <> ''), text_sha256 text NOT NULL CHECK (text_sha256 ~ '^[0-9a-f]{64}$'),
    acceptat_de integer NOT NULL, acceptat_la timestamptz NOT NULL DEFAULT now(),
    retras_de integer, retras_la timestamptz,
    CHECK ((retras_de IS NULL) = (retras_la IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS ai_acorduri_unul_valabil ON public.ai_acorduri (cabinet_id, tenant_id, furnizor, versiune) WHERE retras_la IS NULL;
CREATE TABLE IF NOT EXISTS public.ai_surse (
    id bigserial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    tenant_id integer NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    tip text NOT NULL CHECK (tip IN ('bon', 'chitanta', 'extras_linie', 'factura_primita')),
    cheie text NOT NULL CHECK (btrim(cheie) <> ''),
    incerta boolean NOT NULL DEFAULT false,
    creat_la timestamptz NOT NULL DEFAULT now(),
    UNIQUE (cabinet_id, tenant_id, tip, cheie)
);
CREATE TABLE IF NOT EXISTS public.ai_aliasuri (
    tenant_id integer NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    fel text NOT NULL CHECK (fel IN ('bon', 'efactura', 'factura', 'extras_linie', 'foto')),
    alias text NOT NULL,
    sursa_id bigint NOT NULL REFERENCES public.ai_surse(id) ON DELETE CASCADE,
    legat_la timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, fel, alias)
);
CREATE TABLE IF NOT EXISTS public.ai_lucrari (
    id bigserial PRIMARY KEY,
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    tenant_id integer NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    sursa_id bigint NOT NULL REFERENCES public.ai_surse(id) ON DELETE CASCADE,
    actor_id integer NOT NULL REFERENCES public.users(id) ON DELETE RESTRICT,
    nivel text NOT NULL CHECK (nivel IN ('noapte', 'imediat')),
    ceruta_de integer,
    primita_la timestamptz NOT NULL DEFAULT now(),
    termen timestamptz NOT NULL,
    stare text NOT NULL CHECK (stare IN ('asteapta', 'in_zbor', 'pregatita', 'la_om', 'rezolvata_om', 'preluata_om', 'anulata')),
    generatie integer NOT NULL DEFAULT 1 CHECK (generatie > 0),
    gen_actor integer NOT NULL,
    acord_id integer REFERENCES public.ai_acorduri(id),
    expediata_la timestamptz, cale text CHECK (cale IN ('lot', 'rapid')), lot_id text,
    rapid_la timestamptz, intarziata boolean NOT NULL DEFAULT false,
    motiv text, nota_id integer, amprenta_initiala text,
    pregatita_la timestamptz, rezolvata_de integer, rezolvata_la timestamptz,
    CHECK (stare <> 'pregatita' OR (nota_id IS NOT NULL AND amprenta_initiala IS NOT NULL AND pregatita_la IS NOT NULL)),
    CHECK (stare <> 'la_om' OR btrim(coalesce(motiv, '')) <> '')
);
CREATE UNIQUE INDEX IF NOT EXISTS ai_lucrari_o_sursa ON public.ai_lucrari (sursa_id) WHERE stare <> 'anulata';
CREATE INDEX IF NOT EXISTS ai_lucrari_de_lucru ON public.ai_lucrari (termen) WHERE stare IN ('asteapta', 'in_zbor');
CREATE TABLE IF NOT EXISTS public.ai_unitati (
    lucrare_id bigint PRIMARY KEY REFERENCES public.ai_lucrari(id) ON DELETE RESTRICT,
    sursa_id bigint NOT NULL UNIQUE REFERENCES public.ai_surse(id) ON DELETE RESTRICT,
    cabinet_id integer NOT NULL, tenant_id integer NOT NULL,
    luna date NOT NULL CHECK (extract(day FROM luna) = 1),
    nivel text NOT NULL CHECK (nivel IN ('noapte', 'imediat')),
    politica text NOT NULL CHECK (politica IN ('z25', 'ai_v1')), versiune_calcul text NOT NULL,
    proba boolean NOT NULL, numarata boolean NOT NULL,
    finalizata_la timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.ai_rezervari (
    lucrare_id bigint PRIMARY KEY REFERENCES public.ai_lucrari(id) ON DELETE CASCADE,
    cabinet_id integer NOT NULL, tenant_id integer NOT NULL,
    luna date NOT NULL CHECK (extract(day FROM luna) = 1),
    nivel text NOT NULL CHECK (nivel IN ('noapte', 'imediat')),
    stare text NOT NULL CHECK (stare IN ('activa', 'consumata', 'eliberata')),
    generatie integer NOT NULL,
    creata_la timestamptz NOT NULL DEFAULT now(), expira_la timestamptz NOT NULL, inchisa_la timestamptz,
    CHECK ((stare = 'activa') = (inchisa_la IS NULL))
);
CREATE INDEX IF NOT EXISTS ai_rezervari_active ON public.ai_rezervari (tenant_id, luna) WHERE stare = 'activa';
CREATE TABLE IF NOT EXISTS public.ai_plafoane (
    tenant_id integer NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    luna date NOT NULL CHECK (extract(day FROM luna) = 1),
    plafon_bani integer NOT NULL CHECK (plafon_bani >= 0),
    setat_de integer NOT NULL, setat_la timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, luna)
);
CREATE TABLE IF NOT EXISTS public.ai_anunturi (
    tenant_id integer NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    luna date NOT NULL CHECK (extract(day FROM luna) = 1),
    fel text NOT NULL CHECK (fel IN ('plafon', 'cota')),
    trimis_la timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, luna, fel)
);
CREATE TABLE IF NOT EXISTS public.ai_comutator (
    id serial PRIMARY KEY,
    pornit boolean NOT NULL, versiune text NOT NULL, motiv text NOT NULL CHECK (btrim(motiv) <> ''),
    proba boolean NOT NULL, setat_de integer NOT NULL, setat_la timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.ai_politica_luna (
    cabinet_id integer NOT NULL REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    luna date NOT NULL CHECK (extract(day FROM luna) = 1),
    politica text NOT NULL CHECK (politica IN ('z25', 'ai_v1')), versiune text NOT NULL, comutator_id integer,
    fixata_la timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (cabinet_id, luna)
);
CREATE TABLE IF NOT EXISTS public.ai_informari (
    cabinet_id integer PRIMARY KEY REFERENCES public.accounting_firms(id) ON DELETE CASCADE,
    informat_la timestamptz NOT NULL, versiune_termeni text NOT NULL, protejat_pana date
);
CREATE TABLE IF NOT EXISTS public.ai_setari (
    id smallint PRIMARY KEY CHECK (id = 1),
    prag time NOT NULL DEFAULT '20:00', scadenta time NOT NULL DEFAULT '07:00', rapid time NOT NULL DEFAULT '05:00',
    schimbat_de integer, schimbat_la timestamptz NOT NULL DEFAULT now(),
    CHECK (rapid < scadenta)
);
"""
TABELE = ("ai_actori", "ai_actori_istoric", "ai_acorduri", "ai_surse", "ai_aliasuri", "ai_lucrari", "ai_unitati", "ai_rezervari", "ai_plafoane",
          "ai_anunturi", "ai_comutator", "ai_politica_luna", "ai_informari", "ai_setari")
INDECSI = ("users_ai_activ_unic", "ai_acorduri_unul_valabil", "ai_lucrari_o_sursa", "ai_rezervari_active")
CONSTRANGERI = ("users_ai_drepturi", "users_ai_fara_acces")
COLOANE = (("users", "este_ai"), ("consum_ai", "proba"), ("consum_ai", "lucrare_id"), ("consum_ai", "cale"), ("consum_ai", "raspuns_sha256"))


def aplica(conn):
    with conn.cursor() as cur:
        cur.execute(DDL)


def lipsuri(cur):
    """Ce lipsește din migrare, în ordinea de mai sus: [] = migrarea e întreagă."""
    erori = []
    for tabel, coloana in COLOANE:
        cur.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s AND column_name = %s",
                    (tabel, coloana))
        if cur.fetchone() is None:
            erori.append("public.%s.%s lipsește" % (tabel, coloana))
    for nume in CONSTRANGERI:
        cur.execute("SELECT 1 FROM pg_constraint WHERE conname = %s AND conrelid = 'public.users'::regclass", (nume,))
        if cur.fetchone() is None:
            erori.append("public.users %s lipsește" % nume)
    cur.execute("SELECT 1 FROM pg_trigger WHERE tgname = 'users_ai_identitate' AND tgrelid = 'public.users'::regclass")
    if cur.fetchone() is None:
        erori.append("public.users users_ai_identitate lipsește")
    for nume in TABELE + INDECSI:
        cur.execute("SELECT to_regclass(%s)", ("public." + nume,))
        if cur.fetchone()[0] is None:
            erori.append("public.%s lipsește" % nume)
    return erori


def toate_lipsurile():
    """Ce spune `lipsuri` pe o bază fără nimic din migrare: starea inițială pe care o cere publicarea în doi timpi."""
    return (["public.%s.%s lipsește" % tc for tc in COLOANE] + ["public.users %s lipsește" % n for n in CONSTRANGERI]
            + ["public.users users_ai_identitate lipsește"] + ["public.%s lipsește" % n for n in TABELE + INDECSI])


def verifica(conn):
    with conn.cursor() as cur:
        return not lipsuri(cur)


def _main():
    from core import db
    db.init_pool()
    with db.get_conn() as conn:
        aplica(conn)
        conn.commit()
        print("migrare_asistent_ai: %s" % ("aplicată" if verifica(conn) else "INCOMPLETĂ"))


if __name__ == "__main__":
    _main()
