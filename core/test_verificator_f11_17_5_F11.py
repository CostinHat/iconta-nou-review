# -*- coding: utf-8 -*-
"""[17.5-F11, DS v2.138] Garda `verificator_conformitate.py::reguli_f11` (pct. 4 și 5): pe sursele lotului nu are constatări (proba pozitivă); fiecare
regulă pică pe forma greșită (proba negativă): semn «?» lipsă pe un titlu a cărui funcționalitate are text de ajutor, semn cu ID greșit, semn dublu,
semn pus pe o fereastră fără text în catalog (F11-AJUTOR); al doilea buton cu aspect de principal într-o fereastră de export (F11-PRINCIPAL).
Funcția (cu harta și ajutoarele ei) se scoate cu `ast` din verificator, ca la F5 / F8, fără să ruleze scanarea întregului depozit."""
import ast
import csv
import glob
import io
import os
import re

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIRME = "static/js/ecrane/firme.js"
CONTROL = "static/js/ecrane/control.js"
# [17.5-F11, AC238 / AC238.a] lista comenzii: cabinet (9) + copiii lor (2) + fereastra firmei (13)
LISTA_AC238 = ["Control fiscal", "Firme", "Setări cont", "Recomandă", "Supervizor", "Activitate", "Consolidare", "Hotărâri AGA", "Consultanță fiscală",
               "Detaliu firmă", "Detaliu termen", "Solicitări client", "Operațiuni speciale", "Cartea mare", "Balanță de verificare", "Plan de conturi",
               "Verificări", "Registrul de evidență fiscală", "Registrul-inventar", "Registre art. 321", "Închidere lună", "Acces client", "Date firmă"]


def _citeste(*p):
    return open(os.path.join(RAD, *p), encoding="utf-8").read()


def _ns():
    src = _citeste("verificator_conformitate.py")
    ns = {"re": re}
    for n in ast.parse(src).body:
        nume = n.name if isinstance(n, ast.FunctionDef) else (n.targets[0].id if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) else None)
        if nume in ("reguli_f11", "_decodeaza_js", "_ids_semne", "AJUTOR_TITLURI_F11", "FARA_AJUTOR_F11"):
            exec(ast.get_source_segment(src, n), ns)
    return ns


def _surse():
    return {os.path.relpath(p, RAD): open(p, encoding="utf-8").read() for p in sorted(glob.glob(os.path.join(RAD, "static", "js", "**", "*.js"), recursive=True))}


def _ruleaza(surse=None, titluri=None, catalog=None):
    return _ns()["reguli_f11"](surse if surse is not None else _surse(), _citeste("static", "js", "cadru.js"),
                               catalog if catalog is not None else _citeste("FUNCTIONALITATI.csv"), titluri)


def _schimba(surse, fis, vechi, nou):
    assert surse[fis].count(vechi) == 1, "ANTI-VACUU: %r lipsește din %s" % (vechi, fis)
    return dict(surse, **{fis: surse[fis].replace(vechi, nou)})


def _id(out):
    return sorted({x[2] for x in out})


def test_sursele_lotului_sunt_conforme():
    assert _ruleaza() == []


def test_harta_acopera_lista_comenzii_si_id_urile_au_text():
    """Fiecare fereastră din lista AC238 are o hotărâre: semn cu ID-ul din catalog (cu text de ajutor) sau motivul pentru care rămâne fără semn."""
    ns = _ns()
    cat = {r["ID"]: (r.get("ajutor") or "").strip() for r in csv.DictReader(io.StringIO(_citeste("FUNCTIONALITATI.csv")))}
    cu_semn = {t for (_, t) in ns["AJUTOR_TITLURI_F11"]}
    assert cu_semn | set(ns["FARA_AJUTOR_F11"]) == set(LISTA_AC238)
    assert not cu_semn & set(ns["FARA_AJUTOR_F11"]) - {"Consultanță fiscală"}
    assert {"Control fiscal", "Detaliu firmă"} <= cu_semn   # pct. 5: «Control fiscal» al cabinetului primește sigur semnul (F022)
    for ids in ns["AJUTOR_TITLURI_F11"].values():
        assert all(cat.get(i) for i in ids), ids


