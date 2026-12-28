# -*- coding: utf-8 -*-
"""D392 (392A / 392B), 17.5-Z25, AC1043: calculul, refuzurile și verdictul validatorului oficial. Citirea din baza de date: `date` e un dublu al lui `pull`."""
from decimal import Decimal as D

import pytest

from core import d392, duk
from core.common import Perioada

MANUAL = {"cif": "14399840", "cod_CAEN": "4711", "nume1": "Magazin & Fiii SRL", "adresa1": "Str. A nr. 1, Cluj", "nume_declarant": "Pop",
          "prenume_declarant": "Ion", "functia_declarant": "Administrator"}


def _date(inregistrat, **sume):
    s = {k: D(0) for k in d392.ETICHETE}
    s.update({k: D(str(v)) for k, v in sume.items()})
    return {"prof": {}, "inregistrat": inregistrat, "sume": s, "documente": {"facturi": 1, "straine": 0, "rapoarte_z": 0, "chitante": 0}}


def _genereaza(monkeypatch, date, **manual):
    monkeypatch.setattr(d392, "pull", lambda *a: date)
    return d392.genereaza(None, "tenant_x", Perioada(2026, luna=12), dict(MANUAL, **manual))


@pytest.mark.parametrize("inregistrat,tip", [(True, "A"), (False, "B")])
def test_varianta_dupa_inregistrare_si_verdictul_anaf(monkeypatch, inregistrat, tip):
    xml, r = _genereaza(monkeypatch, _date(inregistrat, cifra_afaceri="15000.50", val1_L="10000.50", tva1_L="2100.11", val2_L=5000, tva2_L=1050,
                                           val1_A=3000, tva1_A=630, val2_A=200))
    assert r.tip == tip and r.sume["val1_L"] == 10001 and r.total_plata_a == 15001        # rotunjire aritmetică: 0,50 urcă
    assert ("val1_A" in r.sume) == (tip == "B") and ("tva1_L" in r.sume) == (tip == "A")
    assert r.sinteza[0].startswith("Formularul 392" + tip) and any("15.001,00 lei" in x for x in r.sinteza), r.sinteza
    v = duk.valideaza(xml, "d392", an=2026, luna=12, timeout=120)
    if v.get("stare") == "gri":
        pytest.skip("validator D392 indisponibil: %s" % v.get("temei"))
    assert v.get("stare") == "valid", v


def test_suma_scrisa_de_contabil_se_foloseste_si_diferenta_se_spune(monkeypatch):
    _x, r = _genereaza(monkeypatch, _date(True, cifra_afaceri=100, val1_L=100), val1_L="1 250,5", cifra_afaceri="")
    assert r.sume["val1_L"] == 1251 and r.sume["cifra_afaceri"] == 100
    assert any("ai scris 1.251,00" in a and "100" in a for a in r.avertismente), r.avertismente
    with pytest.raises(ValueError, match="nu e un număr"):
        _genereaza(monkeypatch, _date(True, val1_L=100), val1_L="abc")


def test_refuzurile_spun_motivul(monkeypatch):
    for date, manual, text in ((_date(True, cifra_afaceri=300000, val1_L=300000), {}, "numai sub"), (_date(False), {}, "nu are livrări sau achiziții"),
                               (_date(True, cifra_afaceri=-5, val1_L=-5), {}, "negativ"), (_date(True, val1_L=5), {"cod_CAEN": ""}, "codul CAEN")):
        with pytest.raises(ValueError, match=text):
            _genereaza(monkeypatch, date, **manual)
    _genereaza(monkeypatch, _date(True, cifra_afaceri=299999, val1_L=299999))
