"""Numai pe restaurarea privată a df70d249, înainte de mutarea facturii. Nu se rulează pe 8019."""
import json
import sys
from pathlib import Path

import conftest
from core import db

repo = Path(conftest.__file__).resolve().parent
sys.path.insert(0, str(repo / 'frontend_test/e2e'))
import curatenie

def stare():
    rezultat = conftest._randuri_orfane()
    assert rezultat is not None, 'Garda nu a putut citi baza'
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT current_database()")
        assert cur.fetchone() == ('iconta_test',)
        cur.execute("SELECT id,nume,schema_name FROM public.tenants WHERE nume LIKE %s ORDER BY id", (curatenie.PREFIX_FIRMA+'%',))
        return rezultat, cur.fetchall()

if __name__ == '__main__':
    initial, firme = stare()
    print('F155 inițial:', json.dumps([initial, firme], ensure_ascii=False))
    assert initial == {'audit_log': 2, 'firma_rezumat': 16}
    assert firme == [(370963,'E2E Probă 6789627 SRL','tenant_9731')]
    curatenie.scoate(db, [(370963,'tenant_9731')])
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("DELETE FROM public.audit_log a WHERE (id,tenant_id) IN ((9596826,370888),(9598051,370903)) AND NOT EXISTS (SELECT FROM public.tenants WHERE id=a.tenant_id)")
        assert cur.rowcount == 2
        cur.execute("DELETE FROM public.firma_rezumat r WHERE tenant_id=ANY(%s) AND NOT EXISTS (SELECT FROM public.tenants WHERE id=r.tenant_id) RETURNING tenant_id", ([370733,370737,370746,370773,370797,370815,370832,370880],))
        ids=[t for (t,) in cur.fetchall()]
        assert len(set(ids))==8 and all(ids.count(t)==2 for t in ids)
        c.commit()
    assert stare()==({},[])
    print('După igienizarea copiei: conftest._randuri_orfane() = {}, firme E2E = []')
