# -*- coding: utf-8 -*-
"""scripts/diagnostic_plasa.py — diagnosticul plasei fixe (17.5-F12, pct. 11 e)): o singură rulare cu restaurare a fișierelor e2e din manifestul plasei.

Uz: python scripts/diagnostic_plasa.py [--uscat] [--manifest=<fișier>] <ieșire>
  - citește manifestul plasei din arborele în care e chemat (implicit scripts/plasa_16_2.manifest; «--manifest=<fișier>» pentru altul);
  - verifică intrările: căi distincte, fișiere prezente, SHA-256 egal cu al fișierului, selecție nevidă de fișiere e2e;
  - lansează O SINGURĂ invocare a rulatorului cu restaurare: sh scripts/rulare_8019.sh --restaureaza <ieșire> --arbore --doar=<fișier> …,
    câte un «--doar=» pentru fiecare fișier e2e al manifestului, în ordinea lui;
  - cu «--uscat» nu lansează nimic: tipărește un singur rând «COMANDA: <linia de comandă întreagă>» și iese cu 0;
  - un manifest fără niciun fișier e2e, o cale lipsă, o cale repetată sau un SHA diferit = refuz, ieșire 2, fără lansare;
  - după rulare citește <ieșire>/junit.xml și <ieșire>/rulare.meta: fișierele selectate, verdictul fiecăruia și starea restaurărilor de la
    început și de la sfârșit; «restaurare dupa esuata» nu e succes (ieșire nenulă).
Nu e a doua poartă: verdictul de publicare îl dă numai poarta (scripts/poarta_lot.sh). Scriptul nu are alte dependențe decât biblioteca
standard (rulatorul e lângă el, în scripts/)."""
import hashlib
import os
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET

AICI = os.path.dirname(os.path.abspath(__file__))
RAD = os.path.dirname(AICI)
DIR_E2E = "frontend_test/e2e/"


class Refuz(Exception):
    pass


def citeste_argumente(argv):
    uscat, manifest, poz = False, os.path.join(RAD, "scripts", "plasa_16_2.manifest"), []
    for a in argv:
        if a == "--uscat":
            uscat = True
        elif a.startswith("--manifest="):
            manifest = a.split("=", 1)[1]
        elif a.startswith("-"):
            raise Refuz("argument necunoscut: %s" % a)
        else:
            poz.append(a)
    if len(poz) != 1:
        raise Refuz("se cere exact un director de ieșire")
    return uscat, manifest, poz[0]


def intrari(manifest):
    """Fișierele e2e ale manifestului, în ordinea lui, după verificarea fiecărei intrări."""
    if not os.path.isfile(manifest):
        raise Refuz("manifestul lipsește: %s" % manifest)
    vazute, out = set(), []
    with open(manifest, encoding="utf-8") as f:
        for nr, rand in enumerate(f, 1):
            rand = rand.rstrip("\n")
            if not rand.strip() or rand.lstrip().startswith("#"):
                continue
            camp = rand.split("\t")
            if len(camp) < 2:
                raise Refuz("rândul %d al manifestului nu are calea și SHA-ul" % nr)
            cale, amprenta = camp[0].strip(), camp[1].strip()
            if cale in vazute or os.path.basename(cale) in {os.path.basename(x) for x in vazute}:
                raise Refuz("calea %s apare de două ori în manifest" % cale)
            vazute.add(cale)
            plina = os.path.join(RAD, cale)
            if not os.path.isfile(plina):
                raise Refuz("fișierul %s din manifest lipsește" % cale)
            with open(plina, "rb") as g:
                real = hashlib.sha256(g.read()).hexdigest()
            if real != amprenta:
                raise Refuz("SHA-ul fișierului %s (%s) diferă de cel din manifest (%s)" % (cale, real[:12], amprenta[:12]))
            if cale.startswith(DIR_E2E):
                out.append(cale)
    if not out:
        raise Refuz("manifestul nu are niciun fișier e2e")
    return out


def comanda(fisiere, iesire):
    return ["sh", os.path.join(RAD, "scripts", "rulare_8019.sh"), "--restaureaza", iesire, "--arbore"] + \
        ["--doar=" + os.path.basename(f) for f in fisiere]


def verdicte(iesire, fisiere):
    """Verdictul fiecărui fișier din junit.xml: trece / pica (numărul testelor picate) / absent."""
    rez = {os.path.basename(f)[:-3]: {"teste": 0, "picate": 0} for f in fisiere}
    try:
        rad = ET.parse(os.path.join(iesire, "junit.xml")).getroot()
    except (OSError, ET.ParseError):
        return None
    for tc in rad.iter("testcase"):
        modul = (tc.get("classname") or "").split(".")[-1]
        if modul not in rez:
            continue
        rez[modul]["teste"] += 1
        if tc.find("failure") is not None or tc.find("error") is not None:
            rez[modul]["picate"] += 1
    return rez


def restaurari(iesire):
    try:
        meta = open(os.path.join(iesire, "rulare.meta"), encoding="utf-8").read()
    except OSError:
        meta = ""
    inceput = "esuata" if "restaurare inainte esuata" in meta else ("facuta" if os.path.isfile(os.path.join(iesire, "restaurare_inainte.out")) else "absenta")
    sfarsit = "esuata" if "restaurare dupa esuata" in meta else ("facuta" if os.path.isfile(os.path.join(iesire, "restaurare_dupa.out")) else "absenta")
    return inceput, sfarsit


def main(argv):
    try:
        uscat, manifest, iesire = citeste_argumente(argv)
        fisiere = intrari(manifest)
    except Refuz as e:
        print("[diagnostic_plasa] REFUZ: %s" % e, file=sys.stderr)
        return 2
    cmd = comanda(fisiere, iesire)
    if uscat:
        print("COMANDA: " + shlex.join(cmd))
        return 0
    print("[diagnostic_plasa] %d fișiere e2e din %s" % (len(fisiere), manifest))
    rc = subprocess.run(cmd, cwd=RAD).returncode
    inceput, sfarsit = restaurari(iesire)
    v = verdicte(iesire, fisiere)
    for f in fisiere:
        m = os.path.basename(f)[:-3]
        x = (v or {}).get(m)
        stare = "fără JUnit" if v is None else ("absent" if not x["teste"] else ("trece" if not x["picate"] else "pica (%d din %d)" % (x["picate"], x["teste"])))
        print("FISIER %s %s" % (f, stare))
    print("RESTAURARE inceput=%s sfarsit=%s" % (inceput, sfarsit))
    print("RULATOR rc=%d" % rc)
    if sfarsit != "facuta" or inceput != "facuta":
        print("[diagnostic_plasa] restaurarea bazei nu s-a încheiat: rezultatul nu e un succes", file=sys.stderr)
        return rc or 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
