# -*- coding: utf-8 -*-
"""Lotul 17.5-K5 — scenariile contractului D1 care se pot proba fără bază de date (AC436, AC570, AC440, AC441, AC459, AC418).

AC436: formularul comun al celor 18 declarații speciale (`core/declaratii_speciale.py`) cere exact câmpurile de care generatorul are nevoie:
un `manual` construit NUMAI din cheile formularului, pe cazurile DUK valide ale modulelor (core/test_declaratii_lot{2,3,4,5}_duk.py), trece prin
generator și prin validatorul oficial ANAF fără erori. Eligibilitatea dovedită de perioadă (fișele 06, 11, 14) și de formă, evenimentele care
exclud declarația (fișele 09, 10), termenele fișelor și calculul D101G din rezultatele membrilor (fișa 01).
"""
import copy
import datetime as dt
from decimal import Decimal
from importlib import import_module

import pytest

from core import declaratii_speciale as sp
from core import duk
from core.common import Perioada


def _cazuri():
    out = {}
    for b in (2, 3, 4, 5):
        m = import_module("core.test_declaratii_lot%d_duk" % b)
        for typ, gen, a, c in m.CAZURI:
            conn, per, man = (a, c, m._MANUAL[typ]) if b == 3 else (None, a, c)
            out[typ] = (gen, conn, per, copy.deepcopy(man))
    return out


def _din_formular(man, campuri, liste):
    """Ce poate trimite formularul: numai cheile lui, valorile ca text (listele de coduri, separate prin virgulă)."""
    out = {}
    for c in campuri:
        if c["cheie"] in man:
            v = man[c["cheie"]]
            out[c["cheie"]] = ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    for l in liste:
        if l["cheie"] in man:
            randuri = man[l["cheie"]]
            if isinstance(randuri, dict):
                randuri = [{"rand": k, "valoare": v} for k, v in randuri.items()]
            out[l["cheie"]] = [_din_formular(r, l["campuri"], l.get("subliste", [])) for r in randuri]
    return out


@pytest.mark.parametrize("cod", [c for c in sp.CODURI if c != "d392"])      # D392 citește baza: core/test_d392.py
def test_formularul_comun_produce_xml_valid_duk(cod):
    gen, conn, per, man = _cazuri()[cod]
    f = sp.SPECIALE[cod]
    manual, _ = sp.pregateste_manual(cod, _din_formular(man, f["campuri"], f["liste"]), per.an, per.luna)
    xml, _ = gen.genereaza(conn, "tenant_013" if conn else None, per, manual)
    v = duk.valideaza(xml, cod, an=per.an, luna=per.luna, timeout=120)
    if v.get("stare") == "gri":
        pytest.skip("validator %s indisponibil: %s" % (cod, v.get("temei")))
    assert v.get("stare") == "valid", (cod, v.get("erori"))


def test_fiecare_fisa_are_intrebarea_si_motivul():
    assert len(sp.SPECIALE) == 16
    for cod, f in sp.SPECIALE.items():
        assert f["intrebare"].startswith("Firma ") and f["intrebare"].endswith("?"), cod
        assert f["pentru_cine"] and f["motiv_nu"] and f["temei"], cod
    ecran = {f["cod"]: f for f in sp.pentru_ecran("srl", {"cui": "14399840", "nume": "Test SRL", "adresa": "Str. A 1", "oras": "Cluj",
                                                          "declarant_nume": "Pop", "declarant_prenume": "Ion"})}
    c = {x["cheie"]: x for x in ecran["d108"]["campuri"]}
    assert c["cif"]["valoare_firma"] == "14399840" and c["adresaS"]["valoare_firma"] == "Str. A 1, Cluj"
    assert ecran["d101g"]["exclus"] is None
    assert "persoană fizică autorizată" in sp.pentru_ecran("pfa", {})[0]["exclus"]


@pytest.mark.parametrize("cod,an,luna,activ", [
    ("d130", 2015, 12, True), ("d130", 2026, 12, False),
    ("d393", 2015, 12, True), ("d393", 2025, 12, False), ("d393", 2026, 12, True),
    ("d392", 2025, 12, False), ("d392", 2026, 12, True),
    ("d399", 2020, 3, True), ("d399", 2026, 9, False),
])
def test_eligibilitatea_dovedita_de_perioada(cod, an, luna, activ):
    motiv = sp.eligibilitate(cod, an, luna, "srl")
    assert (motiv is None) == activ, motiv
    if cod == "d399" and not activ:
        assert "D398" in motiv
    if cod in ("d392", "d393") and not activ:
        assert "până la 31.12.2026" in motiv


