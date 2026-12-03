"""C266 · serverul privat al producătorului: un arbore (commit exportat din Git sau director dat), pe un cluster Postgres privat, port 8029.
Nu atinge iconta_test, 8019 sau producția: baza este cea din clusterul privat (C266_PG, implicit în scratchpad-ul sesiunii), restaurată din dumpul
configurat în ~/.iconta/test.env (BAZA_TEST_DIR, aceeași regulă ca scripts/baza_test.sh cale-snapshot). Mediul e al probei
(scripts/e2e_poarta.py::_env_test), cu acreditarea bazei înlocuită; canalele de trimitere rămân simulate de acel mediu.

[F156] Corecții față de copia F155: directorul clusterului și dumpul nu mai sunt căi fixe ale altei sesiuni (F155 citea ~/ghid_incoming/snapshot,
care nu e snapshotul F156); clusterul se creează la nevoie (initdb, rol iconta_test_user); `porneste-dir` primește un director (arborele mutant al
calibrării), nu numai un commit; amprenta dumpului restaurat se scrie în restaurare.json.

Uz: python server_privat.py init | restaureaza | porneste <repo> <sha> | porneste-dir <dir> <eticheta> | opreste | stare
"""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

S = os.environ.get("C266_PG", "/tmp/claude-1000/-home-costin-iconta-nou/f4659916-74b3-4a87-af2d-9c2a18e20412/scratchpad/c266")
PGDATA = Path(S) / "pg"
SOCK = os.environ.get("C266_SOCK", "/tmp/c266s")   # directorul socket-ului: calea scratchpad-ului depășește limita de 107 octeți a socket-ului Unix
PORT = 8029
PGPORT = "55432"
BIN = "/usr/lib/postgresql/16/bin"
PG = dict(DB_HOST=SOCK, DB_PORT=PGPORT, DB_NAME="iconta_test", DB_USER="iconta_test_user", DB_PASSWORD="x",
          DATABASE_URL="postgresql://iconta_test_user:x@localhost:%s/iconta_test?host=%s" % (PGPORT, SOCK))
TEMP = Path(S) / "temp"
STARE = Path(S) / "server.json"
ACASA = Path.home() / "iconta_nou"


def dump():
    """Calea dumpului după aceeași regulă ca scripts/baza_test.sh (BAZA_TEST_DIR din ~/.iconta/test.env, implicit ~/backups_test)."""
    d = subprocess.check_output(["sh", "-c", 'set -a; . "$HOME/.iconta/test.env" >/dev/null 2>&1; printf "%s" "${BAZA_TEST_DIR:-$HOME/backups_test}"'],
                                env={"HOME": str(Path.home()), "PATH": "/usr/bin:/bin"}, text=True)
    return Path(d) / "iconta_test.dump"


def psql(db, sql, capture=False):
    r = subprocess.run(["psql", "-h", SOCK, "-p", PGPORT, "-U", "postgres", "-d", db, "-qAt", "-c", sql], check=True,
                       capture_output=capture, text=True)
    return r.stdout if capture else None


def init():
    Path(S).mkdir(parents=True, exist_ok=True)
    Path(SOCK).mkdir(mode=0o700, exist_ok=True)
    if not (PGDATA / "PG_VERSION").exists():
        subprocess.run([BIN + "/initdb", "-D", str(PGDATA), "-U", "postgres", "--auth=trust", "-E", "UTF8", "--locale=C.UTF-8"],
                       check=True, stdout=subprocess.DEVNULL)
    if subprocess.run([BIN + "/pg_ctl", "-D", str(PGDATA), "status"], capture_output=True).returncode:
        subprocess.run([BIN + "/pg_ctl", "-D", str(PGDATA), "-l", str(Path(S) / "pg.log"), "-w", "start",
                        "-o", "-p %s -k %s -c listen_addresses='' -c max_connections=60 -c shared_buffers=128MB" % (PGPORT, SOCK)], check=True)
    if psql("postgres", "select count(*) from pg_roles where rolname='iconta_test_user'", True).strip() == "0":
        psql("postgres", "CREATE ROLE iconta_test_user LOGIN PASSWORD 'x'")
    for rol in ("iconta_user", "iconta_v2_user"):
        if psql("postgres", "select count(*) from pg_roles where rolname='%s'" % rol, True).strip() == "0":
            psql("postgres", "CREATE ROLE %s NOLOGIN" % rol)
    print("cluster privat:", S, "port", PGPORT)


