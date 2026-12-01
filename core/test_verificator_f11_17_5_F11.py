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


# ───────────────────────── [17.5-F12, AC238.b] cele 19 trasee ale anexei arhitectului ─────────────────────────
#: (cheia traseului, fișierul care desenează titlul, titlul din hartă, textul titlului din sursă (decodat), ID-ul anexei)
TRASEE_F12 = [
    ("C1", "static/js/ecrane/cabinet.js", "Firme", "Firme", "F269"),
    ("C2", "static/js/ecrane/setari.js", "Setări cont", "Setări cont", "F270"),
    ("C3", "static/js/ecrane/recomanda.js", "Recomandă", "Recomandă", "F271"),
    ("C4", "static/js/ecrane/supervizor.js", "Supervizor", "Supervizor", "F272"),
    ("C5", "static/js/ecrane/cabinet.js", "Activitate", "Activitate", "F273"),
    ("C6", "static/js/ecrane/cabinet.js", "Consolidare", "Consolidare portofoliu", "F274"),
    ("C7", "static/js/ecrane/cabinet.js", "Hotărâri AGA", "Hotărâri AGA", "F275"),
    ("C8", "static/js/ecrane/cabinet.js", "Consultanță fiscală", "Consultanță fiscală", "F276"),
    ("F1", "static/js/ecrane/consultanta_ecran.js", "Consultanță fiscală", "Consultanță fiscală", "F276"),
    ("F2", FIRME, "Solicitări client", "Solicitări client", "F277"),
    ("F3", "static/js/ecrane/operatiuni_ecran.js", "Operațiuni speciale", "Opera\\u021biuni speciale", "F278"),
    ("F4", FIRME, "Balanță de verificare", "Balan\\u021b\\u0103 de verificare", "F279"),
    ("F5", FIRME, "Plan de conturi", "Plan de conturi", "F280"),
    ("F6", FIRME, "Registrul de evidență fiscală", "Registrul de eviden\\u021b\\u0103 fiscal\\u0103", "F281"),
    ("F7", FIRME, "Registrul-inventar", "Registrul-inventar", "F282"),
    ("F8", FIRME, "Registre art. 321", "Registre art. 321", "F283"),
    ("F9", FIRME, "Închidere lună", "Închidere lună", "F284"),
    ("F10", FIRME, "Acces client", "Acces client", "F285"),
    ("F11", "static/js/ecrane/date_firma.js", "Date firmă", "Date firm\\u0103", "F286"),
]


def test_harta_are_cele_19_trasee_ale_anexei_si_cele_cinci_controale_f11():
    """Cele 19 corespondențe explicite (inclusiv cele două «Consultanță fiscală», chei distincte, același ID F276) și cele cinci controale F11."""
    harta = _ns()["AJUTOR_TITLURI_F11"]
    for _c, fis, titlu, _src, fid in TRASEE_F12:
        assert harta.get((fis, titlu)) == (fid,), (fis, titlu, harta.get((fis, titlu)))
    assert harta[(CONTROL, "Control fiscal")] == harta[(CONTROL, "Detaliu firmă")] == ("F022",)
    assert harta[("static/js/ecrane/termene.js", "Detaliu termen")] == ("F081", "F093")
    assert harta[(FIRME, "Verificări")] == ("F101",) and harta[(FIRME, "Cartea mare")] == ("F061",)
    assert len(harta) == 24 and _ns()["FARA_AJUTOR_F11"] == {}
    cat = {r["ID"]: r for r in csv.DictReader(io.StringIO(_citeste("FUNCTIONALITATI.csv")))}
    assert all((cat.get(fid) or {}).get("ajutor", "").strip() for *_x, fid in TRASEE_F12)


def _cu_semn(src, fid):
    return '<h2 class="pf-titlu">%s ${semnAjutor("%s")}</h2>' % (src, fid)


import pytest  # noqa: E402


@pytest.mark.parametrize("cheie, fis, titlu, src, fid", TRASEE_F12, ids=[t[0] for t in TRASEE_F12])
def test_semnul_lipsa_gresit_si_dublu_pe_fiecare_traseu_pica(cheie, fis, titlu, src, fid):
    surse = _surse()
    n = surse[fis].count(_cu_semn(src, fid))
    assert n >= 1, "ANTI-VACUU: titlul %s lipsește din %s" % (cheie, fis)
    lipsa = dict(surse, **{fis: surse[fis].replace(_cu_semn(src, fid), '<h2 class="pf-titlu">%s</h2>' % src)})
    out = _ruleaza(lipsa)
    assert _id(out) == ["F11-AJUTOR"] and len(out) == n and all(x[0] == fis and "«%s»: se cere exact un semn «?» cu %s" % (titlu, fid) in x[3] for x in out), out
    alt = "F022" if fid != "F022" else "F101"
    gresit = dict(surse, **{fis: surse[fis].replace(_cu_semn(src, fid), _cu_semn(src, alt))})
    out = _ruleaza(gresit)
    assert len(out) == n and all("găsit [('%s',)]" % alt in x[3] for x in out), out
    dublu = dict(surse, **{fis: surse[fis].replace(_cu_semn(src, fid), '<h2 class="pf-titlu">%s ${semnAjutor("%s")} ${semnAjutor("%s")}</h2>' % (src, fid, fid))})
    out = _ruleaza(dublu)
    assert len(out) == n and all("găsit [('%s',), ('%s',)]" % (fid, fid) in x[3] for x in out), out


def test_cele_doua_consultante_fiscale_sunt_judecate_separat():
    """C8 (lista cabinetului) și F1 (fereastra firmei) au același ID, dar dovezi distincte: semnul scos dintr-una nu e acoperit de cealaltă."""
    s = _surse()
    for fis in ("static/js/ecrane/cabinet.js", "static/js/ecrane/consultanta_ecran.js"):
        rau = dict(s, **{fis: s[fis].replace(_cu_semn("Consultanță fiscală", "F276"), '<h2 class="pf-titlu">Consultanță fiscală</h2>')})
        out = _ruleaza(rau)
        assert out and {x[0] for x in out} == {fis}, out
