"""Cititor pentru o rulare dedicată. Argumente: E|C junit.xml director_capturi rc_pytest."""

import hashlib
import importlib.util
import json
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

MODULE = "e2e_fundatie_17_5_F11"
NOD = "test_fundatie_17_5_F11"
SHA_TEST = "7a03840f0b0d87ef64b65e0ecf0328ec6e76d2d722b2fc1a3dad8961315c3cdb"
IDS = tuple(f"g.{n}" for n in range(1, 9))
ROSII_E = IDS[1:7]


def cere(conditie, mesaj):
    if not conditie:
        raise ValueError(mesaj)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def perechi_unice(perechi):
    rezultat = dict(perechi)
    cere(len(rezultat) == len(perechi), "cheie JSON repetată")
    return rezultat


def citeste_json(p):
    return json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=perechi_unice)


def incarca_test():
    here = Path(__file__).resolve().parent
    variante = [here / (MODULE + ".py")] + [
        d / "frontend_test/e2e" / (MODULE + ".py") for d in (here, *here.parents)
    ]
    for cale in variante:
        if cale.is_file():
            cere(sha(cale.read_bytes()) == SHA_TEST, "sursa probei are altă amprentă")
            spec = importlib.util.spec_from_file_location("fundatie_f11", cale)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise ValueError("lipsește sursa probei")


