# -*- coding: utf-8 -*-
"""core/migrare_17_5_k56.py — migrarea unică a lotului 17.5-K56 (AC793, AC794, AC796), într-o singură tranzacție.

Ce aduce, în fiecare schemă de firmă (tenant_<n>), inclusiv cele inactive:
  - avansuri_bancare_incasate / regularizari_avans_bancar: încasarea în avans prin extras (AC794), factura ei de avans, nota
    încasării, baza și TVA disponibile, și consumul lor pe factura finală (AC793), cu limita comună verificată de declanșator
    (două facturi concurente nu pot consuma peste avans; a doua primește 23514);
  - stornari_facturi / stornari_facturi_linii / cantitati_stornate_linii / retururi_stoc: stornarea pe linie (AC796): ce
    cantitate din fiecare linie vândută s-a stornat și ce mișcare de retur s-a făcut la costul ieșirii originale.
Conversia istoricului (ISTORIC_SQL): fiecare factură veche cu storno_din_id primește o clasificare — «integral_istoric» când
perechea linie cu linie e certă (atunci fiecare linie consumă 100% din cantitatea vândută) sau «de_verificat» altfel; nu se
inventează încasări, note ori mișcări. O stornare fără original = oprire (rollback) cu inventarul pentru arhitect.

Cele două șiruri SQL sunt blocurile livrate de arhitect (migrare/schema.sql, migrare/istoric.sql), copiate octet cu octet; DDL-ul
firmelor noi e același bloc, la sfârșitul tenant_template.sql. Reaplicarea nu schimbă nimic (tabele IF NOT EXISTS, umplerea numai
pentru antetele neclasificate). Structura rezultată se compară, pe fiecare firmă, cu o schemă etalon creată din șablon sub
SAVEPOINT; o diferență (obiect omonim divergent) anulează tot.

Rulare: python -m core.migrari_registru ruleaza [--productie] core/migrare_17_5_k56.py
"""
import hashlib
import os

from psycopg2 import sql

from core import db

LOT = "17.5-K56"
RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: identitatea blocurilor livrate (migrare/schema.sql, migrare/istoric.sql)
SHA_SCHEMA_SQL = "fd0ddb8f926c11de27381711b9b0fa00ccfa88c6c235a2e7506f11b29a0d139d"
SHA_ISTORIC_SQL = "7fa9643442a4aa59f0ac0c9374510ac37c63a22672d91816698e32fa8f784937"

#: cheia lacătului consultativ tranzacțional al acestei migrări (o singură rulare K56 odată pe bază)
LACAT_K56 = 1750560793
TABELE_BLOCATE = ("facturi", "factura_linii", "miscari_stoc", "extras_linii")

