# -*- coding: utf-8 -*-
"""core/test_diacritice_afisate.py — GARD DE DIACRITICE PE TEXTUL AFIȘAT (#4, criteriul lui Costin).

CRITERIUL (aceeași distincție ca marker ASCII vs. text afișat):
  • text care ajunge pe ECRAN  -> cu diacritice (ă/â/î/ș/ț);
  • log, assert de test, marker/cod -> ASCII.

Gardul flaghează un șir DOAR dacă e simultan:
  (1) USER-FACING prin ROL sintactic (nu prin ghicit) — un Constant str aflat în:
        - argumentul-mesaj al `HTTPException(<cod>, "MSG")` (poziția `detail` sau kw `detail`);
        - valoarea de string a unei CHEI DE AFIȘARE dintr-un dict (returnat/ridicat):
          mesaj, eroare, cauza, actiune, motiv, temei, limita, avertisment, titlu, remediu, detail;
        - un literal (ne-docstring) din corpul unei EXCEPȚII DE BUSINESS (subclasă de
          ValueError/Exception/RuntimeError) — ex. PerioadaNeconfirmata din core/perioada.py,
          al cărei mesaj ajunge la UI prin handler-ul global (main.py -> 423).
     NU se uită la: `logging.*`/`getLogger().*`, mesaje de `assert`, docstring-uri/comentarii,
     fișiere `test_*.py`. Astea rămân ASCII prin construcție (nu sunt în rolurile de mai sus).
  (2) PROZĂ ROMÂNEASCĂ FĂRĂ DIACRITICE: are spațiu (mai multe cuvinte), are litere mici,
     și NU conține nicio diacritică.
  (3) DATORIE DE DIACRITICE dovedită: conține cel puțin un cuvânt din `_TRIGGERE` — o listă
     CURATĂ de forme ASCII a căror scriere corectă are OBLIGATORIU diacritică (ex. „fara”->fără,
     „invalida”->invalidă, „sterge”->șterge, „pana”->până, „sa”->să, „si”->și). Lista e
     ținută HIGH-PRECISION: cuvinte care ca formă ASCII sunt (aproape) mereu greșite. Formele
     ambigue (infinitiv valid: „verifica”; plural fără diacritică: „invalide”, „emise”; articulat
     valid: „luna”/„factura”/„perioada”) au fost SCOASE ca să nu dea fals-pozitive. Codurile
     (D300, CUI, 4111), acronimele și engleza NU se flaghează. Cuvintele lipite de identificatori
     (`platitor_tva`, `cont_stoc_nou`) sunt ignorate (nu sunt proză, sunt nume de câmp/cod).

Scop: gard UTIL, nu zgomotos. Odată ce un șir e identificat ca având datorie, reparația (cap.6)
adaugă TOATE diacriticele corecte, nu doar cuvântul-declanșator; codurile/câmpurile rămân ASCII.

BASELINE: gol. La 2026-08-15, după diacriticizare, suita e la 0 flagate. Orice mesaj NOU user-facing
fără diacritice va PICA gardul (clichet anti-regresie). Dacă vreodată e nevoie de o excepție
temporară, adaug-o explicit în `_BASELINE` cu motiv — nu relaxa criteriul.
"""
import ast
import glob
import re

import pytest

_DISPLAY_KEYS = {"mesaj", "eroare", "cauza", "actiune", "motiv", "temei",
                 "limita", "avertisment", "titlu", "remediu", "detail"}

_DIAC = set("ăâîșțĂÂÎȘȚşţŞŢ")

# forme ASCII a căror scriere corectă are OBLIGATORIU diacritică (high-precision)
_TRIGGERE = {
    "sa", "fara", "daca", "poti", "intai", "afara", "si", "pana",
    "exista", "sterge", "stergere", "aiba", "adauga", "adaugat", "adaugati",
    "ramas", "ramasa", "reincearca", "reincercati", "incearca", "incercati",
    "completeaza", "corecteaza",
    "inexistenta", "invalida", "negativa", "primita", "rupta", "validata",
    "aleasa", "emisa", "necunoscuta", "necesara", "valabila", "gresita", "gresit",
    "semnatura", "semnaturi", "lipsa", "putin", "putina", "fiecarei", "pret",
    "numar", "numarul", "platitor", "platitorul",
    "gasit", "gasita", "negasit", "gaseste", "lipseste",
    "inregistrat", "inregistrare", "incarcat", "incarcare", "inchis", "inchisa",
    "inceput", "intarziere", "intarziat",
    "cladire", "cladirea", "judet", "judetul",
    "tranzactie", "tranzactia", "tranzactii", "obligatia", "obligatie", "obligatii",
    "cheltuiala", "scadenta", "tara", "societatii",
    "declaratie", "declaratia", "declaratii", "declaratiile",
    "depaseste", "depasit", "depasita", "aceeasi",
    # audit tenant_005 (17.08): mesaje validatori de import
    "gasesc", "tine", "insumeaza", "asociatilor", "asteptat", "depusa", "inainte",
    "raportata", "intelege", "angajarii", "legala", "negasit", "invalida", "inca",
}

