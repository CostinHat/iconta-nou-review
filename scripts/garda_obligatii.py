# -*- coding: utf-8 -*-
"""scripts/garda_obligatii.py — [17.5-U758, P1 / AC1067, P2 / AC920] garda pierderii de acoperire pe testele-obligație din afara nucleului.

Obligațiile = ID-urile inventarului P1 (241, roșii pe 0e16bf58) și P2 (37, K64), înghețate pe E (bfa6059e) în
docs/dovezi/17_5_U758/obligatii_E.json (amprenta în core/test_contract_17_5_U758.py). Pentru fiecare obligație se compară, STATIC, starea de pe E
cu arborele curent:
  - testul există (în fișierul lui sau, prin MUTARI, în alt loc numit explicit — nu se ghicește după nume);
  - aserțiunile nu scad (numărarea porții: poarta_lib._numara) și nu se schimbă (multisetul aserțiunilor normalizate: o aserțiune slăbită
    `==` -> `in`, o toleranță mărită, o comparație scoasă se vede ca schimbare);
  - niciun skip / skipif / xfail / importorskip nou (decorator, apel în corp, pytestmark sau skip la nivel de modul);
  - parametrii nu se pierd: decoratorul `parametrize` rămâne identic (AST);
  - nicio excepție înghițită nouă (try în jurul unei aserțiuni cu except gol / `pass`), niciun `return` nou înaintea ultimei aserțiuni,
    nicio substituire nouă (monkeypatch.setattr / mock.patch / MagicMock) — mock-ul care ocolește codul;
  - fișierul nu intră nou în deselectarea porții (scripts/poarta_sare.txt, scripts/poarta_forma.txt) și nu apar ocoliri noi ale colectării.
O abatere trece numai printr-o intrare explicită (MUTARI: corespondența obligație -> înlocuitor, cu același contract; RETRAGERI: decizie aprobată
cu ID, dată și commit existent; SCHIMBARI: schimbarea de aserțiuni motivată), fiecare cu câmpul `revizie` completat (revizia independentă).
Un motiv scris fără aceste câmpuri nu autorizează nimic (proba: core/test_contract_17_5_U758.py::test_U758_inventar_refuza_*).

  python scripts/garda_obligatii.py --ingheata <rad_E> <inventar.tsv> <iesire.json>   (o singură dată, pe E curat)
  python scripts/garda_obligatii.py --compara <obligatii.json>                          (arborele curent; ieșire 1 = abateri)"""
import ast
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poarta_lib as PL  # noqa: E402

_SLABIRI = {"skip", "skipif", "xfail", "importorskip"}
_MOCK = re.compile(r"^(setattr|patch|patch\.object|MagicMock|Mock|setitem|delattr)$")
_OCOLIRE = re.compile(r"collect_ignore|pytest_collection_modifyitems|pytest_ignore_collect|--deselect|--ignore\b|(?<![\w-])-k ")
DESELECTARE = ("scripts/poarta_sare.txt", "scripts/poarta_forma.txt")


def _pytest_attr(n):
    if isinstance(n, ast.Call):
        n = n.func
    if isinstance(n, ast.Attribute):
        v = n.value
        if isinstance(v, ast.Name) and v.id == "pytest":
            return n.attr
        if isinstance(v, ast.Attribute) and v.attr == "mark" and isinstance(v.value, ast.Name) and v.value.id == "pytest":
            return n.attr
    return None


def _e_asertiune(x):
    if isinstance(x, ast.Assert):
        return True
    if isinstance(x, ast.Call):
        f = x.func
        nume = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
        return nume.startswith(("assert", "expect")) or nume in ("raises", "fail")
    return False


def _norm(x):
    """Aserțiunea normalizată: AST-ul fără poziții și fără mesaj (mesajul nu e contract)."""
    if isinstance(x, ast.Assert):
        x = ast.Assert(test=x.test, msg=None)
    return ast.dump(x, annotate_fields=False, include_attributes=False)


def _corp(fn):
    """Nodurile corpului, fără funcțiile imbricate (ajutoarele locale se numără la ele, nu la test)."""
    out, stiva = [], list(fn.body)
    while stiva:
        n = stiva.pop()
        out.append(n)
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                stiva.append(c)
    return out


