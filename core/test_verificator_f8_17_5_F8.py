# -*- coding: utf-8 -*-
"""[17.5-F8, DS v2.137] Garda `verificator_conformitate.py::reguli_f8` (pct. 3, 9, 10, 12 a): pe sursele lotului nu are constatări (proba pozitivă);
fiecare regulă pică pe forma veche (proba negativă).
Funcția se scoate cu `ast` din verificator (ca F5), fără să ruleze scanarea întregului depozit."""
import ast
import os
import re

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _citeste(*p):
    return open(os.path.join(RAD, *p), encoding="utf-8").read()


def _reguli_f8():
    src = _citeste("verificator_conformitate.py")
    n = next(x for x in ast.parse(src).body if isinstance(x, ast.FunctionDef) and x.name == "reguli_f8")
    ns = {"re": re}
    exec(ast.get_source_segment(src, n), ns)
    return ns["reguli_f8"]


def _surse():
    return dict(css=_citeste("static", "stil.css"), app=_citeste("static", "js", "app.js"), api=_citeste("static", "js", "api.js"),
                firme=_citeste("static", "js", "ecrane", "firme.js"), control=_citeste("static", "js", "ecrane", "control_verdict.js"),
                piese=_citeste("static", "js", "ds_piese.js"), facturi=_citeste("static", "js", "ecrane", "facturi_ecran.js"))


def _id(out):
    return sorted({x[2] for x in out})


def test_sursele_lotului_sunt_conforme():
    assert _reguli_f8()(**_surse()) == []


def test_bara_globala_fara_filtru_sau_lipita_jos_pica():
    s = _surse()
    s["app"] = s["app"].replace("if (eroareBenigna(e))", "if (false)")
    assert _id(_reguli_f8()(**s)) == ["F8-EROARE"]
    s = _surse()
    s["css"] = s["css"].replace("bottom: var(--eroare-jos, 0px)", "bottom: 0")
    assert _id(_reguli_f8()(**s)) == ["F8-EROARE"]


def test_grila_si_zebra_vechi_pica():
    s = _surse()
    s["css"] = s["css"].replace("grid-template-rows: subgrid", "grid-template-rows: auto")
    assert _id(_reguli_f8()(**s)) == ["F8-GRILA"]
    s = _surse()
    s["css"] += "\ntable tbody tr:nth-child(odd) td { background: red; }\n"
    assert _id(_reguli_f8()(**s)) == ["F8-ZEBRA"]


def test_alegerea_fara_motiv_sau_cu_tinta_mica_pica():
    s = _surse()
    s["firme"] = s["firme"].replace("${atributeInactiv(facturi.length ? MOTIV_FARA_BIFA", "${(facturi.length ? MOTIV_FARA_BIFA")
    assert _id(_reguli_f8()(**s)) == ["F8-ALEGE"]
    s = _surse()
    s["css"] = s["css"].replace("#bk-pk-tabel input[data-fid] { min-width: 24px; min-height: 24px;", "#bk-pk-tabel input[data-fid] { min-width: 13px; min-height: 13px;")
    assert _id(_reguli_f8()(**s)) == ["F8-ALEGE"]


def test_minusul_cu_cratima_pica():
    s = _surse()
    s["facturi"] = s["facturi"].replace("baniSemn(p.total)", "bani(p.total)", 1)
    assert _id(_reguli_f8()(**s)) == ["F8-MINUS"]
    s = _surse()
    s["control"] = s["control"].replace("esc(baniSemn(n.suma))", "esc(bani(n.suma))", 1)
    assert _id(_reguli_f8()(**s)) == ["F8-MINUS"]
    s = _surse()
    s["control"] = s["control"].replace("escm(c.temei)", "esc(c.temei)", 1)
    assert _id(_reguli_f8()(**s)) == ["F8-MINUS"]
