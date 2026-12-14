"""Concurență și recuperare între jurnal și OPRIT; callback-uri locale fizice."""
import fcntl
from multiprocessing import get_context
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

if (Path(__file__).resolve().parents[1]/"scripts/reguli_publicare_migrare.py").is_file():
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from reguli_publicare_migrare import Plan, Refuz, inchide_sub_lacat

plan=Plan("17.5-P","a"*40,"b"*40,"core/migrare_exemplu.py","c"*64,"bonuri","cui_cumparator")
idop="id-proba"

def apel(d, intrerupe=None):
    d=Path(d)
    def citeste(nume):
        path=d/nume
        if not path.exists(): return None
        rows=path.read_text().splitlines()
        if len(rows)!=1: raise Refuz("Inchideri multiple")
        return tuple(rows[0].split())
    def scrie(nume,valori):
        with (d/nume).open("a") as f:
            f.write(" ".join(valori)+"\n"); f.flush(); os.fsync(f.fileno())
        if intrerupe==nume: raise InterruptedError(nume)
    with (d/"lacat").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        inchide_sub_lacat(plan,idop,lambda:citeste("jurnal"),lambda:citeste("oprit"),
            lambda:scrie("jurnal",(plan.lot,plan.e,idop)),lambda:scrie("oprit",(plan.lot,plan.e)))


class Inchidere(unittest.TestCase):
    def assertInchidereUnica(self,d):   # [17.5-P0] ajutorul de aserție, cu nume assert* (contorul static al porții)
        self.assertEqual((d/"jurnal").read_text().splitlines(),[" ".join((plan.lot,plan.e,idop))])
        self.assertEqual((d/"oprit").read_text().splitlines(),[" ".join((plan.lot,plan.e))])

    def test_procese_concurente(self):
        with TemporaryDirectory() as cale:
            with get_context("spawn").Pool(3) as pool: pool.map(apel,[cale]*6)
            self.assertInchidereUnica(Path(cale))

    def test_reia_dupa_jurnal_sau_dupa_semnal(self):
        for pas in ("jurnal","oprit"):
            with self.subTest(pas=pas), TemporaryDirectory() as cale:
                with self.assertRaises(InterruptedError): apel(cale,pas)
                apel(cale); apel(cale); self.assertInchidereUnica(Path(cale))

    def test_stari_contradictorii(self):
        for nume,text in [("jurnal","P alt E"),("jurnal","x\nx"),("oprit","17.5-P "+plan.e)]:
            with self.subTest(nume=nume), TemporaryDirectory() as cale:
                d=Path(cale); (d/nume).write_text(text+"\n")
                with self.assertRaises(Refuz): apel(cale)
                self.assertEqual((d/nume).read_text(),text+"\n")



# ---------------------------------------------------------------------------------------------------------------------------------------------
# [17.5-U756, AC759] semnalul OPRIT al primei lansări refuzate nu mai blochează confirmarea operației ajunse la 75; un STOP autentic, un semnal
# al altui lot sau unul de origine incertă rămân opozabili. Depozit Git temporar, jurnal (LOT_JURNAL), coadă (OPRIT_DIR) și canal simulate.
# ---------------------------------------------------------------------------------------------------------------------------------------------
import hashlib
import json
import subprocess
import time

import pytest

import reguli_publicare_migrare as R

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
LOT_P = "17.5-PROBA"


