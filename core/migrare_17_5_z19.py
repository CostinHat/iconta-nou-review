"""Avansuri de casă și reconcilierea contoarelor de stornare. O tranzacție pentru toate firmele."""
from pathlib import Path
from psycopg2 import sql
from core import audit_schema, db

LOT = "17.5-Z19"
TABELE = ("avansuri_numerar", "contracte_speciale_persoane", "d300_confirmari_report", "regularizari_avans_numerar", "z19_corectii_storno")
COLOANE = {"facturi": ["cont_sold_preluat"], "inregistrari": ["baza_cam_stat"], "miscari_stoc": ["intrare_retur_id"]}
FUNCTII = ("cam_contracte_la_validare", "consuma_avans_numerar", "retineri_contract_la_validare")
TRIGGERE = ("inregistrari.cam_contracte_la_validare", "inregistrari.retineri_contract_la_validare",
            "regularizari_avans_numerar.consuma_avans_numerar", "regularizari_avans_numerar.pastreaza_regularizarea_avansului")


def structura_firma():
    text = (Path(__file__).resolve().parents[1] / "tenant_template.sql").read_text()
    return text.split("-- 17.5-Z19 BEGIN\n", 1)[1].split("-- 17.5-Z19 END", 1)[0]


def verifica(conn, scheme=None):
    """Numai citire: contoarele pe care `aplica` nu le poate reconcilia, pe firmă și linie. -> [(schema, linie_sursa, contor, documente)].
    Contorul egal cu dublul documentelor e defectul cunoscut, pe care migrarea îl corectează, deci nu apare."""
    rezultat = []
    with conn.cursor() as c:
        for schema in audit_schema._schemele_tenant(c) if scheme is None else scheme:
            s = sql.Identifier(schema)
            c.execute(sql.SQL("""SELECT coalesce(q.linie_sursa,v.linie_sursa),q.stornata,coalesce(v.s,0)
                FROM {}.cantitati_stornate_linii q
                FULL JOIN (SELECT linie_sursa,sum(cantitate) s FROM {}.stornari_facturi_linii GROUP BY 1) v USING(linie_sursa)
                WHERE q.linie_sursa IS NULL OR (q.stornata<>coalesce(v.s,0) AND NOT (coalesce(v.s,0)>0 AND q.stornata=2*v.s))
                ORDER BY 1""").format(s, s))
            rezultat += [(schema, *r) for r in c.fetchall()]
    return rezultat


def aplica(conn, scheme=None):
    with conn.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (LOT,))
        for schema in audit_schema._schemele_tenant(c) if scheme is None else scheme:
            s = sql.Identifier(schema)
            c.execute(sql.SQL("LOCK TABLE {}.cantitati_stornate_linii, {}.stornari_facturi_linii IN SHARE ROW EXCLUSIVE MODE").format(s,s))
            c.execute(structura_firma().replace("TENANT_PLACEHOLDER",s.as_string(conn)))
            # Numai defectul cunoscut 2×: proveniența o dau liniile imutabile, nu retururile.
            c.execute(sql.SQL("""INSERT INTO {}.z19_corectii_storno
                SELECT q.linie_sursa,q.stornata,v.s FROM {}.cantitati_stornate_linii q
                JOIN (SELECT linie_sursa,sum(cantitate) s FROM {}.stornari_facturi_linii GROUP BY 1) v USING(linie_sursa)
                WHERE q.stornata=2*v.s AND v.s>0 ON CONFLICT DO NOTHING""").format(s,s,s))
            c.execute(sql.SQL("""UPDATE {}.cantitati_stornate_linii q SET stornata=v.s
                FROM (SELECT linie_sursa,sum(cantitate) s FROM {}.stornari_facturi_linii GROUP BY 1) v,
                      {}.z19_corectii_storno a
                WHERE q.linie_sursa=v.linie_sursa AND a.linie_sursa=q.linie_sursa
                  AND a.inainte=q.stornata AND a.dupa=v.s AND q.stornata<>v.s""").format(s,s,s))
            c.execute(sql.SQL("""SELECT q.linie_sursa FROM {}.cantitati_stornate_linii q
                FULL JOIN (SELECT linie_sursa,sum(cantitate) s FROM {}.stornari_facturi_linii GROUP BY 1) v USING(linie_sursa)
                WHERE q.linie_sursa IS NULL OR q.stornata<>coalesce(v.s,0) LIMIT 1""").format(s,s))
            if c.fetchone():
                raise ValueError(f"{schema}: contor de stornare fără reconciliere documentară.")


