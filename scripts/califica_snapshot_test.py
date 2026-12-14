"""califica_snapshot_test.py — AC810 (17.5-U756, C364): calificarea unei copii de test al cărei registru de migrări e incomplet.

DE CE. Snapshoturile aprobate (snapshot_17_5_L22 b5e1def9, snapshot_17_5_K56_C f16f7faf) nu au în `public.migrari_rulate` rândurile a patru
migrări istorice (bon_cui_cumparator, securitate_s8, sesiuni_revocate, tara_partener), deși efectul lor e în schemă. Pe copia brută
canalul unei migrări declarate dă corect «refuz: altă migrare restantă», iar pauza 75 nu se poate califica. Până acum rândurile se
marcau de mână, la fiecare lot, fără dovada efectului. Utilitarul face calificarea o singură dată pe o generație nouă și numai pe dovezi:
  1. amprenta sursei aprobate (înainte și după: sursa nu se schimbă);
  2. restaurarea sursei în baza profilului (identitatea iconta_test / iconta_test_user / loopback / ICONTA_MEDIU=test), prin baza_test.sh;
  3. pentru fiecare migrare nerulată a commitului curent: martorii efectului (MARTORI), schemă cu schemă; «aplicata» numai cu toți martorii
     prezenți, «partiala» / «absenta» / «nedovedibila» (fără martori declarați) altfel — acestea NU se marchează;
  4. marcarea (fel «marcata») numai a celor dovedite, cu SHA-ul complet al commitului și motivul cu trasabilitate la sursă (cale + sha256);
     marcarea e idempotentă (cheia fișier + amprentă): a doua calificare nu adaugă rânduri;
  5. salvarea copiei calificate într-o generație NOUĂ (baza_test.sh salveaza --destinatie, AC756) și recipisa JSON lângă ea.
Orice operație nedovedită = ieșire 1, fără marcaj și fără generație: verdictul numește operația și martorul care lipsește.

Comenzi (rulate din rădăcina depozitului):
  califica_snapshot_test.py stare    --profil <env>                                   -> starea fiecărei migrări nerulate (fără scrieri)
  califica_snapshot_test.py califica --profil <env> --sursa <dir|dump> --sha256 <h> --destinatie <dir nou> [--operatii f1,f2]
  califica_snapshot_test.py pauza    --profil <env> --lot <lot> --candidat <C> --e <E> --baza <B>   -> 75 = așteaptă migrarea declarată,
                                       0 = pregătit (rândul exact cu SHA-ul complet al lui E), 1 = refuz (motivul), 2 = nu se poate ști
  califica_snapshot_test.py recipisa --recipisa <json> --commit <sha complet>          -> 0 numai dacă recipisa e pentru exact acest commit
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RAD, os.path.join(RAD, "scripts")]

#: martorii efectului fiecărei migrări istorice (pe fiecare schemă de firmă care are tabelul, sau pe public).
#: coloană: (tabel, coloană, tip, nulabil, implicit); tabel public: (tabel, {coloană: (tip, nulabil)}); index public: nume.
MARTORI = {
    "core/migrare_bon_cui_cumparator.py": dict(firma=[("bonuri", "cui_cumparator", "text", "YES", None)]),
    "core/migrare_tara_partener.py": dict(firma=[("clienti", "tara", "text", "YES", None)]),
    "core/migrare_securitate_s8.py": dict(public_tabele=[
        ("factor_cabinet", {"user_id": ("bigint", "NO"), "secret_sigilat": ("text", "YES"), "generatie": ("text", "NO"),
                            "ultim_pas": ("bigint", "NO"), "rezerve": ("ARRAY", "NO")}),
        ("livrari_tranzactionale", {"id": ("bigint", "NO"), "furnizor": ("text", "NO"), "referinta": ("text", "YES"), "cerere": ("text", "YES"),
                                    "stare": ("text", "NO"), "continut": ("bytea", "YES"), "creat_la": ("timestamp with time zone", "NO"),
                                    "control_la": ("timestamp with time zone", "NO")})],
        public_indexuri=["ix_livrari_control"]),
    "core/migrare_sesiuni_revocate.py": dict(public_tabele=[
        ("sesiuni_revocate", {"amprenta": ("text", "NO"), "expira_la": ("timestamp with time zone", "NO")})],
        public_indexuri=["ix_sesiuni_revocate_expira"]),
}
ISTORICE = tuple(MARTORI)


def _sha256(cale):
    h = hashlib.sha256()
    with open(cale, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _git(*a):
    return subprocess.run(("git",) + a, cwd=RAD, capture_output=True, text=True, check=True).stdout.strip()


def citeste_profil(cale):
    env = {}
    for ln in open(cale, encoding="utf-8").read().splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, v = ln.split("=", 1)
            env[k.replace("export ", "").strip()] = v.strip().strip("'\"")
    return env


def conectare(profil):
    import psycopg2
    p = citeste_profil(profil)
    if p.get("ICONTA_MEDIU") != "test" or p.get("DB_NAME") != "iconta_test" or p.get("DB_HOST") not in ("localhost", "127.0.0.1", "::1"):
        raise SystemExit("REFUZ: profilul %s nu e un profil de test pe loopback cu baza iconta_test" % profil)
    conn = psycopg2.connect(host=p["DB_HOST"], port=p.get("DB_PORT", "5432"), dbname=p["DB_NAME"], user=p["DB_USER"],
                            password=p.get("DB_PASSWORD"), connect_timeout=5)
    with conn.cursor() as cur:
        cur.execute("SELECT current_database(), current_user")
        if cur.fetchone()[0] != "iconta_test":
            raise SystemExit("REFUZ: conexiunea profilului nu e pe iconta_test")
    return conn


def martori_operatie(cur, fisier, scheme):
    """(stare, prezenti, lipsa) pentru o migrare: «aplicata» numai cu toți martorii; «absenta» fără niciunul; «partiala» altfel;
    «nedovedibila» fără martori declarați (nu se marchează niciodată)."""
    m = MARTORI.get(fisier)
    if m is None:
        return "nedovedibila", [], ["fără martori declarați în MARTORI pentru %s" % fisier]
    prezenti, lipsa = [], []
    for tabel, col, tip, nul, implicit in m.get("firma", []):
        for s in scheme:
            cur.execute("SELECT to_regclass(%s) IS NOT NULL", ('"%s".%s' % (s, tabel),))
            if not cur.fetchone()[0]:
                continue
            cur.execute("SELECT data_type, is_nullable, column_default FROM information_schema.columns WHERE table_schema=%s "
                        "AND table_name=%s AND column_name=%s", (s, tabel, col))
            r = cur.fetchone()
            (prezenti if r == (tip, nul, implicit) else lipsa).append(
                "%s.%s.%s %s" % (s, tabel, col, "prezentă" if r == (tip, nul, implicit) else ("absentă" if r is None else "cu altă definiție %r" % (r,))))
    for tabel, coloane in m.get("public_tabele", []):
        cur.execute("SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema='public' AND table_name=%s",
                    (tabel,))
        are = {c: (t, n) for c, t, n in cur.fetchall()}
        for c, def_ in coloane.items():
            (prezenti if are.get(c) == def_ else lipsa).append(
                "public.%s.%s %s" % (tabel, c, "prezentă" if are.get(c) == def_ else ("absentă" if c not in are else "cu altă definiție %r" % (are[c],))))
    for ix in m.get("public_indexuri", []):
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", ("public.%s" % ix,))
        if cur.fetchone()[0]:
            prezenti.append("index public.%s prezent" % ix)
        else:
            lipsa.append("index public.%s absent" % ix)
    if not prezenti and not lipsa:
        return "absenta", [], ["niciun obiect al migrării (tabelul țintă lipsește din toate schemele)"]
    if not lipsa:
        return "aplicata", prezenti, []
    return ("absenta" if not prezenti else "partiala"), prezenti, lipsa


def stare_copie(conn, commit, operatii=None):
    from core import migrari_registru as MR
    from core import audit_schema as AU
    with conn.cursor() as cur:
        lipsa = MR.nerulate(cur, MR.migrari_la_commit(commit))
        scheme = AU._schemele_tenant(cur)
        out = []
        for fisier, amp in lipsa:
            if operatii is not None and fisier not in operatii:
                out.append(dict(fisier=fisier, amprenta=amp, stare="neeligibila", prezenti=0, lipsa=["nu e printre operațiile calificate"]))
                continue
            st, pr, li = martori_operatie(cur, fisier, scheme)
            out.append(dict(fisier=fisier, amprenta=amp, stare=st, prezenti=len(pr), martori=pr, lipsa=li))
    conn.rollback()
    return out


def cmd_stare(a):
    commit = _git("rev-parse", "--verify", "HEAD^{commit}")
    conn = conectare(a.profil)
    try:
        st = stare_copie(conn, commit, set(ISTORICE))
    finally:
        conn.close()
    print(json.dumps(dict(commit=commit, operatii=[{k: v for k, v in o.items() if k != "martori"} for o in st]), ensure_ascii=False, indent=1))
    return 0 if all(o["stare"] == "aplicata" for o in st if o["stare"] != "neeligibila") else 1


def _restaureaza(profil, sursa_dir, jurnal):
    p = citeste_profil(profil)
    prof_tmp = os.path.join(jurnal, "profil_restaurare.env")
    with open(prof_tmp, "w", encoding="utf-8") as f:
        for k, v in p.items():
            if k != "BAZA_TEST_DIR":
                f.write("%s=%s\n" % (k, v))
        f.write("BAZA_TEST_DIR=%s\n" % sursa_dir)
    env = dict(os.environ, BAZA_TEST_ENV=prof_tmp, E2E_TEMP=os.path.join(jurnal, "e2e_temp"), TMPDIR=jurnal)
    env.pop("BAZA_TEST_DIR", None)
    r = subprocess.run(["sh", os.path.join(RAD, "scripts", "baza_test.sh"), "restaureaza", "--fara-lucrator"], cwd=RAD, env=env,
                       capture_output=True, text=True)
    open(os.path.join(jurnal, "restaurare.log"), "w", encoding="utf-8").write(r.stdout + r.stderr)
    return r.returncode


def cmd_califica(a):
    commit = _git("rev-parse", "--verify", "HEAD^{commit}")
    sursa = a.sursa if a.sursa.endswith(".dump") else os.path.join(a.sursa, "iconta_test.dump")
    sursa_dir = os.path.dirname(os.path.abspath(sursa))
    dest = os.path.abspath(a.destinatie)
    if os.path.lexists(os.path.join(dest, "iconta_test.dump")) or os.path.lexists(os.path.join(dest, "calificare.json")):
        print("REFUZ: destinația %s nu e o generație nouă" % dest)
        return 1
    sha0 = _sha256(sursa)
    if sha0 != a.sha256:
        print("REFUZ: amprenta sursei %s este %s, nu %s (sursa aprobată nu se confirmă)" % (sursa, sha0, a.sha256))
        return 1
    jurnal = os.path.join(os.path.dirname(dest), "." + os.path.basename(dest) + ".jurnal")
    os.makedirs(jurnal, exist_ok=True)
    rc = _restaureaza(a.profil, sursa_dir, jurnal)
    if rc != 0:
        print("REFUZ: restaurarea sursei a eșuat (rc %d, %s/restaurare.log)" % (rc, jurnal))
        return 1
    operatii = set(a.operatii.split(",")) if a.operatii else set(ISTORICE)
    conn = conectare(a.profil)
    try:
        st = stare_copie(conn, commit, operatii)
        nedovedite = [o for o in st if o["stare"] not in ("aplicata", "neeligibila")]
        if nedovedite:
            for o in nedovedite:
                print("REFUZ: %s %s — martor lipsă: %s" % (o["fisier"], o["stare"], "; ".join(o["lipsa"][:5])))
            print("nicio operație marcată, nicio generație salvată")
            json.dump(dict(rezultat="refuz", commit=commit, sursa=sursa, sursa_sha256=sha0, operatii=st), open(
                os.path.join(jurnal, "verdict.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            return 1
        from core import migrari_registru as MR
        marcate = []
        with conn.cursor() as cur:
            for o in st:
                if o["stare"] != "aplicata":
                    continue
                motiv = ("calificare AC810 pe copie: efect dovedit (%d martori) din snapshotul %s sha256 %s; rândul istoric lipsea din registrul "
                         "snapshotului (C364)" % (o["prezenti"], sursa, sha0))
                cur.execute("SELECT count(*) FROM public.migrari_rulate WHERE fisier=%s AND amprenta=%s", (o["fisier"], o["amprenta"]))
                exista = cur.fetchone()[0]
                MR.inregistreaza(cur, o["fisier"], o["amprenta"], "marcata", commit, motiv)
                marcate.append(dict(fisier=o["fisier"], amprenta=o["amprenta"], commit=commit, nou=not exista, martori=o["martori"]))
        conn.commit()
        dupa = stare_copie(conn, commit, operatii)
    finally:
        conn.close()
    env = dict(os.environ)
    env.pop("BAZA_TEST_DIR", None)
    env["BAZA_TEST_ENV"] = a.profil
    r = subprocess.run(["sh", os.path.join(RAD, "scripts", "baza_test.sh"), "salveaza", "--destinatie", dest], cwd=RAD, env=env,
                       capture_output=True, text=True)
    open(os.path.join(jurnal, "salvare.log"), "w", encoding="utf-8").write(r.stdout + r.stderr)
    if r.returncode != 0:
        print("REFUZ: salvarea generației a eșuat: %s" % (r.stdout + r.stderr).strip()[-300:])
        return 1
    sha1 = _sha256(sursa)
    rec = dict(rezultat="calificata", data=datetime.datetime.now().isoformat(timespec="seconds"), commit=commit, sursa=sursa,
               sursa_sha256_inainte=sha0, sursa_sha256_dupa=sha1, generatie=os.path.join(dest, "iconta_test.dump"),
               generatie_sha256=_sha256(os.path.join(dest, "iconta_test.dump")), marcate=marcate,
               ramase_nerulate=[{k: v for k, v in o.items() if k != "martori"} for o in dupa])
    json.dump(rec, open(os.path.join(dest, "calificare.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in rec.items() if k != "marcate"} | dict(marcate=[(m["fisier"], m["nou"]) for m in marcate]),
                     ensure_ascii=False, indent=1))
    return 0 if sha1 == sha0 else 1


def cmd_pauza(a):
    import reguli_publicare_migrare as R
    from core import migrari_registru as MR
    tinta = _git("rev-parse", "--verify", "HEAD^{commit}")
    try:
        plan = R.plan_din_git(RAD, a.lot, a.candidat, a.e, a.baza)
    except R.Refuz as ex:
        print(json.dumps(dict(stare="refuz", motiv=str(ex)), ensure_ascii=False))
        return 1
    if plan is None:
        print(json.dumps(dict(stare="refuz", motiv="nicio declarație de migrare pentru %s" % a.lot), ensure_ascii=False))
        return 1
    conn = conectare(a.profil)
    try:
        ev = MR.evalueaza(tinta, conn, plan)
        stare, motiv = MR.decizie_plan(ev, plan)
    finally:
        conn.close()
    print(json.dumps(dict(stare=stare, motiv=motiv, lot=a.lot, e=plan.e, tinta=tinta, fisier=plan.fisier, digest=plan.digest,
                          lipsa=ev.get("lipsa"), randuri=ev.get("randuri")), ensure_ascii=False, default=str))
    return {"asteapta_migrare": 75, "pregatit": 0, "necunoscut": 2}.get(stare, 1)


def cmd_recipisa(a):
    rec = json.load(open(a.recipisa, encoding="utf-8"))
    if len(a.commit) != 40:
        print("REFUZ: confirmarea cere SHA-ul complet (40 de caractere), nu %r" % a.commit)
        return 1
    if rec.get("commit") != a.commit:
        print("REFUZ: recipisa %s e pentru commitul %s, nu pentru %s: nicio confirmare pentru alt commit" % (a.recipisa, rec.get("commit"), a.commit))
        return 1
    if rec.get("rezultat") != "calificata" or rec.get("sursa_sha256_inainte") != rec.get("sursa_sha256_dupa"):
        print("REFUZ: recipisa nu atestă o calificare completă cu sursa neschimbată")
        return 1
    if _sha256(rec["generatie"]) != rec["generatie_sha256"]:
        print("REFUZ: generația %s nu mai are amprenta din recipisă" % rec["generatie"])
        return 1
    print("recipisa confirmă commitul %s: %d operații marcate, generația %s" % (a.commit, len(rec["marcate"]), rec["generatie_sha256"]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stare"); s.add_argument("--profil", required=True)
    c = sub.add_parser("califica")
    for k in ("--profil", "--sursa", "--sha256", "--destinatie"):
        c.add_argument(k, required=True)
    c.add_argument("--operatii")
    p = sub.add_parser("pauza")
    for k in ("--profil", "--lot", "--candidat", "--e", "--baza"):
        p.add_argument(k, required=True)
    r = sub.add_parser("recipisa"); r.add_argument("--recipisa", required=True); r.add_argument("--commit", required=True)
    a = ap.parse_args(argv)
    return dict(stare=cmd_stare, califica=cmd_califica, pauza=cmd_pauza, recipisa=cmd_recipisa)[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
