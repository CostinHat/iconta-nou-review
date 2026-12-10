"""Pornește probele de bază E odată cu poarta C și așteaptă ambele verdicte."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import secrets
import subprocess
import time

import psycopg2


def pregateste(config, nume, iesire):
    repo = Path(config["repo"]).resolve(strict=True)
    home = Path(config["home"]).resolve(strict=True)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if sha != config["commit"]:
        raise ValueError(f"{nume}: alt commit")
    # Aceeași sursă test.env pe care o citesc baza_test.sh și serverul plasei.
    fisier = home / ".iconta/test.env"
    env = dict(os.environ)
    for k in ("GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_DIR", "LACAT_TEST_PID", "PUBLICA_LACAT",
              "BAZA_TEST_ENV", "DATABASE_URL", "DB_NAME", "DB_USER", "PGSERVICE", "PGHOSTADDR"):
        env.pop(k, None)
    env.update(HOME=str(home), BAZA_TEST_ENV=str(fisier))
    raw = subprocess.check_output(["sh", "-ec", 'set -a; . "$BAZA_TEST_ENV" >&2; env -0'], env=env)
    env = dict(x.decode().split("=", 1) for x in raw.split(b"\0") if x)
    if env.get("ICONTA_MEDIU") != "test" or env.get("DB_NAME") != "iconta_test":
        raise ValueError(f"{nume}: mediul de test nu e confirmat")
    port = int(config["port_http"])
    temporar = Path(config["temp"]).resolve()
    env.update(E2E_PORT=str(port), PROBA_BAZA=f"http://127.0.0.1:{port}", E2E_TEMP=str(temporar),
               BAZA_TEST_DIR=str(Path(config["snapshot"]).resolve(strict=True)),
               POARTA_JURNALE=str(iesire/nume), LACAT_TEST_FISIER=str(home/".iconta/lacat_test"))
    (iesire/nume).mkdir()
    return dict(repo=repo, home=home, temporar=temporar, port=port, sha=sha, env=env)


def conexiuni(lane):
    env = lane["env"]
    directa = dict(host=env["DB_HOST"], port=env["DB_PORT"], user=env["DB_USER"],
                   password=env.get("DB_PASSWORD", ""), dbname="iconta_test", connect_timeout=5)
    if directa["host"] not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("Restaurarea cere un cluster local de test")
    return [psycopg2.connect(**directa), psycopg2.connect(env["DATABASE_URL"], connect_timeout=5)]


def verifica_izolare(e, c):
    for cheie in ("repo", "home", "temporar"):
        a, b = e[cheie], c[cheie]
        if a == b or a in b.parents or b in a.parents:
            raise ValueError("Resursă comună E/C: " + cheie)
    if e["port"] == c["port"]:
        raise ValueError("Portul HTTP e comun")
    cheie = secrets.randbits(62)
    conex = []
    try:
        # Conexiunile de restaurare și aplicație trebuie să vadă același lacăt
        # în propria bază. Cele două baze trebuie să poată lua independent lacătul.
        for lane in (e, c):
            restaurare, aplicatie = conexiuni(lane)
            conex.extend([restaurare, aplicatie])
            for conn, asteptat in ((restaurare, True), (aplicatie, False)):
                with conn.cursor() as cur:
                    cur.execute("SELECT current_database(), current_user, inet_server_addr()::text, pg_try_advisory_lock(%s)", (cheie,))
                    baza, rol, adresa, luat = cur.fetchone()
                    if baza != "iconta_test" or rol != "iconta_test_user" or adresa not in ("127.0.0.1/32","::1/128") or luat != asteptat:
                        raise ValueError("Baza E/C, rolul sau conexiunea aplicației diferă de configurația izolată")
    finally:
        for conn in conex:
            conn.close()


def executa(nume, lane, comanda, iesire, origine):
    inceput = time.monotonic_ns()
    with (iesire/nume/"proces.log").open("xb") as log:
        try:
            rc = subprocess.run(comanda, cwd=lane["repo"], env=lane["env"], stdout=log, stderr=subprocess.STDOUT).returncode
        except OSError as err:
            log.write(str(err).encode())
            rc = 126
    final = time.monotonic_ns()
    return dict(commit=lane["sha"], inceput_ns=inceput-origine, sfarsit_ns=final-origine,
                durata_s=(final-inceput)/1e9, cod=rc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("iesire", type=Path)
    parser.add_argument("--calibrare", action="store_true", help="măsoară subansamblul explicit pe C")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    out = args.iesire.resolve()
    out.mkdir(parents=True, exist_ok=False)
    lanes = {n:pregateste(cfg[n], n, out) for n in ("E","C")}
    verifica_izolare(lanes['E'], lanes['C'])
    if not args.calibrare:
        branch = subprocess.check_output(["git","symbolic-ref","--short","HEAD"], cwd=lanes["C"]["repo"], text=True).strip()
        if branch == "main" or lanes["C"]["env"].get("POARTA_DIAGNOSTIC") == "1":
            raise ValueError("Poarta cere ramura lotului și modul de publicare")
    cmd = {"E": cfg["E"]["comanda"], "C": cfg["C"]["comanda"] if args.calibrare else ["sh","scripts/poarta_lot.sh"]}
    if any(not isinstance(cmd[n], list) or not cmd[n] or not all(isinstance(v,str) for v in cmd[n]) for n in cmd):
        raise ValueError("Comanda trebuie să fie o listă de argumente")
    inceput = time.monotonic_ns()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        viitor = {n:pool.submit(executa,n,lanes[n],cmd[n],out,inceput) for n in ("E","C")}
        rez = {n:p.result() for n,p in viitor.items()}
    e,c=rez["E"],rez["C"]
    comun = min(e['sfarsit_ns'],c['sfarsit_ns'])-max(e['inceput_ns'],c['inceput_ns'])
    rez.update(mod="calibrare" if args.calibrare else "poarta", suprapunere_s=max(0,comun)/1e9,
               lant_s=(time.monotonic_ns()-inceput)/1e9)
    acceptat = comun > 0 and all(rez[n]["cod"] == 0 for n in ("E","C"))
    if acceptat and cfg.get("dupa"):
        (out/"dupa").mkdir()
        rez["dupa"] = executa("dupa",lanes["C"],cfg["dupa"],out,inceput)
        acceptat = rez["dupa"]["cod"] == 0
    rez["lant_s"] = (time.monotonic_ns()-inceput)/1e9
    (out/"durate.json").write_text(json.dumps(rez, indent=2)+"\n")
    return int(not acceptat)


if __name__ == "__main__":
    raise SystemExit(main())
