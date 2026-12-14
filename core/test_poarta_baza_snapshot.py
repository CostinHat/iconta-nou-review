"""C280: baza.json folosește configurația restauratorului, inclusiv test.env."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import poarta_baza as baza


def configuratie(tmp, monkeypatch, randuri=""):
    cfg = tmp / ".iconta" / "test.env"
    cfg.parent.mkdir(exist_ok=True)
    cfg.write_text(randuri)
    monkeypatch.setenv("HOME", str(tmp))
    monkeypatch.delenv("BAZA_TEST_ENV", raising=False)
    monkeypatch.delenv("BAZA_TEST_DIR", raising=False)
    return cfg


def dump(dosar, octeti):
    dosar.mkdir(parents=True, exist_ok=True)
    (dosar / "iconta_test.dump").write_bytes(octeti)
    return hashlib.sha256(octeti).hexdigest()


def test_c280_director_implicit_si_export(tmp_path, monkeypatch):
    configuratie(tmp_path, monkeypatch)
    istoric = dump(tmp_path / "backups_test", b"arhiva implicita")
    selectat = dump(tmp_path / "selectat", b"alta arhiva")
    assert baza._amprenta_dump(tmp_path) == istoric
    monkeypatch.setenv("BAZA_TEST_DIR", str(tmp_path / "selectat"))
    assert baza._amprenta_dump(tmp_path) == selectat


def test_c280_env_al_restauratorului_inclusiv_cale_relativa(tmp_path, monkeypatch):
    configuratie(tmp_path, monkeypatch)
    cfg = tmp_path / "configuratie privata"
    cfg.write_text("BAZA_TEST_DIR='date cu spatii'\n")
    monkeypatch.setenv("BAZA_TEST_ENV", str(cfg))
    monkeypatch.setenv("BAZA_TEST_DIR", str(tmp_path / "alta"))
    dump(tmp_path / "alta", b"nu este restaurata")
    asteptat = dump(tmp_path / "date cu spatii", b"restaurata")
    assert baza._amprenta_dump(tmp_path) == asteptat


def test_c280_dump_configurat_absent(tmp_path, monkeypatch):
    configuratie(tmp_path, monkeypatch, 'BAZA_TEST_DIR="$HOME/arhiva lipsa"\n')
    dump(tmp_path / "backups_test", b"nu este substitut")
    with pytest.raises(FileNotFoundError):
        baza._amprenta_dump(tmp_path)


@pytest.mark.parametrize("schimbat", [False, True])
def test_c280_antetul_scris_sau_refuzat(tmp_path, monkeypatch, schimbat):
    # Rulează main() cu Git și două dumpuri. Numai treptele costisitoare sunt înlocuite.
    binar = tmp_path / "iconta_nou/venv/bin/python"
    binar.parent.mkdir(parents=True)
    binar.symlink_to(sys.executable)
    root = tmp_path / "repo"
    docs = root / "docs/dovezi/16_0"
    docs.mkdir(parents=True)
    scripts = root / "scripts"
    scripts.mkdir()
    for nume in ("baza_test.sh", "lacat_test.sh"):
        (scripts / nume).write_bytes((ROOT / "scripts" / nume).read_bytes())
    (scripts / "genereaza_manifest_plasa.py").write_text("raise SystemExit(0)\n")
    (root / baza.L.MANIFEST).write_text("# manifest de probă\n")
    configuratie(tmp_path, monkeypatch, 'BAZA_TEST_DIR="$HOME/lot"\n')
    initial = dump(tmp_path / "backups_test", b"vechi")
    activ = dump(tmp_path / "lot", b"nou")
    (docs / "snapshot.json").write_text(json.dumps({"id": "vechi", "arhiva_sha256": initial}))
    for args in (["init", "-q", "-b", "main"], ["add", "."],
                 ["-c", "user.name=Test", "-c", "user.email=test@localhost", "commit", "-qm", "test"]):
        subprocess.run(["git", *args], cwd=root, check=True)
    monkeypatch.setattr(baza, "RAD", str(root))
    monkeypatch.setattr(baza.JL, "lot_curent", lambda: "17.5-F156")
    monkeypatch.setattr(baza, "_versiune_pytest", lambda wt: "test")
    monkeypatch.setenv("POARTA_JURNALE", str(tmp_path))
    def trepte(*args, **kwargs):
        if schimbat:
            dump(tmp_path / "lot", b"inlocuit")
        return {}, []
    monkeypatch.setattr(baza.L, "ruleaza_trepte", trepte)
    rc = baza.main()
    raport = root / "docs/dovezi/17_5_F156/baza.json"
    if schimbat:
        assert rc == 1 and not raport.exists()
    else:
        assert rc == 0
        antet = json.loads(raport.read_text())["antet"]
        assert antet["snapshot_arhiva_sha256"] == activ
        assert antet["snapshot_arhiva_la_fel_cu_cea_din_16_0"] is False
        assert antet["snapshot_id"] == "sha256:" + activ


# ---------------------------------------------------------------------------------------------------------------------------------------------
# [17.5-U756, AC756] `baza_test.sh salveaza` cere destinația explicit și refuză, ÎNAINTE de orice deschidere pentru scriere, ținta profilului,
# snapshoturile aprobate (direct, prin legătură simbolică de director sau de fișier, prin legătură fizică) și o generație existentă.
# Hermetic: HOME temporar, lacăt separat, psql / pg_dump / pg_restore simulați (pg_dump scrie un dump sintetic și își consemnează apelul).
# ---------------------------------------------------------------------------------------------------------------------------------------------
import os
import time

APROBAT = b"PGDMP dump aprobat sintetic\n"


def _salvare(tmp):
    home = tmp / "home"
    (home / ".iconta").mkdir(parents=True)
    (home / "ghid_incoming").mkdir()
    profil = home / "profil_aprobat"
    profil.mkdir()
    (profil / "iconta_test.dump").write_bytes(b"PGDMP dump al profilului\n")
    sintetic = home / "sintetic"
    sintetic.mkdir()
    (sintetic / "iconta_test.dump").write_bytes(APROBAT)
    (home / ".iconta" / "test.env").write_text(
        "DB_HOST=localhost\nDB_PORT=5432\nDB_USER=u\nDB_PASSWORD=p\nDB_NAME=iconta_test\nBAZA_TEST_DIR=%s\n" % profil)
    (home / "ghid_incoming" / "pornire_17_5_PROBA.txt").write_text(
        "lot: 17.5-PROBA\nsnapshot: sintetic/iconta_test.dump\nsnapshot_sha256: %s\n" % hashlib.sha256(APROBAT).hexdigest())
    binar = tmp / "bin"
    binar.mkdir()
    apeluri = tmp / "apeluri.txt"
    (binar / "psql").write_text('#!/bin/sh\necho iconta_test\n')
    (binar / "pg_dump").write_text(
        '#!/bin/sh\necho "pg_dump $*" >> "%s"\nwhile [ $# -gt 0 ]; do [ "$1" = -f ] && F="$2"; shift; done\n'
        'printf "PGDMP generatie noua\\n" > "$F"\n[ -n "${PG_DUMP_LENT:-}" ] && sleep "$PG_DUMP_LENT"\n'
        '[ -n "${PG_DUMP_CADE:-}" ] && exit 1\nexit 0\n' % apeluri)
    (binar / "pg_restore").write_text('#!/bin/sh\nfor a; do F="$a"; done\nhead -c 5 "$F" | grep -q PGDMP\n')
    for f in binar.iterdir():
        f.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("BAZA_TEST_DIR", "BAZA_TEST_ENV", "LACAT_TEST_PID")}
    env.update(HOME=str(home), PATH="%s:%s" % (binar, os.environ["PATH"]), LACAT_TEST_FISIER=str(tmp / "lacat"))
    return home, profil, sintetic, apeluri, env


def _ruleaza(env, *args, **kw):
    return subprocess.run(["sh", str(ROOT / "scripts" / "baza_test.sh"), "salveaza", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, **kw)


def _amprenta_fisiere(*dosare):
    out = {}
    for d in dosare:
        for f in sorted(Path(d).rglob("*")):
            st = os.lstat(f)
            out[str(f)] = (st.st_ino, st.st_mtime_ns, st.st_size, os.path.islink(f),
                           hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None)
    return out


def test_ac756_salvarea_fara_destinatie_refuza_inainte_de_scriere(tmp_path):
    home, profil, sintetic, apeluri, env = _salvare(tmp_path)
    inainte = _amprenta_fisiere(profil, sintetic)
    for e in (env, dict(env, BAZA_TEST_DIR=str(tmp_path / "permis"))):
        r = _ruleaza(e)
        assert r.returncode == 2 and "cere destinația explicit" in r.stdout
    assert not apeluri.exists() and not (tmp_path / "permis").exists()
    assert _amprenta_fisiere(profil, sintetic) == inainte


@pytest.mark.parametrize("caz", ["profil_direct", "aprobat_direct", "legatura_director", "legatura_fisier", "legatura_fizica",
                                 "mediu_permis_profil_aprobat", "copie_identica"])
def test_ac756_destinatie_aprobata_refuzata_inainte_de_deschidere(tmp_path, caz):
    home, profil, sintetic, apeluri, env = _salvare(tmp_path)
    nou = tmp_path / "nou"
    if caz == "profil_direct":
        dest, motiv = profil, "ținta efectivă a profilului"
    elif caz == "aprobat_direct":
        dest, motiv = sintetic, "directorul snapshotului aprobat"
    elif caz == "legatura_director":
        (tmp_path / "alias").symlink_to(sintetic, target_is_directory=True)
        dest, motiv = tmp_path / "alias", "directorul snapshotului aprobat"
    elif caz == "legatura_fisier":
        nou.mkdir()
        (nou / "iconta_test.dump").symlink_to(sintetic / "iconta_test.dump")
        dest, motiv = nou, "legătură simbolică"
    elif caz == "legatura_fizica":
        nou.mkdir()
        os.link(sintetic / "iconta_test.dump", nou / "iconta_test.dump")
        dest, motiv = nou, "legătură fizică"
    elif caz == "copie_identica":
        nou.mkdir()
        (nou / "iconta_test.dump").write_bytes(APROBAT)
        dest, motiv = nou, "amprenta snapshotului aprobat"
    else:
        env = dict(env, BAZA_TEST_DIR=str(tmp_path / "permis"))
        dest, motiv = tmp_path / "permis", "diferă de ținta efectivă a profilului"
    inainte = _amprenta_fisiere(profil, sintetic, tmp_path / "nou") if nou.exists() else _amprenta_fisiere(profil, sintetic)
    r = _ruleaza(env, "--destinatie", str(dest))
    assert r.returncode == 1, r.stdout + r.stderr
    assert motiv in r.stdout and "nimic nu s-a deschis pentru scriere" in r.stdout
    assert not apeluri.exists(), "pg_dump a fost pornit"
    dupa = _amprenta_fisiere(profil, sintetic, tmp_path / "nou") if nou.exists() else _amprenta_fisiere(profil, sintetic)
    assert dupa == inainte
    assert hashlib.sha256((sintetic / "iconta_test.dump").read_bytes()).hexdigest() == hashlib.sha256(APROBAT).hexdigest()
    assert not list(Path(os.path.realpath(dest)).glob(".iconta_test.dump.partial*"))


def test_ac756_generatie_noua_atomica_si_unica(tmp_path):
    home, profil, sintetic, apeluri, env = _salvare(tmp_path)
    inainte = _amprenta_fisiere(profil, sintetic)
    gen = tmp_path / "generatii" / "g1"
    r = _ruleaza(env, "--destinatie", str(gen))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (gen / "iconta_test.dump").read_bytes() == b"PGDMP generatie noua\n"
    sha = hashlib.sha256(b"PGDMP generatie noua\n").hexdigest()
    assert ("sha256=" + sha) in r.stdout and (gen / "iconta_test.dump.recipisa").read_text().startswith(sha)
    assert not list(gen.glob(".iconta_test.dump.partial*"))
    r2 = _ruleaza(env, "--destinatie", str(gen))
    assert r2.returncode == 1 and "generație nouă" in r2.stdout
    assert len(apeluri.read_text().splitlines()) == 1
    assert _amprenta_fisiere(profil, sintetic) == inainte


def test_ac756_pg_dump_intrerupt_nu_lasa_dump_aprobat(tmp_path):
    home, profil, sintetic, apeluri, env = _salvare(tmp_path)
    gen = tmp_path / "g_intrerupt"
    r = _ruleaza(dict(env, PG_DUMP_CADE="1"), "--destinatie", str(gen))
    assert r.returncode == 1 and "pg_dump a eșuat" in r.stdout
    assert len(apeluri.read_text().splitlines()) == 1
    assert not (gen / "iconta_test.dump").exists() and not list(gen.glob(".iconta_test.dump.partial*"))
    p = subprocess.Popen(["sh", str(ROOT / "scripts" / "baza_test.sh"), "salveaza", "--destinatie", str(tmp_path / "g_semnal")],
                         cwd=ROOT, env=dict(env, PG_DUMP_LENT="5"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for _ in range(100):
        if list((tmp_path / "g_semnal").glob(".iconta_test.dump.partial*")):
            break
        time.sleep(0.05)
    p.terminate()
    p.wait(timeout=20)
    assert p.returncode != 0
    assert not (tmp_path / "g_semnal" / "iconta_test.dump").exists()
    assert not list((tmp_path / "g_semnal").glob(".iconta_test.dump.partial*"))


def test_ac756_doua_salvari_concurente_o_singura_generatie(tmp_path):
    home, profil, sintetic, apeluri, env = _salvare(tmp_path)
    gen = tmp_path / "g_concurent"
    # 1) prin lacăt: a doua salvare e refuzată cât prima îl ține
    p1 = subprocess.Popen(["sh", str(ROOT / "scripts" / "baza_test.sh"), "salveaza", "--destinatie", str(gen)],
                          cwd=ROOT, env=dict(env, PG_DUMP_LENT="3"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for _ in range(100):
        if (tmp_path / "lacat").exists():
            break
        time.sleep(0.05)
    r2 = _ruleaza(env, "--destinatie", str(gen))
    out1, _ = p1.communicate(timeout=30)
    assert p1.returncode == 0 and "salvat" in out1
    assert r2.returncode == 1 and "REFUZ" in r2.stdout
    # 2) fără lacăt (reentrant, același deținător): publicarea atomică fără suprascriere lasă o singură generație
    gen2 = tmp_path / "g_concurent2"
    e = dict(env, LACAT_TEST_PID=str(os.getpid()), PG_DUMP_LENT="2")
    (tmp_path / "lacat").write_text("%d 0 test\n" % os.getpid())
    ps = [subprocess.Popen(["sh", str(ROOT / "scripts" / "baza_test.sh"), "salveaza", "--destinatie", str(gen2)], cwd=ROOT, env=e,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    rez = [p.communicate(timeout=30)[0] for p in ps]
    coduri = sorted(p.returncode for p in ps)
    assert coduri[0] == 0 and coduri[1] == 1, rez
    assert sum("salvat" in o for o in rez) == 1
    assert (gen2 / "iconta_test.dump").read_bytes() == b"PGDMP generatie noua\n"
    assert not list(gen2.glob(".iconta_test.dump.partial*"))
    assert (sintetic / "iconta_test.dump").read_bytes() == APROBAT
