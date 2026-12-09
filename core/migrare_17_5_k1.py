# -*- coding: utf-8 -*-
"""core/migrare_17_5_k1.py — migrarea unică a lotului 17.5-K1 (sesizările 3575–3578), aplicată într-o singură tranzacție.

Ce adaugă (aditiv: aplicația de pe 17.5-S73 continuă să meargă pe schema extinsă):
  în fiecare schemă de firmă (tenant_<n>):
    - AC502  asociati.cota_beneficii, asociati_istoric.cota_beneficii (numeric, NULL = aceeași cu cota de capital). Conversia copiază
             cota existentă în cota de beneficii, fără să schimbe cota de capital sau istoricul (Legea 31/1990 art. 7 lit. f și art. 67).
    - AC511  vector_fiscal_perioade: perioadele vectorului fiscal (TVA și obligațiile salariale 412/432/480/602), «de la» / «până la»,
             sursa (manual / anaf / pdf). Conversia NU inventează perioade: valorile curente rămân în firma_profil.
    - AC506 / AC527  conturi_bancare (IBAN – cont analitic 512x) și extras_linii.cont_bancar_id. Conversia: fiecare IBAN cunoscut
             (firma_profil.iban, extras_linii.cont_extras) devine un rând pe contul pe care a fost înregistrat până acum (5121, la valută
             5124); cont_extras rămâne neschimbat; IBAN-urile care împart același cont, sau cu lei și valută amestecate, rămân
             «de_clarificat» până la alegerea analiticului.
    - AC523  corectii_tva: corecția TVA a unei facturi primite deja validate (limitarea 50% vehicul, art. 298 CF), legată de factură și de
             nota ei (generată sau preluată o singură dată), cu perioada decontului în care intră (aceeași perioadă, cât decontul nu e
             depus; altfel regularizare în perioada curentă, fără rescrierea declarației depuse). Fără conversie (nicio corecție inventată).
    - AC530  firma_profil.inchidere_lunara_121 (opțiunea pe firmă, inițial oprită) și legătura închiderii cu nota ei:
             perioade_inchideri.nota_inchidere_id / nota_storno_id. Închiderile istorice rămân fără note (nicio notă fabricată).
  în schema public:
    - AC529  raportari.acoperita_de / acoperita_la: firul al cărui răspuns s-a dat în alt fir al aceluiași cabinet.
    - AC524  raportari.alerta_escaladare_la: cheia persistentă a alertei unice la escaladare (o singură alertă pe sesizare, și
             la cereri concurente, și după repornire).

Sursa DDL-ului firmelor noi: tenant_template.sql (aceeași structură). Lista exactă a diferențelor dinaintea rulării o ține
scripts/reguli_publicare_migrare.py::ASTEPTARI (verificată de core/test_migrare_17_5_k1.py față de DDL-ul de aici).
Rulare: python -m core.migrari_registru ruleaza [--productie] core/migrare_17_5_k1.py
"""
from core import db

LOT = "17.5-K1"

