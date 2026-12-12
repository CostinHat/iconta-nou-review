"""[17.5-L22, pct. 4] Proba J1 completată (AC456 / AC457, C350), prin aplicația depozitului curent (cwd), pe copia privată migrată
(Postgres local, baza «iconta_test» a clusterului privat; fără 8019, fără iconta_test real, fără rețea). Un rând JSON pe caz:
caz, așteptat, măsurat, verdict. Completează martorii J1 (proba_j1_contract.py) cu: tranzacția comună și rollback-ul, concurența,
codul păstrat și nerefolosit după ștergerea contului, curățeniile generice ale testelor (C350: user_id / tenant_id / accounting_firm_id),
refuzul UPDATE / DELETE / TRUNCATE, schema migrată (cont_id, firma_id) și evenimentele administratorului platformei."""
import json
import os
import sys
import threading
import uuid

sys.path.insert(0, os.getcwd())
os.environ.setdefault("ICONTA_MEDIU", "test")
from fastapi.testclient import TestClient

import main
from core import auth_api, db, jurnal_actiuni as J

db.init_pool()
SEF = "dovada.71507@sesiuneab.test"
rez = []


def una(q, a=()):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute(q, a)
        r = cur.fetchone()
        conn.rollback()
        return r[0] if r else None


def toate(q, a=()):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute(q, a)
        r = cur.fetchall()
        conn.rollback()
        return r


def scrie(q, a=()):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute(q, a)
        r = cur.fetchone() if cur.description else None
        conn.commit()
        return r


def cui_nou():
    """Un CUI românesc de probă, cu cifra de control calculată (cheia 753217532), absent din clienții firmei."""
    import random
    while True:
        b = str(random.randint(1000000, 9999999))
        k = "753217532"[-len(b):]
        c = (sum(int(x) * int(y) for x, y in zip(b, k)) * 10) % 11 % 10
        v = b + str(c)
        if not una('SELECT 1 FROM "%s".clienti WHERE cui=%%s' % schema, (v,)):
            return v


def caz(nume, asteptat, masurat):
    rez.append({"caz": nume, "asteptat": asteptat, "masurat": masurat, "verdict": "trece" if asteptat == masurat else "pica"})


def tok(uid):
    with db.get_conn() as conn:
        s = auth_api.sesiune_pentru_user(conn, uid)
        conn.commit()
    return {"Authorization": "Bearer " + (s["token"] if isinstance(s, dict) else s)}


ident = toate("select current_database(), inet_server_port()")[0]
if ident[0] != "iconta_test" or ident[1] == 5432:
    raise SystemExit("copia privată nu e cea așteptată: %r" % (ident,))
uid, cab = toate("SELECT id, accounting_firm_id FROM public.users WHERE email=%s", (SEF,))[0]
tid, schema = toate("SELECT id, schema_name FROM public.tenants WHERE accounting_firm_id=%s AND nume='F1 Comert Stoc SRL'", (cab,))[0]
H = tok(uid)
c = TestClient(main.app)
n = lambda: una("SELECT count(*) FROM public.jurnal_actiuni")  # noqa: E731

# 1. Schema migrată (C350): coloanele noi nu poartă numele scanate de curățeniile generice
cols = sorted(r[0] + "." + r[1] for r in toate(
    "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public' AND table_name IN "
    "('operatori','operator_nume','jurnal_actiuni','jurnal_activare') AND column_name IN ('user_id','tenant_id','accounting_firm_id',"
    "'cont_id','firma_id','cabinet_id')"))
caz("schema: cont_id / firma_id / cabinet_id, fără user_id / tenant_id / accounting_firm_id",
    ["jurnal_actiuni.cabinet_id", "jurnal_actiuni.firma_id", "operatori.cont_id"], cols)

