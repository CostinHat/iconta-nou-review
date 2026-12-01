"""Cititor pentru o rulare dedicată a probei REAL 17.5-F12. Argumente: E|C junit.xml director_capturi rc_pytest.
Ieșire: 0 = bilanțul fazei e cel așteptat; 1 = nu; 2 = alt nod, nod sărit sau JUnit fără nodul dedicat."""

import hashlib
import importlib.util
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

MODULE = "e2e_fundatie_17_5_F12"
NOD = "test_fundatie_17_5_F12"
SHA_TEST = "08c155c41216559d1efad72e7eece7513d983d779dcf7ee4282af08894d9377d"
# Predicția fazei E, măsurată la fișă pe E_F11 = b8307fd2 (rularea arhitectului din 29.11.2026): stările în care fiecare identificator PICĂ pe bază.
# Tot ce nu e aici trece pe bază (martori). Pe candidat (faza C) trec toate, în toate stările.
T = "tehnic"
MARE, MIC = "1366x768", "603x590"
ACEEASI_FEREASTRA = {("h.2", None), ("h.5", "C6")}
ROSII_E = {
    "h.2": {MARE, MIC}, "h.3": {MARE, MIC}, "h.5": {MARE, MIC}, "h.9": {T}, "h.12": {T}, "h.13": {T}, "h.14": {T}, "h.15": {MARE, MIC}, "h.16": {T}, "h.17": {T}, "h.18": {T}, "h.19": {T},
    "h.20": {MARE, MIC}, "h.21": {MARE, MIC}, "h.22": {T}, "h.23": {T}, "h.24": {T}, "h.25": {T}, "h.26": {T}, "h.27": {MIC}, "h.28": {MARE, MIC},
}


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
            spec = importlib.util.spec_from_file_location("fundatie_f12", cale)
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
    for key, val in (("f12_test", SHA_TEST), ("f12_dovezi", digest)):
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
            e.get("message") in {"AssertionError: F12_FUNDATIE", "F12_FUNDATIE"},
            "altă aserțiune",
        )
        lines = (e.text or "").splitlines()
        erori = [x[1:].strip() if x.startswith("E ") else x.strip() for x in lines
                 if x.startswith("E ") or re.match(r"^[A-Za-z_][\w.]*(?:Error|Exception):", x.strip())]
        cere(erori and erori[-1] == "AssertionError: F12_FUNDATIE", "altă excepție terminală")
    suites = list(root.iter("testsuite"))
    cere(len(suites) == 1 and node in list(suites[0]), "arbore JUnit inconsistent")
    for k, valoare in {"tests": 1, "failures": int(faza == "E"), "errors": 0, "skipped": 0}.items():
        cere(suites[0].get(k) == str(valoare), "total JUnit inconsistent: " + k)



def capturi_asteptate(mod):
    """Numele capturilor unei rulări complete: una pe (identificator de ecran, rezoluție); la h.5 una pe (traseu, rezoluție)."""
    out = {}
    for w, h in mod.DIM:
        z = f"{w}x{h}"
        for i in mod.IDS_ECRAN:
            if i == "h.5":
                for cheie, *_ in mod.TRASEE:
                    out[mod.nume_png(i, z, cheie)] = (i, z, cheie)
            else:
                out[mod.nume_png(i, z)] = (i, z, None)
    return out