# excepții temporare acceptate (șir user-facing lăsat ASCII, cu motiv). Gol = clichet la 0.
_BASELINE = set()


def _files():
    fs = [f for f in glob.glob("core/*.py") if not f.split("/")[-1].startswith("test_")]
    fs.append("main.py")
    return sorted(f for f in fs if __import__("os").path.exists(f))


def _str_lits(node):
    return [(n.lineno, n.value) for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _is_http(call):
    f = call.func
    return (isinstance(f, ast.Name) and f.id == "HTTPException") or \
           (isinstance(f, ast.Attribute) and f.attr == "HTTPException")


def _cuvinte(s):
    """Cuvinte-proză lowercase din șir. Exclude tokenii lipiți de identificatori (_ sau .)
    — acolo e nume de câmp/cod, nu proză. NB: `x in ("_", ".")`, NU `x in "_."` (șirul gol
    e substring al oricui -> ar sări PRIMUL și ULTIMUL cuvânt)."""
    out = []
    for m in re.finditer(r"[a-z]+", s.lower()):
        before = s[m.start() - 1] if m.start() > 0 else ""
        after = s[m.end()] if m.end() < len(s) else ""
        if before in ("_", ".") or after in ("_", "."):
            continue
        out.append(m.group())
    return out


def flag(s):
    """Întoarce lista sortată de triggere dacă `s` are datorie de diacritice, altfel None."""
    if " " not in s.strip():
        return None
    if not any(c.islower() for c in s):
        return None
    if any(c in _DIAC for c in s):
        return None
    hit = set(_cuvinte(s)) & _TRIGGERE
    # [lotul 12, integrarea I3] „din afara” (locuțiunea prepozițională „din afara UE”, ca „în afara”) se scrie FĂRĂ ă; numai adverbul
    # („afară”) cere diacritica. Excepția e îngustă: fiecare „afara” din șir stă după „din”.
    if "afara" in hit and all(s.lower()[max(0, m.start() - 4):m.start()] == "din " for m in re.finditer(r"\bafara\b", s.lower())):
        hit.discard("afara")
    # [17.5-T] actualizat la corecția 1 17.5-Z25 pct. 1 (core/d100.py:500)
    # [17.5-Z25, corecția 1 pct. 1, C505] forma articulată „cheltuiala” („contul 691 — cheltuiala cu impozitul”) se scrie FĂRĂ ă;
    # numai forma nearticulată („o cheltuială”, „de cheltuială”, „ca cheltuială”) cere diacritica. Excepția e îngustă: niciun
    # „cheltuiala” din șir nu stă după un determinant al formei nearticulate.
    if "cheltuiala" in hit and not re.search(r"\b(o|nicio|vreo|orice|oricare|fiecare|alta|ca|de|drept)\s+cheltuiala\b", s.lower()):
        hit.discard("cheltuiala")
    return sorted(hit) if hit else None


def _candidati():
    """Toate șirurile USER-FACING (fn, linie, text) din core/ + main.py, după rolul sintactic."""
    cands = []
    import os
    for fn in _files():
        try:
            tree = ast.parse(open(fn, encoding="utf-8").read())
        except (SyntaxError, OSError):
            continue
        exc = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef):
                for b in n.bases:
                    bn = b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "")
                    if bn in ("ValueError", "Exception", "RuntimeError"):
                        exc.add(n.name)
        expr_ids = {id(x.value) for x in ast.walk(tree)
                    if isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant)
                    and isinstance(x.value.value, str)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and _is_http(n):
                det = n.args[1] if len(n.args) >= 2 else None
                for kw in n.keywords:
                    if kw.arg == "detail":
                        det = kw.value
                if det is not None:
                    for ln, s in _str_lits(det):
                        cands.append((fn, ln, s))
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values):
                    if isinstance(k, ast.Constant) and k.value in _DISPLAY_KEYS:
                        for ln, s in _str_lits(v):
                            cands.append((fn, ln, s))
            if isinstance(n, ast.ClassDef) and n.name in exc:
                for sub in ast.walk(n):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and id(sub) not in expr_ids:
                        cands.append((fn, sub.lineno, sub.value))
    return cands


def _flagate():
    out = []
    for fn, ln, s in _candidati():
        h = flag(s)
        if h and s not in _BASELINE:
            out.append((fn, ln, s, h))
    return out


