"""[C479] Contul de venit al Z-ului urmează ce s-a vândut; aceeași firmă poate vinde și mărfuri, și servicii."""
from decimal import Decimal as D

import pytest

from core import erori as erori_uc, z_natura


def _nota(pe_cote, natura="", defalcare=None, implicit="704", incasari=None):
    portii = z_natura.repartizeaza(pe_cote, natura, defalcare or [], implicit)
    incasari = incasari or [("5311", sum(D(str(v)) for _, v, _t in pe_cote))]
    return portii, z_natura.incasari_pe_conturi(portii, incasari)


@pytest.mark.parametrize("natura,cont", [("marfuri", "707"), ("servicii", "704"), ("produse", "701"), ("", "704")])
def test_C479_acelasi_implicit_conturi_dupa_vanzare(natura, cont):
    portii, linii = _nota([(21, "726", D("126"))], natura)
    assert portii == [(cont, D("726.00"), D("126"))]
    assert linii == [("5311", cont, D("726.00"))]


def test_C479_mixt_productie_si_servicii_pe_doua_incasari():
    defalcare = [{"natura": "produse", "cota": 11, "suma": 8880}, {"natura": "servicii", "cota": 21, "suma": 121}]
    portii, linii = _nota([(11, "8880", D("880")), (21, "121", D("21"))], "mixt", defalcare,
                          incasari=[("5311", D("5000")), ("5125", D("4001"))])
    assert portii == [("704", D("121.00"), D("21.00")), ("701", D("8880.00"), D("880"))]
    assert sum(s for _, c, s in linii if c == "704") == D("121")
    assert sum(s for _, c, s in linii if c == "701") == D("8880")
    assert sum(s for d, _, s in linii if d == "5311") == D("5000")


def test_C479_mixt_tva_pe_cota_se_inchide_la_ban():
    defalcare = [{"natura": n, "cota": 21, "suma": "0.10"} for n in ("marfuri", "servicii", "produse")]
    portii, _ = _nota([(21, "0.30", D("0.05"))], "mixt", defalcare)
    assert sum(t for _, _v, t in portii) == D("0.05")


@pytest.mark.parametrize("natura,defalcare,motiv", [
    pytest.param("altceva", [], "Alege ce s-a vândut", id="altceva-defalcare0"),
    pytest.param("mixt", [], "La cota 21% defalcarea", id="mixt-defalcare1"),
    pytest.param("mixt", [{"natura": "marfuri", "cota": 21, "suma": 100}],
                 "La cota 21% defalcarea", id="mixt-defalcare2"),
    pytest.param("mixt", [{"natura": "marfuri", "cota": 21, "suma": 121},
                          {"natura": "marfuri", "cota": 9, "suma": 1}],
                 "Defalcarea are sume pe o cotă", id="mixt-defalcare3"),
    pytest.param("marfuri", [{"natura": "marfuri", "cota": 21, "suma": 121}],
                 "Defalcarea se trimite numai", id="marfuri-defalcare4"),
])
def test_C479_refuzuri(natura, defalcare, motiv):
    with pytest.raises(erori_uc.CerereGresita) as refuz:
        z_natura.repartizeaza([(21, "121", D("21"))], natura, defalcare, "704")
    assert str(refuz.value).startswith(motiv)


def test_C479_defalcarea_se_citeste_la_cotele_din_ziua_raportului():
    linii = z_natura.la_cotele_zilei([{"natura": "marfuri", "cota": 11, "suma": 109}, {"natura": "servicii", "cota": 21, "suma": 119}], D("9"), D("19"))
    portii, _ = _nota([(D("9"), "109", D("9")), (D("19"), "119", D("19"))], "mixt", linii)
    assert portii == [("707", D("109.00"), D("9")), ("704", D("119.00"), D("19"))]


def test_C479_vanzarile_fara_tva_din_fisierul_casei_se_defalca():
    pe_cote = z_natura.cu_scutite([("21", D("121"), D("21"))], D("171"))
    defalcare = [{"natura": "marfuri", "cota": 21, "suma": 121}, {"natura": "servicii", "cota": 0, "suma": 50}]
    portii, linii = _nota(pe_cote, "mixt", defalcare, incasari=[("5311", D("171"))])
    assert portii == [("707", D("121.00"), D("21")), ("704", D("50.00"), D("0"))]
    assert linii == [("5311", "707", D("121.00")), ("5311", "704", D("50.00"))]
    with pytest.raises(erori_uc.CerereGresita):
        z_natura.cu_scutite([("21", D("121"), D("21"))], D("100"))


def test_C479_cota_lipsa_din_fisier():
    assert _nota([(None, "50", D("0"))], "marfuri")[0] == [("707", D("50.00"), D("0"))]
    with pytest.raises(erori_uc.CerereGresita):
        z_natura.repartizeaza([(None, "50", D("0"))], "mixt", [{"natura": "marfuri", "cota": 0, "suma": 50}], "704")


def test_C479_rotunjirea_nu_face_tva_negativa_pe_ultima_portie():
    felii = [{"natura": "marfuri", "cota": 21, "suma": "0.03"} for _ in range(5)]
    felii.append({"natura": "servicii", "cota": 21, "suma": "0.01"})
    portii, _ = _nota([(21, "0.16", D("0.03"))], "mixt", felii)
    assert sum(t for _, _, t in portii) == D("0.03")
    assert all(0 <= t <= brut for _, brut, t in portii)


def test_C479_excedentul_nu_ajunge_pe_ultimul_cont():
    with pytest.raises(erori_uc.CerereGresita) as refuz:
        z_natura.incasari_pe_conturi([], [("5311", D("1"))])
    assert str(refuz.value) == "Încasările diferă de vânzările repartizate pe conturi."


def test_C479_analiticul_configurat_ramane_pe_productia_proprie():
    portii, _ = _nota([(11, "111", D("11"))], "mixt",
                      [{"natura": "produse", "cota": 11, "suma": 111}], implicit="701.01")
    assert portii == [("701.01", D("111"), D("11"))]