# 2. Tranzacția comună: efectul și evenimentul în aceeași tranzacție; rollback-ul nu lasă nici efectul, nici evenimentul
scope = {"type": "http", "method": "POST", "path": "/tenants/%d/clienti" % tid, "path_params": {"tenant_id": str(tid)},
         "route": None}
nume_rb = "Proba J1 rollback " + uuid.uuid4().hex[:6]
n0 = n()
t = J.porneste(scope, {"uid": uid, "rol": "admin_firma", "firm": cab})
try:
    try:
        with db.get_conn(schema) as conn, conn.cursor() as cur:
            cur.execute('INSERT INTO "%s".clienti (nume, cui) VALUES (%%s, %%s)' % schema, (nume_rb, cui_nou()))
            raise RuntimeError("eșec după scriere (rollback)")
    except RuntimeError:
        pass
finally:
    J.opreste(t)
caz("rollback: zero evenimente și zero efect", [0, 0], [n() - n0, una('SELECT count(*) FROM "%s".clienti WHERE nume=%%s' % schema, (nume_rb,))])

# 3. Același efect, confirmat (perechea cazului 2): un singur eveniment, scris de `la_commit` în tranzacția efectului (xmin egal)
nume_ok = "Proba J1 confirmat " + uuid.uuid4().hex[:6]
n0 = n()
t = J.porneste(scope, {"uid": uid, "rol": "admin_firma", "firm": cab})
try:
    with db.get_conn(schema) as conn, conn.cursor() as cur:
        cur.execute('INSERT INTO "%s".clienti (nume, cui) VALUES (%%s, %%s) RETURNING id, xmin::text' % schema, (nume_ok, cui_nou()))
        cid, x_client = cur.fetchone()
finally:
    J.opreste(t)
x_ev = toate("SELECT xmin::text FROM public.jurnal_actiuni ORDER BY id DESC LIMIT 1")[0][0]
caz("tranzacție comună: un eveniment, xmin(eveniment) = xmin(efect)", [1, True], [n() - n0, x_client == x_ev])

# 3b. (C356, consemnare) un use-case care confirmă singur (`conn.commit()` în interiorul lui `db.get_conn`, 66 de locuri în uc_tenants.py):
#     evenimentul se scrie numai la ieșirea din `get_conn`, pe tranzacția rămasă, care nu mai are scrieri
nume_c = "Proba J1 commit explicit " + uuid.uuid4().hex[:6]
n0 = n()
t = J.porneste(scope, {"uid": uid, "rol": "admin_firma", "firm": cab})
try:
    with db.get_conn(schema) as conn, conn.cursor() as cur:
        cur.execute('INSERT INTO "%s".clienti (nume, cui) VALUES (%%s, %%s)' % schema, (nume_c, cui_nou()))
        conn.commit()
finally:
    J.opreste(t)
caz("C356: efect confirmat explicit în use-case -> evenimentul jurnalului (consemnare)", [1, 1],
    [una('SELECT count(*) FROM "%s".clienti WHERE nume=%%s' % schema, (nume_c,)), n() - n0])

# 3c. (C356, pe o rută reală) «Adaugă cont» în Plan de conturi: use-case-ul confirmă singur (uc_tenants.tenant_plan_conturi_adauga)
import random as _r
simb = "4111.%d" % _r.randint(700, 999)
n0 = n()
r = c.post("/tenants/%d/plan-conturi" % tid, json={"simbol": simb, "denumire": "Clienți probă L22"}, headers=H)
caz("C356: POST plan-conturi (commit explicit) -> HTTP 200 și un eveniment (consemnare)", [200, 1],
    [r.status_code, n() - n0])

# 4. Concurență: două creări simultane -> două evenimente distincte, câte unul pe document
n1 = n()
raspunsuri = []


def creeaza(i):
    cl = TestClient(main.app)
    rr = cl.post("/tenants/%d/clienti" % tid, json={"nume": "Proba J1 concurenta %d %s" % (i, uuid.uuid4().hex[:4]), "cui": cui_nou(),
                                                    "oras": "Bucuresti", "judet": "B"}, headers=H)
    raspunsuri.append((rr.status_code, (rr.json() or {}).get("client_id")))