SCHEMA_SQL = """-- Append this exact block AFTER the existing PKs in tenant_template.sql.
-- Existing firms: execute the identical block replacing TENANT_PLACEHOLDER with a validated schema identifier.
CREATE TABLE IF NOT EXISTS TENANT_PLACEHOLDER.avansuri_bancare_incasate (
    extras_id integer PRIMARY KEY REFERENCES TENANT_PLACEHOLDER.extras_linii(id),
    factura_avans integer NOT NULL UNIQUE REFERENCES TENANT_PLACEHOLDER.facturi(id),
    nota_incasare integer NOT NULL REFERENCES TENANT_PLACEHOLDER.inregistrari(id),
    baza numeric(12,2) NOT NULL CHECK (baza > 0),
    tva numeric(12,2) NOT NULL CHECK (tva >= 0),
    baza_folosita numeric(12,2) NOT NULL DEFAULT 0 CHECK (baza_folosita BETWEEN 0 AND baza),
    tva_folosita numeric(12,2) NOT NULL DEFAULT 0 CHECK (tva_folosita BETWEEN 0 AND tva)
);
CREATE TABLE IF NOT EXISTS TENANT_PLACEHOLDER.regularizari_avans_bancar (
    extras_id integer NOT NULL REFERENCES TENANT_PLACEHOLDER.avansuri_bancare_incasate(extras_id),
    factura_finala integer NOT NULL REFERENCES TENANT_PLACEHOLDER.facturi(id),
    nota_id integer NOT NULL REFERENCES TENANT_PLACEHOLDER.inregistrari(id),
    baza numeric(12,2) NOT NULL CHECK (baza > 0),
    tva numeric(12,2) NOT NULL CHECK (tva >= 0),
    PRIMARY KEY (extras_id, factura_finala)
);
CREATE TABLE IF NOT EXISTS TENANT_PLACEHOLDER.stornari_facturi (
    factura_storno integer PRIMARY KEY REFERENCES TENANT_PLACEHOLDER.facturi(id),
    factura_sursa integer NOT NULL REFERENCES TENANT_PLACEHOLDER.facturi(id),
    stare text NOT NULL CHECK (stare IN ('nou','integral_istoric','de_verificat')),
    cerere uuid UNIQUE,
    CHECK (factura_storno <> factura_sursa),
    CHECK ((stare = 'nou') = (cerere IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS stornari_facturi_sursa_idx ON TENANT_PLACEHOLDER.stornari_facturi(factura_sursa);
CREATE TABLE IF NOT EXISTS TENANT_PLACEHOLDER.cantitati_stornate_linii (
    linie_sursa integer PRIMARY KEY REFERENCES TENANT_PLACEHOLDER.factura_linii(id),
    vanduta numeric(12,3) NOT NULL CHECK (vanduta > 0),
    stornata numeric(12,3) NOT NULL CHECK (stornata BETWEEN 0 AND vanduta)
);
CREATE TABLE IF NOT EXISTS TENANT_PLACEHOLDER.stornari_facturi_linii (
    linie_storno integer PRIMARY KEY REFERENCES TENANT_PLACEHOLDER.factura_linii(id),
    factura_storno integer NOT NULL REFERENCES TENANT_PLACEHOLDER.stornari_facturi(factura_storno),
    linie_sursa integer NOT NULL REFERENCES TENANT_PLACEHOLDER.factura_linii(id),
    cantitate numeric(12,3) NOT NULL CHECK (cantitate > 0),
    UNIQUE (factura_storno, linie_sursa),
    CHECK (linie_sursa <> linie_storno)
);
CREATE TABLE IF NOT EXISTS TENANT_PLACEHOLDER.retururi_stoc (
    miscare_retur integer PRIMARY KEY REFERENCES TENANT_PLACEHOLDER.miscari_stoc(id),
    miscare_iesire integer NOT NULL REFERENCES TENANT_PLACEHOLDER.miscari_stoc(id),
    linie_storno integer NOT NULL REFERENCES TENANT_PLACEHOLDER.stornari_facturi_linii(linie_storno),
    UNIQUE (linie_storno, miscare_iesire),
    CHECK (miscare_retur <> miscare_iesire)
);
CREATE OR REPLACE FUNCTION TENANT_PLACEHOLDER.consuma_avans_bancar() RETURNS trigger
LANGUAGE plpgsql AS $fn$
BEGIN
    UPDATE TENANT_PLACEHOLDER.avansuri_bancare_incasate a SET
        baza_folosita=a.baza_folosita+NEW.baza, tva_folosita=a.tva_folosita+NEW.tva
    FROM TENANT_PLACEHOLDER.facturi av, TENANT_PLACEHOLDER.facturi f
    WHERE a.extras_id=NEW.extras_id AND av.id=a.factura_avans AND f.id=NEW.factura_finala
      AND av.id<>f.id AND av.directie='emisa' AND f.directie='emisa'
      AND nullif(regexp_replace(upper(trim(av.tert_cui)), '^RO', ''),'') =
          nullif(regexp_replace(upper(trim(f.tert_cui)), '^RO', ''),'')
      AND a.baza_folosita+NEW.baza<=a.baza AND a.tva_folosita+NEW.tva<=a.tva
      AND av.moneda=f.moneda AND f.data_emitere>=av.data_emitere
      AND NEW.tva=round(a.tva*(a.baza_folosita+NEW.baza)/a.baza,2)-a.tva_folosita;
    IF NOT FOUND THEN RAISE EXCEPTION 'Avans incompatibil sau disponibil depasit' USING ERRCODE='23514'; END IF;
    RETURN NULL;
END $fn$;
CREATE OR REPLACE TRIGGER consuma_avans_bancar AFTER INSERT ON TENANT_PLACEHOLDER.regularizari_avans_bancar
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.consuma_avans_bancar();

CREATE OR REPLACE FUNCTION TENANT_PLACEHOLDER.consuma_cantitate_stornata() RETURNS trigger
LANGUAGE plpgsql AS $fn$
DECLARE vandut numeric(12,3);
BEGIN
    SELECT o.cantitate INTO STRICT vandut FROM TENANT_PLACEHOLDER.factura_linii o
    JOIN TENANT_PLACEHOLDER.stornari_facturi s ON s.factura_sursa=o.factura_id
    JOIN TENANT_PLACEHOLDER.factura_linii r ON r.factura_id=s.factura_storno
    JOIN TENANT_PLACEHOLDER.facturi f ON f.id=s.factura_storno AND f.storno_din_id=s.factura_sursa
    WHERE s.factura_storno=NEW.factura_storno AND o.id=NEW.linie_sursa AND r.id=NEW.linie_storno
      AND r.cantitate=-NEW.cantitate AND r.cota_tva=o.cota_tva AND r.pret_unitar=o.pret_unitar
      AND NOT EXISTS (SELECT 1 FROM TENANT_PLACEHOLDER.stornari_facturi x
                      WHERE x.factura_sursa=s.factura_sursa AND x.stare='de_verificat');
    INSERT INTO TENANT_PLACEHOLDER.cantitati_stornate_linii AS d(linie_sursa,vanduta,stornata)
      VALUES (NEW.linie_sursa,vandut,NEW.cantitate)
      ON CONFLICT(linie_sursa) DO UPDATE SET stornata=d.stornata+EXCLUDED.stornata;
    RETURN NULL;
END $fn$;
CREATE OR REPLACE TRIGGER consuma_cantitate_stornata AFTER INSERT ON TENANT_PLACEHOLDER.stornari_facturi_linii
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.consuma_cantitate_stornata();
CREATE OR REPLACE FUNCTION TENANT_PLACEHOLDER.pastreaza_legatura_contabila() RETURNS trigger
LANGUAGE plpgsql AS $fn$
BEGIN
    RAISE EXCEPTION 'Relatie contabila documentata; corectarea cere un document' USING ERRCODE='23514';
END $fn$;
CREATE OR REPLACE TRIGGER pastreaza_regularizarea_avansului BEFORE UPDATE OR DELETE ON TENANT_PLACEHOLDER.regularizari_avans_bancar
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.pastreaza_legatura_contabila();
CREATE OR REPLACE TRIGGER pastreaza_linia_stornata BEFORE UPDATE OR DELETE ON TENANT_PLACEHOLDER.stornari_facturi_linii
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.pastreaza_legatura_contabila();

CREATE OR REPLACE FUNCTION TENANT_PLACEHOLDER.valideaza_sursa_stornarii() RETURNS trigger
LANGUAGE plpgsql AS $fn$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM TENANT_PLACEHOLDER.facturi r
                   WHERE r.id=NEW.factura_storno AND r.storno_din_id=NEW.factura_sursa) THEN
        RAISE EXCEPTION 'Stornarea nu apartine facturii indicate' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $fn$;
CREATE OR REPLACE TRIGGER verifica_antet_stornare BEFORE INSERT OR UPDATE ON TENANT_PLACEHOLDER.stornari_facturi
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.valideaza_sursa_stornarii();

CREATE OR REPLACE FUNCTION TENANT_PLACEHOLDER.valideaza_returul_de_stoc() RETURNS trigger
LANGUAGE plpgsql AS $fn$
DECLARE cat numeric; alocat numeric; asteptat numeric; valoare_anterioara numeric; valoare_noua numeric; valoare_sursa numeric;
BEGIN
    SELECT o.cantitate,o.valoare,r.valoare INTO STRICT cat,valoare_sursa,valoare_noua
    FROM TENANT_PLACEHOLDER.miscari_stoc o JOIN TENANT_PLACEHOLDER.miscari_stoc r ON r.articol_id=o.articol_id
    JOIN TENANT_PLACEHOLDER.stornari_facturi_linii sl ON sl.linie_storno=NEW.linie_storno
    JOIN TENANT_PLACEHOLDER.factura_linii l ON l.id=sl.linie_sursa
    WHERE o.id=NEW.miscare_iesire AND r.id=NEW.miscare_retur AND o.tip='iesire' AND r.tip='intrare'
      AND o.factura_id=l.factura_id AND o.articol_id=l.articol_id AND r.factura_id=sl.factura_storno
      AND r.cantitate>0 AND o.cantitate>0 FOR UPDATE OF o,sl;
    SELECT coalesce(sum(m.cantitate),0),coalesce(sum(m.valoare),0) INTO alocat,valoare_anterioara
    FROM TENANT_PLACEHOLDER.retururi_stoc k JOIN TENANT_PLACEHOLDER.miscari_stoc m ON m.id=k.miscare_retur
    WHERE k.miscare_iesire=NEW.miscare_iesire;
    SELECT cantitate INTO STRICT asteptat FROM TENANT_PLACEHOLDER.miscari_stoc WHERE id=NEW.miscare_retur;
    IF asteptat + (SELECT coalesce(sum(m.cantitate),0) FROM TENANT_PLACEHOLDER.retururi_stoc k
                   JOIN TENANT_PLACEHOLDER.miscari_stoc m ON m.id=k.miscare_retur
                   WHERE k.linie_storno=NEW.linie_storno) >
                 (SELECT cantitate FROM TENANT_PLACEHOLDER.stornari_facturi_linii WHERE linie_storno=NEW.linie_storno)
       OR alocat+asteptat>cat OR valoare_noua<>round(valoare_sursa*(alocat+asteptat)/cat,2)-valoare_anterioara THEN
        RAISE EXCEPTION 'Retur peste iesire sau valoare diferita de costul istoric' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $fn$;
CREATE OR REPLACE TRIGGER verifica_miscarea_de_retur BEFORE INSERT ON TENANT_PLACEHOLDER.retururi_stoc
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.valideaza_returul_de_stoc();
CREATE OR REPLACE TRIGGER pastreaza_miscarea_de_retur BEFORE UPDATE OR DELETE ON TENANT_PLACEHOLDER.retururi_stoc
FOR EACH ROW EXECUTE FUNCTION TENANT_PLACEHOLDER.pastreaza_legatura_contabila();
"""

