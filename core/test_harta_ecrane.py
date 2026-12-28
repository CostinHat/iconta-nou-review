# -*- coding: utf-8 -*-
"""[Regula 13 PERIMETRU + #3 din roadmap] GARD: harta ecranelor nu crește TĂCUT. Fiecare ecran de firmă
(`#fa-*` în static/js) trebuie să fie în inventarul cunoscut; un ecran NOU neînregistrat PICĂ → forțează o
decizie conștientă: fie îl adaugi în `frontend_test/vizual/nav_ecrane.ECRANE` (scanat vizual/comportamental
de `test_acoperire_vizuala`), fie îl adaugi aici în baseline ca DATORIE de scanat.

v1 (19.08, campania gardare #3): baseline = cele 27 ecrane existente. Doar 6 sunt în ECRANE (scanate); restul
= datorie de scanat, se mută din baseline în ECRANE incremental. Scopul acum: niciun ecran NOU nu scapă.
"""
import os
import re
import glob
import pytest

_RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Inventarul ecranelor de firmă la 19.08.2026. Un ecran nou => se adaugă AICI (conștient) + de preferat în ECRANE.
_BASELINE = {
    # [17.5-Z25, AC1031 / AC1034] elemente din Admin › Facturare și Admin › Cabinete (nu ecrane de firmă): probate la 1366 și 390 px
    "fa-act", "fa-actiuni", "fa-amana", "fa-anunt", "fa-lista", "fa-msg",
    # [lotul 10, 428, deciziile Costin 20.10.2026] compensările și fișele clienților — ecrane noi, scanate (`nav_ecrane.ECRANE`)
    "fa-compensari", "fa-clienti",
    "fa-furnizori",   # [lotul 11, decizia Costin 10.3] fișele furnizorilor — ecran nou, scanat (`nav_ecrane.ECRANE`)
    "fa-parteneri",   # [lotul 12, deficiența 461] partenerii firmei — ecran nou, scanat (`nav_ecrane.ECRANE` „parteneri”)
    "fa-acces", "fa-balanta", "fa-banca", "fa-bilant", "fa-bonuri", "fa-casa", "fa-centrecost", "fa-contracte",
    # [Retest 2, 09.10.2026] planul de conturi (decizia Costin O12), scanat (nav_ecrane.ECRANE „planconturi”)
    "fa-planconturi",
    "fa-control", "fa-datefirma", "fa-declaratii", "fa-etransport", "fa-facturi",
    # [lista 3, 30.08.2026] doua artefacte care aveau producator si nu ajungeau la om:
    # Cartea mare (fisa de cont 14-6-22) si jurnalul special de regim marja (normele CF, pct. 86).
    "fa-fisacont", "fa-marja",
    # [lista 3, 30.08.2026] cele doua registre din normele art. 321 alin. (4) CF (lit. e si f).
    # Singurul ecran cu INSCRIERE dintre cele trei: substanta lui nu se deriva din facturi.
    "fa-registre321",
    # [lista 3, 30.08.2026] registrul-inventar (14-1-2), al treilea registru obligatoriu.
    "fa-reginventar",
    # [lista 3, 30.08.2026] registrul de evidenta fiscala — DOUA registre sub un ecran: art. 19
    # (profit, derivat din D101) si art. 68 (persoane fizice, inscris).
    "fa-regfiscal",
    "fa-import", "fa-jurnal",
    "fa-magazin", "fa-mijloace", "fa-operatiuni", "fa-produse", "fa-rapoarte", "fa-raportz", "fa-registratura",
    "fa-rip", "fa-salariati", "fa-solicitari", "fa-stocuri", "fa-verificari",
    # [08.10.2026, decizia Costin U3] „Închidere lună”, card separat în grupul Zilnic — și scanat: `nav_ecrane.ECRANE`
    # („inchidere_luna”).
    "fa-inchidere",
    # [26.10.2026, lotul 13, deficiența 662] NU e un ecran nou: butonul „Începe preluarea” / „Continuă preluarea” din fereastra firmei
    # (`migrare.randeazaPreluareFirma`), care deschide „Import date” al firmei — ecranul `fa-import`, deja scanat (`nav_ecrane`). Butonul
    # îl probează e2e-ul `frontend_test/e2e/e2e_lot13_migr.py` (pașii 662).
    "fa-preluare",
    # [17.5-F5, funcția 502, decizia Costin 26.11.2026 14:31] «Consultanță fiscală», ultimul card al grupului «Contabilitate»; probat de
    # proba REAL (e.4) și de e2e_tinte_17_5_F5.py — DATORIE de scanat vizual (nav_ecrane), ca celelalte din baseline
    "fa-consultanta",
    # [17.5-T] actualizat la AC609 (static/js/ecrane/firme.js:929): «Hotărâri AGA», card al grupului nou «RAPOARTE ȘI CONSULTANȚĂ» din
    # fereastra firmei (17.5-K63); deschide ecranul hotărârilor AGA existent, probat de e2e_receptie_17_5_K63.py — DATORIE de scanat vizual
    "fa-hotarari",
    # [17.5-T] actualizat la AC378 (static/js/ecrane/firme.js, cheia «audit»): cardul «Audit» al grupului «Termene» din fereastra firmei (17.5-Z14);
    # deschide ecranul nou audit_ecran.js, probat de e2e_receptie_cabinet_17_5_Z16.py — DATORIE de scanat vizual
    "fa-audit",
}