#: DDL-ul unei scheme de firmă; {s} = numele schemei, validat înainte
DDL_FIRMA = (
    'ALTER TABLE "{s}".asociati ADD COLUMN IF NOT EXISTS cota_beneficii numeric',
    'ALTER TABLE "{s}".asociati_istoric ADD COLUMN IF NOT EXISTS cota_beneficii numeric',
    """CREATE TABLE IF NOT EXISTS "{s}".vector_fiscal_perioade (
        id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        obligatie text NOT NULL,
        periodicitate text,
        de_la date NOT NULL,
        pana_la date,
        sursa text NOT NULL DEFAULT 'manual',
        creat_de_id integer,
        creat_la timestamp with time zone NOT NULL DEFAULT now(),
        CONSTRAINT vector_fiscal_perioade_obligatie CHECK (obligatie ~ '^(tva|[0-9]{{3}})$'),
        CONSTRAINT vector_fiscal_perioade_periodicitate CHECK (periodicitate IS NULL OR periodicitate IN
            ('lunar', 'trimestrial', 'semestrial', 'anual')),
        CONSTRAINT vector_fiscal_perioade_interval CHECK (pana_la IS NULL OR pana_la >= de_la),
        CONSTRAINT vector_fiscal_perioade_sursa CHECK (sursa IN ('manual', 'anaf', 'pdf')),
        CONSTRAINT vector_fiscal_perioade_unic UNIQUE (obligatie, de_la)
    )""",
    """CREATE TABLE IF NOT EXISTS "{s}".conturi_bancare (
        id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        iban character varying(34) NOT NULL,
        banca text,
        cont_contabil character varying(20) NOT NULL,
        valuta character varying(3) NOT NULL DEFAULT 'RON',
        de_clarificat boolean NOT NULL DEFAULT false,
        sursa text NOT NULL DEFAULT 'manual',
        creat_la timestamp with time zone NOT NULL DEFAULT now(),
        CONSTRAINT conturi_bancare_iban_unic UNIQUE (iban),
        CONSTRAINT conturi_bancare_iban_forma CHECK (iban ~ '^[A-Z]{{2}}[0-9]{{2}}[A-Z0-9]{{8,30}}$'),
        CONSTRAINT conturi_bancare_cont CHECK (cont_contabil ~ '^512[1-5](\\.[0-9A-Za-z]{{1,8}})*$'),
        CONSTRAINT conturi_bancare_sursa CHECK (sursa IN ('manual', 'migrare', 'extras'))
    )""",
    """CREATE TABLE IF NOT EXISTS "{s}".corectii_tva (
        id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        factura_id integer NOT NULL,
        nota_id integer NOT NULL,
        nota_preluata boolean NOT NULL DEFAULT false,
        regim text NOT NULL,
        tva_initial numeric(14,2) NOT NULL,
        tva_nedeductibil numeric(14,2) NOT NULL,
        an_declarare integer NOT NULL,
        luna_declarare integer NOT NULL,
        regularizare boolean NOT NULL DEFAULT false,
        creat_de_id integer,
        creat_la timestamp with time zone NOT NULL DEFAULT now(),
        CONSTRAINT corectii_tva_regim CHECK (regim IN ('vehicul_50')),
        CONSTRAINT corectii_tva_suma CHECK (tva_nedeductibil > 0 AND tva_nedeductibil <= tva_initial),
        CONSTRAINT corectii_tva_luna CHECK (luna_declarare BETWEEN 1 AND 12),
        CONSTRAINT corectii_tva_factura_unic UNIQUE (factura_id),
        CONSTRAINT corectii_tva_nota_unic UNIQUE (nota_id)
    )""",
    'CREATE UNIQUE INDEX IF NOT EXISTS conturi_bancare_cont_unic ON "{s}".conturi_bancare (cont_contabil) WHERE NOT de_clarificat',
    'ALTER TABLE "{s}".extras_linii ADD COLUMN IF NOT EXISTS cont_bancar_id integer',
    'ALTER TABLE "{s}".firma_profil ADD COLUMN IF NOT EXISTS inchidere_lunara_121 boolean NOT NULL DEFAULT false',
    'ALTER TABLE "{s}".perioade_inchideri ADD COLUMN IF NOT EXISTS nota_inchidere_id integer',
    'ALTER TABLE "{s}".perioade_inchideri ADD COLUMN IF NOT EXISTS nota_storno_id integer',
)

#: legăturile (cheile străine) din schema firmei: (tabelă, constrângere, coloană, tabela referită, la ștergerea referitului)
LEGATURI_FIRMA = (
    ("extras_linii", "extras_linii_cont_bancar_fk", "cont_bancar_id", "conturi_bancare", "SET NULL"),
    ("perioade_inchideri", "perioade_inchideri_nota_inchidere_fk", "nota_inchidere_id", "inregistrari", "SET NULL"),
    ("perioade_inchideri", "perioade_inchideri_nota_storno_fk", "nota_storno_id", "inregistrari", "SET NULL"),
    ("corectii_tva", "corectii_tva_factura_fk", "factura_id", "facturi", "RESTRICT"),
    ("corectii_tva", "corectii_tva_nota_fk", "nota_id", "inregistrari", "CASCADE"),
)

#: DDL-ul schemei public
DDL_PUBLIC = (
    "ALTER TABLE public.raportari ADD COLUMN IF NOT EXISTS acoperita_de integer",
    "ALTER TABLE public.raportari ADD COLUMN IF NOT EXISTS acoperita_la timestamp with time zone",
    "ALTER TABLE public.raportari ADD COLUMN IF NOT EXISTS alerta_escaladare_la timestamp with time zone",
)
LEGATURI_PUBLIC = (("raportari", "raportari_acoperita_de_fk", "acoperita_de", "raportari", "SET NULL"),)

#: IBAN-ul în forma păstrată: fără spații, cu majuscule (aceeași regulă ca `reconciliere_api._cont_norm`)
_NORM = "upper(regexp_replace(coalesce({x}, ''), '\\s+', '', 'g'))"


def _are_constrangere(cur, schema, tabel, nume):
    cur.execute("SELECT 1 FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid JOIN pg_namespace n ON n.oid = t.relnamespace "
                "WHERE n.nspname = %s AND t.relname = %s AND c.conname = %s", (schema, tabel, nume))
    return cur.fetchone() is not None


