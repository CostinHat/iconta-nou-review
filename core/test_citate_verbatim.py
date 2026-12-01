# -*- coding: utf-8 -*-
"""CLICHET CARE CREȘTE (21.08.2026): numărul de citări verificabile mecanic nu mai scade.

Gardul de temeiuri verifică azi că citarea ATERIZEAZĂ pe un document din corpus. Limita lui, scrisă
pe față: nu verifică dacă actul spune ce pretinzi. Datoria din 30.07 o numește — opt mențiuni
canonizate fără reverificare, unde *canonizarea a făcut o regulă greșită să arate corect*.

DE CE CREȘTE, nu scade. Calibrat pe cele 34 de citări din registrul de cote (toate la nivel MO):
10 se găsesc verbatim, 24 nu — dar cele 24 NU sunt greșite, sunt de altă formă (parafrază cu
localizator: „art. II pct.42 modifică art.291 CF: cota standard 21%"), uneori mai utilă decât un
citat brut. O regulă „toate verbatim" ar fi cerut rescrierea a 24 de citări corecte.

Deci se păzește ce s-a CÂȘTIGAT: o citare nouă scrisă verbatim ridică pragul; una rescrisă din
verbatim în parafrază îl coboară — și pică.

CE NU POATE SPUNE (declarat, ca tăcerea să nu se citească drept acoperire): când un citat nu se
găsește, cauza poate fi (1) parafrază, (2) altă consolidare a actului în corpus, (3) citat GREȘIT.
Scanul nu le deosebește. Numărul e o măsură, nu un verdict — iar un gard care ar acuza corpusul s-ar
dezactiva singur.
"""
import pytest

from core import scan_citate

# Instalat 21.08.2026. Se RIDICĂ pe măsură ce citările devin verificabile. Nu se coboară.
#
# 06.09.2026: **11 -> 26**, și nu fiindcă s-ar fi scris citări noi. `scan_citate` citea DOAR
# `core/common`, iar politica casei — **decizia 73** — cere ca temeiul să stea în modulul REGULII.
# Cele două module scrise după ea (`cota_tva_incasare`, `perioada_fiscala_tva`) erau invizibile
# aici, împreună cu tot ce mai stă prin module: **36 -> 60** citări văzute, **12 -> 26** verbatim.
# *Cifra veche nu era greșită; măsura o lume mai mică decât credea că măsoară, și se micșora cu
# fiecare temei mutat corect.* Cele 34 nevăzute nu erau datorie ascunsă — sunt de altă formă
# (parafrază cu localizator), exact cazul descris în antetul scanerului.
#: 26 → **32** la 06.09.2026: cele șase citări ale lui OMFP 3254/2017, extrase din corpus și
#: verificate verbatim ÎNAINTE de a fi scrise în modul (scriptul refuza să scrie altfel).
#: 32 → **52** la 01.10.2026 (Pachet FiscalOS §2): 17 constante de modul ancorate cu `common.ancoreaza`
#: (Legea 70/2015, CF art.17/18^1/64/77/291/331, OPANAF 2194/2025, OUG 24/2026) + OUG 28/1999 art.2^3 +
#: rândurile din COTE rescrise verbatim (dividende art.97 alin.7 pt 2026 și 2023, impozit_venit art.78).
#: Fiecare citat a fost căutat în forma consolidată adusă la §1 ÎNAINTE de a fi scris.
#: 52 → **57** la 02.10.2026: HEAD avea deja 55 (în toleranță); +2 = cele două rânduri COTE
#: `impozit_special_valoare_mare` (CF art.500^2 lit.a) 0,9% și Legea 296/2023 art.III 0,3%), căutate verbatim în corpus
#: înainte de scriere. Diferența măsurată HEAD→arbore: 2 noi, 0 pierdute.
#: 57 → **63** la 02.10.2026 (D212 Etapa 5): 63 măsurate în arbore; +4 = constantele de modul `d212.COTA_FORFETARA_DPI`
#: (CF art.72^1 alin.(1)), `COTA_FORFETARA_CEDARE` (art.84 alin.(3)), `COTA_IMPOZIT_VENIT` (art.64 alin.(1)),
#: `PROCENT_COMPENSARE_INVESTITII` (art.119 alin.(2)) — căutate verbatim în forma consolidată înainte de scriere.
#: 63 → **69** la 03.10.2026 (D212 Etapa 5c-2a): +6 = `d212.PREMIU_NEIMPOZABIL` (CF art.110 alin.(4) lit.a), `COTA_PREMII`
#: (art.110 alin.(1)), `COTA_TRANSFER_PANA_3_ANI` / `_PESTE_3_ANI` (art.111 alin.(1) lit.a/b), `COTA_MOSTENIRE` (art.111
#: alin.(3)), `PLAFON_JOCURI_NEIMPOZABIL` (art.110 alin.(4) lit.b) — căutate verbatim în forma consolidată înainte de scriere.
#: 69 → **70** la 03.10.2026 (D212 Etapa 5c-2b): +1 = `d212.PENSIE_NEIMPOZABIL_LUNAR` (CF art.100 alin.(1), 3.000 lei), căutat
#: verbatim în forma consolidată; perioada octombrie 2024 – iulie 2025 dovedită de Legea 244/2024 (adusă în corpus).
#: 70 → **69** la 11.10.2026 (R3, dublurile mutate în registru): −6 = citatele de pe `bacsis.COTA_IMPOZIT`, `cote_tva.COTA_STANDARD`
#: / `COTA_REDUSA`, `d101.COTA_STANDARD`, `d212.COTA_IMPOZIT_VENIT` (constantele scoase) și vechea `tva_redusa` (recitată); +4 =
#: `impozit_venit_categorii` (CF art.64 alin.(1), ambele intrări), `tva_standard` și `tva_redusa` pe textul verbatim al art.291
#: alin.(1)/(2). Nicio prevedere n-a pierdut citatul verificabil: art.17, art.64 alin.(1) și art.291 alin.(1)/(2) au câte unul, în
#: registru — scăderea e numărul dublurilor, nu o citare devenită parafrază.
# [lotul 13, 26.10.2026] 69 -> 78: nouă citări verbatim noi ale lotului 13 (registrul COTE: cotele / pragurile verificării de bun-simț,
# zona decl; ORE_NORMA_INTREAGA, Legea 53/2003 art.112 alin.(1), zona migr), fiecare verificată în corpus
# [17.5-F12, 30.11.2026] 78 -> 86: opt citări verbatim noi ale lotului F12 în registrul COTE (impozit_dividend_pj 2026 / 2025 / 2023 / 2016,
# vouchere_vacanta_salarii_minime, tichet_masa_plafon 2026-10 și celelalte valori datate ale contractelor 501 / 502), fiecare găsită în corpus
VERBATIM_BASELINE = 86


