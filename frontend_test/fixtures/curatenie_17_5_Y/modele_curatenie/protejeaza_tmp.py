"""Verifică obiectele care trebuie păstrate înainte de arhivare sau curățare."""
import fnmatch
import os
from pathlib import Path
import stat
import sys

PROTEJATE = ("tmux-*", "systemd-*", "snap-*", ".X*", "pytest-of-*", "e2e_poarta_capturi")

def rezervat(nume):
    return any(fnmatch.fnmatchcase(nume, model) for model in PROTEJATE)

def temporare_proba():
    """Validează împreună directorul probei, HOME fictiv și spațiul inventariat."""
    raw = os.environ.get("ICONTA_PROBA_CURATENIE")
    if raw is None:
        return Path("/tmp")
    root = Path(raw)
    if (not root.is_absolute() or str(root.resolve(strict=True)) != raw
            or root.is_relative_to(Path("/tmp").resolve())
            or not root.name.startswith("iconta-proba-V-")
            or any(ord(char) < 32 for char in raw)):
        raise ValueError("rădăcină de probă neeligibilă")
    home = root / "home"
    temporare = root / "temporare"
    if os.environ.get("HOME") != str(home):
        raise ValueError("HOME trebuie să fie cel al probei")
    for path in (root, home, temporare):
        st = path.lstat()
        if (not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid()
                or stat.S_IMODE(st.st_mode) != 0o700 or path.is_mount()):
            raise ValueError("proba cere directoare private proprii, cu mod 0700")
    for path in (home / "arhiva", home / "iconta_nou", home / "ghid_incoming"):
        if (path.resolve(strict=True) != path or not path.is_dir()
                or path.stat().st_uid != os.geteuid() or path.is_mount()):
            raise ValueError("destinație operațională în afara copiei")
    return temporare


def fisier_temporar(cale):
    p = Path(cale)
    st = p.lstat()
    return (p.parent == temporare_proba() and stat.S_ISREG(st.st_mode)
            and st.st_uid == os.geteuid() and eligibil(p))


def eligibil(cale):
    p = Path(cale).absolute()
    if any(rezervat(nume) for nume in p.parts) or p.resolve() != p:
        return False
    dev = p.lstat().st_dev
    def verifica(x):
        st = x.lstat()
        if rezervat(x.name) or st.st_dev != dev or stat.S_ISSOCK(st.st_mode):
            return False
        if stat.S_ISDIR(st.st_mode):
            if os.path.ismount(x):
                return False
            return all(verifica(f) for f in x.iterdir())
        return stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode)
    return verifica(p)

def generat(cale):
    p=Path(cale)
    if not p.is_absolute() or p.resolve() != p or any(rezervat(n) for n in p.parts):
        return False
    # Nici o configurare greșită a E2E_TEMP nu autorizează ștergerea
    # ierarhiilor sistemului. /var/tmp rămâne un spațiu temporar separat.
    radacini_sistem = ("/etc", "/usr", "/boot", "/dev", "/sys", "/proc",
                       "/opt", "/run", "/bin", "/sbin", "/lib", "/lib64", "/root")
    if any(p.is_relative_to(n) for n in radacini_sistem):
        return False
    if p.is_relative_to("/var") and Path("/var/tmp") not in p.parents:
        return False
    if p.exists() and p.stat().st_uid != os.geteuid():
        return False
    if any(p == q or p in q.parents for q in (Path("/tmp"), Path.home().resolve(), Path.cwd().resolve(), Path(__file__).resolve())):
        return False
    return (not os.path.lexists(p)) or (p.is_dir() and eligibil(p))


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--temporare"]:
            print(temporare_proba())
            ok = True
        elif len(sys.argv) == 3 and sys.argv[1] == "--fisier-temporar":
            ok = fisier_temporar(sys.argv[2])
        elif len(sys.argv)==3 and sys.argv[1]=="--generat":
            ok=generat(sys.argv[2])
        else:
            ok=len(sys.argv)==2 and eligibil(sys.argv[1])
    except (OSError, RuntimeError, ValueError):
        ok = False
    sys.exit(0 if ok else 1)
