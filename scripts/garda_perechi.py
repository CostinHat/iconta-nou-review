# -*- coding: utf-8 -*-
"""scripts/garda_perechi.py — [17.5-U758, P7 / AC675, CONFORMITATE R15] condițiile perechilor verificator / verificat (calea a doua a declarațiilor).

`core/test_cale_a_doua.py::_perechi()` întoarce 18 intrări: cele 9 declarații (`core/dNNN_reconciliere.py` ~ `core/dNNN.py`) și, a doua oară, aceleași
9 prin depozitele lor (`core/repo_dNNN_reconciliere.py` ~ `core/repo_dNNN.py`). Garda U757 (`_surse`) citește deja modulul ÎMPREUNĂ cu depozitul lui,
deci unitatea reală e perechea de DECLARAȚIE (9); intrările repo_* sunt aceleași surse văzute a doua oară (reconciliere: `perechi_declaratie`).

Pe fiecare pereche, predicatele pe coloanele status / stare / taxare_inversa / furnizor_tva_incasare / directie / tip, din SQL (`alias.col op valoare`,
cu COALESCE) și din Python (`r["col"] == v`, `r.get("col") ...`), normalizate (fără alias, spații, ghilimele, `!=` = `<>`). Garda:
  - fiecare predicat COMUN celor două căi e clasificat: «sursă comună justificată» sau «duplicare voită pentru independență», cu referința și termenul
    de revizuire (`pana_la`); o clasificare expirată (față de data commitului curent, nu de ceasul calendarului) e abatere;
  - mulțimea predicatelor pe FIECARE ramură e înghețată: o condiție mutată, scoasă sau adăugată pe o singură ramură schimbă amprenta ramurii -> abatere
    (o schimbare de lege cere ambele căi și DECIZII, ca în colțul 2 al gărzii vechi; aici se reînghață tabelul, vizibil în diff);
  - o pereche nouă (un `X_reconciliere.py` nou) fără intrare în tabel e abatere."""
import hashlib
import os
import re
import subprocess

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COL = "status|stare|taxare_inversa|furnizor_tva_incasare|directie|tip"
_SQL = re.compile(r"(?:COALESCE\(\s*)?\b\w+\.(%s)\b(?:\s*,\s*([^)]*)\))?\s*(=|<>|!=|\bNOT\s+IN\b|\bIN\b|\bIS\s+NOT\b|\bIS\b)\s*(\([^)]*\)|'[^']*'|%%s|\w+)" % COL, re.I)
_PY = re.compile(r"""(?:\[\s*["'](%s)["']\s*\]|\.get\(\s*["'](%s)["'][^)]*\))\s*(==|!=|\bnot\s+in\b|\bin\b|\bis\s+not\b|\bis\b)\s*(\([^)]*\)|"[^"]*"|'[^']*'|\w+)""" % (COL, COL))


def _norm(col, coal, op, val):
    op = re.sub(r"\s+", " ", op.upper())
    op = {"!=": "<>", "==": "="}.get(op, op)
    val = re.sub(r"\s+", "", val).replace('"', "'").lower()
    return "%s%s %s %s" % (col.lower(), "?" + coal.strip().lower() if coal else "", op, val)


def atomi(src):
    """PURĂ. Mulțimea predicatelor normalizate dintr-un text sursă."""
    out = set()
    for m in _SQL.finditer(src):
        out.add("sql:" + _norm(m.group(1), m.group(2), m.group(3), m.group(4)))
    for m in _PY.finditer(src):
        out.add("py:" + _norm(m.group(1) or m.group(2), None, m.group(3), m.group(4)))
    return out


def surse(rel, rad=RAD):
    """Modulul împreună cu depozitul lui (`core/X.py` + `core/repo_X.py`) — aceeași unitate ca `core/test_cale_a_doua.py::_surse`."""
    out = ""
    for f in (rel, rel.replace("core/", "core/repo_")):
        p = os.path.join(rad, f)
        if os.path.exists(p):
            out += open(p, encoding="utf-8").read()
    return out


def perechi_declaratie(perechi):
    """Cele 18 intrări din `_perechi()` -> perechile de declarație (9): intrările `repo_*` sunt aceleași surse. -> (unice, dublate)"""
    unice = [(v, t) for v, t in perechi if not os.path.basename(v).startswith("repo_")]
    dublate = [(v, t) for v, t in perechi if os.path.basename(v).startswith("repo_")]
    return unice, dublate


def amprenta(multime):
    return hashlib.sha256("\n".join(sorted(multime)).encode()).hexdigest()[:16]


def stare(perechi, rad=RAD, surse_fn=None):
    """{(ver, tinta): {"ver": set, "tinta": set}}"""
    s = surse_fn or (lambda r: surse(r, rad))
    return {(v, t): {"ver": atomi(s(v)), "tinta": atomi(s(t))} for v, t in perechi}


def data_commit(rad=RAD):
    r = subprocess.run(["git", "-C", rad, "log", "-1", "--format=%cs", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or "9999-12-31"


def abateri(st, tabel, azi):
    """PURĂ. st = stare(...); tabel = {(ver, tinta): {"ver": amprentă, "tinta": amprentă, "comune": {atom: (clasa, ref, pana_la)}}}; azi = «AAAA-LL-ZZ»."""
    rele = []
    for p, s in sorted(st.items()):
        nume = "%s ~ %s" % p
        t = tabel.get(p)
        if t is None:
            rele.append("%s: pereche nouă neclasificată (intră în tabelul gărzii, cu predicatele clasificate)" % nume)
            continue
        for ram in ("ver", "tinta"):
            if amprenta(s[ram]) != t[ram]:
                rele.append("%s: predicatele ramurii «%s» s-au schimbat (amprenta %s, înghețată %s): o condiție mutată pe o singură ramură; acum: %s"
                            % (nume, ram, amprenta(s[ram]), t[ram], sorted(s[ram])))
        comune = s["ver"] & s["tinta"]
        for a in sorted(comune):
            c = t["comune"].get(a)
            if c is None:
                rele.append("%s: predicat comun neclasificat: %s" % (nume, a))
                continue
            clasa, ref, pana_la = c
            if clasa not in ("sursă comună justificată", "duplicare voită pentru independență") or not ref.strip():
                rele.append("%s: clasificare invalidă pentru %s" % (nume, a))
            if pana_la < azi:
                rele.append("%s: clasificarea predicatului %s a expirat la %s (se revizuiește, nu se prelungește tacit)" % (nume, a, pana_la))
        for a in sorted(set(t["comune"]) - comune):
            rele.append("%s: clasificare fără predicat comun (stale): %s" % (nume, a))
    for p in sorted(set(tabel) - set(st)):
        rele.append("%s ~ %s: perechea din tabel nu mai există" % p)
    return rele
