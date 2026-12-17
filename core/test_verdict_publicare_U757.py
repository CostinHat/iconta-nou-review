# -*- coding: utf-8 -*-
"""core/test_verdict_publicare_U757.py — AC700 (R176): verdictul final al publicatorului cere ambele destinații.

Se rulează pasul real al publicatorului (`sh scripts/publica_lot.sh --verdict-final <lot> <id> <principal> <sha>`, aceeași funcție
`verdict_final` pe care o cheamă publicarea după restart) în depozite temporare: un depozit principal și două depozite goale, „origin” și
„public”, ca destinații locale. Jurnalul (LOT_JURNAL) și semnalul (OPRIT_DIR, fără alertă) sunt ale probei. Fără împingere reală, fără
restart: destinațiile se pregătesc cu git în directorul temporar.

Nominal: HEAD, origin/main și public/main la SHA-ul candidatului → „publicat”, cod 0, semnal de succes. Negativ: public/main un commit în
urmă, decalajul inversat, referința eliminată, destinația necitibilă, HEAD nepotrivit, copia locală refs/remotes falsă → „incomplet”,
cod nenul, zero semnale de succes, motivul în jurnal și în semnal.
"""
import os
import subprocess

import pytest

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOT = "99.9-U757T"
FARA_HOOK = ["-c", "core.hooksPath=/dev/null", "-c", "user.name=Proba", "-c", "user.email=proba@example.invalid"]


def _git(cwd, *a):
    return subprocess.run(["git", *FARA_HOOK, *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def lume(tmp_path):
    """principal: c1 -> c2 (candidatul); origin.git și public.git primesc c2 (stare nominală)."""
    for d in ("origin.git", "public.git"):
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp_path / d)], check=True)
    p = tmp_path / "principal"
    subprocess.run(["git", "init", "-q", "-b", "main", str(p)], check=True)
    (p / "f.txt").write_text("1\n")
    _git(p, "add", "f.txt")
    _git(p, "commit", "-q", "-m", "c1")
    c1 = _git(p, "rev-parse", "HEAD")
    (p / "f.txt").write_text("2\n")
    _git(p, "commit", "-q", "-am", "c2")
    c2 = _git(p, "rev-parse", "HEAD")
    for d in ("origin", "public"):
        _git(p, "remote", "add", d, str(tmp_path / (d + ".git")))
        _git(p, "push", "-q", d, "main")
    semnal = tmp_path / "semnal"
    semnal.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("ALERTA_CMD",)}
    env.update(LOT_JURNAL=str(tmp_path / "jurnal.log"), OPRIT_DIR=str(semnal), GIT_CONFIG_PARAMETERS="'core.hooksPath=/dev/null'")
    return {"p": p, "c1": c1, "c2": c2, "tmp": tmp_path, "semnal": semnal, "env": env}


def _ruleaza(lume, sha=None):
    sha = sha or lume["c2"]
    py = os.path.join(RAD, "venv", "bin", "python")
    id_ = subprocess.run([py, "scripts/jurnal_lot.py", "inceput", LOT, "publicare"], cwd=RAD, env=lume["env"],
                         capture_output=True, text=True, check=True).stdout.strip()
    r = subprocess.run(["sh", "scripts/publica_lot.sh", "--verdict-final", LOT, id_, str(lume["p"]), sha], cwd=RAD, env=lume["env"],
                       capture_output=True, text=True)
    jurnal = [l.split("\t") for l in open(lume["env"]["LOT_JURNAL"], encoding="utf-8").read().splitlines()]
    sf = [l for l in jurnal if l[0] == LOT and l[1] == "publicare" and l[2] == "sfarsit"]
    semnal = (lume["semnal"] / ("OPRIT_%s.txt" % LOT)).read_text(encoding="utf-8")
    return r, sf, semnal


def _cere_incomplet(r, sf, semnal, motiv):
    assert r.returncode != 0, r.stdout
    assert "[publica_lot] incomplet " in r.stdout and "[publica_lot] publicat" not in r.stdout
    assert len(sf) == 1 and sf[0][5] == "incomplet" and motiv in sf[0][8], sf
    assert semnal.startswith("OPRIT — gata: %s nepublicat - " % LOT), semnal
    return True


