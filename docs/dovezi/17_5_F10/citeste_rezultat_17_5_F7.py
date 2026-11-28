"""Judecă rularea REAL 17.5-F7 (arhitectul, fișa 28.11.2026): XML-ul JUnit, codul pytest, măsurile și capturile.

Folosire: citeste_rezultat_17_5_F7.py <E|C> <junit.xml> <director capturi> <rc pytest>
Faza E (baza F9, b3f4a7f4): rc 1, un singur eșec, exact aserțiunea finală a testului («F7_EMITE_FACTURA»); e.1 trece, e.2–e.7 pică
(măsurat de arhitect cu dovada_baza.sh 17_5_F7 pe F9, 28.11.2026 17:3x). Faza C (candidatul F7): rc 0, toate șapte trec.
Independent de verdictele tipărite de test, cititorul recitește masuri.json, reia judecata testului (funcția `judeca`, încărcată din fișierul
testului) pe fiecare ID și rezoluție și verifică fiecare captură: există, SHA-256 egal cu cel din măsură, PNG cu lățimea și înălțimea
rezoluției. O rezoluție lipsă sau o captură invalidă = «neexecutat» pentru acel ID.
Pe ieșire: numai rânduri «<id> <trece|pica|neexecutat>», în ordinea identificatorilor; ieșirea 0 numai dacă faza e confirmată.
"""

import hashlib
import importlib.util
import json
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ASERTIUNE = "F7_EMITE_FACTURA"
CAI_TEST = ("frontend_test/e2e/e2e_fundatie_17_5_F7.py", "e2e_fundatie_17_5_F7.py")
ROSII_E = ("e.2", "e.3", "e.4", "e.5", "e.6", "e.7")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def png_dim(octeti):
    if len(octeti) < 24 or octeti[:8] != b"\x89PNG\r\n\x1a\n" or octeti[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", octeti[16:24])


def modul_test(here):
    for baza in (here, *here.parents):
        for c in CAI_TEST:
            p = baza / c
            if p.is_file():
                s = importlib.util.spec_from_file_location("fundatie_f7", p)
                m = importlib.util.module_from_spec(s)
                s.loader.exec_module(m)
                return m
    raise SystemExit("testul REAL lipsește: " + ", ".join(CAI_TEST))


def junit(xml):
    r = ET.parse(xml).getroot()
    cazuri = list(r.iter("testcase"))
    esec = [e for c in cazuri for e in list(c) if e.tag in ("failure", "error")]
    return len(cazuri), len(esec), (esec[0].get("message") or esec[0].text or "") if esec else ""


def captura_ok(d, m, z):
    nume = m.get("captura")
    if not nume or not (d / nume).is_file():
        return False
    b = (d / nume).read_bytes()
    w, h = (int(x) for x in z.split("x"))
    return m.get("sha256") == sha(b) and png_dim(b) == (w, h)


def citeste(faza, xml, cap, rc):
    mod = modul_test(Path(__file__).resolve().parent)
    d = Path(cap) / mod.LOT if (Path(cap) / mod.LOT).is_dir() else Path(cap)
    masuri = json.loads((d / "masuri.json").read_text(encoding="utf-8"))
    dims = {"%dx%d" % x for x in mod.DIM}
    verdict = {}
    for i in mod.IDS:
        sc = masuri.get(i) or {}
        if set(sc) != dims or not all(captura_ok(d, sc[z], z) for z in dims):
            verdict[i] = "neexecutat"
            continue
        try:
            ok = all(bool(mod.judeca(i, sc[z])) for z in dims)
        except (KeyError, TypeError, ValueError):
            verdict[i] = "neexecutat"
            continue
        verdict[i] = "trece" if ok else "pica"
    for i in mod.IDS:
        print(i, verdict[i])
    teste, esecuri, mesaj = junit(xml)
    if teste != 1:
        return 2
    if faza == "C":
        return 0 if rc == 0 and esecuri == 0 and all(v == "trece" for v in verdict.values()) else 1
    rosii = tuple(i for i in mod.IDS if verdict[i] == "pica")
    ok = rc == 1 and esecuri == 1 and ASERTIUNE in mesaj and rosii == ROSII_E and "neexecutat" not in verdict.values()
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in ("E", "C"):
        raise SystemExit(__doc__)
    sys.exit(citeste(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])))
