# -*- coding: utf-8 -*-
"""[17.5-F8 pct. 7, AC226] Refuzul CNP-ului din formularul salariatului (creare și editare) deosebește lungimea greșită (cifrele REALE numărate) de
cifra de control greșită; aceeași formulare ca ecranul (`static/js/ecrane/firme.js::mesajCnp`). CNP-ul bun și golul nu au refuz aici.
MUTAȚIE: lungimea raportată ca „CNP invalid” generic -> pică."""
from core.identitate import mesaj_cnp_formular
from core.salariati_api import valideaza_salariat

CNP_OK = "6010101123457"
CNP_CTRL = "6010101123458"


def test_lungimea_numara_cifrele_reale():
    assert mesaj_cnp_formular("601010112345") == "CNP-ul are 12 cifre; trebuie 13."
    assert mesaj_cnp_formular("1234567890123123456789") == "CNP-ul are 22 de cifre; trebuie 13."
    assert mesaj_cnp_formular("6" * 39) == "CNP-ul are 39 de cifre; trebuie 13."


def test_controlul_e_numit_si_difera_de_lungime():
    m = mesaj_cnp_formular(CNP_CTRL)
    assert "cifra de control" in m and "trebuie 13" not in m
    assert m != mesaj_cnp_formular("601010112345")


def test_bun_si_gol():
    assert mesaj_cnp_formular(CNP_OK) is None
    assert mesaj_cnp_formular("") is None and mesaj_cnp_formular(None) is None


def test_serverul_spune_aceeasi_formulare_la_apel_direct():
    er = dict(valideaza_salariat({"nume": "X", "cnp": "60101011234571234"}))
    assert er["cnp"] == "CNP-ul are 17 cifre; trebuie 13.", er
    er = dict(valideaza_salariat({"nume": "X", "cnp": CNP_CTRL}))
    assert er["cnp"].startswith("CNP invalid: cifra de control"), er