def test_ambele_destinatii_la_candidat_publicat(lume):
    r, sf, semnal = _ruleaza(lume)
    assert r.returncode == 0, r.stdout + r.stderr
    c2 = lume["c2"]
    assert "destinație origin/main: așteptat %s, citit %s, disponibilă da" % (c2, c2) in r.stdout
    assert "destinație public/main: așteptat %s, citit %s, disponibilă da" % (c2, c2) in r.stdout
    assert "[publica_lot] publicat %s" % c2 in r.stdout
    assert len(sf) == 1 and sf[0][5] == "publicat"
    assert semnal.startswith("OPRIT — gata: %s publicat %s " % (LOT, c2))


def test_public_un_commit_in_urma_e_incomplet(lume):
    _git(lume["p"], "push", "-q", "-f", "public", "%s:refs/heads/main" % lume["c1"])
    r, sf, semnal = _ruleaza(lume)
    assert _cere_incomplet(r, sf, semnal, "public/main la %s, nu la %s" % (lume["c1"], lume["c2"]))
    assert "origin/main" not in sf[0][8]


def test_origin_un_commit_in_urma_e_incomplet(lume):
    _git(lume["p"], "push", "-q", "-f", "origin", "%s:refs/heads/main" % lume["c1"])
    r, sf, semnal = _ruleaza(lume)
    assert _cere_incomplet(r, sf, semnal, "origin/main la %s, nu la %s" % (lume["c1"], lume["c2"]))


def test_referinta_eliminata_e_incomplet(lume):
    subprocess.run(["git", *FARA_HOOK, "update-ref", "-d", "refs/heads/main"], cwd=lume["tmp"] / "public.git", check=True)
    r, sf, semnal = _ruleaza(lume)
    assert _cere_incomplet(r, sf, semnal, "public/main absentă sau necitibilă")
    assert "destinație public/main: așteptat %s, citit necitibil, disponibilă nu" % lume["c2"] in r.stdout


def test_destinatie_necitibila_e_incomplet(lume):
    _git(lume["p"], "remote", "set-url", "origin", str(lume["tmp"] / "nu-exista.git"))
    r, sf, semnal = _ruleaza(lume)
    assert _cere_incomplet(r, sf, semnal, "origin/main absentă sau necitibilă")


def test_head_nepotrivit_e_incomplet(lume):
    _git(lume["p"], "reset", "-q", "--hard", lume["c1"])
    r, sf, semnal = _ruleaza(lume)
    assert _cere_incomplet(r, sf, semnal, "HEAD la %s, nu la %s" % (lume["c1"], lume["c2"]))


def test_copia_locala_nu_tine_loc_de_destinatie(lume):
    """refs/remotes/public/main spune c2, dar depozitul public e la c1: verdictul citește destinația, nu copia locală."""
    _git(lume["p"], "push", "-q", "-f", "public", "%s:refs/heads/main" % lume["c1"])
    _git(lume["p"], "update-ref", "refs/remotes/public/main", lume["c2"])
    assert _git(lume["p"], "rev-parse", "public/main") == lume["c2"]
    r, sf, semnal = _ruleaza(lume)
    assert _cere_incomplet(r, sf, semnal, "public/main la %s" % lume["c1"])


def test_publicarea_reala_trece_prin_acelasi_verdict():
    """Pasul final al publicării (după restart) este funcția probată aici; vechea verificare numai pe origin/main nu mai există."""
    s = open(os.path.join(RAD, "scripts", "publica_lot.sh"), encoding="utf-8").read()
    linii = [l for l in s.splitlines() if l.strip()]
    assert linii[-1] == 'verdict_final "$LOT" "$ID" "$PRINCIPAL" "$SHA"'
    assert 'rev-parse origin/main)" = "$SHA"' not in s
    assert s.count("ls-remote --exit-code") == 1