def test_autotest_criteriu_are_dinti():
    """Dinți: proza RO fără diacritice + cuvânt-trigger PICĂ; cu diacritice / log ASCII / cod TREC."""
    # TREBUIE flagate:
    assert flag("luna invalida"), "proza RO fara diacritice cu trigger trebuie flagata"
    assert flag("factura inexistenta"), "regresie: 2 cuvinte (primul/ultimul) NU trebuie sarite"
    assert flag("nota trebuie sa aiba cel putin o linie")
    assert flag("pana atunci calculul e blocat")
    assert flag("ramane afara din calcul") == ["afara"], "adverbul „afară” fără diacritică"
    # NU trebuie flagate:
    assert flag("lună invalidă") is None, "are diacritice -> corect"
    assert flag("cannot open socket, retrying now") is None, "engleza / log ASCII"
    assert flag("PERIOADA_BLOCATA") is None, "marker un-cuvant, nu proza"
    assert flag("D300") is None, "cod"
    assert flag("platitor_tva vs snapshot") is None, "trigger lipit de identificator -> ignorat"
    assert flag("Servicii primite de la un prestator din afara UE") is None, "locuțiunea „din afara” se scrie fără ă"


def test_niciun_mesaj_user_facing_fara_diacritice():
    if not glob.glob("core/*.py"):
        pytest.skip("core/*.py absent (rulare in afara radacinii)")
    fl = _flagate()
    raport = "\n".join("  %s:%d  %r  <- lipsesc diacritice pe [%s]" % (fn, ln, s, ",".join(h))
                       for fn, ln, s, h in fl)
    assert not fl, (
        "Mesaj(e) USER-FACING fara diacritice (text pe ecran -> cu diacritice; log/assert -> ASCII). "
        "Adauga diacriticele corecte pe proza (codurile/campurile raman ASCII):\n" + raport)


# ==========================================================================
_VALIDATORI_IMPORT = (
    "core/solduri_api.py", "core/solduri_parteneri_api.py", "core/asociati_import_api.py",
    "core/mijloace_fixe_import_api.py", "core/istoric_declaratii_import_api.py",
    "core/articole_import_api.py", "core/salariati_import_api.py", "core/retete_import_api.py",
    # [14.10.2026] citirea comună a fișierelor de import (refuzurile de format / codare / antet ajung pe ecran) și RIP-ul
    "core/import_tabel.py", "core/rip_migrare_api.py",
)

# [14.10.2026] SINONIMELE DE COLOANĂ trăiesc acum în dicționare de modul (`CAMPURI`), nu în argumentele lui `_gaseste_col`
# (copiile au dispărut, sursa unică e `core.import_tabel`). Se compară cu antetul NORMALIZAT (`import_tabel.norm` scoate
# diacriticele), deci sunt ASCII prin construcție — ca și cheile de căutare normalizate (`_JUDETE_NUME`, `_PREFIXE_CASA`) și
# cuvintele de sub-antet (`_SUBANTET`). Nu sunt mesaje: nu ajung pe ecran.
_SINONIME_DE_COLOANA = {"CAMPURI", "_JUDETE_NUME", "_PREFIXE_CASA", "_SUBANTET"}


def _flagate_import():
    """TOATE mesajele din validatorii de import - fisiere integral user-facing (fiecare mesaj ajunge
    in .caseta-atentie / #mig-eroare / avertismente per rand), scanate INTEGRAL: prinde raise brut,
    det+=, f-string, avertismente.append(...), structuri pe care _candidati() nu le vede. Se exclud:
    docstring-uri; SINONIMELE DE COLOANA (`_SINONIME_DE_COLOANA`: dicționarele de modul cu care se compară antetul normalizat,
    ASCII prin construcție); string-urile SQL (execute, nu mesaj)."""
    import os
    import re as _re2
    _SQL = _re2.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|CREATE|VALUES)\b")
    out = []
    for fn in _VALIDATORI_IMPORT:
        if not os.path.exists(fn):
            continue
        tree = ast.parse(open(fn, encoding="utf-8").read())
        doc_ids = {id(x.value) for x in ast.walk(tree)
                   if isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant)
                   and isinstance(x.value.value, str)}
        col_ids = set()
        for c in tree.body:
            if isinstance(c, ast.Assign) and any(isinstance(x, ast.Name) and x.id in _SINONIME_DE_COLOANA for x in c.targets):
                for lit in ast.walk(c.value):
                    if isinstance(lit, ast.Constant) and isinstance(lit.value, str):
                        col_ids.add(id(lit))
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) \
                    and id(n) not in doc_ids and id(n) not in col_ids:
                if _SQL.search(n.value):
                    continue
                h = flag(n.value)
                if h and n.value not in _BASELINE:
                    out.append((fn, n.lineno, n.value, h))
    return out