fire = [threading.Thread(target=creeaza, args=(i,)) for i in (1, 2)]
[f.start() for f in fire]
[f.join() for f in fire]
ids = sorted(str(x[1]) for x in raspunsuri)
pe_doc = [una("SELECT count(*) FROM public.jurnal_actiuni WHERE firma_id=%s AND document_ref=%s", (tid, i)) for i in ids]
caz("concurență: 2 creări -> 2 evenimente, câte 1 pe document", [[200, 200], 2, [1, 1]],
    [sorted(x[0] for x in raspunsuri), n() - n1, pe_doc])

# 5. Codul permanent: cont sintetic -> cod nou; eveniment; ștergerea contului prin curățenia generică (C350) -> codul rămâne rezervat,
#    evenimentul rămâne, asocierile cu numele dispar; contul următor primește alt cod (nerefolosit)
email = "j1-l22-%s@prisma-cont.test" % uuid.uuid4().hex[:8]
cab_nou = scrie("INSERT INTO public.accounting_firms (nume) VALUES (%s) RETURNING id", ("Cabinet J1 L22 " + email[7:15],))[0]
uid_nou = scrie("INSERT INTO public.users (email, password_hash, rol, accounting_firm_id, nume, prenume, activ) VALUES "
                "(%s, 'x', 'admin_firma', %s, 'Sintetic', 'J1', true) RETURNING id", (email, cab_nou))[0]
cod = una("SELECT cod FROM public.operatori WHERE cont_id=%s", (uid_nou,))
with db.get_conn() as conn, conn.cursor() as cur:
    ev = J.inregistreaza(cur, felul="PROBA L22", descriere="eveniment de probă al contului sintetic", clasa="A", uid=uid_nou,
                         rol="admin_firma", cabinet_id=cab_nou)
    conn.commit()
# curățenia generică exactă a testelor (e2e_lot72_cont._scoate_cabinetul): orice tabelă publică cu user_id / accounting_firm_id
tab = lambda col: [x[0] for x in toate(  # noqa: E731
    "SELECT c.table_name FROM information_schema.columns c JOIN information_schema.tables t ON t.table_schema = c.table_schema AND "
    "t.table_name = c.table_name AND t.table_type = 'BASE TABLE' WHERE c.table_schema = 'public' AND c.column_name = %s AND "
    "c.table_name NOT IN ('users', 'accounting_firms', 'tenants')", (col,))]
eroare_curatenie = None
try:
    with db.get_conn() as conn, conn.cursor() as cur:
        for tb in tab("user_id"):
            cur.execute('DELETE FROM public."%s" WHERE user_id = ANY(%%s)' % tb, ([uid_nou],))
        cur.execute("DELETE FROM public.users WHERE id = ANY(%s)", ([uid_nou],))
        for tb in tab("accounting_firm_id"):
            cur.execute('DELETE FROM public."%s" WHERE accounting_firm_id = %%s' % tb, (cab_nou,))
        cur.execute("DELETE FROM public.accounting_firms WHERE id = %s", (cab_nou,))
        conn.commit()
except Exception as e:  # noqa: BLE001 — C350: curățenia nu trebuie să cadă
    eroare_curatenie = str(e).splitlines()[0]
caz("C350: curățenia generică pe user_id / accounting_firm_id se încheie", None, eroare_curatenie)
caz("cod rezervat după ștergere (cont_id NULL), eveniment păstrat, fără nume asociate",
    [True, True, 0], [una("SELECT cont_id IS NULL FROM public.operatori WHERE cod=%s", (cod,)) is True,
                      una("SELECT count(*) FROM public.jurnal_actiuni WHERE id=%s AND cod_operator=%s", (ev, cod)) == 1,
                      una("SELECT count(*) FROM public.operator_nume WHERE cod=%s", (cod,))])