ISTORIC_SQL = """-- After schema.sql, in the SAME migration transaction. Only legacy headers without a K56 classification.
DO $backfill$
DECLARE h record; complet boolean;
BEGIN
  FOR h IN SELECT f.id, f.storno_din_id AS sursa FROM TENANT_PLACEHOLDER.facturi f
           WHERE f.storno_din_id IS NOT NULL AND NOT EXISTS
             (SELECT 1 FROM TENANT_PLACEHOLDER.stornari_facturi s WHERE s.factura_storno=f.id)
           ORDER BY f.id
  LOOP
    WITH originale AS (SELECT * FROM TENANT_PLACEHOLDER.factura_linii WHERE factura_id=h.sursa),
         retur AS (SELECT * FROM TENANT_PLACEHOLDER.factura_linii WHERE factura_id=h.id),
         perechi AS (
           SELECT o.id AS o_id,r.id AS r_id FROM originale o JOIN retur r
           ON r.descriere='STORNO: '||o.descriere AND r.um=o.um AND r.cantitate=-o.cantitate
           AND o.cantitate>0 AND r.pret_unitar=o.pret_unitar AND r.cota_tva=o.cota_tva AND r.categorie_tva IS NOT DISTINCT FROM o.categorie_tva
           AND r.valoare_neta IS NOT DISTINCT FROM -o.valoare_neta AND r.centru_cost_id IS NOT DISTINCT FROM o.centru_cost_id)
    SELECT EXISTS (SELECT 1 FROM originale)
       AND NOT EXISTS (SELECT o.id FROM originale o LEFT JOIN perechi p ON p.o_id=o.id
                       GROUP BY o.id HAVING count(p.r_id)<>1)
       AND NOT EXISTS (SELECT r.id FROM retur r LEFT JOIN perechi p ON p.r_id=r.id
                       GROUP BY r.id HAVING count(p.o_id)<>1)
       AND (SELECT count(*) FROM TENANT_PLACEHOLDER.facturi WHERE storno_din_id=h.sursa)=1
       AND EXISTS (SELECT 1 FROM TENANT_PLACEHOLDER.facturi o JOIN TENANT_PLACEHOLDER.facturi r ON r.id=h.id
                   WHERE o.id=h.sursa AND o.directie='emisa' AND r.directie='emisa'
                     AND o.storno_din_id IS NULL AND o.tert_cui IS NOT DISTINCT FROM r.tert_cui
                     AND o.client_id IS NOT DISTINCT FROM r.client_id AND o.moneda=r.moneda AND o.total=-r.total AND o.tva=-r.tva)
      INTO complet;
    INSERT INTO TENANT_PLACEHOLDER.stornari_facturi(factura_storno,factura_sursa,stare)
       VALUES (h.id,h.sursa,CASE WHEN complet THEN 'integral_istoric' ELSE 'de_verificat' END);
    IF complet THEN
      INSERT INTO TENANT_PLACEHOLDER.stornari_facturi_linii(linie_storno,factura_storno,linie_sursa,cantitate)
        SELECT r.id,h.id,o.id,o.cantitate FROM TENANT_PLACEHOLDER.factura_linii o
        JOIN TENANT_PLACEHOLDER.factura_linii r ON r.factura_id=h.id AND r.descriere='STORNO: '||o.descriere
          AND r.um=o.um AND r.cantitate=-o.cantitate AND r.pret_unitar=o.pret_unitar AND r.cota_tva=o.cota_tva AND r.categorie_tva IS NOT DISTINCT FROM o.categorie_tva
           AND r.valoare_neta IS NOT DISTINCT FROM -o.valoare_neta AND r.centru_cost_id IS NOT DISTINCT FROM o.centru_cost_id
        WHERE o.factura_id=h.sursa ORDER BY o.id;
    END IF;
  END LOOP;
END $backfill$;
"""