def test_validatori_import_cu_diacritice():
    """Validatorii de import produc DOAR mesaje afisate contabilului. Orice mesaj-proza fara diacritice
    de aici PICA - indiferent de structura (cheie de afisare / raise brut / det+= / f-string). Audit
    tenant_005, straturile de migrare (17.08.2026)."""
    if not glob.glob("core/*.py"):
        pytest.skip("core/*.py absent")
    fl = _flagate_import()
    raport = "\n".join("  %s:%d  %r  <- lipsesc diacritice pe [%s]" % (fn, ln, s, ",".join(h))
                       for fn, ln, s, h in fl)
    assert not fl, ("Mesaj(e) de validator import fara diacritice (text afisat -> cu diacritice):\n" + raport)


# ==========================================================================
# GARD DE DIACRITICE PE GENERATOARELE DE DECLARATII (audit tenant_005, 17.08.2026)
# Mesajele de blocaj/avertisment ale generatoarelor (raise -> pasul 2 in rosu, res.avertismente ->
# warning) se AFISEAZA contabilului -> cu diacritice. Clasa e SISTEMICA (~50 fisiere d100-d710, ~330
# mesaje - backlog in GARZI); lista de mai jos creste pe masura ce se curata cate un fisier. d205
# curatat integral 17.08 (parcurgere Front D).
_GEN_DECLARATII = (
    "core/bilant_api.py",
    "core/d100.py",
    "core/d101.py",
    "core/d101g.py",
    "core/d104.py",
    "core/d107.py",
    "core/d108.py",
    "core/d110.py",
    "core/d112.py",
    "core/d114.py",
    "core/d120.py",
    "core/d130.py",
    "core/d169.py",
    "core/d169n.py",
    "core/d177.py",
    "core/d204.py",
    "core/d205.py",
    "core/d207.py",
    "core/d208.py",
    "core/d212.py",
    "core/d212_engine.py",
    "core/d213.py",
    "core/d214.py",
    "core/d216.py",
    "core/d230.py",
    "core/d300.py",
    "core/d300_manual_api.py",
    "core/d301.py",
    "core/d301_operatiuni_api.py",
    "core/d307.py",
    "core/d311.py",
    "core/d318.py",
    "core/d390.py",
    "core/d390_clasificare_api.py",
    "core/d393.py",
    "core/d394.py",
    "core/d395.py",
    "core/d397.py",
    "core/d398.py",
    "core/d399.py",
    "core/d402.py",
    "core/d403.py",
    "core/d406.py",
    "core/d406_active.py",
    "core/d406_stocuri.py",
    "core/d407.py",
    "core/d603.py",
    "core/d710.py",
    "core/declaratii_api.py",
)


def _flagate_declaratii():
    import os, re as _re3
    _SQL = _re3.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|CREATE|VALUES|WHERE|FROM|JOIN)\b")
    out = []
    for fn in _GEN_DECLARATII:
        if not os.path.exists(fn):
            continue
        tree = ast.parse(open(fn, encoding="utf-8").read())
        doc = {id(x.value) for x in ast.walk(tree)
               if isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant)
               and isinstance(x.value.value, str)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc:
                v = n.value
                if _re3.search(r"\b[a-z]\.[a-z_]{2,}\b", v):
                    continue
                if _re3.search(r"<[A-Za-z/!?]", v) or '="' in v or _SQL.search(v):
                    continue  # tag/atribut XML sau SQL, nu mesaj afisat
                h = flag(v)
                if h and v not in _BASELINE:
                    out.append((fn, n.lineno, v, h))
    return out


def test_generatoare_declaratii_cu_diacritice():
    """Generatoarele de declaratii din _GEN_DECLARATII (curatate) nu mai au mesaje-proza fara diacritice.
    Clasa e sistemica (backlog GARZI); lista creste pe masura ce se curata. RED-probat pe d205."""
    if not glob.glob("core/*.py"):
        pytest.skip("core/*.py absent")
    fl = _flagate_declaratii()
    raport = "\n".join("  %s:%d  %r  <- lipsesc diacritice pe [%s]" % (fn, ln, s, ",".join(h))
                       for fn, ln, s, h in fl)
    assert not fl, ("Mesaj(e) de generator declaratii fara diacritice (text afisat -> cu diacritice):\n" + raport)


