"""protectie_snapshot_test.py — AC756 (17.5-U756, C349): protecția snapshoturilor aprobate ale bazei de test la `baza_test.sh salveaza`.

DE CE. `baza_test.sh salveaza` citea ținta din profilul ~/.iconta/test.env (care suprascrie mediul) și a scris peste snapshotul aprobat S8
(snapshot_17_5_S8, dddb0f7e…) în 17.5-L2. Regula de acum: salvarea cere destinația EXPLICIT (`--destinatie <director>`) și se confruntă, sub
lacătul bazei de test și ÎNAINTE de orice deschidere pentru scriere, cu:
  - ținta efectivă din profil (BAZA_TEST_DIR din fișierul de profil: snapshotul pe care îl restaurează poarta);
  - snapshoturile aprobate: rândurile `snapshot:` / `snapshot_sha256:` din fișele de pornire (~/ghid_incoming/pornire_*.txt, și cele arhivate
    în ~/ghid_incoming/oprite/), țintele BAZA_TEST_DIR ale tuturor profilurilor ~/.iconta/test*.env și rândurile din
    ~/.iconta/snapshoturi_aprobate.txt (o cale pe rând, opțional urmată de sha256);
  - generația existentă: destinația trebuie să fie o generație NOUĂ (fără iconta_test.dump, nici legătură, nici fișier parțial).
Confruntarea compară căile rezolvate (realpath: legătura simbolică de director sau de fișier nu ocolește), identitatea fișierului
(st_dev, st_ino: legătura fizică nu ocolește) și amprenta (sha256: o copie identică a unui dump aprobat e tot aprobată).

Uz (din baza_test.sh): python3 scripts/protectie_snapshot_test.py verifica <destinație> <profil_dir> [<shell_dir>] -> 0 = permis
(tipărește destinația rezolvată), 1 = REFUZ (motivele pe ieșire), 2 = apel greșit.
"""
import hashlib
import os
import re
import sys

NUME_DUMP = "iconta_test.dump"


def _sha256(cale):
    h = hashlib.sha256()
    with open(cale, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _profil_dir(cale_profil):
    """BAZA_TEST_DIR dintr-un fișier de profil (forma KEY=valoare, cu ghilimele opționale și $HOME) -> cale sau None."""
    try:
        text = open(cale_profil, encoding="utf-8").read()
    except OSError:
        return None
    valoare = None
    for ln in text.splitlines():
        m = re.match(r"\s*(?:export\s+)?BAZA_TEST_DIR=(.*)$", ln)
        if m:
            valoare = m.group(1).strip().strip("'\"")
    if not valoare:
        return None
    return os.path.expanduser(valoare.replace("$HOME", os.path.expanduser("~")).replace("${HOME}", os.path.expanduser("~")))


def snapshoturi_aprobate(home=None):
    """[dict(cale, sha256, sursa)] — snapshoturile aprobate cunoscute pe server (vezi docstringul modulului)."""
    home = home or os.path.expanduser("~")
    out = []
    gi = os.path.join(home, "ghid_incoming")
    fise = []
    for d in (gi, os.path.join(gi, "oprite")):
        if os.path.isdir(d):
            fise += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith("pornire_") and f.endswith(".txt")]
    for fisa in fise:
        try:
            text = open(fisa, encoding="utf-8").read()
        except OSError:
            continue
        cale = sha = None
        for ln in text.splitlines():
            m = re.match(r"\s*snapshot:\s*(\S+)", ln)
            if m:
                cale = m.group(1)
            m = re.match(r"\s*snapshot_sha256:\s*([0-9a-f]{64})", ln)
            if m:
                sha = m.group(1)
        if cale or sha:
            if cale and not os.path.isabs(cale):
                cale = os.path.join(home, cale)
            if cale and os.path.basename(cale) != NUME_DUMP and not cale.endswith(".dump"):
                cale = os.path.join(cale, NUME_DUMP)
            out.append(dict(cale=cale, sha256=sha, sursa=fisa))
    dir_iconta = os.path.join(home, ".iconta")
    if os.path.isdir(dir_iconta):
        for f in sorted(os.listdir(dir_iconta)):
            if re.match(r"^test.*\.env$", f):
                d = _profil_dir(os.path.join(dir_iconta, f))
                if d:
                    out.append(dict(cale=os.path.join(d, NUME_DUMP), sha256=None, sursa=os.path.join(dir_iconta, f)))
    lista = os.path.join(dir_iconta, "snapshoturi_aprobate.txt")
    if os.path.exists(lista):
        for ln in open(lista, encoding="utf-8").read().splitlines():
            p = ln.split()
            if not p or p[0].startswith("#"):
                continue
            cale = os.path.expanduser(p[0])
            if os.path.isdir(cale) or not cale.endswith(".dump"):
                cale = os.path.join(cale, NUME_DUMP)
            out.append(dict(cale=cale, sha256=(p[1] if len(p) > 1 and re.match(r"^[0-9a-f]{64}$", p[1]) else None), sursa=lista))
    return out


