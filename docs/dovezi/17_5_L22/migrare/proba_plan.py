"""[17.5-L22, pct. 7] Planul migrării L22 recunoscut de canal, pe copii private ale lui S8 (Postgres local, fără producție, fără 8019).
Planul se citește din obiectele Git (`reguli_publicare_migrare.plan_din_git`: declarația docs/dovezi/17_5_L22/migrare_asteptata.json pe C,
digestul fișierului, apartenența la lot), iar starea fiecărei copii se judecă cu `migrari_registru.evalueaza` + `decizie_plan`, aceleași
funcții ca la publicare. Stări: schema inițială -> asteapta_migrare; o tabelă a migrării deja creată -> refuz; digest declarat greșit -> refuz;
schema completă cu rândul exact (fișier, amprentă, rulata, E) -> pregatit; schema completă fără rândul exact -> refuz.
Apoi: două aplicări independente (coduri identice, departajarea după id la același moment de creare) și reaplicarea fără efect.
Uz (din depozit): python proba_plan.py <C> <baza publicată> <url cluster privat fără numele bazei> <ieșire.json>"""
import dataclasses
import json
import os
import subprocess
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
import psycopg2

import reguli_publicare_migrare as R
from core import migrari_registru as M

C, BAZA, URL, IESIRE = sys.argv[1:5]
REPO = os.getcwd()
PG = ["psql", URL + "/postgres", "-XAtq", "-v", "ON_ERROR_STOP=1", "-c"]
rez = {"C": C, "baza": BAZA}


#: migrările anterioare lotului, înregistrate pe producție, dar absente din registrul copiei S8 (măsurat: `nerulate` pe copia S8 le numește);
#: în copiile probei ele se MARCHEAZĂ numai în registru (fără DDL), ca punctul de plecare să fie al producției
ANTERIOARE = ("core/migrare_bon_cui_cumparator.py", "core/migrare_securitate_s8.py", "core/migrare_sesiuni_revocate.py",
              "core/migrare_tara_partener.py")


def baza_noua(nume):
    subprocess.run(PG + ["DROP DATABASE IF EXISTS %s" % nume], check=True)
    subprocess.run(PG + ["CREATE DATABASE %s TEMPLATE l22_s8 OWNER iconta_test_user" % nume], check=True)
    url = URL.replace("postgres@", "iconta_test_user:x@") + "/" + nume
    with psycopg2.connect(url) as cx, cx.cursor() as cur:
        for f in ANTERIOARE:
            M.inregistreaza(cur, f, M.amprenta(subprocess.run(["git", "show", "%s:%s" % (C, f)], capture_output=True, text=True,
                                                              check=True).stdout), "marcata", commit=BAZA,
                            motiv="proba L22: registrul copiei S8 adus la starea producției")
    return url


def migreaza(url):
    env = dict(os.environ, DATABASE_URL=url, DB_NAME=url.rsplit("/", 1)[1])
    p = subprocess.run([sys.executable, "-m", "core.migrari_registru", "ruleaza", "core/migrare_17_5_l2.py"], env=env, capture_output=True,
                       text=True, cwd=REPO)
    return p.returncode, (p.stdout + p.stderr).strip().splitlines()[-1:]


def judeca(url, plan):
    with psycopg2.connect(url) as conn:
        ev = M.evalueaza(C, conn, plan)
        return list(M.decizie_plan(ev, plan))


plan = R.plan_din_git(REPO, "17.5-L22", C, C, BAZA)
rez["plan"] = dataclasses.asdict(plan) if dataclasses.is_dataclass(plan) else str(plan)

u = baza_noua("l22_plan_init")
rez["schema initiala"] = judeca(u, plan)

u = baza_noua("l22_plan_partial")
with psycopg2.connect(u) as cx, cx.cursor() as cur:
    cur.execute("CREATE SEQUENCE public.operator_cod_seq AS bigint START WITH 1 MINVALUE 1 NO CYCLE")
    cur.execute("CREATE TABLE public.operatori (cod bigint PRIMARY KEY, cont_id integer UNIQUE REFERENCES public.users(id) ON DELETE SET NULL, "
                "atribuit_la timestamptz NOT NULL DEFAULT now())")
rez["stare partiala (operatori creata)"] = judeca(u, plan)

gresit = dataclasses.replace(plan, digest="0" * 64)
rez["digest declarat gresit (schema initiala)"] = judeca(baza_noua("l22_plan_digest"), gresit)

u1 = baza_noua("l22_m1")
rez["aplicarea 1"] = migreaza(u1)
with psycopg2.connect(u1) as cx, cx.cursor() as cur:   # rândul exact al publicării: commitul E = C (operația canalului scrie E)
    cur.execute("UPDATE public.migrari_rulate SET commit=%s WHERE fisier=%s", (C, plan.fisier))
rez["schema completa, rand exact"] = judeca(u1, plan)
with psycopg2.connect(u1) as cx, cx.cursor() as cur:
    cur.execute("UPDATE public.migrari_rulate SET commit=%s WHERE fisier=%s", (BAZA, plan.fisier))
rez["schema completa, rand cu alt E"] = judeca(u1, plan)
with psycopg2.connect(u1) as cx, cx.cursor() as cur:
    cur.execute("UPDATE public.migrari_rulate SET commit=%s WHERE fisier=%s", (C, plan.fisier))

u2 = baza_noua("l22_m2")
rez["aplicarea 2"] = migreaza(u2)
Q = ("SELECT string_agg(cod || ':' || coalesce(cont_id::text, '-'), ',' ORDER BY cod) FROM public.operatori",
     "SELECT md5(string_agg(cod || '|' || nume || '|' || valabil_de_la::text, ',' ORDER BY cod, valabil_de_la)) FROM public.operator_nume",
     "SELECT count(*) FROM public.jurnal_actiuni")


def amprente(url):
    with psycopg2.connect(url) as cx, cx.cursor() as cur:
        out = []
        for q in Q:
            cur.execute(q)
            out.append(cur.fetchone()[0])
        return out


a1, a2 = amprente(u1), amprente(u2)
rez["doua aplicari independente: coduri si nume identice"] = a1[:2] == a2[:2]
with psycopg2.connect(u1) as cx, cx.cursor() as cur:
    cur.execute("SELECT u.creat_la, array_agg(o.cod ORDER BY u.id), array_agg(u.id ORDER BY u.id) FROM public.users u JOIN public.operatori o "
                "ON o.cont_id = u.id GROUP BY u.creat_la HAVING count(*) > 1 ORDER BY count(*) DESC LIMIT 1")
    m = cur.fetchone()
    rez["acelasi moment de creare: conturi, coduri (ordinea id-ului)"] = [str(m[0]), m[2], m[1], m[1] == sorted(m[1])] if m else None
    cur.execute("SELECT count(*) FROM public.users u LEFT JOIN public.operatori o ON o.cont_id = u.id WHERE o.cod IS NULL")
    rez["conturi fara cod"] = cur.fetchone()[0]
rez["reaplicare pe m1"] = migreaza(u1)
rez["reaplicare: amprente identice (coduri, nume, evenimente)"] = amprente(u1) == a1
rez["schema completa dupa reaplicare"] = judeca(u1, plan)
json.dump(rez, open(IESIRE, "w"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(rez, ensure_ascii=False, default=str)[:3000])