def verifica_png(data, dim):
    cere(data.startswith(b"\x89PNG\r\n\x1a\n"), "semnătură PNG")
    p = 8
    chunks = []
    payload = bytearray()
    while p < len(data):
        cere(len(data) - p >= 12, "PNG trunchiat")
        n = int.from_bytes(data[p : p + 4], "big")
        tip = data[p + 4 : p + 8]
        final = p + 8 + n
        cere(final + 4 <= len(data), "bloc PNG trunchiat")
        cere(
            zlib.crc32(data[p + 4 : final])
            == int.from_bytes(data[final : final + 4], "big"),
            "CRC PNG",
        )
        if not chunks:
            cere(
                tip == b"IHDR"
                and n == 13
                and struct.unpack(">II", data[p + 8 : p + 16]) == dim,
                "dimensiuni PNG",
            )
        if tip==b"IHDR":
            depth,kind,compression,filter_method,interlace=data[p+16:final]
            channels={0:1,2:3,3:1,4:2,6:4}.get(kind)
            depths={0:(1,2,4,8,16),2:(8,16),3:(1,2,4,8),4:(8,16),6:(8,16)}
            cere(channels and depth in depths[kind] and compression==filter_method==0 and interlace in (0,1),"format PNG")
        if tip==b"IDAT":
            payload.extend(data[p+8:final])
        chunks.append(tip)
        p = final + 4
        if tip == b"IEND":
            cere(n == 0 and p == len(data), "sfârșit PNG")
            break
    cere(
        chunks
        and chunks[-1] == b"IEND"
        and b"IDAT" in chunks
        and chunks.count(b"IHDR") == 1,
        "PNG incomplet",
    )

    treceri=((0,0,1,1),) if interlace==0 else ((0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),(0,2,2,4),(1,0,2,2),(0,1,1,2))
    liniile=[]
    for x,y,dx,dy in treceri:
        w,h=dim
        coloane=max(0,(w-x+dx-1)//dx)
        if coloane:
            marime=1+(coloane*channels*depth+7)//8
            liniile.extend([marime]*len(range(y,h,dy)))
    total=sum(liniile)
    decoder=zlib.decompressobj()
    raw=decoder.decompress(payload,total+1)
    cere(decoder.eof and not decoder.unused_data and len(raw)==total,"date PNG incomplete")
    poz=0
    for marime in liniile:
        cere(raw[poz]<=4,"filtru de linie PNG")
        poz+=marime


class NodInvalid(ValueError):
    pass


def verifica_junit(xml, faza, rc, digest):
    root = ET.parse(xml).getroot()
    cases = list(root.iter("testcase"))
    if len(cases)!=1:
        raise NodInvalid("JUnit fără un nod dedicat unic")
    node=cases[0]
    if node.get("name")!=NOD or node.get("classname") not in {MODULE,"e2e."+MODULE,"frontend_test.e2e."+MODULE} or node.find("skipped") is not None:
        raise NodInvalid("alt nod sau nod sărit")
    if node.get("file"):
        cere(
            node.get("file")
            in {
                MODULE + ".py",
                "frontend_test/e2e/" + MODULE + ".py",
                "e2e/" + MODULE + ".py",
            },
            "cale nod JUnit",
        )
    for key, val in (("f11_test", SHA_TEST), ("f11_dovezi", digest)):
        cere(
            [
                p.get("value")
                for p in node.findall("./properties/property")
                if p.get("name") == key
            ]
            == [val],
            "JUnit " + key,
        )
    issues = (
        list(root.iter("failure"))
        + list(root.iter("error"))
        + list(root.iter("skipped"))
    )
    if faza == "C":
        cere(rc == 0 and not issues, "candidatul nu are nod executat verde")
    else:
        cere(
            faza == "E"
            and rc == 1
            and len(issues) == 1
            and issues[0] in node.findall("failure"),
            "stare sau cod de ieșire pentru E",
        )
        e = issues[0]
        cere(
            e.get("message") in {"AssertionError: F11_FUNDATIE", "F11_FUNDATIE"},
            "altă aserțiune",
        )
        lines = (e.text or "").splitlines()
        cere(
            any(
                x.strip() == "AssertionError: F11_FUNDATIE"
                or x.startswith("E ")
                and x[1:].strip() == "AssertionError: F11_FUNDATIE"
                for x in lines
            ),
            "lipsește aserțiunea terminală",
        )


def citeste(faza, xml, cap, rc):
    rezultat = {i: "neexecutat" for i in IDS}
    try:
        mod = incarca_test()
        cap = Path(cap)
        d = cap / mod.LOT if (cap / mod.LOT).is_dir() else cap
        verifica_junit(xml, faza, rc, mod.amprenta_dovezi(d))
        masuri, registru = (
            citeste_json(d / n) for n in ("masuri.json", "capturi.json")
        )
        cere(set(masuri) == set(IDS), "inventar de identificatori")
        asteptate = {mod.nume_png(i, f"{w}x{h}") for i in IDS for w, h in mod.DIM}
        cere(set(registru) == asteptate, "inventar de capturi")
        amprente = set()
        for i in IDS:
            scene = masuri[i]
            cere(set(scene) == {f"{w}x{h}" for w, h in mod.DIM}, "rezoluții " + i)
            for dim in mod.DIM:
                z = f"{dim[0]}x{dim[1]}"
                nume = mod.nume_png(i, z)
                cere(not (d/nume).is_symlink() and scene[z].get("captura") == nume, "captură atribuită altei scene")
                date = (d / nume).read_bytes()
                cere(
                    registru[nume] == {"id": i, "rezolutie": z, "sha256": sha(date)},
                    "registru inconsistent",
                )
                digest = registru[nume]["sha256"]
                cere(digest not in amprente, "aceeași imagine în două scene")
                amprente.add(digest)
                verifica_png(date, dim)
        prep=citeste_json(d/"pregatire.json")
        for i,aspect in (("g.2","hotarari_aga"),("g.3","consultanta")):
            for z,scena in masuri[i].items():
                cere(mod.pregatit(prep,scena["firma"],aspect),"pregătire nereușită pentru "+i+" "+z)
        motive=mod.analiza(masuri)
        rezultat={i:mod.verdict(motive[i]) for i in IDS}
        valid=all(mod.verdict({z:lista})==("pica" if faza=="E" and i in ROSII_E else "trece")
                  for i in IDS for z,lista in motive[i].items())
    except NodInvalid as exc:
        for i in IDS:
            print(i,"neexecutat")
        print(str(exc),file=sys.stderr)
        return 2
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        ET.ParseError,
        zlib.error,
    ) as exc:
        print("F11: " + str(exc), file=sys.stderr)
        valid = False
    for i, v in rezultat.items():
        print(i, v)
    return 0 if valid else 1


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in {"E", "C"} or not sys.argv[4].isdigit():
        raise SystemExit(__doc__)
    raise SystemExit(citeste(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])))
