"""N1. Pe copia de test migrată prin canalul Z3, cu două cabinete create de probă."""
import os
from contextlib import ExitStack
from pathlib import Path
from psycopg2.extensions import parse_dsn
from uuid import uuid4

import pytest
from psycopg2 import errors, sql

from core import db, gdpr_sterge, mediu_test, tenant_provisioning, tenant_stergere
from frontend_test.e2e import curatenie

TABELE = ("audit_cereri", "audit_fise", "ong_repartizari", "productie_legaturi")
CUI = "18547290"


def creeaza(conn, nume, template):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO public.accounting_firms (nume) VALUES (%s) RETURNING id", (nume,))
        cabinet = cur.fetchone()[0]
        cur.execute("INSERT INTO public.users (email,password_hash,nume,rol,accounting_firm_id,activ) "
                    "VALUES (%s,'test','Administrator','admin_firma',%s,true) RETURNING id",
                    (uuid4().hex + "@example.invalid", cabinet))
        user = cur.fetchone()[0]
    firma = tenant_provisioning.provision_tenant(conn, nume, CUI, cabinet, user, template)
    tid = firma["tenant_id"]
    with conn.cursor() as cur:
        cur.execute("INSERT INTO public.audit_fise (tenant_id,exercitiu,auditor,nr_aspaas,contract) "
                    "VALUES (%s,2026,'Auditor sintetic','123','contract de probă')", (tid,))
        cur.execute("INSERT INTO public.audit_cereri (tenant_id,exercitiu,id_cerere,obiect,termen,stare) "
                    "VALUES (%s,2026,%s,'Balanță','2026-12-01','de trimis')", (tid, str(uuid4())))
        cur.execute("INSERT INTO public.ong_repartizari (tenant_id,linie_id,activitate,procent_afsp,temei) "
                    "VALUES (%s,1,'comun',60,'Alocare sintetică')", (tid,))
        cur.execute("INSERT INTO public.productie_legaturi (tenant_id,operatie_tip,operatie_id,sursa_tip,sursa_id,cost,explicatie) "
                    "VALUES (%s,'obtinere',1,'consum',1,12.00,'Cost sintetic')", (tid,))
    return tid, firma["schema_name"], cabinet, nume


def continut(conn, tid):
    with conn.cursor() as cur:
        rezultat = {}
        for tabela in TABELE:
            cur.execute(sql.SQL("SELECT to_jsonb(t) FROM public.{} t WHERE tenant_id=%s").format(
                sql.Identifier(tabela)), (tid,))
            rezultat[tabela] = [row[0] for row in cur.fetchall()]
        return rezultat


@pytest.fixture(scope="module")
def structura_z3():
    """Folosește recepția deja migrată sau o copie. Niciun DDL pe baza comună a porții."""
    from core import migrare_17_5_z3 as migrare
    from core.proba_cluster_n1 import copie_n1

    mediu_test.verifica()
    db.init_pool()
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT current_database(), current_user, current_setting('port')")
        baza, rol, port_primar = cur.fetchone()
        assert baza == "iconta_test" and rol == "iconta_test_user"
        existente = migrare.prezente(cur)
        if existente:
            migrare.verifica(cur)
    destinatie = os.environ.get("ICONTA_N1_DATABASE_URL")
    if existente and not destinatie:
        yield
        return

    with ExitStack() as context:
        proprie = not destinatie
        if proprie:
            director = Path(os.environ.get("BAZA_TEST_DIR") or Path.home() / "backups_test")
            destinatie = context.enter_context(copie_n1(director / "iconta_test.dump"))
        dsn = parse_dsn(destinatie)
        if (set(dsn) - {"host", "user", "port", "dbname", "password"} or
                dsn.get("host") not in {"127.0.0.1", "localhost"} or dsn.get("user") != rol or
                dsn.get("dbname") != baza or not dsn.get("port", "").isdecimal() or
                int(dsn["port"]) == int(port_primar)):
            raise ValueError("N1 cere o copie locală iconta_test pe alt port, cu rolul sintetic.")
        env = context.enter_context(pytest.MonkeyPatch.context())
        for k in list(os.environ):
            if k.startswith("PG") or k in {"DB_HOST", "DB_PORT", "DB_USER", "DB_NAME", "DB_PASSWORD"}:
                env.delenv(k)
        env.setenv("DATABASE_URL", destinatie)
        mediu_test.verifica()
        db.inchide_pool()
        try:
            db.init_pool()
            with db.get_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT current_database(), current_user, inet_server_port(), inet_server_addr()")
                nume, user, port, adresa = cur.fetchone()
                if (nume, user, port) != (baza, rol, int(dsn["port"])) or adresa not in ("127.0.0.1", "::1"):
                    raise ValueError("Poolul N1 nu a ajuns în copia desemnată.")
                if proprie:
                    migrare.aplica(conn)
                else:
                    migrare.verifica(cur)
            yield
        finally:
            db.inchide_pool()
            env.undo()
            db.init_pool()


