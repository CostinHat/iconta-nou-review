# -*- coding: utf-8 -*-
"""core/temeiuri.py - gaseste locurile din cod care CITEAZA un temei (act normativ sau regula de
validator). Pe forme PARTIALE: cauti ACTUL, nu potrivirea exacta - "OUG 89/2025" gaseste si
"OUG 89/2025 art.III alin.(4) lit.b". La o schimbare legislativa, primul pas e o comanda, nu o
cautare manuala prin cod.

  python -m core.temeiuri "OUG 89/2025"            # act, cu tot ce-l citeaza (articolele incluse)
  python -m core.temeiuri "A91b"                   # regula de validator (gaseste "DUK regula A91b")
  python -m core.temeiuri "structura D300"         # structura ANAF (citarea marcată: vezi `incalcari_structura`)

Output: fisier:linie [functia care contine linia] context. Functia (prin ast) spune CE face codul
acolo - o cota, un prag, o conditie - nu doar ca exista o linie."""
import ast
import pathlib

_RAD = pathlib.Path(__file__).resolve().parent.parent


def _functie_la_linie(tree, lineno):
    """Numele functiei/metodei care CONTINE linia (cea mai interioara), sau '<modul>' / '?'."""
    if tree is None:
        return "?"
    best = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", None) or node.lineno
            if node.lineno <= lineno <= end and (best is None or node.lineno > best.lineno):
                best = node
    return best.name if best is not None else "<modul>"


def gaseste(query, radacina=None):
    """[{fisier, linie, functie, context}] pentru locurile din core/*.py care CONTIN `query`
    (substring -> formele partiale/cu articol se gasesc). O simpla cautare de text, deci acopera
    ambele categorii (normativ + validator) fara reguli separate."""
    rad = pathlib.Path(radacina) if radacina else _RAD
    q = query.strip()
    rez = []
    for f in sorted(rad.glob("core/*.py")):
        src = f.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            tree = None
        for i, line in enumerate(src.splitlines(), 1):
            if q and q in line:
                rez.append({"fisier": f.name, "linie": i,
                            "functie": _functie_la_linie(tree, i), "context": line.strip()})
    return rez


# ── [17.5-A5, AC644] CITAREA STRUCTURII ANAF, păzită mecanic ─────────────────────────────────────────────────────────────────────────
# Referința normativă se DELIMITEAZĂ de propoziția explicativă printr-un MARCAJ: textul „ANAF structura” (exact așa, cu majuscule). Un
# text marcat e o citare și are forma canonică
#     ANAF structura <formular> <versiune> (anaf_surse/<fișierul structurii din corpus>)
# — formularul (D300, D112, D101G…), versiunea (un token cu cel puțin o cifră: A10.0.0, 0726_030826, v6) și sursa REALĂ: un fișier care
# există în anaf_surse/. Proza explicativă („de verificat în structura oficială D300”, „structura D112 cere…”) nu poartă marcajul și nu
# se judecă. Până la A5 forma nu era păzită: aceeași frază apărea în proză și în citare (datoria test_datorie_gard_structura_absent).
_STRUCTURA_MARCAJ = "ANAF structura"
_STRUCTURA_CANONICA = __import__("re").compile(
    r"ANAF structura (?P<form>D\d{3}[A-Z]?)\s+(?P<vers>[^\s()\"',;]*\d[^\s()\"',;]*)\s+\((?P<sursa>anaf_surse/[^)\s]+)\)")


def incalcari_structura(text, radacina=None):
    """[(linie, motiv, continut)] — fiecare apariție a marcajului „ANAF structura” care nu e în forma canonică: formular + versiune +
    (anaf_surse/<fișier existent>). O linie cu `TEMEI LIBER: <motiv>` e exceptată (mostre didactice)."""
    rad = pathlib.Path(radacina) if radacina else _RAD
    viol = []
    for i, line in enumerate(str(text).splitlines(), 1):
        if "TEMEI LIBER" in line:
            continue
        start = 0
        while True:
            k = line.find(_STRUCTURA_MARCAJ, start)
            if k < 0:
                break
            start = k + len(_STRUCTURA_MARCAJ)
            m = _STRUCTURA_CANONICA.match(line, k)
            if not m:
                rest = line[k:k + 60]
                motiv = ("fără formular" if not __import__("re").match(r"ANAF structura D\d{3}", rest) else
                         "fără versiune" if not __import__("re").match(r"ANAF structura D\d{3}[A-Z]?\s+[^\s()]*\d", rest) else
                         "fără sursa din corpus (anaf_surse/…) între paranteze")
                viol.append((i, "citare marcată „ANAF structura” %s" % motiv, line.strip()))
            elif not (rad / m.group("sursa")).is_file():
                viol.append((i, "sursa %s nu există în corpus" % m.group("sursa"), line.strip()))
    return viol


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print('uz: python -m core.temeiuri "<act|regula>"   (ex: "OUG 89/2025", "A91b", "structura D300")')
        sys.exit(2)
    q = sys.argv[1]
    hits = gaseste(q)
    if not hits:
        print("Niciun loc din core/ nu citeaza %r." % q)
        sys.exit(0)
    print("%d locuri citeaza %r:" % (len(hits), q))
    for h in hits:
        print("  %s:%d  [%s]  %s" % (h["fisier"], h["linie"], h["functie"], h["context"][:100]))
