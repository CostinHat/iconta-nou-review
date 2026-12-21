"""[17.5-Z11, AC674] Canalul nominal al conversiei facturi.status «de_preluat» -> «emisa»: cele 13 cazuri ale adaptorului
(PROBA_TINTITA_17_5_Z11.md, «Adaptorul pe candidat»). Fiecare caz trece prin rulatorul și CLI-ul oficial din core/migrari_registru.py
(`main`: verifica --publicare / --confirmare, ruleaza --productie), într-un depozit Git temporar (B -> C -> E, PASS, operația deschisă de
`reguli_publicare_migrare.deschide`, acordul semnat cu ssh-keygen pe o cheie de probă) și pe o bază izolată: scheme `tenant_<n>` create în
tranzacția testului pe iconta_test, cu fiecare „conexiune” a rulatorului ca SAVEPOINT al aceleiași tranzacții, anulată la sfârșit.
Limite declarate: backupul (systemd, journalctl, arhiva) e înlocuit de o recipisă `Backup` dată rulatorului; deriva de schemă e cea dată
de test (`drift_schema`); „altă conexiune” a chitanței e alt SAVEPOINT al aceleiași tranzacții."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import time

import pytest

from core import audit_schema, db
from core import migrari_registru as mr

RAD_REAL = Path(__file__).resolve().parents[1]
LOT = "17.5-Z11"
FISIER = "core/migrare_17_5_z1.py"
NS = "iconta-publicare-migrare-v1"


def _git(cwd, *args):
    return subprocess.check_output(["git", "-C", str(cwd), "-c", "core.hooksPath=/dev/null", *args], text=True).strip()


class _Legatura:
    """O „conexiune” a rulatorului = un SAVEPOINT în tranzacția testului (commit = RELEASE, rollback / close = ROLLBACK TO)."""
    n = 0

    def __init__(self, c):
        _Legatura.n += 1
        self.c, self.sp, self.activ, self.autocommit = c, "sp_z11_%d" % _Legatura.n, True, False
        with c.cursor() as cur:
            cur.execute("SAVEPOINT " + self.sp)

    def cursor(self, *a, **k):
        return self.c.cursor(*a, **k)

    def commit(self):
        if self.activ:
            with self.c.cursor() as cur:
                cur.execute("RELEASE SAVEPOINT " + self.sp)
            self.activ = False

    def rollback(self):
        if self.activ:
            with self.c.cursor() as cur:
                cur.execute("ROLLBACK TO SAVEPOINT " + self.sp)

    def close(self):
        if self.activ:
            self.rollback()
            with self.c.cursor() as cur:
                cur.execute("RELEASE SAVEPOINT " + self.sp)
            self.activ = False

    def set_session(self, **_k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, tip, *_):
        if tip is None:
            self.commit()
        else:
            self.rollback()


def _cheie(d, nume):
    k = d / nume
    subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", str(k)], check=True)
    pub = (d / (nume + ".pub")).read_text().split()
    return k, "%s %s" % (pub[0], pub[1])


class Canal:
    """Un depozit Git izolat cu o operație Z11 deschisă pe E și inventarul ei fixat; aceeași bază (tranzacția testului)."""

    def __init__(self, t, conn, scheme, monkeypatch, cheie_costin, alta_migrare=False):
        self.t, self.conn, self.scheme, self.mp = t, conn, scheme, monkeypatch
        t.mkdir(parents=True)
        self.repo = repo = t / "repo"
        repo.mkdir()
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.name", "Proba")
        _git(repo, "config", "user.email", "proba@example.invalid")
        (repo / "scripts").mkdir()
        for f in ("scripts/reguli_publicare_migrare.py", "scripts/canal_migrare.py"):
            shutil.copy2(RAD_REAL / f, repo / f)
        (repo / "scripts/semnatar_migrare.allowed_signers").write_text('costin namespaces="%s" %s\n' % (NS, cheie_costin[1]))
        (repo / "tenant_template.sql").write_text("-- schema de probă\n")
        (repo / ".gitignore").write_text("__pycache__/\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-qm", "B")
        self.b = _git(repo, "rev-parse", "HEAD")
        _git(repo, "checkout", "-qb", "lucru/lot17-5z11")
        (repo / "core").mkdir()
        shutil.copy2(RAD_REAL / FISIER, repo / FISIER)
        if alta_migrare:
            (repo / "core/migrare_alta_z11.py").write_text("if __name__ == '__main__':\n    pass\n")
        self.digest = hashlib.sha256((repo / FISIER).read_bytes()).hexdigest()
        decl = repo / "docs/dovezi/17_5_Z11/migrare_asteptata.json"
        decl.parent.mkdir(parents=True)
        decl.write_text(json.dumps(dict(lot=LOT, fisier=FISIER, digest=self.digest, tabel="facturi", coloana="status"), indent=2) + "\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-qm", "C")
        self.c = _git(repo, "rev-parse", "HEAD")
        _git(repo, "commit", "-q", "--allow-empty", "-m", "E")
        self.e = _git(repo, "rev-parse", "HEAD")
        self.log = repo / ".git/publica_verdicte.log"
        self.log.write_text("PASS %s %s 2026-12-21T00:00:00+02:00 C=%s fisiere=-\n" % (self.e, LOT, self.c))
        monkeypatch.setattr(mr, "RAD", str(repo))
        monkeypatch.setattr(mr, "PASS_LOG", str(self.log))
        self.r = r = mr._reguli()
        self.op = "%d-%d" % (os.getpid(), time.time_ns())
        cwd = os.getcwd()
        try:
            os.chdir(repo)
            assert r.deschide(repo, LOT, self.e, self.op) is not None
        finally:
            os.chdir(cwd)
        _git(repo, "checkout", "-q", "main")
        _git(repo, "merge", "-q", "--ff-only", "lucru/lot17-5z11")
        _git(repo, "update-ref", "refs/remotes/origin/main", self.e)
        self.plan, self.o, self.d = r.operatie_curenta(repo, self.e)
        self.drift = {}
        for nume, fn in (("_conexiune_productie", lambda: (_Legatura(conn), None)), ("_conexiune_z11", lambda: _Legatura(conn)),
                         ("_cu_registrul", self._registru), ("_env_productie", lambda: None),
                         ("drift_schema", lambda _c, _t: dict(self.drift)), ("backup_confirmat", self._backup),
                         ("_reporneste_daca_e_cazul", self._fara_restart)):
            monkeypatch.setattr(mr, nume, fn)
        self.backup_fals = None
        self.inventar = self.citeste()
        raw = r.canon(self.inventar)
        self.cale_inv = t / "inventar_fixare.json"
        self.cale_inv.write_bytes(raw)
        monkeypatch.setenv("Z11_INVENTAR", str(self.cale_inv))
        monkeypatch.setenv("Z11_INVENTAR_SHA256", hashlib.sha256(raw).hexdigest())

    # --- dublurile mediului: registrul și backupul ---
    def _registru(self, scrie):
        with _Legatura(self.conn) as c, c.cursor() as cur:
            scrie(cur)

    def _backup(self, d, plan, o, acord_ns):
        if self.backup_fals is not None:
            return self.backup_fals(plan, o, acord_ns), {"cale": "/var/backups/iconta/proba.dump"}
        return (self.r.Backup(plan.e, "iconta_v2", "iconta-backup.service", "a" * 32, True, time.time_ns(), "b" * 64),
                {"cale": "/var/backups/iconta/proba.dump"})

    @staticmethod
    def _fara_restart(_productie):
        raise AssertionError("rulatorul nu repornește aplicația: restartul îl face numai confirmarea")

    # --- baza și CLI ---
    def modul(self):
        return mr._modul_z11(self.plan)

    def citeste(self, ref=None):
        with self.conn.cursor() as cur:
            return self.modul().citeste(cur, ref)

    def cli(self, *argv):
        cwd = os.getcwd()
        try:
            os.chdir(self.repo)
            return mr.main(list(argv))
        except SystemExit as ex:
            return ex.code
        finally:
            os.chdir(cwd)

    def publicare(self):
        return self.cli("verifica", self.e, "--publicare")

    def confirmare(self):
        return self.cli("verifica", self.e, "--confirmare", self.op)

    def ruleaza(self):
        return self.cli("ruleaza", "--productie", FISIER)

    def asteapta(self):
        assert self.publicare() == 75
        self.r.adauga_stadiu(self.d, "asteapta_migrare")

    def acord(self, cheie, **schimbari):
        emis = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        obj = dict(versiune=1, decizie="APROB_MIGRAREA", lot=LOT, c=self.c, e=self.e, fisier=FISIER, sha256_migrare=self.digest,
                   operatie=self.op, emis_la=emis)
        obj.update(schimbari)
        raw = (json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        (self.d / "aprobare.json").write_bytes(raw)
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-Y", "sign", "-f", str(cheie[0]), "-n", NS, str(self.d / "aprobare.json")],
                       check=True, capture_output=True)

    def rulat(self):
        """Fluxul complet al operației: 75, acordul lui Costin, backupul, rulatorul."""
        self.asteapta()
        self.acord(self.cheie)
        assert self.ruleaza() == 0
        return json.loads((self.d / "chitanta.json").read_text())

    def stadii(self):
        return [s["stadiu"] for s in self.r.stadii(self.d)]

    def asteptat(self):
        return {s: ([1] if s != self.scheme[-1] else []) for s in self.scheme}


@pytest.fixture
def baza(monkeypatch):
    """Tranzacția testului pe iconta_test, cu trei scheme de probă: două cu o candidată deschisă (1) și una blocată (2), plus martori
    (primită, ciornă, emisă), și o schemă fără candidate; anulată la sfârșit."""
    db.init_pool()
    with db.get_conn() as c:
        try:
            with c.cursor() as cur:
                cur.execute("SELECT current_database()")
                assert cur.fetchone()[0].startswith("iconta_test")
                base = random.randrange(10**11, 10**12)
                scheme = sorted("tenant_%d" % (base + i) for i in range(3))
                for i, s in enumerate(scheme):
                    cur.execute("CREATE SCHEMA %s" % s)
                    cur.execute("CREATE TABLE %s.facturi (id integer primary key, directie text, status varchar(20) default 'emisa', "
                                "data_emitere date, total numeric, tip text NOT NULL DEFAULT 'factura')" % s)
                    cur.execute("CREATE TABLE %s.factura_linii (id integer primary key, factura_id integer references %s.facturi(id), "
                                "descriere text)" % (s, s))
                    cur.execute("CREATE TABLE %s.perioade_blocate (an integer, luna integer, primary key (an, luna))" % s)
                    cur.execute("INSERT INTO %s.perioade_blocate VALUES (2026, 9)" % s)
                    if i < 2:
                        cur.execute("INSERT INTO %s.facturi (id, directie, status, data_emitere, total) VALUES "
                                    "(1,'emisa','de_preluat','2026-11-02',121), (2,'emisa','de_preluat','2026-09-10',145), "
                                    "(3,'primita','de_preluat','2026-11-02',32), (4,'emisa','ciorna','2026-11-02',12), "
                                    "(5,'emisa','emisa','2026-11-02',29)" % s)
                        cur.execute("INSERT INTO %s.factura_linii VALUES (1,1,'serviciu'), (2,5,'martor')" % s)
                    else:
                        cur.execute("INSERT INTO %s.facturi (id, directie, status, data_emitere, total) VALUES "
                                    "(5,'emisa','emisa','2026-11-02',29)" % s)
                mr._tabel(cur)
                cur.execute("DELETE FROM public.migrari_rulate WHERE fisier = %s", (FISIER,))
            monkeypatch.setattr(audit_schema, "_schemele_tenant", lambda _cur: list(scheme))
            yield c, scheme
        finally:
            c.rollback()


@pytest.fixture
def chei(tmp_path_factory):
    d = tmp_path_factory.mktemp("chei_z11")
    return _cheie(d, "costin"), _cheie(d, "strain")


@pytest.fixture
def canal(baza, chei, tmp_path, monkeypatch):
    conn, scheme = baza
    made = []

    def fa(**k):
        x = Canal(tmp_path / ("op%d" % len(made)), conn, scheme, monkeypatch, chei[0], **k)
        x.cheie, x.strain = chei
        made.append(x)
        return x
    return fa


def _neschimbat(x):
    assert x.citeste() == x.inventar
    assert not (x.d / "intentie.json").exists()


def test_z1_plan(canal):
    x = canal()
    plan = x.r.plan_din_git(x.repo, LOT, x.c, x.e, x.b)
    assert (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (LOT, FISIER, x.digest, "facturi", "status")
    assert mr._plan_z11(plan) and not mr._plan_z1(plan)
    (x.repo / FISIER).write_text((x.repo / FISIER).read_text() + "# schimbat după poartă\n")
    _git(x.repo, "commit", "-qam", "E2")
    e2 = _git(x.repo, "rev-parse", "HEAD")
    with pytest.raises(x.r.Refuz, match="schimbat dupa poarta"):
        x.r.plan_din_git(x.repo, LOT, x.c, e2, x.b)


def test_z1_pauza(canal):
    x = canal()
    assert x.publicare() == 75
    st = x.stadii()
    assert "inventar_legat" in st and not set(st) & {"publicat", "nepublicat", "ddl_inceput", "rulata"}
    _neschimbat(x)
    x.r.adauga_stadiu(x.d, "asteapta_migrare")
    assert x.publicare() == 75   # operația rămâne deschisă, aceeași, fără DML și fără restart
    _neschimbat(x)


def test_z1_inventar(canal, monkeypatch):
    x = canal()
    monkeypatch.delenv("Z11_INVENTAR")
    assert x.publicare() == 1
    _neschimbat(x)
    y = canal()   # incomplet: o schemă lipsă, cu amprenta „aprobată” a exemplarului incomplet
    inv = dict(y.inventar)
    inv.pop(y.scheme[-1])
    raw = y.r.canon(inv)
    y.cale_inv.write_bytes(raw)
    monkeypatch.setenv("Z11_INVENTAR_SHA256", hashlib.sha256(raw).hexdigest())
    assert y.publicare() == 1
    y.r.adauga_stadiu(y.d, "asteapta_migrare")
    y.acord(y.cheie)
    assert y.ruleaza() not in (0, None)
    _neschimbat(y)
    z = canal()   # al altei operații: inventarul legat al lui z e înlocuit cu cel al lui x
    assert z.publicare() == 75
    z.r.adauga_stadiu(z.d, "asteapta_migrare")
    (z.d / "inventar.json").write_bytes(y.r.canon(inv))
    z.acord(z.cheie)
    assert z.ruleaza() not in (0, None)
    _neschimbat(z)


def test_z1_restanta(canal):
    x = canal(alta_migrare=True)
    assert x.publicare() == 1
    x.r.adauga_stadiu(x.d, "asteapta_migrare")
    x.acord(x.cheie)
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    assert "ddl_inceput" not in x.stadii()


def test_z1_drift(canal):
    x = canal()
    x.asteapta()
    x.drift = {x.scheme[0]: dict(tabele_lipsa=["tabela_straina"], coloane_lipsa={}, tip_dif={}, nullable_dif={}, triggere_lipsa=[])}
    assert x.publicare() == 1
    x.acord(x.cheie)
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    assert "refuz_rulator" in x.stadii()


def test_z1_acord(canal):
    x = canal()
    x.asteapta()
    assert x.ruleaza() not in (0, None)   # absent
    _neschimbat(x)
    x.acord(x.strain)   # semnat de altă identitate
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    x.acord(x.cheie, e="f" * 40)   # pentru alt E
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    x.acord(x.cheie, lot="17.5-Z10")   # acordul identității Z1 pentru operația Z11
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    assert "acord_verificat" not in x.stadii() and "ddl_inceput" not in x.stadii()


def test_z1_backup(canal):
    x = canal()
    x.asteapta()
    x.acord(x.cheie)
    x.backup_fals = lambda plan, o, acord_ns: x.r.Backup(plan.e, "iconta_v2", "iconta-backup.service", "a" * 32, True,
                                                         acord_ns - 10**9, "b" * 64)   # încheiat înaintea acordului
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    x.backup_fals = lambda plan, o, acord_ns: x.r.Backup("f" * 40, "iconta_v2", "iconta-backup.service", "a" * 32, True,
                                                         time.time_ns(), "b" * 64)   # al altei operații (alt E)
    assert x.ruleaza() not in (0, None)
    _neschimbat(x)
    assert "ddl_inceput" not in x.stadii()


def test_z1_registru(canal):
    x = canal()
    x.rulat()
    assert x.confirmare() == 0
    with x.conn.cursor() as cur:
        cur.execute("UPDATE public.migrari_rulate SET commit = %s WHERE fisier = %s", ("f" * 40, FISIER))
    assert x.confirmare() == 1   # E greșit în registru
    with x.conn.cursor() as cur:
        cur.execute("UPDATE public.migrari_rulate SET commit = %s, amprenta = %s WHERE fisier = %s", (x.e, "0" * 64, FISIER))
    assert x.confirmare() == 1   # digest greșit în registru


def test_z1_date(canal):
    x = canal()
    x.asteapta()
    with x.conn.cursor() as cur:
        mr.inregistreaza(cur, FISIER, x.digest, "rulata", x.e)   # registrul exact, fără conversie
    assert x.confirmare() == 1
    assert x.citeste() == x.inventar


def test_z1_partial(canal):
    x = canal()
    x.rulat()
    assert x.confirmare() == 0
    with x.conn.cursor() as cur:
        cur.execute("UPDATE %s.facturi SET status = 'de_preluat' WHERE id = 1" % x.scheme[0])
    assert x.confirmare() == 1


def test_z1_intrerupere(canal, monkeypatch):
    x = canal()
    x.asteapta()
    x.acord(x.cheie)

    def cadere(*_a, **_k):
        raise KeyboardInterrupt("întrerupere între DML și registru")
    original = mr.inregistreaza
    monkeypatch.setattr(mr, "inregistreaza", cadere)
    with pytest.raises(KeyboardInterrupt):
        x.ruleaza()
    monkeypatch.setattr(mr, "inregistreaza", original)
    convertit = x.citeste(x.inventar)
    intentie = (x.d / "intentie.json").read_bytes()
    assert convertit == x.modul().tinta(x.inventar)
    assert x.ruleaza() == 3   # reconciliere: fără rând de registru, nimic reaplicat
    assert "reconciliere" in x.stadii()
    assert x.citeste(x.inventar) == convertit and (x.d / "intentie.json").read_bytes() == intentie
    assert x.confirmare() == 1
    with x.conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM public.migrari_rulate WHERE fisier = %s", (FISIER,))
        assert cur.fetchone()[0] == 0


def test_z1_confirmare(canal):
    x = canal()
    ch = x.rulat()
    assert ch["returning"] == x.asteptat()
    assert x.confirmare() == 0
    stare = x.citeste(x.inventar)
    assert x.ruleaza() == 0   # reluarea aceleiași operații: «deja rulată», fără a doua conversie
    assert x.citeste(x.inventar) == stare
    rand = (FISIER, x.digest, "rulata", x.e)
    assert x.r.confirma(x.plan, rand, "pregatit", 0, (x.e,) * 4, True, False) == "publicat"
    with pytest.raises(x.r.Refuz):
        x.r.confirma(x.plan, rand, "pregatit", 0, (x.e, x.e, x.e, x.b), True, False)   # restart neverificat pe un braț
    with pytest.raises(x.r.Refuz):
        x.r.confirma(x.plan, rand, "pregatit", 1, (x.e,) * 4, True, False)
    with x.conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM public.migrari_rulate WHERE fisier = %s", (FISIER,))
        assert cur.fetchone()[0] == 1


def test_z1_revenire(canal):
    x = canal()
    x.rulat()
    s = x.scheme[0]
    with x.conn.cursor() as cur:
        cur.execute("UPDATE %s.factura_linii SET descriere = 'alt serviciu' WHERE id = 1" % s)
    with pytest.raises(ValueError):
        mr.revenire_z11(x.d, x.plan, conexiune=lambda: _Legatura(x.conn))
    with x.conn.cursor() as cur:
        cur.execute("UPDATE %s.factura_linii SET descriere = 'serviciu' WHERE id = 1" % s)
        cur.execute("INSERT INTO %s.perioade_blocate VALUES (2026, 11)" % s)
    with pytest.raises(ValueError):
        mr.revenire_z11(x.d, x.plan, conexiune=lambda: _Legatura(x.conn))
    assert all(g["facturi"]["1"]["status"] == "emisa" for g in x.citeste(x.inventar).values() if "1" in g["facturi"])   # nimic inversat
    with x.conn.cursor() as cur:
        cur.execute("DELETE FROM %s.perioade_blocate WHERE an = 2026 AND luna = 11" % s)
    assert mr.revenire_z11(x.d, x.plan, conexiune=lambda: _Legatura(x.conn)) == x.asteptat()
    assert x.citeste() == x.inventar
    assert "revenire" in x.stadii()