def citeste(faza, xml, cap, rc):
    ids = None
    try:
        mod = incarca_test()
        ids = mod.IDS
        rezultat = {i: "neexecutat" for i in ids}
        cere(set(ROSII_E) <= set(ids) and all(v <= mod.stari(i) for i, v in ROSII_E.items()), "predicția E numește identificatori sau stări străine")
        cap = Path(cap)
        d = cap / mod.LOT if (cap / mod.LOT).is_dir() else cap
        verifica_junit(xml, faza, rc, mod.amprenta_dovezi(d))
        masuri, registru, prep = (citeste_json(d / n) for n in ("masuri.json", "capturi.json", "pregatire.json"))
        cere(list(masuri) == list(ids) or set(masuri) == set(ids), "inventar de identificatori")
        cere(prep.get("anexa_sha") == mod.ANEXA_SHA, "pregătirea nu e legată de anexa textelor de ajutor")
        rezumate = prep["rezumate"]
        cere(isinstance(rezumate, dict) and bool(rezumate) and all(
            k.isdigit() and int(k) > 0 and isinstance(v, list) and {"consultanta", "hotarari_aga"} <= set(v)
            for k, v in rezumate.items()), "pregătire incompletă sau eroare la recalculare")
        asteptate = capturi_asteptate(mod)
        cere({p.name for p in d.glob("*.png")} == set(asteptate), "dosarul PNG diferă de scenele cerute")
        cere(set(registru) == set(asteptate), "inventar de capturi")
        amprente = {}
        for nume, (i, z, cheie) in asteptate.items():
            w, h = (int(x) for x in z.split("x"))
            scena = masuri[i].get(z)
            cere(isinstance(scena, dict), "scenă lipsă " + i + " " + z)
            atribuita = scena.get("captura") if cheie is None else ((scena.get("trasee") or {}).get(cheie) or {}).get("captura")
            cere(not (d / nume).is_symlink() and atribuita == nume, "captură atribuită altei scene: " + nume)
            date = (d / nume).read_bytes()
            cere(registru[nume] == {"id": i, "rezolutie": z, "sha256": sha(date)}, "registru inconsistent")
            # aceeași imagine în două scene = dovadă refolosită; singura pereche admisă e fereastra «Consolidare», fotografiată și de h.2 și de traseul C6 al lui h.5 (aceeași rezoluție)
            alta = amprente.get(registru[nume]["sha256"])
            cere(alta is None or (alta[1] == z and {alta[0], (i, cheie)} == ACEEASI_FEREASTRA), "aceeași imagine în două scene: " + nume)
            amprente[registru[nume]["sha256"]] = ((i, cheie), z)
            verifica_png(date, (w, h))
        for i in ids:
            cere(set(masuri[i]) == mod.stari(i), "stările măsurate la " + i)
        for i in mod.IDS_TEHNIC:
            cere("captura" not in masuri[i][mod.TEHNIC], "probă tehnică cu captură")
        if faza == "E":
            for z, h3 in masuri["h.3"].items():
                cere(any(linie[2].startswith("-") and [linie[0],linie[1],mod.MINUS+linie[2][1:]] in n["conturi_sql"]
                         for n in h3["detalii"] for linie in n["linii"]), "altă cauză E h.3")
            for z, h5 in masuri["h.5"].items():
                for cheie, context, titlu, fid in mod.TRASEE:
                    t = h5["trasee"][cheie]["titlu"]
                    cere(t["nr_h2"] == 1 and t["h2"] == mod.H2_AFISAT.get(cheie, titlu) and t["semne"] == []
                         and (mod.F1 in t["antet"]) == (context == "firma"), "predicție E h.5 " + cheie)
                for nume, ids_control in mod.CONTROALE_F11:
                    x = h5["controale"][nume]
                    cere(not mod._a_semn(x["titlu"], ids_control, nume) and not mod._a_ajutor(x["ajutor"], ids_control), "regresie control F11 " + nume)
            inv = masuri["h.9"][mod.TEHNIC]
            linie = inv["inventar"]["date"]["rezultate"][0]
            cere(inv["inventar"]["status"] == 200 and linie["articol_id"] == inv["articol"] and
                 (linie["diferenta"], linie["valoare"]) == ("15.000", "164.25"), "altă cauză E h.9")
            functii = {"h.12": "dividende_pe_beneficiari", "h.13": "rezultat_vot", "h.14": "disponibil_t5",
                       "h.16": "m1_comparatie", "h.17": "m2_vouchere", "h.18": "m4_marja", "h.19": "m5_scutire"}
            for i, f in functii.items():
                calc = masuri[i][mod.TEHNIC]["calcule"]
                cere(set(calc) == set(mod.ASTEPTAT_CALC[i]), "inventar E " + i)
                modul = "hotarare_dividende" if i in ("h.12", "h.13", "h.14") else "consultanta_fiscala"
                for k, x in calc.items():
                    if k == "scutire":
                        cere(set(x) == set(mod.ASTEPTAT_CALC[i][k]) and all(v == {"lipsa": modul + ".scutire_pj_dovedita"} for v in x.values()), "altă cauză scutire")
                    else:
                        cere(x == {"lipsa": modul + "." + f}, "altă cauză E " + i + "/" + k)
        motive = mod.analiza(masuri)
        rezultat = {i: mod.verdict(i, motive[i]) for i in ids}
        valid = True
        for i in ids:
            for z, lista in motive[i].items():
                asteptat = "pica" if faza == "E" and z in ROSII_E.get(i, ()) else "trece"
                gasit = "neexecutat" if isinstance(lista, dict) else ("pica" if lista else "trece")
                if gasit != asteptat:
                    valid = False
                    print("F12: %s %s este %s, se așteaptă %s" % (i, z, gasit, asteptat), file=sys.stderr)
    except NodInvalid as exc:
        for i in ids or ():
            print(i, "neexecutat")
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, IndexError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError, zlib.error) as exc:
        print("F12: " + str(exc), file=sys.stderr)
        valid = False
        rezultat = {i: "neexecutat" for i in ids or ()}
    for i, v in rezultat.items():
        print(i, v)
    return 0 if valid else 1


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] not in {"E", "C"} or not sys.argv[4].isdigit():
        raise SystemExit(__doc__)
    raise SystemExit(citeste(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])))
