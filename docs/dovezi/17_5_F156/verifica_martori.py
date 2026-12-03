"""Verifică martorii pe baza restaurată, cu generatoarele versiunii din PYTHONPATH."""
import json
import os
import psycopg2
from core import control_incrucisat, d406
from core.clienti_api import cheie_partener
from core.erori import RefuzGenerare

def citeste():
    import conftest
    assert conftest._randuri_orfane() == {}, "Garda nativă trebuie să citească zero orfani"

    with psycopg2.connect(os.environ.get("DATABASE_URL") or "") as conn:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.tenants WHERE nume LIKE 'E2E Probă%'")
            assert cur.fetchone() == (0,), "Firma sintetică de test nu aparține snapshotului"
            cur.execute("SELECT current_database(), nume, schema_name FROM public.tenants WHERE id=105785")
            db, firma, schema = cur.fetchone()
            assert (db, firma, schema) == ("iconta_test", "F6 Migrare Test SRL", "tenant_9055")
            cur.execute("SET LOCAL search_path TO tenant_9055, public")
            cur.execute("SELECT f.id,c.id FROM facturi f JOIN clienti c ON c.id=f.client_id WHERE f.serie='PROBA156' AND f.numar='1' AND c.nume='Martor Județ F156' AND f.data_emitere=DATE '2026-11-02' AND f.data_scadenta=DATE '2026-12-02' AND c.judet IS NULL AND f.tert_judet IS NULL")
            [(factura, client)] = cur.fetchall()
        try:
            control_incrucisat._thunk_d394(conn, schema, 2026, 11)
        except RefuzGenerare as e:
            assert "lipsește județul" in str(e) and "Martor Județ F156 (operațiunea L)" in str(e), str(e)
            assert e.ecran == "clienti" and e.camp_ecran == "partener:%s:judet" % cheie_partener(None, "Martor Județ F156")
            ref = {"firma": firma, "perioada": "11/2026", "nume_partener": "Martor Județ F156", "factura_id": factura,
                   "client_id": client, "destinatie": e.ecran, "camp": e.camp_ecran}
        else:
            raise AssertionError("D394 nu a emis refuzul județului")
        with conn.cursor() as cur:
            cur.execute("SELECT nume, schema_name FROM public.tenants WHERE id=105779")
            firma, schema = cur.fetchone()
            assert (firma,schema)==("F1 Comert Stoc SRL","tenant_9049")
            cur.execute("SET LOCAL search_path TO tenant_9049, public")
            cur.execute("SELECT count(*) FROM tenant_9049.facturi WHERE data_emitere >= DATE '2026-11-01' AND data_emitere < DATE '2026-12-01'")
            assert cur.fetchone()==(0,), "Istoricul F1 11/2026 trebuie să fie gol"
        xml, res = d406.genereaza(conn, schema, 2026, 10)
        ids = [row["nota_id"] for row in res.note_terti_fara_partener]
        linii = res.terti_fara_partener
        assert xml and len(linii)>len(ids)>0 and set(ids)=={int(nr) for nr,cont,suma in linii}
        assert len(linii)==8 and set(ids)=={114,115,116,117,121,122}
        return {"baza": db, "AC325": ref, "AC328": {"firma": firma, "perioada": "10/2026",
                "nr_linii":len(linii), "note_ids": ids}}
if __name__ == "__main__":
    print(json.dumps(citeste(),ensure_ascii=False,indent=2))
