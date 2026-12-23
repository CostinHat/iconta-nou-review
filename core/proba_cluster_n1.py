"""Cluster PostgreSQL temporar pentru ștergerile N1 din poarta pe snapshot nemigrat."""
import os
import secrets
import socket
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def copie_n1(snapshot):
    if not snapshot.is_file():
        raise FileNotFoundError(f"Lipsește snapshotul bazei de test pentru N1: {snapshot}")
    binar = Path(subprocess.check_output(["pg_config", "--bindir"], text=True).strip())
    with tempfile.TemporaryDirectory(prefix="iconta-n1-") as director:
        rad = Path(director)
        cluster = rad / "pgdata"
        parola = secrets.token_hex(24)
        secret = rad / "init.pw"
        secret.write_text(parola + "\n")
        secret.chmod(0o600)
        # TCP pe loopback: și conexiunile deschise separat de curățenie văd aceeași copie.
        with socket.socket() as liber:
            liber.bind(("127.0.0.1", 0))
            port = liber.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
        env.update(PGHOST="127.0.0.1", PGPORT=str(port), PGUSER="postgres", PGPASSWORD=parola)

        def ruleaza(exe, *args, **kw):
            subprocess.run([str(binar / exe), *args], env=env, check=True, **kw)

        ruleaza("initdb", "-D", str(cluster), "-U", "postgres", "--pwfile=" + str(secret),
                "--auth-host=scram-sha-256", "--auth-local=peer", "-E", "UTF8", "--locale=C.UTF-8",
                stdout=subprocess.DEVNULL)
        opt = f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories=''"
        ruleaza("pg_ctl", "-D", str(cluster), "-l", str(rad / "postgres.log"), "-o", opt, "-w", "start")
        try:
            # Rolul aplicației are drepturile din copia sintetică. Rolul omonim celui de producție nu se poate conecta.
            ruleaza("psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", "postgres",
                    input=("CREATE ROLE iconta_user NOLOGIN;\n"
                           f"CREATE ROLE iconta_test_user LOGIN PASSWORD '{parola}';\n"
                           "CREATE DATABASE iconta_test OWNER iconta_test_user;\n"),
                    text=True, stdout=subprocess.DEVNULL)
            ruleaza("pg_restore", "--exit-on-error", "--no-owner", "--role=iconta_test_user",
                    "-d", "iconta_test", str(snapshot))
            yield f"postgresql://iconta_test_user:{parola}@127.0.0.1:{port}/iconta_test"
        finally:
            ruleaza("pg_ctl", "-D", str(cluster), "-m", "fast", "-w", "stop")
