"""[17.5-K56, REVENIRE.md «Calificarea pauzei 75 pe copie»] Stările native ale canalului (migrari_registru.evalueaza + decizie_plan, aceleași
funcții ca la publicare), pe conexiunea explicită a copiei iconta_test, cu planul citit din obiectele Git (reguli_publicare_migrare.plan_din_git).
Uz (din rădăcina worktree-ului, sub lacăt, cu PG* ale copiei): python califica_pauza.py <C> <E publicat> <eticheta> -> o linie JSON."""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
import psycopg2

import reguli_publicare_migrare as R
from core import migrari_registru as M

C, E, ET = sys.argv[1:4]
plan = R.plan_din_git(os.getcwd(), "17.5-K56", C, C, E)
with psycopg2.connect(host=os.environ["PGHOST"], dbname="iconta_test", user="iconta_test_user") as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT current_database(), current_user")
        ident = cur.fetchone()
    ev = M.evalueaza(C, conn, plan)
    stare, motiv = M.decizie_plan(ev, plan)
print(json.dumps(dict(eticheta=ET, baza=ident, plan=dict(fisier=plan.fisier, digest=plan.digest, c=plan.c, e=plan.e),
                      stare=stare, motiv=motiv, lipsa=ev.get("lipsa"), randuri=ev.get("randuri"), schema=ev.get("schema"),
                      scheme=len(ev.get("scheme") or []), drift_firme=len(ev.get("drift") or {})), ensure_ascii=False, default=str))
