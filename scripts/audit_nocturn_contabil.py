"""audit_nocturn_contabil.py — AC708 (17.5-U756; GARZI cat.7): controlul nocturn al partidei duble pe fiecare firmă și perioadă, cu orfanii.

CE FACE. Pentru fiecare firmă din public.tenants și fiecare perioadă cerută (implicit: luna curentă și cea dinainte), citește cu
core.echilibru_perioada.echilibru_perioada_db (aceeași regulă ca verificarea «Echilibru» din aplicație) Σ debit, Σ credit, diferența și
numărul liniilor orfane (linii fără înregistrare; un orfan n-are dată, deci numărul e al firmei). Sesiunea e NUMAI-CITIRE
(SET TRANSACTION READ ONLY): nimic nu se scrie în bază. Rezultatul, pe rând: firma, perioada, sold (debit / credit / diferență), orfani,
starea: «ok», «abatere» (dezechilibru sau orfani) sau «eroare_citire» (firma nu s-a putut citi: rezultat DISTINCT, niciodată «ok»).
Raportul JSON se scrie în --iesire (audit_<data>.json); rezumatul, în jurnalul serviciului (stdout).
Ieșire: 0 = toate «ok», 1 = cel puțin o abatere, 2 = cel puțin o eroare de citire (domină).

Uz: python3 scripts/audit_nocturn_contabil.py --profil <fișier env cu DATABASE_URL> [--perioade 2026-10,2026-11] [--firme tenant_001,…]
                                              [--iesire <director>]
Programarea: config/iconta-audit-nocturn.service + config/iconta-audit-nocturn.timer (instalate de operator, INSTALARE.md).
"""
import argparse
import datetime
import json
import os
import sys

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAD)


def _dsn(cale):
    env = {}
    for ln in open(cale, encoding="utf-8").read().splitlines():
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1)
            env[k.replace("export ", "").strip()] = v.strip().strip("'\"")
    if env.get("DATABASE_URL"):
        return env["DATABASE_URL"]
    return "host=%s port=%s dbname=%s user=%s password=%s" % (env.get("DB_HOST", "localhost"), env.get("DB_PORT", "5432"), env["DB_NAME"],
                                                              env["DB_USER"], env.get("DB_PASSWORD", ""))


def perioade_implicite(azi=None):
    azi = azi or datetime.date.today()
    prec = (azi.replace(day=1) - datetime.timedelta(days=1))
    return [(prec.year, prec.month), (azi.year, azi.month)]


def controleaza(conectare, firme=None, perioade=None):
    """-> [rânduri]. `conectare()` dă o conexiune nouă (o firmă care nu se poate citi nu oprește celelalte)."""
    from core import echilibru_perioada as EP
    perioade = perioade or perioade_implicite()
    conn = conectare()
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute("SELECT id, schema_name, coalesce(nume, '') FROM public.tenants WHERE schema_name ~ '^tenant_[0-9]+$' ORDER BY id")
            toate = cur.fetchall()
        conn.rollback()
    finally:
        conn.close()
    if firme:
        cunoscute = {s for _i, s, _n in toate}
        toate = [t for t in toate if t[1] in firme] + [(None, s, "") for s in firme if s not in cunoscute]
    rez = []
    for tid, schema, nume in toate:
        for an, luna in perioade:
            rand = dict(firma_id=tid, firma=schema, nume=nume, perioada="%04d-%02d" % (an, luna))
            try:
                c = conectare()
                try:
                    c.set_session(readonly=True)
                    r = EP.echilibru_perioada_db(c, '"%s"' % schema.replace('"', ""), an, luna)
                finally:
                    c.rollback()
                    c.close()
                rand.update(sigma_debit=str(r["sigma_debit"]), sigma_credit=str(r["sigma_credit"]), diferenta=str(r["diferenta"]),
                            orfani=r["orfani"], stare="ok" if r["echilibrat"] and not r["orfani"] else "abatere")
            except Exception as e:  # noqa: BLE001 — eroarea de citire e un rezultat distinct, nu o verificare verde
                rand.update(sigma_debit=None, sigma_credit=None, diferenta=None, orfani=None, stare="eroare_citire",
                            eroare="%s: %s" % (type(e).__name__, (str(e).strip().splitlines() or [""])[0]))
            rez.append(rand)
    return rez


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profil", required=True)
    ap.add_argument("--perioade", default=None, help="AAAA-LL,AAAA-LL (implicit: luna precedentă și luna curentă)")
    ap.add_argument("--firme", default=None)
    ap.add_argument("--iesire", default=None)
    a = ap.parse_args(argv)
    import psycopg2
    perioade = [tuple(int(x) for x in p.split("-")) for p in a.perioade.split(",")] if a.perioade else None
    firme = a.firme.split(",") if a.firme else None
    t0 = datetime.datetime.now().astimezone()
    try:
        dsn = _dsn(a.profil)
        rez = controleaza(lambda: psycopg2.connect(dsn, connect_timeout=10), firme, perioade)
    except Exception as e:  # noqa: BLE001 — fără inventarul firmelor nu există niciun rezultat: eroare de citire, ieșirea 2
        print("[audit_nocturn] EROARE DE CITIRE: %s: %s" % (type(e).__name__, (str(e).strip().splitlines() or [""])[0]))
        return 2
    for r in rez:
        if r["stare"] == "eroare_citire":
            print("[audit_nocturn] EROARE_CITIRE firma %s perioada %s: %s" % (r["firma"], r["perioada"], r["eroare"]))
        else:
            print("[audit_nocturn] %s firma %s (%s) perioada %s: debit %s, credit %s, diferență %s, orfani %d" % (
                r["stare"].upper(), r["firma"], r["nume"], r["perioada"], r["sigma_debit"], r["sigma_credit"], r["diferenta"], r["orfani"]))
    erori = sum(1 for r in rez if r["stare"] == "eroare_citire")
    abateri = sum(1 for r in rez if r["stare"] == "abatere")
    cod = 2 if erori else (1 if abateri else 0)
    if a.iesire:
        os.makedirs(a.iesire, exist_ok=True)
        cale = os.path.join(a.iesire, "audit_%s.json" % t0.strftime("%Y%m%d_%H%M%S"))
        json.dump(dict(inceput=t0.isoformat(timespec="seconds"), cod=cod, firme=len({r["firma"] for r in rez}), rezultate=rez),
                  open(cale, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("[audit_nocturn] raport: %s" % cale)
    print("[audit_nocturn] %d rezultate: %d ok, %d abateri, %d erori de citire; ieșirea %d" % (len(rez), len(rez) - abateri - erori, abateri, erori, cod))
    return cod


if __name__ == "__main__":
    sys.exit(main())