class RefuzMigrare(RuntimeError):
    """Oprire înainte de commit: toată tranzacția se anulează."""


def _verifica_blocurile():
    for text, sha, nume in ((SCHEMA_SQL, SHA_SCHEMA_SQL, "schema.sql"), (ISTORIC_SQL, SHA_ISTORIC_SQL, "istoric.sql")):
        if hashlib.sha256(text.encode()).hexdigest() != sha:
            raise RefuzMigrare("blocul %s nu mai este cel livrat" % nume)


def _pentru(text, conn, schema):
    return text.replace("TENANT_PLACEHOLDER", sql.Identifier(schema).as_string(conn))


def scheme_firme(cur):
    """Schemele de firmă din catalog (inclusiv cele inactive), comparate cu public.tenants. -> (scheme, divergente)"""
    cur.execute("SELECT nspname FROM pg_namespace WHERE nspname ~ '^tenant_[0-9]+$' ORDER BY nspname")
    catalog = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT schema_name FROM public.tenants WHERE schema_name IS NOT NULL ORDER BY schema_name")
    inregistrate = [r[0] for r in cur.fetchall()]
    divergente = (["%s: în public.tenants, fără schemă în catalog" % s for s in sorted(set(inregistrate) - set(catalog))]
                  + ["%s: schemă în catalog, fără rând în public.tenants" % s for s in sorted(set(catalog) - set(inregistrate))])
    return catalog, divergente