def revino(conn, scheme=None):
    with conn.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (LOT,))
        for schema in audit_schema._schemele_tenant(c) if scheme is None else scheme:
            s = sql.Identifier(schema)
            c.execute(sql.SQL("LOCK TABLE {}.avansuri_numerar, {}.regularizari_avans_numerar, "
                              "{}.cantitati_stornate_linii IN ACCESS EXCLUSIVE MODE").format(s,s,s))
            c.execute(sql.SQL("""SELECT EXISTS(SELECT 1 FROM {}.avansuri_numerar) OR EXISTS(
                SELECT 1 FROM {}.z19_corectii_storno a LEFT JOIN {}.cantitati_stornate_linii q USING(linie_sursa)
                WHERE q.stornata IS DISTINCT FROM a.dupa)""").format(s,s,s))
            if c.fetchone()[0]:
                raise ValueError(f"{schema}: operații ulterioare; revino pe copia verificată.")
            c.execute(sql.SQL("LOCK TABLE {}.contracte_speciale_persoane IN ACCESS EXCLUSIVE MODE").format(s))
            c.execute(sql.SQL("SELECT EXISTS(SELECT 1 FROM {}.contracte_speciale_persoane) OR "
                              "EXISTS(SELECT 1 FROM {}.inregistrari WHERE baza_cam_stat IS NOT NULL)").format(s,s))
            if c.fetchone()[0]:
                raise ValueError(f"{schema}: note salariale sau speciale după migrare; revino pe copia verificată.")
            c.execute(sql.SQL("DROP TRIGGER cam_contracte_la_validare ON {}.inregistrari").format(s))
            c.execute(sql.SQL("DROP FUNCTION {}.cam_contracte_la_validare()").format(s))
            c.execute(sql.SQL("DROP TRIGGER retineri_contract_la_validare ON {}.inregistrari").format(s))
            c.execute(sql.SQL("DROP FUNCTION {}.retineri_contract_la_validare()").format(s))
            c.execute(sql.SQL("DROP TABLE {}.contracte_speciale_persoane").format(s))
            c.execute(sql.SQL("ALTER TABLE {}.inregistrari DROP COLUMN baza_cam_stat").format(s))
            c.execute(sql.SQL("""UPDATE {}.cantitati_stornate_linii q SET stornata=a.inainte
                FROM {}.z19_corectii_storno a WHERE q.linie_sursa=a.linie_sursa""").format(s,s))
            c.execute(sql.SQL("DROP TABLE {}.regularizari_avans_numerar, {}.avansuri_numerar, {}.z19_corectii_storno").format(s,s,s))
            c.execute(sql.SQL("SELECT EXISTS(SELECT 1 FROM {}.facturi WHERE cont_sold_preluat IS NOT NULL)").format(s))
            if c.fetchone()[0]:
                raise ValueError(f"{schema}: există solduri documentate după migrare.")
            c.execute(sql.SQL("ALTER TABLE {}.facturi DROP COLUMN cont_sold_preluat").format(s))
            c.execute(sql.SQL("SELECT EXISTS(SELECT 1 FROM {}.d300_confirmari_report)").format(s))
            if c.fetchone()[0]:
                raise ValueError(f"{schema}: există confirmări ulterioare de report TVA.")
            c.execute(sql.SQL("DROP TABLE {}.d300_confirmari_report").format(s))
            c.execute(sql.SQL("SELECT EXISTS(SELECT 1 FROM {}.miscari_stoc WHERE intrare_retur_id IS NOT NULL)").format(s))
            if c.fetchone()[0]:
                raise ValueError(f"{schema}: există retururi la furnizori ulterioare migrării.")
            c.execute(sql.SQL("ALTER TABLE {}.miscari_stoc DROP COLUMN intrare_retur_id").format(s))
            c.execute(sql.SQL("ALTER TABLE {}.ajustari_fiscale DROP CONSTRAINT ajustari_fiscale_suma_check, "
                              "ADD CONSTRAINT ajustari_fiscale_suma_check CHECK (suma > 0)").format(s))
            c.execute(sql.SQL("DROP FUNCTION {}.consuma_avans_numerar()").format(s))

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Aplică migrarea Z19 sau revine tranzacțional.")
    grup = parser.add_mutually_exclusive_group()
    grup.add_argument("--revenire", action="store_true")
    grup.add_argument("--verifica", action="store_true", help="numai citire: listează contoarele care ar opri migrarea")
    argumente = parser.parse_args()
    db.init_pool()
    with db.get_conn() as conexiune:
        if argumente.verifica:
            with conexiune.cursor() as c:
                c.execute("SET TRANSACTION READ ONLY")
            gasite = verifica(conexiune)
            for schema, linie, contor, documente in gasite:
                print("%s\tlinia %s\tcontor %s\tdocumente %s" % (schema, linie, contor, documente))
            print("Contoare de lămurit: %d" % len(gasite))
            raise SystemExit(1 if gasite else 0)
        (revino if argumente.revenire else aplica)(conexiune)
        conexiune.commit()
