# -*- coding: utf-8 -*-
"""Pentru cate rute e ORB PRIN CONSTRUCTIE detectorul de apelanti din R70.

DE UNDE VINE. Pe 27.08.2026 am mutat butonul de divergenta de denumire de pe
`PUT /tenants/{id}` pe `POST /tenants/{id}/nume-ales`. Ruta veche a ramas cu **zero** apelanti in
`static/` — masurat direct, cu anti-vacuu. Gardul R70, facut exact pentru clasa asta, **nu a
raportat-o**, si nu din neatentie: regula lui cauta bucatile literale ale caii (fara `/`), iar
singura bucata literala a rutei e `tenants` — care apare de 235 de ori in JS.

CE MASOARA. Pentru fiecare ruta, frecventa celei mai RARE ancore literale a ei in tot `static/`.
Daca si cea mai rara ancora apare de multe ori, ancora nu mai identifica ruta: detectorul va
raspunde INTOTDEAUNA „are apelant", indiferent de adevar.

CE NU MASOARA, si se scrie ca sa nu fie confundat: **nu spune care rute chiar n-au apelant.**
Spune doar despre care dintre ele detectorul nu poate afirma nimic. O ruta din lista poate fi
chemata de zece ecrane; ce lipseste e capacitatea de a afla.

Ruleaza: ./venv/bin/python scripts/scan_ancore_rute.py [--prag N]
"""
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PRAG_IMPLICIT = 40


def bucati(cale):
    """Regula 4 a detectorului din R70: bucatile literale, fara `/`, fara parametri."""
    return [b for b in re.split(r"/", cale) if b and not b.startswith("{")]


# ─────────────────────────────────────────────────────────────────────────────
# [R80, 30.08.2026] ANCORA E UN SEGMENT DE CALE, NU UN CUVANT.
#
# DE UNDE VINE. Pe 30.08, in aceeasi zi, TREI seturi de rute au orbit fara ca aplicatia sa se
# schimbe: cele patru `/tenants/{id}/jurnal` (cuvantul `jurnal` a trecut de 40 de aparitii odata cu
# ecranul jurnalului de regim marja) si cele sase `/salariati` (cuvantul a trecut pragul odata cu
# caseta „numarul mediu de salariati" de pe ecranul de bilant). RUTELE AU APELANTI in toate cazurile.
# Ce crestea era numai incapacitatea detectorului de a o dovedi.
#
# Costin, la a doua crestere: *„cifra creste din vocabular, iar tu o citesti in trei locuri —
# instrument care minte tacit."*
#
# CE SE SCHIMBA. Frecventa nu se mai numara pe cuvantul gol (`js.count("jurnal")` prinde si
# „Registru jurnal" dintr-un titlu), ci pe formele in care un cuvant poate fi o REFERINTA DE RUTA:
#   - precedat de `/`  -> `/tenants/${t.id}/jurnal?an=`  (calea scrisa in `api.get`)
#   - intre ghilimele  -> `ruta: "nota-sgr"`            (dispecerizarea prin tabel)
# A doua forma NU se scoate: chiar de-aia `bucati()` nu punea `/` in fata — vezi docstringul lui
# `core/test_ruta_fara_apelant.bucati`. Pastrarea ei e conditia ca schimbarea asta sa nu strice
# recunoasterea rutelor dispecerizate.
#
# CE NU REZOLVA, declarat: o ruta chemata prin concatenare in bucati (`"/tenants/" + id + sufix`)
# ramane invizibila la fel ca inainte; si o cale care apare intr-un COMENTARIU tot se numara, fiindca
# scanul citeste JS ca text, nu ca AST.
_RE_ANCORA = {}


def _re_ancora(ancora):
    r = _RE_ANCORA.get(ancora)
    if r is None:
        # [Lotul 5, 15.10.2026] după ghilimea, ancora e o RUTĂ numai dacă literalul se oprește acolo sau continuă cu `/` / `?`
        # („facturi”, „facturi/12”); „facturi restante” — textul dat lui `cate(n, "factură restantă", "facturi restante")` după
        # clasa pluralului (261/263) — nu e o referință de rută, iar numărat ca una împingea ancora peste prag și făcea rutele
        # facturilor să pară fără apelant.
        e = re.escape(ancora)
        r = _RE_ANCORA[ancora] = re.compile(r"""/%s(?![\w-])|["'`]%s(?=["'`/?])""" % (e, e))
    return r


def _referinte(js, ancora):
    """Aceeași expresie și aceeași ordine ca finditer. Căutăm întâi literalul."""
    rx = _re_ancora(ancora)
    if not ancora:
        yield from rx.finditer(js)
        return
    # Ambele ramuri încep cu exact un caracter înaintea ancorei.
    # La refuz reluăm cu o poziție mai departe (inclusiv suprapuneri).
    poz = js.find(ancora, 1)
    while poz != -1:
        gasit = rx.match(js, poz - 1)
        if gasit is not None:
            yield gasit
        poz = js.find(ancora, gasit.end() + 1 if gasit is not None else poz + 1)


def frecventa(js, ancora):
    """De cate ori apare `ancora` in forma in care ar putea fi o referinta de ruta."""
    return sum(1 for _ in _referinte(js, ancora))


def apare(js, ancora):
    """`ancora` apare macar o data ca referinta de ruta? Inlocuieste `ancora in js`."""
    return next(_referinte(js, ancora), None) is not None