def _real(p):
    return os.path.realpath(p) if p else None


def verifica(destinatie, profil_dir, shell_dir=None, home=None):
    """(refuzuri, dump_final) — refuzurile ca text; listă goală = permis. Nu scrie nimic și nu creează directoare."""
    refuz = []
    if not destinatie or not destinatie.strip():
        return ["destinația lipsește: salvarea cere `--destinatie <director>` explicit (nu se ia din profil sau din mediu)"], None
    dest = os.path.abspath(os.path.expanduser(destinatie))
    dest_real = _real(dest)
    dump = os.path.join(dest_real, NUME_DUMP)
    if shell_dir and profil_dir and _real(shell_dir) != _real(profil_dir):
        refuz.append("ținta din mediu (BAZA_TEST_DIR=%s) diferă de ținta efectivă a profilului (%s): profilul ar suprascrie mediul; "
                     "dă destinația explicit cu --destinatie și scoate BAZA_TEST_DIR din mediu" % (shell_dir, profil_dir))
    if profil_dir and dest_real == _real(profil_dir):
        refuz.append("destinația %s este ținta efectivă a profilului (BAZA_TEST_DIR=%s), snapshotul restaurat de poartă" % (dest, profil_dir))
    aprobate = snapshoturi_aprobate(home)
    stat_dump = os.stat(dump) if os.path.exists(dump) else None
    sha_dump = None
    for a in aprobate:
        cale = a["cale"]
        if cale and dest_real == _real(os.path.dirname(cale)):
            refuz.append("destinația %s este directorul snapshotului aprobat %s (sursa: %s)" % (dest, cale, a["sursa"]))
            continue
        if stat_dump is not None:
            if cale and os.path.islink(dump) and _real(cale) == _real(dump):
                refuz.append("destinația %s duce (legătură simbolică) la snapshotul aprobat %s (sursa: %s)" % (dest, cale, a["sursa"]))
            elif cale and os.path.exists(cale):
                s = os.stat(cale)
                if (s.st_dev, s.st_ino) == (stat_dump.st_dev, stat_dump.st_ino):
                    refuz.append("%s este legătură fizică la snapshotul aprobat %s (sursa: %s)" % (dump, cale, a["sursa"]))
            if a["sha256"]:
                sha_dump = sha_dump or _sha256(dump)
                if sha_dump == a["sha256"]:
                    refuz.append("%s are amprenta snapshotului aprobat %s… (sursa: %s)" % (dump, a["sha256"][:16], a["sursa"]))
    if os.path.lexists(os.path.join(dest, NUME_DUMP)) or os.path.lexists(dump):
        refuz.append("destinația %s are deja %s: salvarea scrie numai într-o generație nouă (director fără dump)" % (dest, NUME_DUMP))
    return list(dict.fromkeys(refuz)), dump


def main(argv):
    if len(argv) < 3 or argv[0] != "verifica":
        print(__doc__)
        return 2
    refuz, dump = verifica(argv[1], argv[2], argv[3] if len(argv) > 3 else None)
    if refuz:
        for r in refuz:
            print("[baza_test] REFUZ: %s" % r)
        print("[baza_test] REFUZ: nimic nu s-a deschis pentru scriere")
        return 1
    print(dump)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
