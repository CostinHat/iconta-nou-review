# -*- coding: utf-8 -*-
"""core/test_calibrare_inversor_U757.py — AC692 (CONFORMITATE R100): un instrument care își DECLARĂ direcția de eroare în antet are în
calibrare un caz MARCAT ca inversor de direcție — un caz care ar cădea dacă direcția declarată e inversă.

Marcajul: eticheta cazului de calibrare începe cu „INVERSOR”. Direcția declarată se citește din docstringul de antet al modulului
(«plafon inferior», «plafon superior», «supra-numărat», «subestimează»). Garda nu rescrie instrumentele (decizia din R100: «Deschide gardă,
nu o construi acum»): instrumentul care declară o direcție fără caz inversor e numit; cele cunoscute azi fără caz sunt restul inventariat
(`FARA_INVERSOR_E`), cu clichet — un instrument nou cu direcție declarată și fără caz inversor face garda roșie.

LIMITELE IDENTIFICĂRII DIN ANTETE: numai cele patru formulări, numai în docstringul modulului (nu în funcții, nu în comentarii); un antet
care declară direcția altfel («sub-numără», «cifra e minimă») nu e văzut; un caz inversor marcat altfel decât prin etichetă nu e văzut.
Numitorul pe E (17.12.2026): 18 instrumente cu direcție declarată în scripts/*.py și core/scan*.py; cu caz inversor după U757: 1 (R97).
"""
import ast
import io
import os
import re

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRECTIE = re.compile(r"plafon inferior|plafon superior|supra-num[aă]r|subestime", re.I)
INVERSOR = re.compile(r"[\"']INVERSOR\b")

# Instrumentele cu direcție declarată și fără caz inversor, măsurate pe E: restul R100, de completat (nu se rescriu în U757).
FARA_INVERSOR_E = {
    "core/scan_js_texte.py",
    "core/scan_pereche_act_articol.py",
    "core/scan_refuz_tacut.py",
    "scripts/masoara_p3.py",
    "scripts/p7_criterii.py",
    "scripts/scan_1c_verificabil.py",
    "scripts/scan_cale_cerere.py",
    "scripts/scan_ds_verificator.py",
    "scripts/scan_ghid_suprapuneri.py",
    "scripts/scan_lista3.py",
    "scripts/scan_p7_straturi.py",
    "scripts/scan_ramas.py",
    "scripts/scan_rute_clasificate.py",
    "scripts/scan_sonde_stare.py",
    "scripts/scan_tranzactii.py",
    "scripts/sonda_facturi_necontate.py",
    "scripts/sonda_note_fara_factura_id.py",
}


def _instrumente():
    for d, filtru in (("scripts", lambda f: f.endswith(".py")), ("core", lambda f: f.startswith("scan") and f.endswith(".py"))):
        for f in sorted(os.listdir(os.path.join(RAD, d))):
            if filtru(f):
                yield "%s/%s" % (d, f), io.open(os.path.join(RAD, d, f), encoding="utf-8").read()


def declara_directie(src):
    try:
        doc = ast.get_docstring(ast.parse(src)) or ""
    except SyntaxError:
        return False
    return bool(DIRECTIE.search(doc))


def fara_caz_inversor(surse):
    """[instrument] — declară o direcție în antet și n-are niciun caz de calibrare marcat INVERSOR."""
    return sorted(f for f, s in surse if declara_directie(s) and not INVERSOR.search(s))


def test_numitorul_instrumentelor_cu_directie_declarata():
    cu = sorted(f for f, s in _instrumente() if declara_directie(s))
    assert len(cu) == 18 and "scripts/scan_r97_livrat_tacut.py" in cu, cu


def test_instrumentul_R97_are_cazul_inversor_iar_restul_e_numit():
    lipsa = fara_caz_inversor(list(_instrumente()))
    assert "scripts/scan_r97_livrat_tacut.py" not in lipsa
    assert set(lipsa) <= FARA_INVERSOR_E, "instrument nou cu direcție declarată și fără caz INVERSOR: %s" % sorted(set(lipsa) - FARA_INVERSOR_E)


def test_cele_sapte_calibrari_R97_sunt_urmarite_si_doua_sunt_inversoare():
    import scan_r97_livrat_tacut as s
    probe = s.calibrare_sintetica()
    assert len(probe) == 7 and all(ok for _e, ok in probe), probe
    assert [e for e, _ok in probe if e.startswith("INVERSOR")] == [
        "INVERSOR NEGATIV  copil de container parcurs generic -> scos din clasa",
        "INVERSOR NEGATIV  copil de container -> nu se numara tacut"]


def test_cazul_inversor_schimba_rezultatul_in_directia_opusa(monkeypatch):
    """Instrumentul cu direcția inversă (nu mai recunoaște parcurgerea generică a unui container, deci SUPRA-numără clasa): cad exact
    cele două cazuri inversoare; celelalte cinci, care stau pe aceeași presupunere, trec mai departe."""
    import scan_r97_livrat_tacut as s
    monkeypatch.setattr(s, "randat_generic", lambda *a, **k: False)
    probe = dict(s.calibrare_sintetica())
    cazute = sorted(e for e, ok in probe.items() if not ok)
    assert cazute == sorted(e for e in probe if e.startswith("INVERSOR")), cazute


def test_garda_cade_si_numeste_instrumentul_fara_cazurile_inversoare():
    """Mutația din condiția R100: se scot cele două cazuri inversoare din R97 și rămân cinci — toate verzi pentru tipar —, iar garda cade
    și numește instrumentul."""
    surse = dict(_instrumente())
    src = surse["scripts/scan_r97_livrat_tacut.py"]
    fara = "\n".join(l for l in src.splitlines() if '"INVERSOR' not in l and "container.copil_nenumit\" not in" not in l
                     and "\"container.copil_nenumit\" in container)," not in l)
    assert not INVERSOR.search(fara)
    surse["scripts/scan_r97_livrat_tacut.py"] = fara
    assert "scripts/scan_r97_livrat_tacut.py" in fara_caz_inversor(list(surse.items()))
