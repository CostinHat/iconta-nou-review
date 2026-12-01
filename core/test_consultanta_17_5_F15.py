"""Contractele de prezentare M2 și Consultanță cabinet. Reguli de calcul păstrate."""
import datetime
from decimal import Decimal
from pathlib import Path

from core import consultanta_fiscala as cf

DATA = datetime.date(2026, 11, 3)


def test_502_2_1_ipoteza_de_baza_si_simularea_documentata(monkeypatch):
    salariati = [{"id": 1, "nume": "Probă", "prenume": "Ana", "brut": Decimal("8000")}]
    monkeypatch.setattr(cf, "_salariati_activi", lambda cur, schema, la: salariati)
    masura = cf.m2(None, "s", {}, DATA)
    ipoteze = " ".join(masura["ipoteze"])
    campuri = {"salariati": [{"cheie": "1", "nume": "Probă Ana", "brut": "8000"}]}
    dosar = {"sector": "privat", "salariati": {"1": {"drept": "eligibil", "vac": "400", "anterior": "0", "zile": 12}}}
    rezultat = cf.simulare_m2(dosar, campuri, DATA)
    assert rezultat["stare"] == cf.SE_APLICA and len(rezultat["salariati"]) == 1
    assert rezultat["sens"] == cf.SENS_NET_SALARIATI
    assert "dosarul M2" in ipoteze and "plafonul lor nu e în registrul datat" not in ipoteze
    assert cf.simulare_m2({"sector": "public"}, campuri, DATA)["stare"] == cf.NU_SE_APLICA


def test_ac294_text_si_componente():
    # Calculul se confruntă cu patru valori distincte, inclusiv suma simulării care nu intră în agregat.
    masuri = [
        {"stare": cf.SE_APLICA, "sens": cf.SENS_ECONOMIE_FIRMA, "suma": "123.45"},
        {"stare": cf.SE_APLICA, "sens": cf.SENS_NET_SALARIATI, "suma": "21"},
        {"stare": cf.LIPSESC, "sens": cf.SENS_ESTIMARE_M5, "suma": "54"},
        {"stare": cf.LIPSESC, "sens": cf.SENS_ECONOMIE_FIRMA, "suma": "76",
         "simulare": {"stare": cf.SE_APLICA, "sens": cf.SENS_ECONOMIE_FIRMA, "suma": "99"}},
    ]
    assert cf.economie_compatibila({"masuri": masuri}) == Decimal("123.45")
    sursa = (Path(cf.__file__).resolve().parents[1] / "static/js/ecrane/cabinet.js").read_text()
    assert "Estimările condiționate și avantajul net al salariaților se văd separat." in sursa
