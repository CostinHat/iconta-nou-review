"""Verifică martorii pe baza restaurată, cu generatoarele versiunii din PYTHONPATH."""
import json
import psycopg2
from core import control_incrucisat, d406
from core.clienti_api import cheie_partener
from core.erori import RefuzGenerare

def citeste():
    with psycopg2.connect("") as conn:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), nume, schema_name FROM public.tenants WHERE id=105779")
            db, firma, schema = cur.fetchone()
            assert (db, firma, schema) == ("iconta_test", "F1 Comert Stoc SRL", "tenant_9049")
            cur.execute("SET LOCAL search_path TO tenant_9049, public")
            cur.execute("SELECT f.id,c.id FROM facturi f JOIN clienti c ON c.id=f.client_id WHERE f.serie='PROBA155' AND f.numar='1' AND c.nume='Martor Județ F155' AND c.judet IS NULL AND f.tert_judet IS NULL")
            [(factura, client)] = cur.fetchall()
        try:
            control_incrucisat._thunk_d394(conn, schema, 2026, 11)
        except RefuzGenerare as e:
            assert "lipsește județul" in str(e) and "Martor Județ F155 (operațiunea L)" in str(e), str(e)
            assert e.ecran == "clienti" and e.camp_ecran == "partener:%s:judet" % cheie_partener(None, "Martor Județ F155")
            ref = {"firma": firma, "perioada": "11/2026", "nume_partener": "Martor Județ F155", "factura_id": factura,
                   "client_id": client, "destinatie": e.ecran, "camp": e.camp_ecran}
        else:
            raise AssertionError("D394 nu a emis refuzul județului")
        xml, res = d406.genereaza(conn, schema, 2026, 10)
        ids = [row["nota_id"] for row in res.note_terti_fara_partener]
        linii = res.terti_fara_partener
        assert xml and len(linii)>len(ids)>0 and set(ids)=={int(nr) for nr,cont,suma in linii}
        return {"baza": db, "AC325": ref, "AC328": {"firma": firma, "perioada": "10/2026",
                "nr_linii":len(linii), "note_ids": ids}}
if __name__ == "__main__":
    print(json.dumps(citeste(),ensure_ascii=False,indent=2))
