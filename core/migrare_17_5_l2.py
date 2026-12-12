"""17.5-L2 (contractul J1: AC456, AC457). [C350] Coloanele noi se numesc `cont_id` / `firma_id` / `cabinet_id`: curățeniile generice
ale testelor șterg din orice tabelă publică ce are coloana contului sau a firmei în forma veche, iar codul și jurnalul nu se șterg. O singură migrare publică, aditivă, care se poate reaplica fără efect.

Ce aduce:
  - `public.operatori` — codul permanent al fiecărui cont (OP-000001…): unic pe platformă, numeric, din `public.operator_cod_seq` (nu se
    refolosește niciodată), fără nume, e-mail, rol sau cabinet; rămâne rezervat după ștergerea contului (`cont_id` devine NULL);
  - `public.operator_nume` — evidența separată cod → nume, cu perioade de valabilitate (redenumirea închide perioada veche și deschide una
    nouă; ștergerea contului elimină toate asocierile codului cu nume);
  - `public.jurnal_actiuni` — jurnalul acțiunilor, NUMAI ADĂUGARE: rolul aplicației nu are UPDATE / DELETE / TRUNCATE pe el (refuz de
    permisiune), iar un declanșator refuză orice modificare sau ștergere și pentru un rol căruia i s-ar reda dreptul;
  - `public.jurnal_activare` — momentul unic al activării (cu fus orar), același pentru jurnal și pentru cardul „Activitate”.

La prima aplicare: codurile conturilor existente (și ale celor dezactivate încă prezente) se atribuie în ordinea creării (`creat_la`), cu
`id`-ul contului ca departajare; numele valabil de la crearea contului. Reaplicarea nu schimbă coduri, nume sau evenimente.
"""
from core import db

LOT = "17.5-L2"