def _orfane(cur, schema):
    cur.execute(sql.SQL("SELECT f.id, f.storno_din_id FROM {s}.facturi f WHERE f.storno_din_id IS NOT NULL AND NOT EXISTS "
                        "(SELECT 1 FROM {s}.facturi o WHERE o.id = f.storno_din_id) ORDER BY f.id")
                .format(s=sql.Identifier(schema)))
    return cur.fetchall()


def _etalon(cur, scheme):
    """Structura K56 a fiecărei firme față de o schemă etalon creată din tenant_template.sql (sub SAVEPOINT, anulată)."""
    from uuid import uuid4
    from core.migrari_registru import _structura_k56
    from core.tenant_provisioning import parametrizeaza_template
    with open(os.path.join(RAD, "tenant_template.sql"), encoding="utf-8") as f:
        sablon = f.read()
    if sablon.count(SCHEMA_SQL.strip()) != 1:
        raise RefuzMigrare("tenant_template.sql nu conține o singură copie exactă a blocului K56")
    ref = "zk56_" + uuid4().hex
    cur.execute("SAVEPOINT etalon_k56")
    try:
        cur.execute("SET LOCAL search_path TO pg_catalog, public")
        cur.execute(parametrizeaza_template(sablon, ref))
        etalon = _structura_k56(cur, ref)
        return [s for s in scheme if _structura_k56(cur, s) != etalon]
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT etalon_k56")
        cur.execute("RELEASE SAVEPOINT etalon_k56")


