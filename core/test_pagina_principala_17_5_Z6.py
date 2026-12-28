# -*- coding: utf-8 -*-
"""[17.5-Z6, AC1054] Blocul static al paginii principale: titlul cu «program de contabilitate», ce este iConta, prețul din registrul facturii
(nu scris de mână) și «Ghiduri contabile» cu /ghid și temele date; pagina servită îl are în locul de pornire al aplicației."""
import os
import re

from core import abonament as A
from core import pagina_principala as PP

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_blocul_are_ce_este_pretul_din_registru_si_ghidurile():
    h = PP.bloc([("tva", "TVA"), ("salarii", "Salarii")])
    assert "program de contabilitate" in h and "<h2>Ghiduri contabile</h2>" in h
    assert re.findall(r'href="(/ghid[^"]*)"', h) == ["/ghid", "/ghid/tema/tva", "/ghid/tema/salarii"]
    for _pana, lei in A.GRILE[-1].trepte:
        assert "%s lei pe firmă" % str(lei).replace(".", ",") in h
    assert "%d de documente" % A.DOCUMENTE_INCLUSE in h and str(A.PRET_DOCUMENT).replace(".", ",") + " lei" in h
    assert PP.bloc([]).count("/ghid/tema/") == 0


def test_pagina_servita_are_titlul_si_blocul_in_locul_aplicatiei():
    with open(os.path.join(RAD, "static", "index.html"), encoding="utf-8") as f:
        sursa = f.read()
    p = PP.pagina(sursa, [("tva", "TVA")])
    titlu = re.search(r"<title>(.*?)</title>", p).group(1)
    assert "program de contabilitate" in titlu
    assert '<div id="app"><main id="despre-iconta">' in p and p.count("<title>") == 1
