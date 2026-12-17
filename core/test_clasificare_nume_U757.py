# -*- coding: utf-8 -*-
"""core/test_clasificare_nume_U757.py — AC678 (CONFORMITATE R23): nume declarate și necitite, primele două module din nouă (D205, D300).

Candidații nu se scriu de mână: `candidati(modul)` îi derivă prin AST — nume declarate la nivel de modul și câmpuri de `dataclass` pe
care nimic din modul nu le citește (citire = `Name` / `Attribute` în context Load; un argument cu nume la construcție nu e citire).
Fiecare candidat are o dispoziție scrisă (`convenție` = rămâne, citit în altă parte sau prin altă cale, cu locul; `urmă de intenție` =
început și oprit, cu ce rămâne de făcut ca rest de produs) și o probă mecanică a locului citit sau a căutării făcute.

Proba citirii dinamice (pozitiv / negativ): un nume pe care modulul nu-l citește local, dar pe care alt modul îl citește prin
`getattr(obj, "nume")` sau prin `dataclasses.fields`, NU se clasează mort; un nume necitit nicăieri rămâne fără citire.
"""
import ast
import io
import os
import re
import textwrap

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _citeste(rel):
    return io.open(os.path.join(RAD, rel), encoding="utf-8").read()


def _e_dataclass(cls):
    return any((isinstance(d, ast.Name) and d.id == "dataclass") or (isinstance(d, ast.Call) and getattr(d.func, "id", "") == "dataclass")
               for d in cls.decorator_list)


def candidati_din_sursa(src):
    """{nume} — `NUME` declarat la nivel de modul sau `Clasa.camp` de dataclass, fără nicio citire în aceeași sursă."""
    arbore = ast.parse(src)
    declarate = set()
    for n in arbore.body:
        if isinstance(n, ast.Assign):
            declarate |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            declarate.add(n.target.id)
        elif isinstance(n, ast.ClassDef) and _e_dataclass(n):
            declarate |= {"%s.%s" % (n.name, x.target.id) for x in n.body
                          if isinstance(x, ast.AnnAssign) and isinstance(x.target, ast.Name)}
    nume_citite = {x.id for x in ast.walk(arbore) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)}
    atribute_citite = {x.attr for x in ast.walk(arbore) if isinstance(x, ast.Attribute) and isinstance(x.ctx, ast.Load)}
    out = set()
    for d in declarate:
        if "." in d:
            if d.split(".", 1)[1] not in atribute_citite:
                out.add(d)
        elif d not in nume_citite and not (d.startswith("__") and d.endswith("__")):
            out.add(d)
    return out


def candidati(rel):
    return candidati_din_sursa(_citeste(rel))


def citiri_dinamice(nume, surse):
    """[(fișier, cum)] — citiri ale lui `nume` din alte surse: `getattr(x, "nume")`, cheia lui într-un dicționar de etichete al unui
    cititor care parcurge `dataclasses.fields`, sau atributul `.nume` / `modul.nume` în alt modul. `surse` = {fișier: text}."""
    simplu = nume.split(".")[-1]
    out = []
    for f, s in sorted(surse.items()):
        if re.search(r"getattr\([^,()]+,\s*[\"']%s[\"']" % re.escape(simplu), s):
            out.append((f, "getattr"))
        if "dataclasses.fields(" in s and re.search(r"[\"']%s[\"']\s*:" % re.escape(simplu), s):
            out.append((f, "dataclasses.fields + eticheta"))
        if re.search(r"\.%s\b(?!\s*=[^=])" % re.escape(simplu), s):
            out.append((f, "atribut"))
    return out