def restaureaza():
    init()
    d = dump()
    amprenta = hashlib.sha256(d.read_bytes()).hexdigest()
    psql("postgres", "DROP DATABASE IF EXISTS iconta_test WITH (FORCE)")
    psql("postgres", "CREATE DATABASE iconta_test OWNER iconta_test_user")
    r = subprocess.run(["pg_restore", "-h", SOCK, "-p", PGPORT, "-U", "postgres", "-d", "iconta_test", "--no-owner", "--role=iconta_test_user", str(d)],
                       capture_output=True, text=True)
    erori = [ln for ln in r.stderr.splitlines() if "error" in ln.lower()]
    psql("iconta_test", "TRUNCATE public.declaratii_coada, public.declaratii_in_asteptare, public.inregistrari_in_asteptare, public.login_esecuri, "
         "public.reset_parola_token, public.tokene_activare, public.telefon_coduri")
    firme = psql("iconta_test", "select count(*) from public.tenants", True).strip()
    (Path(S) / "restaurare.json").write_text(json.dumps({"dump": str(d), "sha256": amprenta, "pg_restore_rc": r.returncode,
                                                          "erori": erori[:20], "firme": firme, "ora": time.strftime("%F %T")}, ensure_ascii=False, indent=1))
    print("restaurat", d, amprenta[:16], "firme", firme, "pg_restore rc", r.returncode, "erori", len(erori))


def _porneste_arbore(arb, eticheta, repo_scripturi):
    opreste()
    sys.path.insert(0, os.path.join(repo_scripturi, "scripts"))
    os.environ["E2E_TEMP"] = str(TEMP)
    import e2e_poarta
    env = e2e_poarta._env_test()
    env.update(PG)
    env["E2E_TEMP"] = str(TEMP)
    for k in ("ICONTA_AI_SIMULAT", "ICONTA_ANAF_SIMULAT", "ICONTA_BON_DIR"):
        if env.get(k):
            os.makedirs(env[k], exist_ok=True)
    py = str(arb / "venv/bin/python")
    r = subprocess.run([py, "scripts/publica_static.py", "--din-arbore"], cwd=str(arb), env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("publica_static: " + (r.stdout + r.stderr)[-400:])
    log = open(TEMP / ("uvicorn_%s.log" % eticheta), "w")
    p = subprocess.Popen([py, "-m", "uvicorn", "main:app", "--port", str(PORT)], cwd=str(arb), env=env, stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True)
    STARE.write_text(json.dumps({"pid": p.pid, "eticheta": eticheta, "arbore": str(arb)}))
    for _ in range(120):
        time.sleep(1)
        if subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "http://127.0.0.1:%d/" % PORT], capture_output=True,
                          text=True).stdout == "200":
            print("pornit", eticheta, "pid", p.pid)
            return
    raise SystemExit("serverul privat nu răspunde; vezi " + str(TEMP / ("uvicorn_%s.log" % eticheta)))


def porneste(repo, sha):
    opreste()
    shutil.rmtree(TEMP / "iconta_nou", ignore_errors=True)
    arb = TEMP / "iconta_nou"
    arb.mkdir(parents=True)
    a = subprocess.run(["git", "-C", repo, "archive", sha], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(arb)], input=a, check=True)
    for n in ("venv", "import_fiscalos"):
        os.symlink(str(ACASA / n), str(arb / n))
    _porneste_arbore(arb, sha[:12], repo)


def porneste_dir(d, eticheta):
    TEMP.mkdir(parents=True, exist_ok=True)
    _porneste_arbore(Path(d).resolve(), eticheta, str(Path(d).resolve()))


def opreste():
    if STARE.exists():
        st = json.loads(STARE.read_text())
        try:
            os.killpg(st["pid"], signal.SIGTERM)
            time.sleep(2)
        except ProcessLookupError:
            pass
        STARE.unlink()


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "init":
        init()
    elif c == "restaureaza":
        restaureaza()
    elif c == "porneste":
        porneste(sys.argv[2], sys.argv[3])
    elif c == "porneste-dir":
        porneste_dir(sys.argv[2], sys.argv[3])
    elif c == "stare":
        print(STARE.read_text() if STARE.exists() else "oprit")
    else:
        opreste()