def test_semnul_lipsa_pe_control_fiscal_al_cabinetului_pica():
    rau = _schimba(_surse(), CONTROL, '<h2 class="pf-titlu">Control fiscal ${semnAjutor("F022")}</h2>', '<h2 class="pf-titlu">Control fiscal</h2>')
    out = _ruleaza(rau)
    assert _id(out) == ["F11-AJUTOR"] and [x[3] for x in out] == ["«Control fiscal»: se cere exact un semn «?» cu F022 (text de ajutor în catalog), găsit []"]


def test_semnul_cu_id_gresit_pica():
    # un ID cu rând în catalog, dar al altei funcționalități: titlul cere F022
    rau = _schimba(_surse(), CONTROL, '<h2 class="pf-titlu">Detaliu firmă ${semnAjutor("F022")}</h2>', '<h2 class="pf-titlu">Detaliu firmă ${semnAjutor("F101")}</h2>')
    assert [x[3] for x in _ruleaza(rau)] == ["«Detaliu firmă»: se cere exact un semn «?» cu F022 (text de ajutor în catalog), găsit [('F101',)]"]
    # un ID fără rând în catalog, oriunde în sursă
    rau = _schimba(_surse(), FIRME, '${semnAjutor("F101")}</h2>', '${semnAjutor("F999")}</h2>')
    out = [x[3] for x in _ruleaza(rau)]
    assert "semn «?» cu ID-ul F999, fără text de ajutor în catalog (ID greșit sau rând lipsă)" in out and len(out) == 2, out


def test_semnul_dublu_pica():
    rau = _schimba(_surse(), FIRME, 'Cartea mare ${semnAjutor("F061")}</h2>', 'Cartea mare ${semnAjutor("F061")} ${semnAjutor("F061")}</h2>')
    assert [x[3] for x in _ruleaza(rau)] == ["«Cartea mare»: se cere exact un semn «?» cu F061 (text de ajutor în catalog), găsit [('F061',), ('F061',)]"]


def test_fereastra_fara_text_in_catalog_ramane_fara_semn():
    """O fereastră a cărei funcționalitate n-are text de ajutor în catalog nu primește semn (fără semn = conform; cu semn = constatare)."""
    catalog = _citeste("FUNCTIONALITATI.csv")
    rand = next(r for r in csv.DictReader(io.StringIO(catalog)) if r["ID"] == "F128")
    assert not (rand["ajutor"] or "").strip(), "ANTI-VACUU: F128 are acum text de ajutor; alege alt ID fără text"
    titluri = {(CONTROL, "Detaliu firmă"): ("F128",)}
    fara = _schimba(_surse(), CONTROL, '<h2 class="pf-titlu">Detaliu firmă ${semnAjutor("F022")}</h2>', '<h2 class="pf-titlu">Detaliu firmă</h2>')
    assert _ruleaza(fara, titluri) == []
    cu = _schimba(_surse(), CONTROL, '<h2 class="pf-titlu">Detaliu firmă ${semnAjutor("F022")}</h2>', '<h2 class="pf-titlu">Detaliu firmă ${semnAjutor("F128")}</h2>')
    assert sorted(x[3] for x in _ruleaza(cu, titluri)) == ["semn «?» cu ID-ul F128, fără text de ajutor în catalog (ID greșit sau rând lipsă)",
                                                            "«Detaliu firmă»: semn «?» fără text de ajutor în catalog pentru F128"]


def test_al_doilea_principal_in_fereastra_de_export_pica():
    """AC242: forma de pe E_F8 («Adaugă ajustarea» buton-primar lângă «Descarcă PDF» din bară) e prinsă; «Descarcă PDF» însuși nu."""
    rau = _schimba(_surse(), FIRME, '<button class="buton-secundar" id="aj-adauga"', '<button class="buton-primar" id="aj-adauga"')
    out = _ruleaza(rau)
    assert _id(out) == ["F11-PRINCIPAL"] and len(out) == 1 and "«Registrul de evidență fiscală»: «Adaugă ajustarea»" in out[0][3], out
    rau = _schimba(_surse(), FIRME, '<button class="buton-secundar" id="rf-adauga"', '<button class="buton-primar" id="rf-adauga"')
    out = _ruleaza(rau)
    assert len(out) == 1 and out[0][3].startswith("«Registrul de evidență fiscală»: «Înscrie în registru» are aspect de principal"), out
    # Balanța: PDF-ul (buton-primar, «Descarcă PDF») e principalul ferestrei, nu constatare
    assert '<button class="buton-primar" id="b-pdf">Descarcă PDF</button>' in _ns()["_decodeaza_js"](_citeste(FIRME))