@pytest.fixture
def pereche(structura_z3):
    mediu_test.verifica()
    db.init_pool()
    template = (Path(__file__).resolve().parents[1] / "tenant_template.sql").read_text()
    firme = []
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            if cur.fetchone()[0] != mediu_test.descrie()["dbname"]:
                pytest.fail("Baza conectată diferă de mediul sintetic verificat")
        for rol in ("țintă", "martor"):
            nume = f"{curatenie.PREFIX_FIRMA} Z3 N1 {rol} {uuid4().hex}"
            firme.append(creeaza(conn, nume, template))
    try:
        yield firme
    finally:
        for tid, schema, cabinet, nume in firme:
            curatenie.scoate(db, [(tid, schema)])
            with db.get_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT 1 FROM public.accounting_firms WHERE id=%s AND nume=%s", (cabinet, nume))
                if cur.fetchone():
                    gdpr_sterge.executa(conn, cabinet, nume, None)
                cur.execute("DELETE FROM public.gdpr_stergeri WHERE cabinet_id=%s", (cabinet,))


@pytest.mark.parametrize("drum", ["scoate_firma", "gdpr_cabinet", "curatenie_e2e"])
def test_AC378_AC857_AC869_stergere_izolata(pereche, drum):
    (tid, schema, cabinet, nume), (martor, schema_martor, _, _) = pereche
    with db.get_conn() as conn:
        initial = continut(conn, martor)
        assert all(len(valori) == 1 for valori in initial.values())
        assert all(len(valori) == 1 for valori in continut(conn, tid).values())
        if drum == "scoate_firma":
            with pytest.raises(ValueError, match="confirmare"):
                tenant_stergere.sterge(conn, tid, "scoatere_firma", None, confirmare="CUI greșit")
            preview = tenant_stergere.previzualizare(conn, tid)
        try:
            if drum == "scoate_firma":
                tenant_stergere.sterge(conn, tid, "scoatere_firma", None, confirmare=CUI)
            elif drum == "gdpr_cabinet":
                gdpr_sterge.executa(conn, cabinet, nume, None)
        except errors.ForeignKeyViolation as exc:
            pytest.fail(f"{drum}: cheia străină împiedică ștergerea firmei: {exc.diag.table_name}")
    if drum == "curatenie_e2e":
        curatenie.scoate(db, [(tid, schema)])
    with db.get_conn() as conn, conn.cursor() as cur:
        assert continut(conn, tid) == dict.fromkeys(TABELE, [])
        assert continut(conn, martor) == initial
        cur.execute("SELECT EXISTS(SELECT 1 FROM public.tenants WHERE id=%s), "
                    "EXISTS(SELECT 1 FROM public.tenants WHERE id=%s), "
                    "to_regnamespace(%s) IS NULL, to_regnamespace(%s) IS NOT NULL", (tid, martor, schema, schema_martor))
        assert cur.fetchone() == (False, True, True, True)
        cur.execute("SELECT EXISTS(SELECT 1 FROM public.accounting_firms WHERE id=%s)", (cabinet,))
        assert cur.fetchone()[0] == (drum != "gdpr_cabinet")
    if drum == "scoate_firma":
        assert {t: preview["randuri_de_sters"].get(t) for t in TABELE} == dict.fromkeys(TABELE, 1)
        assert set(("1 cerere a auditorului", "1 fișă de audit", "1 repartizare pe activități",
                    "1 legătură de cost de producție")) <= set(preview["ce_dispare"])
