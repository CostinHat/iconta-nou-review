# -*- coding: utf-8 -*-
"""[17.5-Z25, AC1031] Un PostgreSQL gol, pornit pentru testele de facturare și șters la capăt: ele fac `DROP SCHEMA public` și scriu concurent, deci nu
au voie pe baza de test comună. Numai pe un socket din directorul lui temporar, fără port de rețea și fără date."""
import atexit
import functools
import glob
import os
import shutil
import subprocess
import tempfile

import pytest


@functools.lru_cache(maxsize=1)
def dsn():
    if os.environ.get("PG_FACTURARE_DSN"):      # în afara serverului: un cluster gol pornit de mână
        return os.environ["PG_FACTURARE_DSN"]
    bin_ = sorted(glob.glob("/usr/lib/postgresql/*/bin"))
    if not bin_:
        pytest.skip("PostgreSQL (initdb) nu e instalat pe stația asta")
    d = tempfile.mkdtemp(prefix="pgfact_")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    ruleaza = lambda *a: subprocess.run([os.path.join(bin_[-1], a[0]), *a[1:]], env=env, check=True, stdout=subprocess.DEVNULL, timeout=60)   # noqa: E731

    def opreste():
        subprocess.run([os.path.join(bin_[-1], "pg_ctl"), "-D", d + "/date", "-m", "immediate", "stop"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        shutil.rmtree(d, ignore_errors=True)
    atexit.register(opreste)
    ruleaza("initdb", "-D", d + "/date", "-U", "fc", "-A", "trust", "--no-sync", "-E", "UTF8", "--locale=C.UTF-8")
    ruleaza("pg_ctl", "-D", d + "/date", "-l", d + "/jurnal", "-w", "-o", "-c listen_addresses='' -k %s -c fsync=off" % d, "start")
    ruleaza("createdb", "-h", d, "-U", "fc", "fc")
    return "host=%s dbname=fc user=fc" % d


def test_clusterul_e_gol_si_fara_retea():
    import psycopg2
    k = psycopg2.connect(dsn())
    try:
        cur = k.cursor()
        cur.execute("SELECT current_setting('listen_addresses'), current_database()")
        assert os.environ.get("PG_FACTURARE_DSN") or cur.fetchone() == ("", "fc")
    finally:
        k.close()