# ==========================================================================
# ==========================================================================
# GARD DE DIACRITICE PE FRONTEND (static/js/**/*.js) — extensie #4 (Costin).
# ==========================================================================
# Motiv: pana acum gardul scana DOAR core/*.py + main.py (roluri AST). Textul
# user-facing din JS nu era pazit deloc — carduri de meniu scrise ASCII
# („Incasari zilnice", „Operatiuni speciale", „solduri si rulaje").
#
# JS n-are AST in Python -> folosim REGEX + EURISTICI DE POZITIE. Aceleasi
# 3 porti ca la Python (spatiu = proza, minuscule, ZERO diacritice) + o lista
# HIGH-PRECISION separata `_TRIGGERE_JS`. Preferam FALSE NEGATIVE (ratam
# cateva) in loc de FALSE POSITIVE (semnalam ASCII legitim: clase, id-uri,
# cai API, chei, enum-uri).
#
# POZITII DE AFISARE scanate (doar aici cautam siruri):
#   1. chei de afisare dintr-un obiect: `titlu:`/`desc:`/`eticheta:`/`subtitlu:`
#      /`antet:`/`mesaj:`/`avertisment:`/`placeholder:`/`tooltip:`/`label:`
#      urmate imediat de un string literal (carduri, meniuri);
#   2. atribuiri la `.innerHTML`/`.textContent`/`.innerText`/`.title`
#      /`.placeholder` (RHS = string literal);
#   3. primul argument-string al `nav.deschide(`/`nav.mergi(`/`nav.inlocuieste(`
#      (titlu de ecran);
#   4. template-literale: NODURILE DE TEXT HTML (ce e intre `>` si `<`), DUPA ce
#      stergem interpolarile `${...}` (asa nu scapa enum-uri de tip
#      `o.status === "ciorna"` ca text afisat).
#
# EXCLUSE prin constructie (nu sunt in pozitiile de mai sus):
#   • `console.*`; `api.get/post/put/del(...)` (cai); `querySelector`/`classList`
#     /`getElementById`/`dataset` (selectoare); `import ... from`; `?v=`;
#   • atributele `class=`/`id=`/`data-*` din template-literale (traiesc INTRE
#     `<` si `>`, nu intre `>` si `<` -> nodurile de text le exclud automat);
#   • `semnAjutor("F005")` — argumentul e un COD de marker, nu text afisat;
#   • orice valoare de comparatie/enum din `${...}` (stearsa inainte de scan).
#
# `_decode_js` decodeaza `\\uXXXX`/`\\xXX` INAINTE de verificare: un sir scris
# cu escape (`"Declara\\u021bii"`) are diacritica dupa decode -> NU e flagat.
#
# `_TRIGGERE_JS`: forme ASCII a caror scriere corecta cere OBLIGATORIU o
# diacritica. Formele AMBIGUE (corecte ca ASCII) au fost SCOASE ca sa nu dea
# fals-pozitive: „note"/„notele" (plural corect), „sponsorizare" (nearticulat
# corect), „salariatul" (articulat corect), „scadent" (adj. corect),
# „perioada"/„luna"/„factura" (articulat corect), „aproba"/„aprobat" (participiu
# corect), „ciorna" (articulat corect), „generat" (participiu masc. corect).
# Raman doar formele pe care ASCII e (aproape) mereu gresit in text afisat.
# ==========================================================================

_TRIGGERE_JS = {
    # substantive/actiuni de UI, ASCII = mereu gresit
    "incasari", "incasare", "incasarile", "incasarea",
    "operatiuni", "operatiune", "operatiunile",
    "plati", "plateste", "platesti", "platit", "platita",
    "marja", "sponsorizari",
    "simpla", "fisa",
    "adauga", "adaugat", "adaugati", "adaugare",
    "sterge", "stergere", "stersa", "sters",
    "inregistrare", "inregistrari", "inregistrat", "inregistreaza",
    "salariati", "salariatii",
    "valideaza",
    "cautare", "cauta", "cautati",
    "urmatoarea", "urmatorul", "urmatoare",
    "inchide", "inchisa", "inchidere",
    "atentie", "scadenta", "scadente",
    "ruleaza", "reporneste", "pregatit", "pregateste", "pregatire",
    "greseli", "greseala", "greseste",
    "descarcat", "descarca", "descarcare",
    "generata", "iesire", "reincarca", "incearca",
    # conjunctii/prepozitii/verbe scurte, ASCII = mereu gresit
    "si", "fara", "pana", "dupa", "tara", "daca", "exista", "lipseste",
    "gasit", "gasita", "societatii",
    "declaratie", "declaratia", "declaratii", "declaratiile",
}

# excepcii temporare acceptate (sir user-facing lasat ASCII, cu motiv). Gol = clichet la 0.
_BASELINE_JS = set()

_JS_STR = r"(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"
_JS_TMPL_RE = re.compile(r"`(?:[^`\\]|\\.)*`", re.S)
_JS_KEY_RE = re.compile(
    r"\b(titlu|desc|eticheta|subtitlu|antet|mesaj|avertisment|placeholder|tooltip|label)"
    r"\s*:\s*" + _JS_STR)
