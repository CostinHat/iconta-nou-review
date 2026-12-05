"""Două curățări simultane în fixtura V2; deținerea și disputa folosesc lacătul real al produsului."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

P = Path(__file__).resolve().parent
MODELE = P / "modele_curatenie"


def ruleaza(repo):
    with tempfile.TemporaryDirectory(prefix="iconta-proba-V-", dir=Path.home()) as d:
        rad = Path(d)
        h = rad/"home"
        tmp = rad/"temporare"
        h.mkdir(mode=0o700)
        tmp.mkdir(mode=0o700)
        g=h/"ghid_incoming"
        proiect=h/"iconta_nou"
        for path in (g,h/"arhiva",proiect/"scripts",proiect/"venv/bin"):
            path.mkdir(parents=True)
        for n in ("curatenie_server.sh","protejeaza_tmp.py"):
            shutil.copyfile(MODELE/n,g/n)
        (proiect/"venv/bin/python").symlink_to(sys.executable)
        shutil.copyfile(repo/"scripts/lacat_test.py",proiect/"scripts/lacat_test.py")
        subprocess.run(["git","init","-q",str(proiect)],check=True)
        martor = tmp/"iconta_martor_concurent.log"
        martor.write_text("eligibil")
        vechi=time.time()-10*86400
        os.utime(martor,(vechi,vechi))
        recent = tmp/"iconta_recent.log"
        recent.write_text("păstrat")
        # Blocăm primul proces după ce a luat lacătul, la inventarul worktree. Folosim un FIFO,
        # nu o temporizare probabilistică. Procesul concurent trece prin aceeași cale reală de ștergere.
        bin_dir=rad/"bin"
        bin_dir.mkdir()
        fifo=rad/"continua"
        os.mkfifo(fifo,0o600)
        ajuns=rad/"ajuns"
        git=shutil.which("git")
        intermediar=bin_dir/"git"
        intermediar.write_text('#!/bin/sh\nif [ "$1 $2" = "worktree list" ] && [ -n "$PROBA_PRIMUL" ] && [ ! -e "$REPER" ]; then\n  : > "$REPER"\n  read -r linie < "$BARIERA"\nfi\nexec "$GIT_REAL" "$@"\n')
        intermediar.chmod(0o700)
        env={"HOME":str(h),"PATH":str(bin_dir)+":"+os.defpath,"LC_ALL":"C",
             "ICONTA_PROBA_CURATENIE":str(rad),"LACAT_TEST_FISIER":str(rad/"lacat"),
             "GIT_REAL":git,"REPER":str(ajuns),"BARIERA":str(fifo)}
        cmd=["bash",str(g/"curatenie_server.sh"),"--sterge"]
        with subprocess.Popen(cmd,env=env|{"PROBA_PRIMUL":"1"},cwd=proiect,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True) as p:
            try:
                sfarsit=time.monotonic()+30
                while not ajuns.exists():
                    if p.poll() is not None or time.monotonic()>=sfarsit:
                        raise AssertionError("primul proces nu a ajuns la barieră")
                    time.sleep(.025)
                al_doilea=subprocess.run(cmd,env=env,cwd=proiect,capture_output=True,text=True,timeout=30)
                assert al_doilea.returncode==2 and "REFUZ" in al_doilea.stdout, al_doilea
                assert martor.is_file() and recent.is_file() and p.poll() is None
                with fifo.open("w") as f: f.write("continua\n")
                iesire,_=p.communicate(timeout=120)
                assert p.returncode==0, iesire
                assert not martor.exists() and recent.read_text()=="păstrat"
                print("Concurență confirmată: un deținător, un refuz rc 2, martorul eligibil șters o singură dată.")
            finally:
                if p.poll() is None:
                    os.killpg(p.pid,signal.SIGKILL)
                    p.wait()


if __name__=="__main__":
    ruleaza(Path(sys.argv[1]).resolve())
