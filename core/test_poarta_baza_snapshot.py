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