DDL = """
CREATE SEQUENCE IF NOT EXISTS public.operator_cod_seq AS bigint START WITH 1 MINVALUE 1 NO CYCLE;

CREATE TABLE IF NOT EXISTS public.operatori (
    cod bigint PRIMARY KEY,
    cont_id integer UNIQUE REFERENCES public.users(id) ON DELETE SET NULL,
    atribuit_la timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.operator_nume (
    cod bigint NOT NULL REFERENCES public.operatori(cod),
    nume text NOT NULL,
    valabil_de_la timestamptz NOT NULL,
    valabil_pana_la timestamptz,
    PRIMARY KEY (cod, valabil_de_la),
    CHECK (valabil_pana_la IS NULL OR valabil_pana_la >= valabil_de_la)
);

CREATE TABLE IF NOT EXISTS public.jurnal_actiuni (
    id bigserial PRIMARY KEY,
    moment timestamptz NOT NULL DEFAULT clock_timestamp(),
    autor text NOT NULL CHECK (autor IN ('om', 'sistem', 'asistent_ai')),
    cod_operator bigint REFERENCES public.operatori(cod),
    rol text,
    cabinet_id integer,
    firma_id integer,
    nivel text NOT NULL CHECK (nivel IN ('document', 'firma', 'cabinet', 'platforma')),
    clasa text NOT NULL CHECK (clasa IN ('A', 'D')),
    felul text NOT NULL,
    document_tip text,
    document_ref text,
    descriere text NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_jurnal_actiuni_firma ON public.jurnal_actiuni (firma_id, moment DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_jurnal_actiuni_cabinet ON public.jurnal_actiuni (cabinet_id, moment DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_jurnal_actiuni_document ON public.jurnal_actiuni (firma_id, document_tip, document_ref, moment DESC, id DESC);

CREATE TABLE IF NOT EXISTS public.jurnal_activare (
    id smallint PRIMARY KEY CHECK (id = 1),
    activat_la timestamptz NOT NULL
);

CREATE OR REPLACE FUNCTION public.jurnal_actiuni_numai_adaugare() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
    RAISE EXCEPTION 'jurnalul acțiunilor permite numai adăugare' USING ERRCODE = 'insufficient_privilege';
END
$f$;
DROP TRIGGER IF EXISTS jurnal_actiuni_numai_adaugare ON public.jurnal_actiuni;
CREATE TRIGGER jurnal_actiuni_numai_adaugare BEFORE UPDATE OR DELETE ON public.jurnal_actiuni
    FOR EACH ROW EXECUTE FUNCTION public.jurnal_actiuni_numai_adaugare();
DROP TRIGGER IF EXISTS jurnal_actiuni_fara_golire ON public.jurnal_actiuni;
CREATE TRIGGER jurnal_actiuni_fara_golire BEFORE TRUNCATE ON public.jurnal_actiuni
    FOR EACH STATEMENT EXECUTE FUNCTION public.jurnal_actiuni_numai_adaugare();
REVOKE UPDATE, DELETE, TRUNCATE ON public.jurnal_actiuni FROM PUBLIC;
REVOKE UPDATE, DELETE, TRUNCATE ON public.jurnal_actiuni FROM CURRENT_USER;

-- codul nu se schimbă și nu trece la alt cont; legătura se poate doar rupe (ștergerea contului)
CREATE OR REPLACE FUNCTION public.operatori_cod_permanent() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'codul operatorului rămâne rezervat' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF NEW.cod <> OLD.cod OR (OLD.cont_id IS NOT NULL AND NEW.cont_id IS NOT NULL AND NEW.cont_id <> OLD.cont_id)
       OR (OLD.cont_id IS NULL AND NEW.cont_id IS NOT NULL) THEN
        RAISE EXCEPTION 'codul operatorului nu se modifică' USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN NEW;
END
$f$;
DROP TRIGGER IF EXISTS operatori_cod_permanent ON public.operatori;
CREATE TRIGGER operatori_cod_permanent BEFORE UPDATE OR DELETE ON public.operatori
    FOR EACH ROW EXECUTE FUNCTION public.operatori_cod_permanent();

CREATE OR REPLACE FUNCTION public.operator_nume_cont(u public.users) RETURNS text LANGUAGE sql IMMUTABLE AS $f$
    SELECT NULLIF(btrim(concat_ws(' ', NULLIF(btrim(u.prenume), ''), NULLIF(btrim(u.nume), ''))), '')
$f$;

-- un cont nou își primește codul la înregistrare
CREATE OR REPLACE FUNCTION public.operatori_la_cont_nou() RETURNS trigger LANGUAGE plpgsql AS $f$
DECLARE c bigint;
BEGIN
    c := nextval('public.operator_cod_seq');
    INSERT INTO public.operatori (cod, cont_id, atribuit_la) VALUES (c, NEW.id, now());
    IF public.operator_nume_cont(NEW) IS NOT NULL THEN
        INSERT INTO public.operator_nume (cod, nume, valabil_de_la) VALUES (c, public.operator_nume_cont(NEW), now());
    END IF;
    RETURN NEW;
END
$f$;
DROP TRIGGER IF EXISTS operatori_la_cont_nou ON public.users;
CREATE TRIGGER operatori_la_cont_nou AFTER INSERT ON public.users
    FOR EACH ROW EXECUTE FUNCTION public.operatori_la_cont_nou();

-- redenumirea închide perioada numelui vechi și deschide una nouă (rolul, cabinetul, reactivarea nu ating codul)
CREATE OR REPLACE FUNCTION public.operatori_la_redenumire() RETURNS trigger LANGUAGE plpgsql AS $f$
DECLARE c bigint; n text := public.operator_nume_cont(NEW);
BEGIN
    IF n IS NOT DISTINCT FROM public.operator_nume_cont(OLD) THEN
        RETURN NEW;
    END IF;
    SELECT cod INTO c FROM public.operatori WHERE cont_id = NEW.id;
    IF c IS NULL THEN
        RETURN NEW;
    END IF;
    UPDATE public.operator_nume SET valabil_pana_la = clock_timestamp() WHERE cod = c AND valabil_pana_la IS NULL;
    IF n IS NOT NULL THEN
        INSERT INTO public.operator_nume (cod, nume, valabil_de_la) VALUES (c, n, clock_timestamp());
    END IF;
    RETURN NEW;
END
$f$;
DROP TRIGGER IF EXISTS operatori_la_redenumire ON public.users;
CREATE TRIGGER operatori_la_redenumire AFTER UPDATE OF nume, prenume ON public.users
    FOR EACH ROW EXECUTE FUNCTION public.operatori_la_redenumire();

-- ștergerea contului: codul rămâne rezervat, evenimentele rămân cum au fost scrise, iar asocierile codului cu nume dispar toate
CREATE OR REPLACE FUNCTION public.operatori_la_stergere() RETURNS trigger LANGUAGE plpgsql AS $f$
BEGIN
    DELETE FROM public.operator_nume WHERE cod = (SELECT cod FROM public.operatori WHERE cont_id = OLD.id);
    RETURN OLD;
END
$f$;
DROP TRIGGER IF EXISTS operatori_la_stergere ON public.users;
CREATE TRIGGER operatori_la_stergere BEFORE DELETE ON public.users
    FOR EACH ROW EXECUTE FUNCTION public.operatori_la_stergere();
"""

# conturile existente fără cod, în ordinea creării (departajare: id-ul contului); o reaplicare nu mai găsește niciunul
FARA_COD = """SELECT u.id, u.creat_la, public.operator_nume_cont(u) FROM public.users u
               WHERE NOT EXISTS (SELECT 1 FROM public.operatori o WHERE o.cont_id = u.id) ORDER BY u.creat_la, u.id"""

ACTIVARE = "INSERT INTO public.jurnal_activare (id, activat_la) VALUES (1, now()) ON CONFLICT (id) DO NOTHING"


def aplica(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('migrare_17_5_l2'))")
        cur.execute(DDL)
        cur.execute(FARA_COD)
        for uid, creat_la, nume in cur.fetchall():   # unul câte unul: ordinea codurilor = ordinea creării, nu ordinea unei evaluări în bloc
            cur.execute("INSERT INTO public.operatori (cod, cont_id, atribuit_la) VALUES (nextval('public.operator_cod_seq'), %s, now()) "
                        "RETURNING cod", (uid,))
            cod = cur.fetchone()[0]
            if nume:
                cur.execute("INSERT INTO public.operator_nume (cod, nume, valabil_de_la) VALUES (%s, %s, %s)", (cod, nume, creat_la))
        cur.execute(ACTIVARE)


if __name__ == "__main__":
    db.init_pool()
    with db.get_conn() as conn:
        aplica(conn)