# Dispozițiile, una pe candidat: (dispoziție, fișierul în care e citit / căutat, proba regex a citirii — None la urmă —, motivul).
_SER = ("core/coada_api.py", r"dataclasses\.asdict\(res\)")   # serializarea rezultatului în public.declaratii_depuse.randuri
CLASIFICARE = {
    "core/d205.py": {
        "Beneficiar.categ": ("convenție", "core/declaratii_componente.py", r'"categ"\s*:\s*"categorie de venit"',
                             "citit prin serializare: tabelul de componente parcurge dataclasses.fields(Beneficiar) și îl arată ca «categorie de "
                             "venit»; NU intră în XML (validatorul respinge atributul, d205.py:297)"),
        "Beneficiar.castig1": ("convenție + urmă de intenție", "core/declaratii_componente.py", r'"castig1"\s*:',
                               "citit prin serializare (coloană monetară a Beneficiarilor); urma: Tcastig = Σ castig1 numai la tip_venit1=25 "
                               "(d205.py:23, :253), ramură negenerată — modulul emite numai dividende (08); rest de produs: secțiunea "
                               "câștigurilor (tip_venit 25), predat separat"),
        "Beneficiar.pierdere1": ("convenție + urmă de intenție", "core/declaratii_componente.py", r'"pierdere1"\s*:',
                                 "citit prin serializare (coloană monetară); urma: Tpierd = Σ pierdere1 la tip_venit1=25, ramură negenerată "
                                 "(Tpierd = 0); rest de produs, ca la castig1"),
        "DENUMIRE_OFICIALA": ("convenție", "core/portal_api.py", r'getattr\(importlib\.import_module\("core\." \+ t\), "DENUMIRE_OFICIALA"',
                              "citit dinamic prin getattr(importlib.import_module('core.' + tip), 'DENUMIRE_OFICIALA') — denumirea "
                              "formularului în portal (convenția tuturor modulelor de declarație)"),
        "RezultatD205.avertismente": ("convenție", "core/uc_coada.py", r'getattr\(res, "avertismente", None\)',
                                      "citit prin getattr la intrarea în coadă (uc_coada.py:335) și la generare (uc_declaratii.py:444)"),
        "RezultatD205.rectificativa": ("convenție", "core/uc_declaratii.py", r'getattr\(res, "rectificativa", None\)',
                                       "scris de core/rectificativa.py:434, citit prin getattr la generare (uc_declaratii.py:447)"),
        "RezultatD205.depunere_anterioara_nr": ("convenție", "core/rectificativa.py", r'"depunere_anterioara_nr" in rand',
                                                "scris de rectificativa.py:435, citit din rândurile serializate (randuri_din_res -> "
                                                "declaratii_depuse.randuri) în rectificativa.py:214"),
    },
    "core/d300.py": {
        "DENUMIRE_OFICIALA": ("convenție", "core/portal_api.py", r'getattr\(importlib\.import_module\("core\." \+ t\), "DENUMIRE_OFICIALA"',
                              "citit dinamic prin getattr în portal_api.py:47 (denumirea formularului D300 în portal), ca la D205"),
        "RANDURI_ADITIVE": ("convenție", "core/d300_manual_api.py", r"from core\.d300 import [^\n]*RANDURI_ADITIVE",
                            "importat și citit de d300_manual_api.py:33, :120, :190 (rândurile completate manual peste cele derivate)"),
        "Rezultat.ajustari_taxa": ("convenție", "core/d300_reconciliere.py", r'getattr\(res, "ajustari_taxa", None\)',
                                   "citit prin getattr de calea a doua (d300_reconciliere.py:292)"),
        "Rezultat.excluse_strain": ("convenție", "core/control_incrucisat.py", r'getattr\(res, "excluse_strain", None\)',
                                    "citit prin getattr de controlul încrucișat (control_incrucisat.py:253, :1039)"),
        "Rezultat.note_ajustare": ("convenție", _SER[0], _SER[1],
                                   "citit prin serializare: dataclasses.asdict(res) persistă rezultatul în declaratii_depuse.randuri; niciun "
                                   "cititor pe nume în cod (căutat în core/, scripts/, main.py, static/)"),
        "Rezultat.nula_asumata": ("convenție", _SER[0], _SER[1],
                                  "citit prin serializare (asdict -> declaratii_depuse.randuri); niciun cititor pe nume în cod"),
        "Rezultat.tva_de_plata": ("convenție", _SER[0], _SER[1],
                                  "rezultatul decontului, persistat prin serializare (asdict) și citit de testele D300 (ex. "
                                  "test_d300_taxare_inversa_beneficiar.py::test_beneficiar_net_zero)"),
        "Rezultat.tva_de_recuperat": ("convenție", _SER[0], _SER[1],
                                      "ca tva_de_plata: persistat prin serializare (asdict), citit de testele D300"),
        "REGULI": ("urmă de intenție", "core/facturi.py", None,
                   "marcajul versiunii regulilor („2026.1”) e citit numai de facturi.py:162 pentru ieșirea lui; în d300 nicio ieșire nu-l "
                   "poartă (căutat: getattr, .REGULI, «REGULI» în core/, scripts/, main.py); rest de produs: emiterea lui în rezultatul "
                   "D300 sau scoaterea — decizie, predată separat"),
        "_LIVRARE_RAND": ("urmă de intenție", "core/d300.py", None,
                          "tabel cotă -> rând de livrare declarat, dar generatorul mapează direct (d300.py setr('R9_1'…), linia 620); citat "
                          "numai în documentația probelor e2e și, deliberat neimportat, în d300_reconciliere.py:53 (calea a doua); rest de "
                          "produs: generatorul să-l folosească sau scoaterea lui"),
        "_ACHIZ_RAND": ("urmă de intenție", "core/d300.py", None,
                        "tabel cotă -> rând de achiziție declarat, generatorul mapează direct (setr('R22_1'…), linia 753); 9 % lipsește din "
                        "tabel, dar e tratat în cod; rest de produs, ca la _LIVRARE_RAND"),
    },
}