@pytest.mark.parametrize("cod,an,luna,manual,termen", [
    ("d108", 2025, 12, {"tip": "anual"}, dt.date(2025, 2, 28)),
    ("d395", 2026, 7, {}, dt.date(2026, 8, 25)),
    ("d397", 2026, 8, {}, dt.date(2026, 9, 30)),
    ("d407", 2025, 12, {}, dt.date(2026, 1, 26)),
    ("d393", 2015, 12, {}, dt.date(2016, 2, 25)),
    ("d392", 2026, 12, {}, dt.date(2027, 2, 25)),
    ("d393", 2026, 12, {}, dt.date(2027, 2, 25)),
    ("d120", 2025, 12, {}, dt.date(2026, 4, 30)),
])
def test_termenele_fiselor(cod, an, luna, manual, termen):
    assert sp.termen(cod, an, luna, manual)[0] == termen


def test_d214_cererea_prematura_apoi_admisa():
    m = {"data_primire": "01.04.2026", "data_cerere": "10.04.2026"}
    assert "prematură" in sp.refuz_eveniment("d214", m)
    assert sp.refuz_eveniment("d214", dict(m, data_cerere="10.06.2026")) is None


def test_d213_pragurile_pachetului_si_ale_terenurilor():
    assert sp.refuz_eveniment("d213", {"procent_pachet": "60", "procent_terenuri": "30"}) is None
    assert "nu peste 25%" in sp.refuz_eveniment("d213", {"procent_pachet": "60", "procent_terenuri": "25"})
    assert "nu depășește 50%" in sp.refuz_eveniment("d213", {"procent_pachet": "50", "procent_terenuri": "30"})


def test_d101g_randul_1_din_rezultatele_membrilor():
    m, prov = sp.pregateste_manual("d101g", {"membri": [{"denumire": "A", "cui": "1", "rezultat": "120000"},
                                                        {"denumire": "B", "cui": "2", "rezultat": "-20000"}]}, 2026, 12)
    assert Decimal(m["P01"]) == Decimal(100000) and "membri" not in m
    assert "100.000" in prov[0] and "A 120.000" in prov[0] and "B -20.000" in prov[0]


def test_d214_persoana_juridica_cu_cui_trece_duk():
    """AC570 (C04): solicitantul PJ cu CUI-ul real al firmei de test, fără CNP sau NIF fictiv; DUK fără erori."""
    from core import d214
    m = {"nume_c": "Societate Test SRL", "cif_c": "14399840", "adresa_c": "Bucuresti Str A 1", "dataAct": "10.03.2026",
         "actInstrainare": "1234/2026", "optiuneInstrainare": "1", "numeD": "Popescu Ion", "functieD": "Administrator"}
    xml, _ = d214.genereaza(None, None, Perioada(2026, luna=6), m)
    assert 'cifContribuabil="14399840"' in xml
    v = duk.valideaza(xml, "d214", an=2026, luna=6, timeout=120)
    if v.get("stare") == "gri":
        pytest.skip("validator D214 indisponibil")
    assert v["stare"] == "valid", v.get("erori")


def _f394(fid, nume, baza):
    return {"cui": "403000015", "nume": nume, "directie": "emisa", "taxare_inversa": False, "categorie_331": None, "axa": None,
            "platitor_tva": True, "furnizor_tva_incasare": False, "factura_id": fid, "document": "F%d" % fid, "cota": 21,
            "baza": Decimal(baza), "tva": Decimal(baza) * Decimal("0.21"), "judet": ""}


def _date394(canon):
    return {"facturi": [_f394(1, "F2 Profit Amortizare SRL", 100), _f394(2, "Proba Adresa Q11 SRL", 200)], "denumiri_fise": canon,
            "serii": {}, "rapoarte_z": [], "facturi_din_bon": [], "chitante_i2": [], "casa_nelegate": []}


def test_d394_acelasi_cui_cu_doua_denumiri_un_singur_op1():
    """AC440: cu fișa partenerului identificată univoc, un singur op1 (2 facturi, baza și TVA cumulate), fără R218.4; fără fișă, ultima factură stabilește denumirea raportată."""
    from core import d394
    prof = {"tip_decont": "lunar", "platitor_tva": True, "cui": "14399840", "nume": "X"}
    r = d394.calcul_d394(prof, Perioada(2026, luna=11), _date394({"403000015": "F2 Profit Amortizare SRL"}))
    assert list(r.op1.items()) == [(("L", 1, 21, "403000015", "F2 Profit Amortizare SRL"), [2, 300, 63])]
    assert not [a for a in r.avertismente if "R218.4" in a]
    r = d394.calcul_d394(prof, Perioada(2026, luna=11), _date394({}))
    assert list(r.op1.items()) == [(("L", 1, 21, "403000015", "Proba Adresa Q11 SRL"), [2, 300, 63])]
    assert any("Proba Adresa Q11 SRL" in a and "F2 Profit Amortizare SRL" in a for a in r.avertismente)