def _legaturi(cur, schema, legaturi):
    for tabel, nume, coloana, referita, la_stergere in legaturi:
        if not _are_constrangere(cur, schema, tabel, nume):
            cur.execute('ALTER TABLE "%s".%s ADD CONSTRAINT %s FOREIGN KEY (%s) REFERENCES "%s".%s(id) ON DELETE %s'
                        % (schema, tabel, nume, coloana, schema, referita, la_stergere))


def conversie_conturi(cur, schema):
    """Conturile bancare cunoscute până acum (IBAN-ul firmei și conturile din extrase), fiecare pe contul pe care s-a înregistrat
    (5121, la valută 5124). Ambiguitățile (două IBAN-uri pe același cont, lei și valută amestecate) rămân «de_clarificat».
    Idempotentă: un IBAN deja în registru nu se mai adaugă. -> numărul rândurilor noi."""
    n_ext = _NORM.format(x="l.cont_extras")
    n_fp = _NORM.format(x="iban")
    cur.execute(f"""
        WITH surse AS (
            SELECT {n_ext} AS iban, bool_or(l.valuta) AS are_valuta, bool_or(NOT l.valuta) AS are_lei
              FROM "{schema}".extras_linii l WHERE {n_ext} <> '' GROUP BY 1
            UNION ALL
            SELECT {n_fp}, false, true FROM "{schema}".firma_profil WHERE {n_fp} <> ''
        ), pe_iban AS (
            SELECT iban, bool_or(are_valuta) AS are_valuta, bool_or(are_lei) AS are_lei FROM surse
             WHERE iban ~ '^[A-Z]{{2}}[0-9]{{2}}[A-Z0-9]{{8,30}}$' GROUP BY iban
        ), cu_cont AS (
            SELECT iban, CASE WHEN are_valuta AND NOT are_lei THEN '5124' ELSE '5121' END AS cont,
                   CASE WHEN are_valuta AND NOT are_lei THEN 'EUR' ELSE 'RON' END AS valuta,
                   (are_valuta AND are_lei) AS amestec
              FROM pe_iban
        )
        INSERT INTO "{schema}".conturi_bancare (iban, banca, cont_contabil, valuta, de_clarificat, sursa)
        SELECT c.iban,
               (SELECT fp.banca FROM "{schema}".firma_profil fp WHERE {_NORM.format(x="fp.iban")} = c.iban LIMIT 1),
               c.cont, c.valuta,
               c.amestec OR (SELECT count(*) FROM cu_cont d WHERE d.cont = c.cont) > 1
                         OR EXISTS (SELECT 1 FROM "{schema}".conturi_bancare v WHERE v.cont_contabil = c.cont),
               'migrare'
          FROM cu_cont c
         WHERE NOT EXISTS (SELECT 1 FROM "{schema}".conturi_bancare v WHERE v.iban = c.iban)
         ORDER BY c.iban
    """)
    noi = cur.rowcount
    cur.execute(f"""UPDATE "{schema}".extras_linii l SET cont_bancar_id = c.id FROM "{schema}".conturi_bancare c
                    WHERE l.cont_bancar_id IS NULL AND {n_ext} = c.iban""")
    return noi


def aplica_firma(conn, schema):
    """DDL + conversii pe o schemă de firmă. Idempotentă (reaplicarea nu dublează nimic)."""
    if not db.schema_valida(schema):
        raise ValueError("schema invalidă: %r" % schema)
    with conn.cursor() as cur:
        for sql in DDL_FIRMA:
            cur.execute(sql.format(s=schema))
        _legaturi(cur, schema, LEGATURI_FIRMA)
        cur.execute(f'UPDATE "{schema}".asociati SET cota_beneficii = cota WHERE cota_beneficii IS NULL AND cota IS NOT NULL')
        cur.execute(f'UPDATE "{schema}".asociati_istoric SET cota_beneficii = cota WHERE cota_beneficii IS NULL')
        conversie_conturi(cur, schema)


def aplica_public(conn):
    with conn.cursor() as cur:
        for sql in DDL_PUBLIC:
            cur.execute(sql)
        _legaturi(cur, "public", LEGATURI_PUBLIC)


def schemele(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name ~ '^tenant_[0-9]+$' ORDER BY schema_name")
        return [r[0] for r in cur.fetchall()]


def aplica(conn):
    """Toată migrarea, pe conexiunea dată (tranzacția e a apelantului: o eroare pe orice schemă = nimic aplicat)."""
    aplica_public(conn)
    scheme = schemele(conn)
    for s in scheme:
        aplica_firma(conn, s)
    return scheme


def main():
    db.init_pool()
    with db.get_conn() as conn:   # o singură tranzacție: get_conn comite la ieșire, iar o excepție anulează tot
        scheme = aplica(conn)
    print("migrare_17_5_k1: public + %d scheme de firmă (%s)" % (len(scheme), ", ".join(scheme)))


if __name__ == "__main__":
    main()