def masoara(prag=PRAG_IMPLICIT):
    import core.test_ruta_fara_apelant as r70
    rute = r70._scan().citeste_rute()
    js = r70._static()
    # `_static()` intoarce un SIR. Prima versiune a masuratorii facea `"\n".join(js)` — adica
    # spargea sirul in caractere. Toate frecventele ieseau 0 si concluzia era „doar o ruta e
    # oarba", falsa si in directia comoda. A prins-o cazul cunoscut, nu recitirea.
    if not isinstance(js, str):
        js = "\n".join(js.values() if hasattr(js, "values") else js)
    # Dicționarul aparține strict acestei citiri a surselor, inclusiv pentru zero.
    numar = {}

    def frecventa_locala(b):
        if b not in numar:
            numar[b] = frecventa(js, b)
        return numar[b]

    orbi, vazute = [], []
    for r in rute:
        bs = bucati(r["cale"])
        if not bs:
            orbi.append((r["metoda"], r["cale"], 0, "nicio bucata literala"))
            continue
        rara = min(bs, key=frecventa_locala)
        f = numar[rara]
        if f > prag:
            orbi.append((r["metoda"], r["cale"], f, rara))
        else:
            vazute.append((r["metoda"], r["cale"], f))
    return rute, js, orbi, vazute


# ─────────────────────────────────────────────────────────────────────────────
# [S1, 28.08.2026 — decizia (c) la R80] VERDICTUL, in patru stari, si de ce nu in doua.
#
# Pana azi masuratoarea spunea cate rute sunt oarbe, dar gardul care o consuma avea doua raspunsuri:
# „are apelant" si „n-are". Cele 51 de rute mute cadeau, prin constructie, in PRIMUL — fiindca
# ancora lor apare peste tot, deci `all(b in js ...)` e mereu adevarat. Adica orbirea se citea ca
# VERDE, tacut.
#
# Principiul, scris in DECIZII pe 15.07.2026: **gri nu se falsifica in verde.** Un „nu stiu" pus in
# aceeasi galeata cu un „da" nu e o simplificare, e o afirmatie falsa despre acoperire.
#
# CELE PATRU STARI, cu acelasi vocabular ca verificatorul (`ACCEPTAT / GRI / ROSU / EXCLUS`):
#   ACCEPTAT — ancora discrimineaza SI se gaseste in `static/`  -> ruta e chemata
#   ROSU     — ancora discrimineaza SI nu se gaseste            -> ruta nu e chemata de nimic
#   GRI      — ancora NU discrimineaza                          -> detectorul nu poate afirma nimic
#   EXCLUS   — ruta isi declara in cod lipsa ecranului, sau e un artefact cunoscut al detectorului
#
# ORDINEA CONTEAZA: EXCLUS se decide inaintea lui GRI, fiindca o ruta declarata ramane declarata
# indiferent daca detectorul ar fi putut-o vedea. GRI se decide inaintea lui ACCEPTAT — asta e chiar
# reparatia: o ruta despre care nu se poate afirma nimic nu are voie sa cada in verde.
STARI = ("ACCEPTAT", "GRI", "ROSU", "EXCLUS")


def verdicte(prag=PRAG_IMPLICIT):
    """{(metoda, cale): stare} — cate un verdict pentru FIECARE ruta, fara rest."""
    import core.test_ruta_fara_apelant as r70
    rute, js, orbi, _vazute = masoara(prag)
    oarbe = {(m, c) for m, c, _f, _a in orbi}
    acceptate = r70.acceptate()
    out = {}
    for r in rute:
        cheie = (r["metoda"], r["cale"])
        bs = r70.bucati(r["cale"])
        if cheie in acceptate:
            out[cheie] = "EXCLUS"
        elif cheie in oarbe or not bs:
            out[cheie] = "GRI"
        elif all(apare(js, b) for b in bs):
            out[cheie] = "ACCEPTAT"
        else:
            out[cheie] = "ROSU"
    return out


def rezumat(prag=PRAG_IMPLICIT):
    """(total, {stare: n}) — forma in care il citesc verificatorul si raportul portii."""
    v = verdicte(prag)
    return len(v), {s: sum(1 for x in v.values() if x == s) for s in STARI}


def main():
    prag = PRAG_IMPLICIT
    if "--prag" in sys.argv:
        prag = int(sys.argv[sys.argv.index("--prag") + 1])
    rute, js, orbi, vazute = masoara(prag)
    print("rute: %d · JS citit: %d caractere · prag: %d aparitii"
          % (len(rute), len(js), prag))
    print()
    print("ORBI PRIN CONSTRUCTIE: %d din %d" % (len(orbi), len(rute)))
    for metoda, cale, f, rara in sorted(orbi, key=lambda x: (x[1], x[0])):
        print("   %-7s %-46s ancora %r x%d" % (metoda, cale, rara, f))
    print()
    total, r = rezumat(prag)
    print("VERDICT: %d rute = ACCEPTAT %d + GRI %d + ROSU %d + EXCLUS %d"
          % (total, r["ACCEPTAT"], r["GRI"], r["ROSU"], r["EXCLUS"]))
    print("         GRI = detectorul nu poate afirma nimic. NU e verde.")
    print()
    print("[anti-vacuu] rute cu ancora discriminanta: %d" % len(vazute))
    print("[anti-vacuu] `tenants` in JS: %d aparitii" % js.count("tenants"))


if __name__ == "__main__":
    main()
