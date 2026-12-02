"""Verifică sursele etalonului și judecă un export de observații fără a-i delega așteptările."""
import argparse
import csv
import json
import re
import hashlib
import subprocess
from decimal import Decimal, InvalidOperation

BASE = "572b2d99cb9d11fbd65b4a3ca580e6bdc7e189fe"
from pathlib import Path

FIELDS = {"obligatoriu_contract","lipseste_din_operatie","efect_contract","operatii_contract","rol_dupa_efect","id_destinatie_istoric","stare_asteptata_inainte","text_dictionar_sau_document","valoare_document"}


def load(pachet,repo):
    catalog=json.loads((pachet/"surse_clasa/oracol_clase_17_5_F15.json").read_text())["pozitii"]
    refs={}
    texts={}
    with (pachet/"referinte_control_17_5_F154.tsv").open() as src:
        for row in csv.DictReader(src,delimiter="\t"):
            key=tuple(row[k] for k in ("pozitie","control","camp","conditie"))
            if key in refs or key[0] not in catalog or key[2] not in FIELDS or not key[1]:
                raise ValueError(f"Cheie dublată sau străină: {key}")
            if row["stare"]=="documentat":
                fn,no=row["sursa_fisier_linie"].rsplit(":",1)
                if Path(fn).is_absolute() or ".." in Path(fn).parts:raise ValueError(fn)
                p=(pachet if fn.startswith("surse_clasa/") else repo)/fn
                if p not in texts:
                    # Referințele la cod și contract se citesc din obiectul Git E, chiar dacă lucrul a avansat la C.
                    content = p.read_text() if fn.startswith("surse_clasa/") else subprocess.check_output(
                        ["git", "-C", str(repo), "show", f"{BASE}:{fn}"], text=True)
                    texts[p] = content.splitlines()
                if not row["valoare"] or not 1<=int(no)<=len(texts[p]) or not texts[p][int(no)-1].strip():raise ValueError(str(key))
            elif row["stare"]!="fără sursă" or row["valoare"] or row["sursa_fisier_linie"]:
                raise ValueError(f"Referință ambiguă: {key}")
            refs[key]=row
    if {k[0] for k in refs}!=set(catalog) or len(catalog)!=604:
        raise ValueError("Cohorta nominală nu este completă")
    return refs


def equivalent(ref, actual):
    field, expected, condition = ref["camp"], ref["valoare"], ref["conditie"]
    if field == "stare_asteptata_inainte" and expected == "an, luna":
        if not isinstance(actual, dict) or set(actual) != {"inainte","dupa"}:
            return False
        for state in actual.values():
            if not isinstance(state,dict) or set(state) != {"an","luna"}:
                return False
            if type(state["an"]) is not int or type(state["luna"]) is not int or not 1 <= state["luna"] <= 12:
                return False
        return actual["inainte"] == actual["dupa"]
    if field == "obligatoriu_contract":
        return type(actual) is bool and actual is (expected == "true")
    if field == "operatii_contract":
        return type(actual) is int and actual == int(expected)
    if field == "valoare_document":
        if type(actual) not in (int, float, str):
            return False
        try:
            number = Decimal(str(actual))
            return number.is_finite() and number == Decimal(expected)
        except InvalidOperation:
            return False
    if not isinstance(actual, str):
        return False
    text = " ".join(actual.split())
    wanted = " ".join(expected.split())
    if field == "text_dictionar_sau_document" and any(word in condition for word in ("· fragment","· text_vizibil ·","· text_contine ·")):
        return wanted in text
    return text == wanted


def witness(key, item, folder, commit, run):
    filename = item.get("martor", "")
    if not filename:
        return None
    path = (folder / filename).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError(f"Martor absent sau exterior dosarului: {filename}")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != item.get("sha256_martor"):
        raise ValueError(f"SHA martor diferit: {filename}")
    proof = json.loads(raw)
    for name,value in zip(("pozitie","control","camp","conditie"),key):
        if proof.get(name) != value:
            raise ValueError(f"Identitate diferită ({name}): {filename}")
    if proof.get("commit") != commit or proof.get("rulare") != run or not proof.get("selector_sau_gest"):
        raise ValueError(f"Commit, rulare sau gest greșit: {filename}")
    if "observat" not in proof:
        raise ValueError(f"Lipsește măsurarea din {filename}")
    return proof


def judge(refs, observations, folder, commit, run):
    positions = {key[0] for key in refs}
    seen = set()
    for item in observations:
        key = tuple(item[k] for k in ("pozitie","control","camp","conditie"))
        if key in seen or key[0] not in positions or not key[1].strip() or key[2] not in FIELDS:
            raise ValueError(f"Observație repetată sau cheie invalidă: {key}")
        seen.add(key)
        ref = refs.get(key)
        if ref is None and any(k[:3] == key[:3] for k in refs):
            raise ValueError(f"Condiție străină: {key}")
        proof = witness(key, item, folder, commit, run)
        if ref is None or ref["stare"] == "fără sursă":
            yield key, "NEJUDECABIL"
        elif proof is None:
            yield key, "NEEXECUTAT"
        else:
            yield key, "TRECE" if equivalent(ref, proof["observat"]) else "PICĂ"
    for key in refs.keys() - seen:
        yield key, "NEEXECUTAT" if refs[key]["stare"] == "documentat" else "NEJUDECABIL"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", type=Path, help="checkout curat al main-ului publicat F153")
    ap.add_argument("--observatii", type=Path)
    ap.add_argument("--commit")
    ap.add_argument("--rulare")
    ap.add_argument("--faza", choices=["E","C"])
    args = ap.parse_args()
    refs = load(Path(__file__).resolve().parent, args.repo)
    if args.observatii:
        if not (args.commit and re.fullmatch(r"[a-f0-9]{40}",args.commit) and args.rulare and args.faza):
            ap.error("Exportul cere --faza E/C, --commit SHA complet și --rulare ID.")
        if args.faza == "E" and args.commit != BASE:
            ap.error("E trebuie să fie main la publicarea F153.")
        with args.observatii.open() as src:
            results = list(judge(refs, (json.loads(row) for row in src if row.strip()),
                                 args.observatii.parent, args.commit, args.rulare))
        for key,status in sorted(results):
            print(*key,status,sep="\t")
        fatal = {"NEEXECUTAT","PICĂ"} if args.faza == "C" else {"NEEXECUTAT"}
        raise SystemExit(int(any(status in fatal for _,status in results)))
    print("604 poziții;",len(refs),"referințe;",sum(x["stare"]=="documentat" for x in refs.values()),"documentate")
