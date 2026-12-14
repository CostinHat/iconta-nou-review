# -*- coding: utf-8 -*-
"""[17.5-U756, AC705 / C341] Cele două forme ale fișierelor de pași: fișierul arhitectului (~/ghid_incoming/pasi_<lot>.txt: titlul pe primul rând, apoi
«aserțiune | pas | ecran | operator | valoare | descriere | sursă») și forma documentară din depozit (docs/dovezi/<lot>/pasi.txt: un ID pe rând, primul =
pasul a)). Parserul arhitectului (scripts/oracol_pasi.py::parseaza, folosit de lansator și de publicator) nu mai sare tăcut un prim rând care e pas:
îl refuză explicit, cu rândul și remediul, iar lansatorul refuză ÎNAINTEA parcurgerii. Forma documentară își păstrează cititorul și martorul."""
import os
import sys
import types

import pytest

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAD, "scripts"))
import oracol_pasi as OP  # noqa: E402

TITLU = "17.5-PROBA — oracol pe copia locală a cabinetului de test"
A1 = "a.1 | cabinet | Cabinet, 603×590 | text_contine | Suport | În partea de sus se vede „Suport”. | Reper de probă."
A2 = "a.2 | factura | Factură primită, 1366×768 | text_contine | Achiziție intracomunitară? | Se vede întrebarea. | Reper de probă."


def test_ac705_o1_fisierul_arhitectului_cu_titlu_si_forma_documentara():
    arh, erori = OP.parseaza("\n".join([TITLU, A1, A2]) + "\n")
    assert erori == []
    assert [a["id"] for a in arh] == ["a.1", "a.2"], "ambii pași, o singură dată"
    doc = OP.citeste_pasi_documentar("a.1\na.2\n")
    assert doc == ["a.1", "a.2"] and doc[0] == "a.1", "forma documentară: primul rând e pasul a)"
    pasi_json = {"asertiuni": [{"id": a["id"], "operator": a["operator"], "valoare": a["valoare"], "cheie": "dom:#x|text"} for a in arh]}
    assert OP.refuzuri("\n".join([TITLU, A1, A2]), pasi_json) == [], "comparația publicatorului trece"


def test_ac705_o2_fara_titlu_refuz_explicit_la_primul_rand():
    arh, erori = OP.parseaza("\n".join([A1, A2]) + "\n")
    assert len(erori) == 1 and erori[0].startswith("rândul 1 este pasul a.1") and "titlul" in erori[0]
    assert [a["id"] for a in arh] == ["a.2"]
    pasi_json = {"asertiuni": [{"id": i, "operator": "text_contine", "valoare": v, "cheie": "dom:#x|text"}
                               for i, v in (("a.1", "Suport"), ("a.2", "Achiziție intracomunitară?"))]}
    ref = OP.refuzuri("\n".join([A1, A2]), pasi_json)
    assert any("rândul 1 este pasul a.1" in r for r in ref), "publicatorul nu mai trece cu a.1 pierdut"


def test_ac705_o2_lansatorul_refuza_inainte_de_parcurgere(tmp_path, monkeypatch, capsys):
    import lanseaza_verificator as LV
    pasi = tmp_path / "pasi_17_5_PROBA.txt"
    pasi.write_text("\n".join([A1, A2]) + "\n", encoding="utf-8")
    pj = tmp_path / "pasi.json"
    pj.write_text('{"asertiuni": []}', encoding="utf-8")
    parcurs = tmp_path / "parcurs_17_5_PROBA.py"
    parcurs.write_text("def ruleaza(pagina, ctx):\n    pass\n", encoding="utf-8")
    pornit = []
    monkeypatch.setattr(LV, "ruleaza_parcurs", lambda *a, **k: pornit.append(a))
    monkeypatch.setattr(LV.LT, "ia", lambda *a, **k: pornit.append("lacat") or 0)
    a = types.SimpleNamespace(parcurs=str(parcurs), pasi_txt=str(pasi), pasi_json=str(pj), scenariu=None, sectiune=None, formate=[], csv=None,
                              verificator="code", lot="17.5-PROBA", parcurgere="inainte", fara_parcurs=False)
    cod, complet, _contor = LV._lanseaza(a, "0" * 40, types.SimpleNamespace())
    out = capsys.readouterr().out
    assert (cod, complet) == (1, False)
    assert "REFUZ" in out and "rândul 1 este pasul a.1" in out
    assert pornit == [], "nici lacătul, nici parcursul nu au pornit"


@pytest.mark.parametrize("prim", ["Format: aserțiune | pas | ecran | operator | valoare | descriere | sursă", TITLU + " | ediția 2"])
def test_ac705_titlul_cu_bara_nu_e_pas(prim):
    arh, erori = OP.parseaza("\n".join([prim, A1, A2]))
    assert erori == [] and [a["id"] for a in arh] == ["a.1", "a.2"]