_JS_ASSIGN_RE = re.compile(
    r"\.(innerHTML|textContent|innerText|title|placeholder)\s*\+?=\s*" + _JS_STR)
_JS_NAV_RE = re.compile(r"nav\.(?:deschide|mergi|inlocuieste)\s*\(\s*" + _JS_STR)
#: [deficiența 264] titlul ferestrei scris ca template cu interpolare (`nav.deschide(`Editeaza — ${nume}`)`) — interpolarea se șterge
_JS_NAV_TMPL_RE = re.compile(r"nav\.(?:deschide|mergi|inlocuieste)\s*\(\s*(`(?:[^`\\]|\\.)*`)")
_JS_INTERP_RE = re.compile(r"\$\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}")
_JS_TEXTNODE_RE = re.compile(r">([^<>]+)<")
_RUTA_RE = re.compile(r"(GET|POST|PUT|DELETE|PATCH) /")
#: [17.10.2026, inceput.js] ramura de ternar care e chiar atributul `data-actiune="<rută>"` (forma pe care o cere verificatorul,
#: ACTIUNE_REFUZATA_NEMARCATA) — tot o rută, nu text afișat; orice alt atribut rămâne judecat
_ATRIBUT_ACTIUNE_RE = re.compile(r"^\s*data-actiune=\"")
_JS_ATRIBUT_RE = re.compile(r"\b(?:aria-label|title|placeholder|alt)=\"([^\"$]*)\"")

# POZITIILE 5 si 6 (06.09.2026). Gardul vedea `eticheta: "..."` dar NU si cele doua forme in care
# ecranele scriu de fapt etichetele:
#   5. eticheta POZITIONALA a unui camp de formular — `C("data_livrare", "Data livrarii")`. Prima
#      parametru e NUMELE campului (snake_case, minuscule), al doilea e ce citeste omul. Selectia e
#      structurala: se cere ca primul argument sa arate a nume de camp, nu ca functia sa se cheme `C`.
#   6. eticheta unei OPTIUNI de select — `["comodat", "Comodat"]`. Primul element e valoarea trimisa
#      la ruta, al doilea e textul din `<option>`.
# Ambele ies din `esc(...)` intr-un `<label>`/`<option>`/`aria-label` — text afisat, nu cod.
#
# EXCLUS anume: `cond: { camp: "tip", val: ["a", "b"] }`. Perechea de acolo e o lista de VALORI,
# nu o pereche valoare-eticheta. Prins la calibrare, nu ghicit: instrumentul de masura raporta
# `regularizare_incasat` drept text afisat. Fara excludere, gardul ar fi cerut diacritice pe o
# valoare trimisa la server — a gresi in cealalta directie (METODA §22).
_JS_CAMP_RE = re.compile(
    r"\b[A-Za-z_$][\w$]*\(\s*(?:\"[a-z][a-z0-9_]*\"|'[a-z][a-z0-9_]*')\s*,\s*" + _JS_STR)
_JS_PERECHE_RE = re.compile(r"\[\s*" + _JS_STR + r"\s*,\s*" + _JS_STR + r"\s*\]")
_JS_VAL_INAINTE_RE = re.compile(r"val\s*:\s*$")


def _decode_js(s):
    """Decodeaza escape-urile JS (\\uXXXX, \\xXX, \\n...) ca diacriticele scrise
    cu escape sa conteze drept diacritice (nu drept ASCII)."""
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
    s = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)
    for a, b in [("\\n", " "), ("\\t", " "), ("\\r", " "), ("\\'", "'"),
                 ('\\"', '"'), ("\\`", "`"), ("\\\\", "\\")]:
        s = s.replace(a, b)
    return s


def _flag_js(s):
    """Ca `flag`, dar cu `_TRIGGERE_JS`. Intoarce lista triggere sau None.
    Aceleasi 3 porti: proza (spatiu), minuscule, ZERO diacritice."""
    if " " not in s.strip():
        return None
    if not any(c.islower() for c in s):
        return None
    if any(c in _DIAC for c in s):
        return None
    hit = set(_cuvinte(s)) & _TRIGGERE_JS
    return sorted(hit) if hit else None


