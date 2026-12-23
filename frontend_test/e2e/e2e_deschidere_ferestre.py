"""Fiecare fereastră din registru se deschide o singură dată, din căutare, cu titlul și reperul ei, fără să scrie nimic.
Înlocuiește în poartă cele trei parcurgeri care deschideau aceleași ferestre (meniuri, destinații, focus: 668 de teste, 45 de minute)."""
import pytest

from e2e_meniuri_17_5_CAT import (conturi, context_destinatie, ferestre, firma_de_proba, firma_pentru_declaratie,  # noqa: F401
                                  test_fereastra_si_contextul_de_la_destinatie as _deschide)
from conftest import firma_e2e  # noqa: F401


@pytest.mark.parametrize("f,tinta", [(f, f) for f in ferestre()], ids=lambda f: f.get("id") or f.get("cheie") or f.get("tip"))
def test_fereastra_se_deschide(context_destinatie, f, tinta, request):
    _deschide(context_destinatie, f, tinta, request)
    assert f is tinta
