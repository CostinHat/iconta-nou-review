# -*- coding: utf-8 -*-
"""core/test_docstring_implicit_U757.py — AC676 (CONFORMITATE R16): o afirmație din docstring despre valoarea IMPLICITĂ a unui parametru
se compară, repetabil, cu semnătura funcției.

Martorul: `core/observare.py::trimite_email_html` scria «expeditor_nume: … (implicit 'iConta')», iar semnătura dă «iConta.eu»; reparat
în U757. Garda distinge afirmația de implicit (rândul parametrului, cuvântul «implicit») de un EXEMPLU de valoare (expeditor_nume='<Firma>
prin iConta.eu', în descrierea lui reply_to): exemplul nu e o afirmație de implicit. Un exemplu despre ALT modul își numește fișierul și
simbolul, iar valoarea lui se confruntă cu apelul din acel loc.

LIMITELE PROXY-ULUI, scrise: vede numai forma «<parametru>: … implicit <valoare>» pe rândul parametrului, în docstringurile funcțiilor din
core/ (fără teste); o afirmație formulată altfel («are valoarea X dacă lipsește») sau scrisă în comentariu, nu în docstring, nu se vede.
Măsurat pe E (17.12.2026): o singură afirmație de această formă în core/, chiar martorul — deci garda e clichet pe ce se scrie de acum.
"""
import ast
import io
import os
import re

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_AFIRMATIE = re.compile(r"^\s*(\w+)\s*[:=-].{0,200}?\bimplicit\b\s*[:=]?\s*(?:\(\s*)?(['\"`«„]?)([^'\"`»”),;\n]+)\2", re.M | re.I)


def afirmatii_implicit(src):
    """[(funcție, parametru, valoarea din docstring, valoarea din semnătură)] pentru fiecare afirmație de implicit găsită."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        a = n.args
        impl = dict(zip([p.arg for p in a.args][len(a.args) - len(a.defaults):], a.defaults))
        impl.update({p.arg: d for p, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None})
        for m in _AFIRMATIE.finditer(ast.get_docstring(n) or ""):
            p = m.group(1)
            if p in impl:
                try:
                    real = ast.literal_eval(impl[p])
                except ValueError:
                    real = ast.unparse(impl[p])
                out.append((n.name, p, m.group(3).strip(), str(real)))
    return out


def nepotriviri(src):
    return [x for x in afirmatii_implicit(src) if x[2] != x[3]]


def _core():
    for f in sorted(os.listdir(os.path.join(RAD, "core"))):
        if f.endswith(".py") and not f.startswith("test_"):
            yield f, io.open(os.path.join(RAD, "core", f), encoding="utf-8").read()


def test_afirmatiile_de_implicit_din_core_spun_ce_spune_semnatura():
    toate = [(f,) + x for f, s in _core() for x in afirmatii_implicit(s)]
    assert ("observare.py", "trimite_email_html", "expeditor_nume", "iConta.eu", "iConta.eu") in toate, toate   # anti-vacuu: martorul
    assert [x for x in toate if x[3] != x[4]] == []


def test_martorul_trimite_email_html_si_exemplul_intermodular():
    from core import observare
    import inspect
    sig = inspect.signature(observare.trimite_email_html)
    doc = observare.trimite_email_html.__doc__
    assert sig.parameters["expeditor_nume"].default == "iConta.eu"
    assert "(implicit 'iConta.eu')" in doc
    # exemplul despre alt modul numește fișierul și simbolul, iar valoarea lui e cea din apelul de acolo
    assert "core/notificari_scadenta.py::emite_pentru_firma" in doc and "expeditor_nume='<Firma> prin iConta.eu'" in doc
    apel = io.open(os.path.join(RAD, "core", "notificari_scadenta.py"), encoding="utf-8").read()
    assert 'expeditor_nume="%s prin iConta.eu" % firma_nume' in apel


_SURSA = '''
def f(catre, expeditor_nume="{impl}", reply_to=None):
    """Trimite.

    reply_to: adresa de răspuns; exemplu: expeditor_nume='<Firma> prin iConta.eu' la notificări.
    expeditor_nume: numele afisat al expeditorului (implicit '{text}').
    """
'''


def test_numai_implicitul_schimbat_e_respins():
    assert nepotriviri(_SURSA.format(impl="iConta.eu", text="iConta.eu")) == []
    assert nepotriviri(_SURSA.format(impl="iConta", text="iConta.eu")) == [("f", "expeditor_nume", "iConta.eu", "iConta")]


def test_numai_textul_schimbat_e_respins():
    assert nepotriviri(_SURSA.format(impl="iConta.eu", text="iConta")) == [("f", "expeditor_nume", "iConta", "iConta.eu")]


def test_textul_fara_afirmatie_de_implicit_nu_da_fals_pozitiv():
    src = _SURSA.format(impl="iConta.eu", text="x").replace(" (implicit 'x')", "")
    assert afirmatii_implicit(src) == [] and nepotriviri(src) == []