def fapte_functie(fn, modul_slab=0):
    noduri = _corp(fn)
    aser = [x for x in noduri if _e_asertiune(x)]
    slabiri = modul_slab + sum(1 for d in fn.decorator_list if _pytest_attr(d) in _SLABIRI)
    slabiri += sum(1 for x in noduri if isinstance(x, ast.Call) and _pytest_attr(x) in _SLABIRI)
    param = sorted(ast.dump(d, annotate_fields=False, include_attributes=False) for d in fn.decorator_list if _pytest_attr(d) == "parametrize")
    ultima = max((getattr(x, "lineno", 0) for x in aser), default=0)
    returnuri = sum(1 for x in noduri if isinstance(x, ast.Return) and x.lineno < ultima)
    inghitite = 0
    for x in noduri:
        if isinstance(x, ast.Try) and any(_e_asertiune(y) for st in x.body for y in ast.walk(st)):
            for h in x.handlers:
                larg = h.type is None or (isinstance(h.type, ast.Name) and h.type.id in ("Exception", "BaseException", "AssertionError"))
                gol = all(isinstance(s, (ast.Pass, ast.Continue)) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)) for s in h.body)
                if larg and gol:
                    inghitite += 1
    mock = 0
    for x in noduri:
        if isinstance(x, ast.Call):
            f = x.func
            nume = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Attribute) and f.value.attr == "patch":
                nume = "patch." + f.attr
            if _MOCK.match(nume or ""):
                mock += 1
    return {"aserturi": PL._numara(fn), "aser_norm": sorted(hashlib.sha256(_norm(x).encode()).hexdigest()[:16] for x in aser),
            "slabiri": slabiri, "parametrize": hashlib.sha256("|".join(param).encode()).hexdigest()[:16] if param else "",
            "returnuri_inainte": returnuri, "inghitite": inghitite, "mock": mock}


def fapte_fisier(src):
    """PURĂ. {`test` sau `Clasa::test`: fapte} pentru un fișier de test; None la SyntaxError."""
    try:
        t = ast.parse(src)
    except SyntaxError:
        return None
    modul_slab = 0
    for n in t.body:
        if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "pytestmark" for x in n.targets):
            modul_slab += sum(1 for x in ast.walk(n.value) if _pytest_attr(x) in _SLABIRI)
        elif isinstance(n, ast.Expr) and _pytest_attr(n.value) in _SLABIRI:
            modul_slab += 1
    out = {}
    for n in t.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            out[n.name] = fapte_functie(n, modul_slab)
        elif isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith("test"):
                    out[n.name + "::" + m.name] = fapte_functie(m, modul_slab)
    return out


def tipare_deselectare(rad):
    out = []
    for f in DESELECTARE:
        try:
            out += [ln.split()[0] for ln in open(os.path.join(rad, f), encoding="utf-8") if ln.strip() and not ln.startswith("#")]
        except OSError:
            pass
    return out


def deselectat(cale, tipare):
    return any(fnmatch.fnmatch(cale, t) or cale == t for t in tipare)


def ocoliri_colectare(rad):
    n = 0
    for f in ("conftest.py", "core/conftest.py", "frontend_test/e2e/conftest.py", "pytest.ini", "setup.cfg", "pyproject.toml", "tox.ini"):
        try:
            n += len(_OCOLIRE.findall(open(os.path.join(rad, f), encoding="utf-8").read()))
        except OSError:
            pass
    return n


def _id_functie(nod_id):
    """`cale::[Clasa::]test[param]` -> (cale, `[Clasa::]test`, param sau '')."""
    cale, _, rest = nod_id.partition("::")
    m = re.match(r"^(.*?)(\[.*\])?$", rest)
    return cale, m.group(1), (m.group(2) or "")


def ingheata(rad, ids, sha):
    tipare = tipare_deselectare(rad)
    cache, ob = {}, {}
    for i in ids:
        cale, fn, param = _id_functie(i)
        if cale not in cache:
            try:
                cache[cale] = fapte_fisier(open(os.path.join(rad, cale), encoding="utf-8").read()) or {}
            except OSError:
                cache[cale] = None
        fis = cache[cale]
        ob[i] = {"cale": cale, "functie": fn, "param": param, "exista": bool(fis) and fn in fis, "fapte": (fis or {}).get(fn),
                 "deselectat": deselectat(cale, tipare)}
    return {"sha": sha, "ocoliri": ocoliri_colectare(rad), "obligatii": ob}