def test_candidatii_sunt_cei_derivati_si_toti_clasificati():
    for rel, cl in CLASIFICARE.items():
        assert candidati(rel) == set(cl), (rel, sorted(candidati(rel)), sorted(cl))
    assert (len(CLASIFICARE["core/d205.py"]), len(CLASIFICARE["core/d300.py"])) == (7, 11)


def test_fiecare_dispozitie_e_motivata():
    for rel, cl in CLASIFICARE.items():
        for nume, (disp, loc, _proba, motiv) in cl.items():
            assert disp.split(" + ")[0] in ("convenție", "urmă de intenție"), (nume, disp)
            assert os.path.exists(os.path.join(RAD, loc)), (nume, loc)
            assert len(motiv) > 60, (nume, motiv)


def test_cele_sase_nume_din_R23_sunt_clasificate_individual():
    numite = {"core/d205.py": ("Beneficiar.categ", "Beneficiar.castig1", "Beneficiar.pierdere1"),
              "core/d300.py": ("REGULI", "_LIVRARE_RAND", "_ACHIZ_RAND")}
    for rel, nume in numite.items():
        for n in nume:
            assert n in CLASIFICARE[rel], (rel, n)


def test_locul_citit_e_real():
    """Convențiile: citirea există, prin calea numită (regexul pe fișierul numit). Urmele: căutarea pe depozit nu găsește nicio citire."""
    for rel, cl in CLASIFICARE.items():
        for nume, (disp, loc, proba, _m) in cl.items():
            if proba:
                assert re.search(proba, _citeste(loc)), (rel, nume, loc)
    comp = _citeste("core/declaratii_componente.py")
    assert 'element="Beneficiar"' in comp and "dataclasses.fields(element)" in comp
    assert re.search(r'"reguli":\s*REGULI', _citeste("core/facturi.py"))
    surse = {}
    for d in ("core", "scripts"):
        for f in os.listdir(os.path.join(RAD, d)):
            if f.endswith(".py") and not f.startswith("test_") and f != "d300.py":
                surse["%s/%s" % (d, f)] = _citeste("%s/%s" % (d, f))
    surse["main.py"] = _citeste("main.py")
    for nume in ("_LIVRARE_RAND", "_ACHIZ_RAND", "REGULI"):
        assert not [f for f, s in surse.items() if re.search(r"d300\.%s\b|from core\.d300 import[^\n]*\b%s\b|getattr\([^)]*d300[^)]*%s" % (nume, nume, nume), s)], nume
    for nume in ("_LIVRARE_RAND", "_ACHIZ_RAND"):
        assert [x for x in citiri_dinamice(nume, surse) if x[1] != "atribut"] == [], nume


# ── proba citirii dinamice: pozitiv / negativ ──

_MODUL_A = textwrap.dedent('''
    from dataclasses import dataclass
    PRAG = 5
    MORT = 7

    @dataclass
    class Rand:
        cheie: str
        ascuns: int = 0

    def f():
        return Rand(cheie="x", ascuns=1).cheie
''')
_MODUL_B = textwrap.dedent('''
    import dataclasses
    import a
    ETICHETE = {"ascuns": "valoare ascunsă"}

    def g():
        return getattr(a, "PRAG")

    def h(element):
        return {ETICHETE.get(c.name, c.name): getattr(element, c.name) for c in dataclasses.fields(element)}
''')


def test_citirea_dinamica_nu_e_clasata_moarta():
    cand = candidati_din_sursa(_MODUL_A)
    assert cand == {"PRAG", "MORT", "Rand.ascuns"}          # zero citiri locale pentru toate trei
    surse = {"b.py": _MODUL_B}
    assert ("b.py", "getattr") in citiri_dinamice("PRAG", surse)
    assert ("b.py", "dataclasses.fields + eticheta") in citiri_dinamice("Rand.ascuns", surse)


def test_numele_necitit_nicaieri_ramane_fara_citire():
    assert citiri_dinamice("MORT", {"b.py": _MODUL_B}) == []
