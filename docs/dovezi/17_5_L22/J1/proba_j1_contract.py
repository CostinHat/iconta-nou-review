"""Proba J1 (AC456 / AC457) prin aplicație, pe copia privată migrată (Postgres local, port 55432, baza «iconta_test» a clusterului privat).
Fără 8019, fără iconta_test real, fără rețea (ANAF simulat gol). Fiecare caz scrie un rând JSON: caz, așteptat, măsurat, verdict."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient

import main
from core import auth_api, db

db.init_pool()
c = TestClient(main.app)
SEF = "dovada.71507@sesiuneab.test"
rez = []


def una(sql, args=()):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, args)
        r = cur.fetchone()
        conn.rollback()
        return r[0] if r else None


def n():
    return una("SELECT count(*) FROM public.jurnal_actiuni")


def caz(nume, asteptat, masurat):
    ok = asteptat == masurat
    rez.append({"caz": nume, "asteptat": asteptat, "masurat": masurat, "verdict": "trece" if ok else "pica"})
    print(json.dumps(rez[-1], ensure_ascii=False), flush=True)


def token(email):
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM public.users WHERE email=%s", (email,))
            uid = cur.fetchone()[0]
        s = auth_api.sesiune_pentru_user(conn, uid)
        conn.rollback()
    return {"Authorization": "Bearer " + (s["token"] if isinstance(s, dict) else s)}, uid


H, uid = token(SEF)
cab = una("SELECT accounting_firm_id FROM public.users WHERE id=%s", (uid,))
tid = una("SELECT id FROM public.tenants WHERE accounting_firm_id=%s AND nume LIKE 'F1 %%' ORDER BY id LIMIT 1", (cab,))

# 1. 50 de intrări eșuate, 20 de cereri anonime, link invalid, resetare pentru adresă necunoscută: zero rânduri
n0 = n()
for i in range(50):
    c.post("/auth/login", json={"email": SEF, "parola": "gresita-%d" % i})
for i in range(20):
    c.post("/tenants/%d/clienti" % tid, json={"nume": "anonim"})
c.post("/public/confirma-email", json={"token": "link-invalid"})
c.post("/auth/reset", json={"email": "nimeni.%d@exemplu.test" % os.getpid()})
caz("A: 50 intrări eșuate + 20 anonime + link invalid + resetare necunoscută", 0, n() - n0)

# 2. consultări individuale, reînnoirea sesiunii, citiri: zero; exportul cabinetului: unul
n0 = n()
c.get("/tenants/%d/clienti" % tid, headers=H)
c.get("/tenants/%d/jurnal-actiuni" % tid, headers=H)
c.post("/auth/reinnoieste", headers=H)
caz("C: consultări, reînnoirea sesiunii, citiri", 0, n() - n0)
n0 = n()
r = c.get("/gdpr/export-cabinet", headers=H)
caz("A(c): exportul cabinetului (HTTP %d)" % r.status_code, 1 if r.status_code == 200 else 0, n() - n0)

# 3. clasa I: 30 de salvări automate ale aceleiași ciorne și 10 notificări citite: zero
n0 = n()
for i in range(30):
    c.put("/tenants/%d/ciorne-formular/emitere" % tid, json={"continut": {"camp": i}}, headers=H)
for i in range(10):
    c.post("/notificari/citit", headers=H)
caz("I: 30 salvări automate + 10 notificări citite", 0, n() - n0)

# 4. o acțiune protejată refuzată unui utilizator autentificat: exact un refuz
n0 = n()
r = c.get("/admin/activitate/cabinete", headers=H)
caz("A(d): refuz pentru utilizator autentificat (HTTP %d)" % r.status_code, 1, n() - n0)

# 5. o fișă creată: un eveniment cu referința documentului; refuzul CUI: zero; aceeași cerere repetată cu același efect refuzat: zero
n0 = n()
from core import identitate as _id
import random
_baza = str(random.randint(1000000, 8999999))
CUI_NOU = next(_baza + str(k) for k in range(10) if _id.valideaza_cui(_baza + str(k))[0])
r = c.post("/tenants/%d/clienti" % tid, json={"nume": "Proba J1 %d SRL" % os.getpid(), "cui": CUI_NOU}, headers=H)
cid = (r.json() or {}).get("client_id")
ev = una("SELECT descriere || ' | ' || coalesce(document_tip,'') || ' ' || coalesce(document_ref,'') FROM public.jurnal_actiuni ORDER BY id DESC LIMIT 1")
caz("D: fișă creată -> un eveniment cu referința (%s)" % ev, 1, n() - n0)
n0 = n()
c.post("/tenants/%d/clienti" % tid, json={"nume": "Gresit", "cui": "40571236"}, headers=H)
caz("D: refuz CUI invalid -> zero evenimente", 0, n() - n0)
n0 = n()
c.put("/tenants/%d/clienti/%s" % (tid, cid), json={"telefon": "0700000000"}, headers=H)
c.put("/tenants/%d/clienti/%s" % (tid, cid), json={"telefon": "0700000000"}, headers=H)
caz("D: două modificări legitime separate -> două evenimente", 2, n() - n0)

# 6. redenumirea operatorului: evenimentul vechi păstrează numele de atunci; codul nu se schimbă
cod = una("SELECT cod FROM public.operatori WHERE cont_id=%s", (uid,))
nume_vechi = una("SELECT nume FROM public.operator_nume WHERE cod=%s AND valabil_pana_la IS NULL", (cod,))
eid = una("SELECT max(id) FROM public.jurnal_actiuni WHERE cod_operator=%s AND firma_id=%s", (cod, tid))
r = c.post("/eu/profil", json={"nume": "Redenumit", "prenume": "Probă"}, headers=H)
vazut = [x for x in c.get("/tenants/%d/jurnal-actiuni" % tid, headers=H).json()["randuri"] if x["id"] == eid]
caz("AC456: codul după redenumire", cod, una("SELECT cod FROM public.operatori WHERE cont_id=%s", (uid,)))
caz("AC457: numele istoric pe evenimentul vechi", nume_vechi, vazut[0]["nume_operator"] if vazut else None)
c.post("/eu/profil", json={"nume": nume_vechi.split(" ", 1)[-1] if nume_vechi else "", "prenume": nume_vechi.split(" ", 1)[0] if nume_vechi else ""},
       headers=H)

# 7. codul propriu în Setări cont
r = c.get("/cod-operator", headers=H)
caz("AC456: Setări cont arată codul propriu", "OP-%06d" % cod, r.json().get("cod"))

# 8. vederile: firma, documentul, cabinetul; PDF-ul aceleiași selecții
r = c.get("/tenants/%d/jurnal-actiuni?document_tip=clienti&document_ref=%s" % (tid, cid), headers=H)
caz("vedere document: evenimentele fișei", True, r.status_code == 200 and all(x["document_ref"] == str(cid) for x in r.json()["randuri"]) and r.json()["total"] >= 1)
r = c.get("/jurnal-actiuni?tenant_id=%d" % tid, headers=H)
caz("vedere cabinet filtrată pe firmă", True, r.status_code == 200 and all(x["tenant_id"] == tid for x in r.json()["randuri"]))
r = c.get("/jurnal-actiuni/pdf?tenant_id=%d" % tid, headers=H)
caz("PDF-ul selecției", "application/pdf", r.headers.get("content-type"))

# 9. un alt cabinet nu vede evenimentele acestui cabinet
alt = una("SELECT u.email FROM public.users u WHERE u.rol='admin_firma' AND u.accounting_firm_id<>%s AND u.activ ORDER BY u.id LIMIT 1", (cab,))
H2, _u2 = token(alt)
r = c.get("/tenants/%d/jurnal-actiuni" % tid, headers=H2)
caz("izolare: firma altui cabinet (HTTP)", 404, r.status_code)
r = c.get("/jurnal-actiuni", headers=H2)
caz("izolare: cabinetul altui cont nu conține firma probei", True, all(x["tenant_id"] != tid for x in r.json()["randuri"]))

# 10. integritatea: rolul aplicației nu modifică și nu șterge un eveniment
import psycopg2
for op in ("UPDATE public.jurnal_actiuni SET descriere='x' WHERE id=%s", "DELETE FROM public.jurnal_actiuni WHERE id=%s"):
    try:
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute(op, (eid,))
        caz("integritate: " + op.split()[0], "refuz de permisiune", "acceptat")
    except psycopg2.errors.InsufficientPrivilege as e:
        caz("integritate: " + op.split()[0], "refuz de permisiune", "refuz de permisiune")

print(json.dumps({"sumar": {"trece": sum(r["verdict"] == "trece" for r in rez), "pica": sum(r["verdict"] == "pica" for r in rez)}}, ensure_ascii=False))
