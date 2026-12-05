"""Declanșează contractul la primul commit al pornirii curente pe ramura lucru/*."""
import fcntl
from pathlib import Path
import subprocess
import sys

import jurnal_lot as jurnal


def start_lot(randuri, lot):
    for rand in reversed(randuri):
        if len(rand) >= 9 and rand[:3] == [lot, "pornire", "inceput"]:
            return rand[6], rand[4]
    return None


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def verifica():
    lot = jurnal.lot_curent()
    pornire = start_lot(jurnal.citeste_jurnal(), lot)
    if not pornire:
        if git("rev-list", "--count", "main..HEAD") != "1":
            return 0
        return subprocess.call([sys.executable, "scripts/publica_lot.py", "--proba", lot])
    operatie, baza = pornire
    parinte = git("rev-parse", "HEAD^")
    if subprocess.run(["git", "merge-base", "--is-ancestor", baza, parinte]).returncode:
        print("REFUZ: părintele commitului nu descinde din baza pornirii.", file=sys.stderr)
        return 1
    # Fișierul este local worktree-ului, distinct pe ramură și operație de pornire.
    cheie = "%s %s %s " % (lot, operatie, git("symbolic-ref", "HEAD"))
    cale = Path(git("rev-parse", "--git-path", "proba_la_commit.log"))
    with cale.open("a+", encoding="utf-8") as marcaje:
        fcntl.flock(marcaje, fcntl.LOCK_EX)
        marcaje.seek(0)
        for rand in marcaje:
            if rand.startswith(cheie):
                confirmat = rand[len(cheie):].strip()
                if not subprocess.run(["git", "merge-base", "--is-ancestor", confirmat, "HEAD"]).returncode:
                    return 0
        rc = subprocess.call([sys.executable, "scripts/publica_lot.py", "--proba", lot])
        if rc == 0:
            marcaje.write(cheie + git("rev-parse", "HEAD") + "\n")
        return rc


if __name__ == "__main__":
    sys.exit(verifica())