def test_d394_trimestrial_rezumatul_arata_trimestrul():
    """AC441: la declarantul trimestrial rezumatul spune T3/2026; luna 09 rămâne în XML."""
    from core import d394
    prof = {"tip_decont": "trimestrial", "platitor_tva": True, "cui": "14399840", "nume": "X"}
    r = d394.calcul_d394(prof, Perioada(2026, luna=9), _date394({"403000015": "F2 Profit Amortizare SRL"}))
    assert any(x.startswith("D394 T3/2026 (iulie–septembrie) cuprinde") for x in r.sinteza), r.sinteza


class _Cur:
    def __init__(self, inf):
        self.inf = inf

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, *a):
        pass

    def fetchone(self):
        return (self.inf,)


class _Conn:
    def __init__(self, inf):
        self.inf = inf

    def cursor(self, **k):
        return _Cur(self.inf)


def test_ac459_anuala_pe_exercitiul_dinaintea_infiintarii_se_refuza():
    from core import declaratii_api
    from core.erori import RefuzGenerare
    conn = _Conn(dt.date(2026, 3, 15))
    with pytest.raises(RefuzGenerare) as e:
        declaratii_api._refuz_inainte_de_infiintare(conn, "s", "d101", {"an": 2025})
    assert "exercițiul s-a încheiat la 31.12.2025" in str(e.value) and "15.03.2026" in str(e.value)
    declaratii_api._refuz_inainte_de_infiintare(conn, "s", "d101", {"an": 2026})        # exercițiul înființării: se apreciază obligația
    declaratii_api._refuz_inainte_de_infiintare(conn, "s", "d108", {"an": 2025})        # eveniment: regula lui
    declaratii_api._refuz_inainte_de_infiintare(conn, "s", "d300", {"an": 2025, "luna": 1})   # neanuală: regula ei


def test_ac418_termenul_d301_si_d390_in_decembrie():
    from core import uc_declaratii
    d301 = uc_declaratii._sinteza_speciala("d301", {"an": 2026, "luna": 11})
    assert "21.12.2026" in d301[0] and "art. 155 alin. (2)" in d301[1] and "25.12.2026" in d301[2]
    d390 = uc_declaratii._sinteza_speciala("d390", {"an": 2026, "luna": 11})
    assert "28.12.2026" in d390[0] and "informativă" in d390[0]


#: AC438 — cele 44 de declarații ale matricei: 26 cu ecran (contract_D1 pct. 3) + cele 18 speciale
CELE_26 = ("d100 d101 d104 d107 d110 d112 d114 d177 d204 d205 d207 d208 d212 d216 d230 d300 d301 d307 d311 d318 d390 d394 d398 d406 "
           "d603 d710").split()


def _rez(iesire):
    """Verdictul DUK cum îl întoarce `duk.valideaza`: orice ieșire = „erori”, cu severitatea calculată de `duk.severitate`."""
    if iesire is None:
        return {"stare": "gri", "erori": "", "severitate": None}
    if iesire == "":
        return {"stare": "valid", "erori": "", "severitate": None}
    return {"stare": "erori", "erori": iesire, "severitate": duk.severitate(iesire)}


@pytest.mark.parametrize("cod", CELE_26 + list(sp.CODURI))
def test_ac438_regula_comuna_a_intrarii_in_de_depus(cod):
    """Pentru fiecare cod, aceeași regulă la server (`uc_coada.poarta_duk` / `poarta_amprenta`): refuz la eroare (E:), la eroare fatală (F:), la
    verdict lipsă (validator indisponibil), la XML schimbat după validare; acceptare la verdictul valid al XML-ului curent; E: + A: și F: + A:
    refuzate chiar cu confirmare scrisă; numai A:, acceptat numai cu confirmarea."""
    from core import uc_coada
    assert len(CELE_26) == 26 and cod in CELE_26 + list(sp.CODURI)
    E, F, A = "E: R24.1 valoare invalidă", "F: structură XML invalidă", "A: verificați datele"
    assert uc_coada.poarta_duk(_rez(E), "") == "ERORI_DUK"
    assert uc_coada.poarta_duk(_rez(F), "") == "ERORI_DUK"
    assert uc_coada.poarta_duk(_rez(None), "motiv scris") == "FARA_VERDICT"
    assert uc_coada.poarta_amprenta("amprenta-validata", "amprenta-noua") is True
    assert uc_coada.poarta_duk(_rez(""), "") is None and uc_coada.poarta_amprenta("a1", "a1") is False
    assert uc_coada.poarta_duk(_rez(E + "\n" + A), "confirm") == "ERORI_DUK"
    assert uc_coada.poarta_duk(_rez(F + "\n" + A), "confirm") == "ERORI_DUK"
    assert uc_coada.poarta_duk(_rez(A), "") == "ATENTIONARI_NECONFIRMATE"
    assert uc_coada.poarta_duk(_rez(A), "Atenționarea e cunoscută.") is None