def _ecrane_din_cod():
    ids = set()
    for f in glob.glob(os.path.join(_RAD, "static", "js", "**", "*.js"), recursive=True):
        # `[a-z0-9]+`, nu `[a-z]+`: pe `#fa-registre321` varianta veche extragea `fa-registre` —
        # adica gardul raporta despre un id care NU EXISTA, si l-ar fi cerut in baseline sub un nume
        # gresit. Un gard care isi vede jumatate din tinta e mai rau decat unul care n-o vede deloc:
        # tace verde despre altceva. Vezi `test_regexul_vede_un_id_cu_cifra`.
        ids |= set(re.findall(r"\bfa-[a-z0-9]+\b", open(f, encoding="utf-8").read()))
    return ids


def test_harta_ecrane_nu_creste_tacut():
    noi = _ecrane_din_cod() - _BASELINE
    assert not noi, ("ecran(e) `#fa-*` NOU neînregistrat: %s. Adaugă-l în frontend_test/vizual/nav_ecrane.ECRANE "
                     "(ca să fie scanat de test_acoperire_vizuala) SAU în _BASELINE aici (datorie de scanat, conștientă)."
                     % sorted(noi))


def test_regexul_vede_un_id_cu_cifra_INTREG(tmp_path):
    """CALIBRARE pe modul de esec propriu (METODA §22): potrivirea PARTIALA.

    Se face pe un fisier SINTETIC, nu pe `fa-registre321` din aplicatie — daca ancora ar fi ecranul
    real, proba ar muri in ziua in care ecranul se redenumeste (METODA §29). Ce trebuie sa ramana
    adevarat nu e ca aplicatia are un id cu cifra, ci ca detectorul il citeste intreg.
    """
    f = tmp_path / "sintetic.js"
    f.write_text('corp.querySelector("#fa-abc123"); corp.querySelector("#fa-xyz");', encoding="utf-8")
    gasite = set(re.findall(r"\bfa-[a-z0-9]+\b", f.read_text(encoding="utf-8")))
    assert gasite >= {"fa-abc123"}, (
        "regexul taie id-ul la prima cifra: a gasit %s. Un id raportat trunchiat trimite pe cineva "
        "sa adauge in baseline un nume care nu exista in cod." % sorted(gasite))
    assert "fa-abc" not in gasite, "regexul lasa si forma trunchiata — baseline-ul ar creste de doua ori"


def test_baseline_nu_are_ecrane_disparute():
    """Un ecran din baseline care nu mai există în cod = baseline stătut (curăță-l)."""
    disparute = _BASELINE - _ecrane_din_cod()
    assert not disparute, "ecrane în _BASELINE care nu mai există în cod (curăță baseline): %s" % sorted(disparute)