@pytest.fixture(scope="module")
def inv():
    return scan_citate.inventar()


def test_citarile_verificabile_nu_scad(inv):
    """Miezul. O citare care era verbatim și devine parafrază pierde tăcut singura verificare care
    spune că actul chiar zice ce pretindem."""
    n = sum(1 for _c, _t, v in inv if v is True)
    assert n >= VERBATIM_BASELINE, (
        "citări verificabile mecanic: %d < %d. O citare verbatim a devenit parafrază, sau documentul "
        "din corpus s-a schimbat. Dacă e intenționat, coboară VERBATIM_BASELINE cu motivul scris — "
        "dar întâi întreabă-te dacă nu cumva citatul era greșit." % (n, VERBATIM_BASELINE))


def test_clichetul_nu_e_stat(inv):
    """Anti-datorie-stătută, ca la clichetul constantelor: ce s-a câștigat se ridică în prag."""
    n = sum(1 for _c, _t, v in inv if v is True)
    assert n <= VERBATIM_BASELINE + 4, (
        "sunt %d citări verbatim, pragul e %d — ridică VERBATIM_BASELINE, altfel câștigul se poate "
        "pierde tăcut." % (n, VERBATIM_BASELINE))


def test_fiecare_citare_are_text_si_url(inv):
    """Fără astea două, verificarea nici nu se poate încerca — iar `None` ar dilua măsura."""
    fara = ["%s (%s)" % (c, t) for c, t, v in inv if v is None]
    assert not fara, (
        "citări fără `text_citat` sau fără `url` către corpus, ori cu fișier lipsă: %s" % fara)


def test_domeniul_nu_are_plafon_tacut():
    """Niciun modul sarit la culegere. Un `except: continue` care inghite un ImportError face
    domeniul sa se stranga fara ca nimic sa spuna ceva — chiar forma reparata de R169."""
    sarite = scan_citate.module_sarite()
    assert not sarite, ("module `core/*.py` care nu s-au importat la culegerea temeiurilor: %s. "
                        "Daca unul e legitim nescanabil, spune-o aici cu motivul." % sarite)


def test_scanul_chiar_vede_citarile(inv):
    """Anti-vacuu pe domeniu: dacă `common` se reorganizează și culegerea se golește, clichetul ar
    trece pe gol raportând verde despre o lume pe care n-o citește."""
    assert len(inv) >= 30, "prea puține citări văzute (%d) — verifică `scan_citate._temeiuri`" % len(inv)
    assert any(v is True for _c, _t, v in inv), "niciun citat verbatim — potrivirea s-a rupt"
    assert any(v is False for _c, _t, v in inv), (
        "TOATE citările trec — fie s-a rezolvat totul (ridică pragul), fie potrivirea a devenit "
        "prea permisivă și nu mai discriminează")


def test_potrivirea_nu_e_permisiva():
    """Contra-direcția, legată: un fragment scurt sau un localizator NU trebuie să treacă drept citat.
    Fără asta, potrivirea s-ar putea slăbi până devine tautologică."""
    class _T:
        text_citat = "art. 291"        # doar localizator, sub pragul de 25 de caractere normalizate
        url = "anaf_surse/legea_141_2025_consolidat.html"
    assert scan_citate._verbatim(_T()) is False


def test_normalizarea_ignora_diacritice_si_marcaj():
    """Documentele din corpus sunt HTML cu diacritice; citatele se scriu în text curat."""
    assert scan_citate._norm("<p>Cotă redusă&nbsp;de 11%</p>") == "cota redusa nbsp de 11"