def _jurnal(repo, *a):
    r = subprocess.run([sys.executable, "scripts/jurnal_lot.py", *a], cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _oprit(repo, stare, sha="-"):
    subprocess.run(["sh", "scripts/incheie_lot.sh", LOT_P, stare, sha, "refuz la prima lansare a publicării"], cwd=repo, check=True,
                   capture_output=True)


@pytest.fixture
def publicare_75(tmp_path, monkeypatch):
    """Prima lansare refuzată (stop + OPRIT nepublicat), relansarea ajunsă la 75 pe același SHA (operația id2), stub-urile canalului."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    for f in SCRIPTS.iterdir():
        if f.is_file() and f.name != "publica_prod.sh":
            (repo / "scripts" / f.name).symlink_to(f)
    (repo / "scripts" / "publica_prod.sh").write_text('#!/bin/sh\necho "restart $*" >> "%s"\n' % (tmp_path / "restarturi.txt"))
    (tmp_path / "ghid" / "oprite").mkdir(parents=True)
    monkeypatch.setenv("LOT_JURNAL", str(tmp_path / "jurnal.log"))
    monkeypatch.setenv("OPRIT_DIR", str(tmp_path / "ghid"))
    monkeypatch.setenv("LOT", LOT_P)
    monkeypatch.delenv("ALERTA_CMD", raising=False)
    for a in (["init", "-q", "-b", "main"], ["-c", "user.name=p", "-c", "user.email=p@localhost", "commit", "-q", "--allow-empty", "-m", "E"]):
        subprocess.run(["git", *a], cwd=repo, check=True)
    e = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    id1 = _jurnal(repo, "inceput", LOT_P, "publicare")
    _jurnal(repo, "sfarsit", LOT_P, "publicare", id1, "stop")
    _oprit(repo, "nepublicat")
    time.sleep(1.1)
    id2 = _jurnal(repo, "inceput", LOT_P, "publicare")
    d = R.dir_operatie(R.comun(repo), e, id2)
    plan = R.Plan(LOT_P, "c" * 40, e, "core/migrare_proba.py", "d" * 64, "bonuri", "cui_cumparator")
    R.adauga_stadiu(d, "deschisa")
    canal = {"stare": "asteapta_migrare"}
    monkeypatch.setattr(R, "operatie_curenta", lambda repo_, e_, lot=None: (plan, dict(lot=LOT_P, e=e, operatie=id2), d))
    monkeypatch.setattr(R, "_stare_registru", lambda repo_, e_, op: (0, dict(stare="pregatit", rand=[plan.fisier, plan.digest, "rulata", e]))
                        if canal["stare"] == "pregatit" else (1, dict(stare="asteapta_migrare")))
    monkeypatch.setattr(R, "brate_publicare", lambda repo_, e_, op: ((e, e, e, e), True, [], e))
    _jurnal(repo, "sfarsit", LOT_P, "publicare", id2, "asteapta_migrare", "e=%s operatie=%s" % (e, id2))
    monkeypatch.chdir(repo)
    assert R._main_adaptor(["asteapta", e, id2]) == 0
    return dict(repo=repo, e=e, op=id2, d=d, canal=canal, tmp=tmp_path)


def _confirma(p):
    try:
        return R.confirma_operatie(p["repo"], ["publica_lot.sh", "--confirma-migrare", LOT_P, p["e"]], LOT_P, p["e"]), None
    except R.Refuz as ex:
        return 1, str(ex)


def _publicate(p):
    return sum(1 for ln in (p["tmp"] / "jurnal.log").read_text().splitlines()
               if ln.split("\t")[1:3] == ["publicare", "sfarsit"] and ln.split("\t")[5] == "publicat")


def _restarturi(p):
    f = p["tmp"] / "restarturi.txt"
    return len(f.read_text().splitlines()) if f.exists() else 0


def test_ac759_semnalul_primei_lansari_arhivat_la_75_si_confirmarea_trece(publicare_75):
    p = publicare_75
    activ = p["tmp"] / "ghid" / ("OPRIT_%s.txt" % LOT_P)
    assert not activ.exists(), "la 75 a rămas un OPRIT terminal activ"
    arh = sorted((p["d"] / "semnale_anterioare").iterdir())
    assert len(arh) == 2
    rec = json.loads(arh[1].read_text()) if arh[1].suffix == ".json" else json.loads(arh[0].read_text())
    octeti = (arh[0] if arh[0].suffix != ".json" else arh[1]).read_bytes()
    assert rec["sha256"] == hashlib.sha256(octeti).hexdigest() and "nepublicat" in rec["continut"] and "stop" in rec["motiv"]
    assert R.semnal(LOT_P) is None
    p["canal"]["stare"] = "pregatit"   # acordul, backupul și migrarea simulate
    assert _confirma(p) == (0, None)
    assert _publicate(p) == 1 and _restarturi(p) == 1
    assert activ.read_text().split()[3:6] == [LOT_P, "publicat", p["e"]]
    assert _confirma(p) == (0, None), "reluarea confirmării după succes"
    assert _publicate(p) == 1 and _restarturi(p) == 1


def test_ac759_stop_autentic_dupa_75_ramane_opozabil(publicare_75):
    p = publicare_75
    time.sleep(1.1)
    _oprit(p["repo"], "nepublicat")
    inainte = (p["tmp"] / "ghid" / ("OPRIT_%s.txt" % LOT_P)).read_bytes()
    p["canal"]["stare"] = "pregatit"
    rc, refuz = _confirma(p)
    assert rc == 1 and "nepublicat" in refuz
    assert (p["tmp"] / "ghid" / ("OPRIT_%s.txt" % LOT_P)).read_bytes() == inainte
    assert _publicate(p) == 0 and _restarturi(p) == 0


@pytest.mark.parametrize("semnal,motiv", [("OPRIT — gata: 17.5-ALTUL nepublicat - 2026-12-14T10:00:00+02:00\n", "ilizibil"),
                                          ("OPRIT — gata: %s nepublicat - 2026-12-01T10:00:00+02:00\n" % LOT_P, "nepublicat"),
                                          ("OPRIT — gata: %s publicat %s 2026-12-01T10:00:00+02:00\n" % (LOT_P, "f" * 40), "altei publicari")])
def test_ac759_semnal_strain_sau_incert_blocheaza(publicare_75, semnal, motiv):
    p = publicare_75
    f = p["tmp"] / "ghid" / "oprite" / ("OPRIT_%s.txt" % LOT_P)
    f.write_text(semnal)
    p["canal"]["stare"] = "pregatit"
    rc, refuz = _confirma(p)
    assert rc == 1 and motiv in refuz
    assert f.read_text() == semnal
    assert _publicate(p) == 0 and _restarturi(p) == 0


def test_ac759_migrare_nerulata_nicio_aprobare_implicita(publicare_75):
    p = publicare_75
    assert _confirma(p) == (75, None)
    assert _publicate(p) == 0 and _restarturi(p) == 0


if __name__=="__main__": unittest.main(verbosity=2)
