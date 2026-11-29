"""Judecă rularea REAL 17.5-F8 (arhitectul; fixat la fișă pe E_F10 = f7b6b51970e9a16142e8845e3295cac8e53b313d, 29.11.2026): XML-ul JUnit, codul pytest, măsurile și capturile.

Folosire: citeste_rezultat_17_5_F8.py <E|C> <junit.xml> <director capturi> <rc pytest>
Faza E (baza F10): rc 1, eșecul e exact aserțiunea finală a testului; roșii exact identificatorii din ROSII_E (măsurați pe E_F10,
rularea /tmp/f8f din 29.11.2026). Faza C (candidatul F8): rc 0, toate verzi.
Independent de verdictele tipărite de test, cititorul recitește masuri.json și capturi.json, reia analiza testului (aceleași funcții,
încărcate din fișierul testului), verifică fiecare captură (există, SHA-256 egal cu registrul, PNG cu lățimea și înălțimea rezoluției
declarate) și fiecare ID la ambele rezoluții.
Pe ieșire: numai rânduri «<id> <trece|pica|neexecutat>», în ordinea identificatorilor; codul de ieșire 0 numai dacă faza e confirmată.
"""

import hashlib
import importlib.util
import json
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ASERTIUNE = "F8_FUNDATIE"
CAI_TEST = ("frontend_test/e2e/e2e_fundatie_17_5_F8.py", "e2e_fundatie_17_5_F8.py")
ROSII_E = tuple("e.%d" % n for n in range(2, 13))   # măsurat pe E_F10 (8019, iconta_test restaurată): e.1 trece, e.2–e.12 pică


def sha(b):
    return hashlib.sha256(b).hexdigest()


def png_dim(octeti):
    """(lățime, înălțime) din antetul IHDR; None dacă fișierul nu e PNG."""
    if len(octeti) < 24 or octeti[:8] != b"\x89PNG\r\n\x1a\n" or octeti[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", octeti[16:24])


def modul_test(here):
    for c in CAI_TEST:
        p = here / c
        if p.is_file():
            s = importlib.util.spec_from_file_location("fundatie_f8", p)
            m = importlib.util.module_from_spec(s)
            s.loader.exec_module(m)
            return m
    raise SystemExit("testul REAL lipsește: " + ", ".join(CAI_TEST))


def junit(xml):
    """-> (teste, eșecuri, mesajul primului eșec)."""
    r = ET.parse(xml).getroot()
    cazuri = list(r.iter("testcase"))
    esec = [e for c in cazuri for e in list(c) if e.tag in ("failure", "error")]
    return len(cazuri), len(esec), (esec[0].get("message") or esec[0].text or "") if esec else ""


def capturi_ok(mod, d, masuri):
    """{id: {rez: [probleme]}} pentru capturile citate de măsuri."""
    reg = json.loads((d / "capturi.json").read_text(encoding="utf-8"))
    out = {}
    for i in mod.IDS:
        out[i] = {}
        for z, m in (masuri.get(i) or {}).items():
            p = []
            nume = m.get("captura")
            if not nume:
                p.append("fără captură")
            else:
                f = d / nume
                if not f.is_file():
                    p.append("captura lipsește: " + nume)
                else:
                    b = f.read_bytes()
                    if (reg.get(nume) or {}).get("sha256") != sha(b):
                        p.append("amprentă diferită de registru: " + nume)
                    if (reg.get(nume) or {}).get("rezolutie") != z:
                        p.append("captura e de la altă rezoluție: " + nume)
                    w, h = (int(x) for x in z.split("x"))
                    if png_dim(b) != (w, h):
                        p.append("PNG %s are %s, nu %s" % (nume, png_dim(b), (w, h)))
            out[i][z] = p
    return out


def citeste(faza, xml, cap, rc):
    here = Path(__file__).resolve().parent
    for _ in range(3):
        if any((here / c).is_file() for c in CAI_TEST):
            break
        here = here.parent
    mod = modul_test(here)
    d = Path(cap) / mod.LOT if (Path(cap) / mod.LOT).is_dir() else Path(cap)
    masuri = json.loads((d / "masuri.json").read_text(encoding="utf-8"))
    dims = {"%dx%d" % x for x in mod.DIM}
    cap_ok = capturi_ok(mod, d, masuri)
    verdict = {}
    for i in mod.IDS:
        if set(masuri.get(i) or {}) != dims or any(cap_ok[i].get(z) for z in dims):
            verdict[i] = "neexecutat"
            continue
        motive = {z: mod.ANALIZE[i](masuri[i][z]) for z in dims}
        verdict[i] = "trece" if not any(motive.values()) else "pica"
    for i in mod.IDS:
        print(i, verdict[i])
    teste, esecuri, mesaj = junit(xml)
    if teste != 1:
        return 2
    if faza == "C":
        return 0 if rc == 0 and esecuri == 0 and all(v == "trece" for v in verdict.values()) else 1
    if ROSII_E is None:
        return 3   # faza E nefixată: predicția se pune la fișă
    rosii = tuple(i for i in mod.IDS if verdict[i] == "pica")
    ok = rc == 1 and esecuri == 1 and ASERTIUNE in mesaj and rosii == tuple(ROSII_E) and "neexecutat" not in verdict.values()
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in ("E", "C"):
        raise SystemExit(__doc__)
    sys.exit(citeste(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])))