def aplica(conn):
    """Toată migrarea pe conexiunea și tranzacția apelantului (fără commit aici): o eroare pe orice firmă = nimic aplicat.
    -> {schema: {stare: număr}} clasificările istorice."""
    _verifica_blocurile()
    rezultat = {}
    with conn.cursor() as cur:
        cur.execute("SELECT current_setting('server_version_num')::int")
        if cur.fetchone()[0] // 10000 != 16:
            raise RefuzMigrare("migrarea K56 e calificată numai pe PostgreSQL 16")
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (LACAT_K56,))
        scheme, divergente = scheme_firme(cur)
        for d in divergente:
            print("[migrare_17_5_k56] schemă divergentă: %s" % d)
        if not scheme:
            raise RefuzMigrare("nicio schemă de firmă în catalog")
        for s in scheme:
            if not db.schema_valida(s):
                raise RefuzMigrare("schemă invalidă: %r" % s)
            ident = sql.Identifier(s)
            cur.execute(sql.SQL("LOCK TABLE {}, {}, {}, {} IN SHARE ROW EXCLUSIVE MODE").format(
                *[sql.SQL("{}.{}").format(ident, sql.Identifier(t)) for t in TABELE_BLOCATE]))
            cur.execute(_pentru(SCHEMA_SQL, conn, s))
            orfane = _orfane(cur, s)
            if orfane:
                raise RefuzMigrare("%s: stornări fără factura originală (storno, sursa): %s" % (s, orfane))
            cur.execute(_pentru(ISTORIC_SQL, conn, s))
            cur.execute(sql.SQL("SELECT stare, count(*) FROM {}.stornari_facturi GROUP BY stare ORDER BY stare").format(ident))
            rezultat[s] = dict(cur.fetchall())
        diferite = _etalon(cur, scheme)
        if diferite:
            raise RefuzMigrare("structură K56 diferită de șablon în: %s" % ", ".join(diferite))
    return rezultat


def main():
    db.init_pool()
    with db.get_conn() as conn:   # o singură tranzacție: get_conn comite la ieșire, iar o excepție anulează tot
        rezultat = aplica(conn)
    de_verificat = {s: r["de_verificat"] for s, r in rezultat.items() if r.get("de_verificat")}
    print("migrare_17_5_k56: %d scheme de firmă; stornări istorice de verificat: %s" % (len(rezultat), de_verificat or "niciuna"))


if __name__ == "__main__":
    main()