def compara(inghetat, rad, mutari=None, retrageri=None, schimbari=None, git_exista=None):
    """PURĂ față de `rad` (citire). -> listă de abateri nemotivate; o intrare din MUTARI / RETRAGERI / SCHIMBARI fără câmpurile cerute e ea însăși abatere."""
    mutari, retrageri, schimbari = mutari or {}, retrageri or {}, schimbari or {}
    git_exista = git_exista or (lambda c: subprocess.run(["git", "-C", rad, "cat-file", "-e", c + "^{commit}"], capture_output=True).returncode == 0)
    rele, tipare, cache = [], tipare_deselectare(rad), {}

    def fapte(cale):
        if cale not in cache:
            try:
                cache[cale] = fapte_fisier(open(os.path.join(rad, cale), encoding="utf-8").read()) or {}
            except OSError:
                cache[cale] = {}
        return cache[cale]

    for tab, campuri in ((mutari, ("inlocuitor", "contract", "revizie")), (retrageri, ("decizie", "data", "commit", "absenta", "revizie")),
                         (schimbari, ("motiv", "revizie"))):
        for k, v in tab.items():
            lipsa = [c for c in campuri if not str((v or {}).get(c, "")).strip()]
            if lipsa:
                rele.append("%s: intrare fără %s — un motiv scris nu autorizează abaterea" % (k, ", ".join(lipsa)))
    for k, v in retrageri.items():
        if v and v.get("commit") and not git_exista(v["commit"]):
            rele.append("%s: retragerea numește commitul %s, care nu există" % (k, v["commit"]))
        if v and not re.fullmatch(r"(AC|C)?\d+(\.\d+)?", str(v.get("decizie", ""))):
            rele.append("%s: retragerea nu numește o decizie cu ID (AC…/C…/număr)" % k)
    for i, o in sorted(inghetat["obligatii"].items()):
        if not o["exista"]:
            continue
        vechi = o["fapte"]
        cale, fn = o["cale"], o["functie"]
        if i in retrageri and all(str(retrageri[i].get(c, "")).strip() for c in ("decizie", "data", "commit", "absenta", "revizie")):
            if fn in fapte(cale):
                rele.append("%s: retras, dar testul încă există (controlul absenței)" % i)
            continue
        if i in mutari and mutari[i].get("inlocuitor"):
            ncale, nfn, _ = _id_functie(mutari[i]["inlocuitor"])
        else:
            ncale, nfn = cale, fn
        acum = fapte(ncale).get(nfn)
        ce = []
        if acum is None:
            ce.append("testul nu mai există" + (" (înlocuitorul %s lipsește)" % mutari[i]["inlocuitor"] if i in mutari else ""))
        else:
            if acum["aserturi"] < vechi["aserturi"]:
                ce.append("aserțiuni %d -> %d" % (vechi["aserturi"], acum["aserturi"]))
            elif sorted(set(vechi["aser_norm"]) - set(acum["aser_norm"])) and i not in schimbari:
                ce.append("aserțiuni schimbate (%d din %d nu mai apar identic: slăbire posibilă)"
                          % (len(set(vechi["aser_norm"]) - set(acum["aser_norm"])), len(set(vechi["aser_norm"]))))
            if acum["slabiri"] > vechi["slabiri"]:
                ce.append("skip / xfail nou (%d -> %d)" % (vechi["slabiri"], acum["slabiri"]))
            if acum["parametrize"] != vechi["parametrize"] and i not in schimbari:
                ce.append("parametrize schimbat (parametri pierduți sau înlocuiți)")
            if acum["inghitite"] > vechi["inghitite"]:
                ce.append("excepție înghițită nouă în jurul unei aserțiuni")
            if acum["returnuri_inainte"] > vechi["returnuri_inainte"]:
                ce.append("return timpuriu nou înaintea ultimei aserțiuni")
            if acum["mock"] > vechi["mock"] and i not in schimbari:
                ce.append("substituire nouă (mock / monkeypatch: %d -> %d)" % (vechi["mock"], acum["mock"]))
        if not o["deselectat"] and deselectat(ncale, tipare):
            ce.append("fișierul a intrat în deselectarea porții (poarta_sare / poarta_forma)")
        if ce:
            rele.append("%s: %s" % (i, "; ".join(ce)))
    if ocoliri_colectare(rad) > inghetat.get("ocoliri", 0):
        rele.append("ocolire nouă a colectării în conftest / configurarea pytest (%d -> %d)" % (inghetat.get("ocoliri", 0), ocoliri_colectare(rad)))
    return rele


def citeste_inventar(tsv):
    ids = []
    for ln in open(tsv, encoding="utf-8").read().splitlines()[1:]:
        c = ln.split("\t")
        if len(c) > 2 and c[0] in ("P1", "P2"):
            ids.append((c[0], c[2]))
    return ids


def main(argv):
    if argv[:1] == ["--ingheata"] and len(argv) == 4:
        rad, tsv, iesire = argv[1:]
        sha = subprocess.run(["git", "-C", rad, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        inv = citeste_inventar(tsv)
        d = ingheata(rad, [i for _, i in inv], sha)
        for g, i in inv:
            d["obligatii"][i].setdefault("grupe", []).append(g)
        json.dump(d, open(iesire, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
        print("înghețat %d obligații pe %s (%d existente)" % (len(d["obligatii"]), sha[:8], sum(o["exista"] for o in d["obligatii"].values())))
        return 0
    if argv[:1] == ["--compara"] and len(argv) == 2:
        rele = compara(json.load(open(argv[1], encoding="utf-8")), RAD)
        print("\n".join(rele) if rele else "fără abateri")
        return 1 if rele else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