def sabloane_js(text):
    """([(start, corp)], [(start, literal)]): FIECARE template literal din sursa JS, inclusiv cele imbricate in `${...}` (ternarele de afisare:
    `${a.activ ? `<button>Dezactiveaza</button>` : ""}`); in `corp` interpolarile sunt inlocuite cu spatii de aceeasi lungime
    (offset -> linie ramane valid). [deficienta 264] Inainte, `_JS_TMPL_RE` se rupea la primul backtick imbricat, deci textele din
    ternare nu se vedeau deloc. Urmareste sirurile, comentariile si acoladele, deci un backtick din comentariu sau din sir nu deschide
    nimic; limita: o expresie regulata JS care contine un backtick. Al doilea element: ramurile ternarelor din interpolari."""
    res, n = [], len(text)
    ternare = []    # [(start, literal cu delimitatori)] — ramurile `? "x" : "y"` din interpolari: text afisat

    def ramura(i):
        p = text[:i].rstrip()[-1:]
        return p in ("?", ":")

    def sir(i, q):
        i += 1
        while i < n and text[i] != q:
            i += 2 if text[i] == "\\" else 1
        return i + 1

    def cod(i, pana_la_acolada):
        adanc = 0
        while i < n:
            c = text[i]
            if c in "\"'":
                j = sir(i, c)
                if pana_la_acolada and ramura(i):
                    ternare.append((i, text[i:j]))
                i = j
                continue
            if c == "`":
                j = sablon(i)
                if pana_la_acolada and ramura(i) and "<" not in res[-1][1]:
                    ternare.append((i, "`" + res[-1][1] + "`"))
                i = j
                continue
            if c == "/" and text[i + 1:i + 2] == "/":
                j = text.find("\n", i)
                i = n if j < 0 else j
                continue
            if c == "/" and text[i + 1:i + 2] == "*":
                j = text.find("*/", i + 2)
                i = n if j < 0 else j + 2
                continue
            if c == "{":
                adanc += 1
            elif c == "}":
                if pana_la_acolada and adanc == 0:
                    return i + 1
                adanc -= 1
            i += 1
        return i

    def sablon(i):
        start, i, corp = i, i + 1, []
        while i < n and text[i] != "`":
            if text[i] == "\\":
                corp.append(text[i:i + 2])
                i += 2
            elif text[i] == "$" and text[i + 1:i + 2] == "{":
                j = cod(i + 2, True)
                corp.append(" " * (j - i))
                i = j
            else:
                corp.append(text[i])
                i += 1
        res.append((start + 1, "".join(corp)))
        return i + 1

    cod(0, False)
    return res, ternare


def _lineno(text, pos):
    return text.count("\n", 0, pos) + 1


def scan_js_text(text, flag=None):
    """Intoarce [(linie, rol, text_decodat, [triggere])] pentru un sursa JS.
    Extras DOAR din pozitiile de afisare (chei, atribuiri, nav.*, noduri-text). `flag` = criteriul (implicit
    diacriticele, `_flag_js`); `test_text_afisat_limbaj` refoloseste extractia cu criteriul majusculelor."""
    out = []
    _flag_js = flag or globals()["_flag_js"]

    def emit(pos, rol, raw):
        d = _decode_js(raw[1:-1])  # scoate ghilimelele/backtick-urile
        h = _flag_js(d)
        if h:
            out.append((_lineno(text, pos), rol, d.strip(), h))

    for m in _JS_KEY_RE.finditer(text):
        emit(m.start(2), "cheie:" + m.group(1), m.group(2))
    for m in _JS_ASSIGN_RE.finditer(text):
        emit(m.start(2), "atribuire:" + m.group(1), m.group(2))
    for m in _JS_NAV_RE.finditer(text):
        emit(m.start(1), "nav", m.group(1))
    for m in _JS_NAV_TMPL_RE.finditer(text):
        emit(m.start(1), "nav", "`" + _JS_INTERP_RE.sub(" ", m.group(1)[1:-1]) + "`")
    for m in _JS_CAMP_RE.finditer(text):
        emit(m.start(1), "camp-eticheta", m.group(1))
    for m in _JS_PERECHE_RE.finditer(text):
        # `val: [...]` = lista de valori de comparatie, nu pereche valoare-eticheta
        if _JS_VAL_INAINTE_RE.search(text[max(0, m.start() - 10):m.start()]):
            continue
        emit(m.start(2), "optiune", m.group(2))
    sabloane, ternare = sabloane_js(text)
    for base, body in sabloane:     # [264] toate template-urile, si cele imbricate in ${...}
        for am in _JS_ATRIBUT_RE.finditer(body):     # [264] aria-label / title / placeholder / alt = citite de om
            d = _decode_js(am.group(1))
            h = _flag_js(d)
            if h:
                out.append((_lineno(text, base + am.start(1)), "atribut", d.strip(), h))
        for tm in _JS_TEXTNODE_RE.finditer(body):
            d = _decode_js(tm.group(1))
            h = _flag_js(d)
            if h:
                out.append((_lineno(text, base + tm.start(1)), "text-html", d.strip(), h))
    for pos, raw in ternare:     # [264] ramurile ternarelor din interpolari
        if not _RUTA_RE.match(_ATRIBUT_ACTIUNE_RE.sub("", raw[1:])):   # o ruta (`data-actiune`) nu e text afisat
            emit(pos, "ternar", raw)
    return out


