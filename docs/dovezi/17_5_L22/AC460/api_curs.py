"""[17.5-L22, AC460] API public v1, emitere în valută, prin HTTP în proces (FastAPI TestClient pe `main.app` al depozitului dat), pe o copie
privată Postgres a copiei de test, cu transportul BNR SIMULAT indisponibil (nicio cerere spre bnr.ro; pe 8019 serverul de test ar descărca
cursul real). Cazuri, pe F1, 20.11.2026: EUR fără curs -> 422 + CURS_INDISPONIBIL; monedă necunoscută (XQZ) -> diagnostic distinct;
EUR cu cursul de probă 5,3442 din 19.11.2026 (numai pe copie) -> o singură factură. Facturile și notele se numără înainte / după fiecare cerere.
Uz: DATABASE_URL=<copia privată> python api_curs.py <depozit> <ieșire.json>"""
import json, os, sys
from pathlib import Path
rad, iesire = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
os.environ.setdefault("ICONTA_MEDIU", "test")
sys.path.insert(0, str(rad)); os.chdir(rad)
import psycopg2
u = os.environ["DATABASE_URL"]
cx = psycopg2.connect(u); cx.autocommit = True; cur = cx.cursor()
cur.execute("select current_database(), host(inet_server_addr()), inet_server_port()")
ident = cur.fetchone()
if ident[0] != "iconta_test" or ident[2] == 5432:
    raise SystemExit("Copia privată nu e cea așteptată: %r" % (ident,))
cur.execute("select id, schema_name, accounting_firm_id from public.tenants where nume='F1 Comert Stoc SRL'")
tid, schema, firm = cur.fetchone()
from core import curs_bnr
def _fara_retea(*a, **k):
    raise OSError("transport BNR simulat: indisponibil (proba L22)")
curs_bnr._descarca = _fara_retea
try:
    from core import uc_curs_bnr
    if hasattr(uc_curs_bnr, "_descarca"):
        uc_curs_bnr._descarca = _fara_retea
except ImportError:
    pass
import urllib.request as _ur
_ur.urlopen = _fara_retea   # orice alt drum spre rețea în proces
import main
from fastapi.testclient import TestClient
from core import api_public, db
db.init_pool()
with db.get_conn() as conn:
    cheie = api_public.genereaza(conn, firm, "Probă L22 AC460")["cheie"]
    conn.commit()
cl = TestClient(main.app)
def numara():
    cur.execute('select (select count(*) from "%s".facturi), (select count(*) from "%s".inregistrari)' % (schema, schema)); return cur.fetchone()
def emite(moneda):
    corp = {"data_emitere": "2026-11-20", "tert_nume": "PARTENER PROBA SRL", "tert_cui": "14399840", "tert_adresa": "Str. Test 1, București",
            "moneda": moneda, "linii": [{"descriere": "Servicii de probă", "cantitate": 1, "pret_unitar": 100, "cota_tva": 21, "um": "buc"}]}
    r = cl.post("/api/v1/firme/%d/facturi" % tid, json=corp, headers={"X-Api-Key": cheie})
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, r.text
cur.execute("select data, curs from public.curs_bnr_zilnic where moneda='EUR' order by data"); eur = cur.fetchall()
rez = {"copie": ident, "firma": "F1 Comert Stoc SRL", "tenant": tid, "data": "20.11.2026"}
try:
    # EUR rămâne în nomenclatorul cache-ului (un rând sintetic DUPĂ data facturii, 01.12.2026), fără niciun curs la sau înainte de 20.11.2026:
    # cu BNR indisponibil, cursul monedei recunoscute nu se poate afla (cazul contractului), fără să devină «monedă necotată»
    cur.execute("delete from public.curs_bnr_zilnic where moneda='EUR'")
    cur.execute("insert into public.curs_bnr_zilnic (data, moneda, curs) values ('2026-12-01', 'EUR', 5.0)")
    n0 = numara(); rez["EUR_fara_curs"] = emite("EUR"); n1 = numara()
    rez["XQZ_necunoscuta"] = emite("XQZ"); n2 = numara()
    cur.execute("insert into public.curs_bnr_zilnic (data, moneda, curs) values ('2026-11-19', 'EUR', 5.3442)")
    rez["EUR_cu_curs"] = emite("EUR"); n3 = numara()
finally:
    cur.execute("delete from public.curs_bnr_zilnic where moneda='EUR'")
    cur.executemany("insert into public.curs_bnr_zilnic (data, moneda, curs) values (%s, 'EUR', %s)", eur)
rez["facturi_note"] = {"inainte": n0, "dupa_EUR_fara_curs": n1, "dupa_XQZ": n2, "dupa_EUR_cu_curs": n3}
st, c = rez["EUR_fara_curs"]; st2, c2 = rez["XQZ_necunoscuta"]
verd = {
  "EUR fără curs: HTTP 422 cu CURS_INDISPONIBIL în corpul structurat": st == 422 and '"CURS_INDISPONIBIL"' in json.dumps(c),
  "XQZ: refuz distinct (422, fără CURS_INDISPONIBIL)": st2 == 422 and "CURS_INDISPONIBIL" not in json.dumps(c2) and json.dumps(c2) != json.dumps(c),
  "zero documente la refuzuri": n1 == n0 and n2 == n0,
  "EUR cu curs: o singură factură": rez["EUR_cu_curs"][0] in (200, 201) and n3[0] == n0[0] + 1,
}
rez["verificari"] = verd; rez["VERDICT"] = "trece" if all(verd.values()) else "pica"
iesire.parent.mkdir(parents=True, exist_ok=True)
iesire.write_text(json.dumps(rez, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(json.dumps(rez, ensure_ascii=False, default=str)[:2500])