uid_urm = scrie("INSERT INTO public.users (email, password_hash, rol, accounting_firm_id, nume, prenume, activ) VALUES "
                "(%s, 'x', 'angajat', %s, 'Sintetic', 'J1b', true) RETURNING id", ("b-" + email, cab))[0]
cod_urm = una("SELECT cod FROM public.operatori WHERE cont_id=%s", (uid_urm,))
caz("codul nu se refolosește: contul următor are cod mai mare", True, bool(cod and cod_urm and cod_urm > cod))
with db.get_conn() as conn, conn.cursor() as cur:   # același drum generic pentru contul al doilea
    for tb in tab("user_id"):
        cur.execute('DELETE FROM public."%s" WHERE user_id = ANY(%%s)' % tb, ([uid_urm],))
    cur.execute("DELETE FROM public.users WHERE id = %s", (uid_urm,))
    conn.commit()

# 6. Curățenia generică pe tenant_id (curatenie.scoate): tabelele publice cu tenant_id nu includ jurnalul
tab_t = [x[0] for x in toate("SELECT c.table_name FROM information_schema.columns c JOIN information_schema.tables t ON t.table_schema = "
                             "c.table_schema AND t.table_name = c.table_name AND t.table_type = 'BASE TABLE' WHERE c.table_schema = 'public' "
                             "AND c.column_name = 'tenant_id' AND c.table_name <> 'tenants'")]
caz("C350: tabelele scanate pe tenant_id nu includ tabelele J1", [], sorted(set(tab_t) & {"jurnal_actiuni", "operatori", "operator_nume",
                                                                                        "jurnal_activare"}))

# 7. Numai adăugare: UPDATE / DELETE / TRUNCATE refuzate rolului aplicației
for op, q in (("UPDATE", "UPDATE public.jurnal_actiuni SET descriere='x' WHERE id=%s" % ev),
              ("DELETE", "DELETE FROM public.jurnal_actiuni WHERE id=%s" % ev),
              ("TRUNCATE", "TRUNCATE public.jurnal_actiuni")):
    try:
        scrie(q)
        m = "permis"
    except Exception as e:  # noqa: BLE001
        m = "refuzat: " + type(e).__name__
    caz("integritate: %s" % op, True, m.startswith("refuzat"))
caz("evenimentul de probă există încă după încercări", 1, una("SELECT count(*) FROM public.jurnal_actiuni WHERE id=%s", (ev,)))

# 8. Administratorul platformei: acțiunea lui asupra unui cabinet se jurnalizează (rol, cabinetul vizat); vederea cabinetului îi e refuzată
sa = toate("SELECT id FROM public.users WHERE rol='superadmin' AND activ ORDER BY id LIMIT 1")
if sa:
    HS = tok(sa[0][0])
    n2 = n()
    de_test = una("SELECT de_test FROM public.accounting_firms WHERE id=%s", (cab,))
    r = TestClient(main.app).post("/admin/cabinete/%d/de-test" % cab, json={"de_test": bool(de_test)}, headers=HS)
    ultim = toate("SELECT rol, cabinet_id, clasa, felul FROM public.jurnal_actiuni ORDER BY id DESC LIMIT 1")[0]
    caz("admin platformă: acțiunea asupra cabinetului -> un eveniment A, cu cabinetul vizat", [True, 1, cab, "A"],
        [r.status_code < 400, n() - n2, ultim[1], ultim[2]])
    rv = TestClient(main.app).get("/jurnal-actiuni", headers=HS)
    caz("admin platformă: vederea cabinetului refuzată (lot dedicat)", True, rv.status_code in (403, 404))
else:
    caz("admin platformă", "cont superadmin în copie", "lipsă")

print("\n".join(json.dumps(x, ensure_ascii=False, default=str) for x in rez))