def _js_files():
    return sorted(glob.glob("static/js/**/*.js", recursive=True))


def _flagate_js():
    out = []
    for fn in _js_files():
        try:
            text = open(fn, encoding="utf-8").read()
        except OSError:
            continue
        for ln, rol, s, h in scan_js_text(text):
            if s not in _BASELINE_JS:
                out.append((fn, ln, rol, s, h))
    return out


def test_autotest_js_criteriu_are_dinti():
    """Dinti pe euristica JS: text afisat ASCII PICA; selectoare/cai/enum/diacritice TREC."""
    # TREBUIE flagate (text afisat, pozitie de afisare, ASCII + trigger):
    assert scan_js_text('nav.deschide("Adauga firma", (c) => {})'), "titlu nav ASCII"
    assert scan_js_text('x.innerHTML = `<div>Sterge randul si gata</div>`;'), "nod-text HTML ASCII"
    assert scan_js_text('const c = { titlu: "Operatiuni speciale" };'), "cheie de afisare ASCII"
    assert _flag_js("Incasari zilnice"), "trigger direct"
    # NU trebuie flagate:
    assert not scan_js_text('api.get("/tenants/adauga/lista")'), "cale API, nu afisare"
    assert not scan_js_text('el.classList.add("adauga-activ")'), "selector CSS, nu afisare"
    assert not scan_js_text('x.innerHTML = `<div class="adauga-btn"></div>`;'), "atribut, nu nod-text"
    assert not scan_js_text('t = `${o.status === "adauga" ? "a" : "b"}`;'), "enum in ${...}"
    assert not scan_js_text('console.log("nu am gasit inregistrarea")'), "console, nu afisare"
    assert _flag_js("Adaugă firmă") is None, "are diacritice -> corect"
    assert _flag_js(_decode_js("Declara\\u021bii lucrate")) is None, "escape diacritic -> corect"
    assert _flag_js("firme-optiune-titlu") is None, "un-cuvant (fara spatiu) -> nu e proza"
    # POZITIILE 5 si 6, ambele directii (adaugate 06.09.2026):
    assert scan_js_text('C("data_livrare", "Data livrarii si a platii")'), \
        "eticheta pozitionala de camp ASCII"
    assert scan_js_text('optiuni: [["chirie", "Chirie platita si incasata"]]'), \
        "eticheta de optiune ASCII"
    assert not scan_js_text('C("data_livrare", "Data livrării și a plății")'), \
        "eticheta pozitionala CU diacritice -> corect"
    assert not scan_js_text('cond: { camp: "fel", val: ["chirie platita", "chirie incasata"] }'), \
        "`val: [...]` sunt VALORI trimise la ruta, nu etichete afisate"
    assert not scan_js_text('C("DATA_LIVRARE", "Data livrarii si a platii")'), \
        "primul argument nu arata a nume de camp -> nu e o eticheta de formular"


def test_niciun_text_afisat_js_fara_diacritice():
    fs = _js_files()
    if not fs:
        pytest.skip("static/js/**/*.js absent (rulare in afara radacinii)")
    print("\n[gard-diacritice-JS] fisiere JS scanate: %d" % len(fs))
    assert len(fs) > 0, "0 fisiere scanate -> gardul nu ruleaza"
    fl = _flagate_js()
    raport = "\n".join("  %s:%d  [%s]  %r  <- lipsesc diacritice pe [%s]"
                       % (fn, ln, rol, s, ",".join(h)) for fn, ln, rol, s, h in fl)
    assert not fl, (
        "Text AFISAT in JS fara diacritice (pe ecran -> cu diacritice; cod/cai/selectoare -> ASCII). "
        "Adauga diacriticele corecte pe proza:\n" + raport)


def test_ternarul_cu_atributul_data_actiune_e_ruta_nu_text():
    """[17.10.2026] Ramura `' data-actiune="POST /eu/…"'` e o rută (cerută literal de verificator), nu text afișat; o ramură cu text
    rămâne judecată. MUTAȚIE: `_ATRIBUT_ACTIUNE_RE.sub` scos -> ramura cu ruta e semnalată („inceput”) -> pică."""
    crit = lambda s: (["inceput"] if "inceput" in s else []) or None   # noqa: E731 — orice cuvânt fără diacritice, ca în gardă
    ruta = 'x = `<b${a ? \' data-actiune="POST /eu/inceput/lucrez-singur"\' : ""}>`;'
    text = 'x = `<b>${a ? \'Primii pasi la inceput\' : ""}</b>`;'
    assert [r for _ln, r, _s, _h in scan_js_text(ruta, crit)] == []
    assert [r for _ln, r, _s, _h in scan_js_text(text, crit)] == ["ternar"]
