# -*- coding: utf-8 -*-
"""P6 valul 2 — un cache admis isi poarta cele cinci lucruri, si dovada nu e o promisiune.

Textul canonic (`PLAN_HARDENING.md:713-716`) admite cache local **numai DECLARAT**, cu cinci
lucruri langa el: rol · sursa autoritativa · motiv · invalidare · dovada de reconstructie identica.

Garda are trei straturi, si al treilea e cel care conteaza:

  1. FIECARE cache clasificat ca `declarat` are o `Declaratie` in modulul lui, cu toate cele cinci
     campuri pline. Se verifica pe CAMPURI, nu pe text — o declaratie scrisa in proza intr-un
     docstring ar fi «declarata» pentru un om si invizibila pentru o garda.
  2. Campul `dovada` numeste o functie de test care EXISTA cu adevarat, in fisierul asta. O
     declaratie care trimite la o proba inexistenta e mai rea decat lipsa ei: se citeste ca
     verificata. Se cauta in AST-ul fisierului, nu cu o expresie regulata peste text.
  3. Probele de reconstructie CHIAR ruleaza: golesc cache-ul si compara raspunsul. Fiecare are si
     o aserțiune ANTI-VACUUM — un cache care se reconstruieste gol de doua ori ar trece o
     comparatie de egalitate fara sa dovedeasca nimic.

CE NU ACOPERA, scris: probele compara raspunsul DUPA golire cu cel dinainte, in ACELASI proces.
Nu pot arata ca doua procese ar reconstrui la fel — pentru sase din cele sapte, sursa e un fisier
versionat sau o functie pura, deci e acelasi lucru; pentru `firma_rezumat._SANATATE` diferenta
dintre procese e reala si e DECLARATA in clasificare (difera prin vechime, nu prin adevar).
"""
from __future__ import annotations

import ast
import importlib
import io
import os
import sys

import pytest

RADACINA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RADACINA, "scripts"))
sys.path.insert(0, RADACINA)

import p6_clasificare as CL  # noqa: E402
from core.cache_declarat import Declaratie, numele_declaratiei  # noqa: E402

ACEST_FISIER = os.path.abspath(__file__)
#: `core/conftest.py` lasă `anaf_api.aduce_localitati` real aici: proba localităților simulează ANAF prin `interogare=`, fără rețea.
LOCALITATI_ANAF_REAL = True


def _cache_declarate():
    """Perechile (modul, nume) pe care clasificarea le accepta ca **cache declarat**."""
    return sorted(k for k, v in CL.TABEL.items() if v.fel == "declarat")


def _declaratia(modul, nume):
    return getattr(importlib.import_module(modul), numele_declaratiei(nume), None)


def _functiile_din_fisierul_asta():
    arb = ast.parse(io.open(ACEST_FISIER, encoding="utf-8").read())
    return {n.name for n in ast.walk(arb)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


# ============================================================
#  1+2. DECLARATIA — structura, si dovada care chiar exista
# ============================================================
def test_exista_cache_declarate_de_verificat():
    """ANTI-VACUUM pe garda insasi: daca `fel == 'declarat'` ar disparea din clasificare, toate
    probele parametrizate de mai jos s-ar goli si ar trece triumfal peste nimic."""
    assert len(_cache_declarate()) >= 7, (
        "clasificarea nu mai contine cache-uri declarate — garda asta n-ar mai verifica nimic")


@pytest.mark.parametrize("modul,nume", _cache_declarate(),
                         ids=["%s::%s" % x for x in _cache_declarate()])
def test_fiecare_cache_declarat_poarta_cele_cinci_lucruri(modul, nume):
    d = _declaratia(modul, nume)
    assert isinstance(d, Declaratie), (
        "%s::%s e acceptat ca «cache declarat», dar n-are `%s` de tip `Declaratie` in modulul lui. "
        "Regula canonica admite cache-ul NUMAI declarat."
        % (modul, nume, numele_declaratiei(nume)))
    goale = [c for c in CL.CINCI if not str(getattr(d, c, "")).strip()]
    assert not goale, "%s::%s are campuri goale: %s" % (modul, nume, goale)


@pytest.mark.parametrize("modul,nume", _cache_declarate(),
                         ids=["%s::%s" % x for x in _cache_declarate()])
def test_dovada_numeste_o_proba_care_exista(modul, nume):
    """Al treilea strat. O declaratie care trimite la un test inexistent se citeste ca verificata."""
    d = _declaratia(modul, nume)
    assert "::" in d.dovada, (
        "%s::%s — `dovada` trebuie sa fie `fisier::functie`, e %r" % (modul, nume, d.dovada))
    fis, fn = d.dovada.split("::", 1)
    assert os.path.basename(fis) == os.path.basename(ACEST_FISIER), (
        "%s::%s trimite la %s; probele de reconstructie stau in %s"
        % (modul, nume, fis, os.path.basename(ACEST_FISIER)))
    assert fn in _functiile_din_fisierul_asta(), (
        "%s::%s trimite la proba `%s`, care NU exista. O dovada promisa si nescrisa e mai rea "
        "decat una lipsa." % (modul, nume, fn))


def test_P6_UNDECLARED_CACHES_e_zero():
    """Cheia ceruta de valul 2, scrisa ca aserțiune, nu ca cifra intr-un raport."""
    fara = [(m, n) for m, n in _cache_declarate()
            if not isinstance(_declaratia(m, n), Declaratie)]
    assert not fara, "P6_UNDECLARED_CACHES=%d: %s" % (len(fara), fara)


# ============================================================
#  3. RECONSTRUCTIA IDENTICA — cele sapte probe
# ============================================================
def test_ajutor_se_reconstruieste_identic():
    from core import ajutor
    vechi = ajutor._CACHE
    try:
        ajutor._CACHE = None
        intai = ajutor._incarca()
        assert intai, "cache-ul de ajutor s-a reconstruit GOL — comparatia de mai jos n-ar dovedi nimic"
        ajutor._CACHE = None
        din_nou = ajutor._incarca()
        assert din_nou == intai
        assert len(intai) > 50, "doar %d functionalitati: sursa pare trunchiata" % len(intai)
    finally:
        ajutor._CACHE = vechi


def test_cautare_se_reconstruieste_identic():
    """[lotul 13, 681] Sursele căutării din antet, golite, se recitesc identic din aceleași fișiere."""
    from core import cautare
    vechi = dict(cautare._cache)
    try:
        cautare._cache.clear()
        intai = (cautare.carduri_firma(), cautare.operatiuni())
        assert len(intai[0]) > 20 and len(intai[1]) > 20, "%d carduri, %d operațiuni: sursa pare trunchiată" % tuple(map(len, intai))
        cautare._cache.clear()
        assert (cautare.carduri_firma(), cautare.operatiuni()) == intai
    finally:
        cautare._cache.clear(); cautare._cache.update(vechi)


def test_ghid_teme_se_reconstruieste_identic():
    """Cache-ul golit se reface identic din aceleași surse (lot 06.10)."""
    import main
    from core import ghid_teme
    vechi = dict(ghid_teme._CACHE)
    try:
        ghid_teme._CACHE.clear(); ghid_teme._CACHE["cheie"] = None
        intai = main._ghid_teme_index()
        assert len(intai[0]) > 5000, "doar %d ghiduri: sursa pare trunchiată" % len(intai[0])
        ghid_teme._CACHE.clear(); ghid_teme._CACHE["cheie"] = None
        assert main._ghid_teme_index() == intai
    finally:
        ghid_teme._CACHE.clear(); ghid_teme._CACHE.update(vechi)


def test_baza_ai_se_reconstruieste_identic():
    from core import raportari_ai
    vechi = raportari_ai._BAZA
    try:
        raportari_ai._BAZA = None
        intai = raportari_ai._baza_cunostinte()
        assert intai.strip(), "baza de cunostinte s-a reconstruit GOALA"
        raportari_ai._BAZA = None
        assert raportari_ai._baza_cunostinte() == intai
        assert intai.count("\n") > 20, "prea putine pozitii LIVE: sursa pare trunchiata"
    finally:
        raportari_ai._BAZA = vechi


def test_enum_xsd_se_reconstruieste_identic():
    from core import d112
    TIP = "Str_caenListSType"
    vechi = dict(d112._ENUM_XSD_CACHE)
    try:
        d112._ENUM_XSD_CACHE.clear()
        intai = d112._enum_xsd(TIP)
        assert intai, "enumerarea %s a iesit GOALA — XSD-ul lipseste sau tipul s-a redenumit" % TIP
        d112._ENUM_XSD_CACHE.clear()
        assert d112._enum_xsd(TIP) == intai
    finally:
        d112._ENUM_XSD_CACHE.clear()
        d112._ENUM_XSD_CACHE.update(vechi)


def test_sarbatori_se_reconstruiesc_identic():
    from core import scadente
    vechi = dict(scadente._cache_sarb)
    try:
        scadente._cache_sarb.clear()
        intai = scadente.sarbatori_legale(2026)
        assert len(intai) >= 15, "doar %d sarbatori in 2026 — calendarul pare incomplet" % len(intai)
        scadente._cache_sarb.clear()
        assert scadente.sarbatori_legale(2026) == intai
    finally:
        scadente._cache_sarb.clear()
        scadente._cache_sarb.update(vechi)


def test_predarea_bnr_se_reconstruieste_identic():
    """Aici «reconstructie identica» inseamna altceva, si de-aia e scris: predarea NU e o sursa de
    valoare, e un context de diagnostic. Proba are doua parti.

    (a) GOLIREA DEGRADEAZA LA STAREA DE DINAINTE DE DESCARCARE, nu la altceva: o predare absenta,
        expirata sau evacuata da acelasi `(None, set())`.
    (b) DECIZIA NU TRECE PE-ACOLO — structural, pe AST: in `curs_pentru`, valoarea intoarsa pe
        calea de succes vine din `_din_cache`, iar `_preluare` apare numai pe caile de refuz.
        Asta e ce face golirea inofensiva, si se poate ARATA, nu doar afirma.
    """
    import datetime
    from core import curs_bnr as cb

    vechi = dict(cb._PREDARE)
    try:
        cb._PREDARE.clear()
        gol = cb._preluare("EUR", datetime.date(2026, 9, 1))
        cb._preda("EUR", datetime.date(2026, 9, 1), RuntimeError("x"), {"EUR"})
        cb._PREDARE[("EUR", datetime.date(2026, 9, 1))] = (-10 ** 9, RuntimeError("x"), {"EUR"})
        expirat = cb._preluare("EUR", datetime.date(2026, 9, 1))
        assert gol == expirat == (None, set()), (
            "o predare expirata da %r, o absenta da %r — degradarea nu e la aceeasi stare"
            % (expirat, gol))

        cb._PREDARE.clear()
        for i in range(cb._PREDARE_MAX + 10):
            cb._preda("T%d" % i, datetime.date(2026, 1, 1), None, set())
        assert len(cb._PREDARE) == cb._PREDARE_MAX, (
            "plafonul nu tine: %d chei" % len(cb._PREDARE))
    finally:
        cb._PREDARE.clear()
        cb._PREDARE.update(vechi)

    sursa = io.open(os.path.join(RADACINA, "core", "curs_bnr.py"), encoding="utf-8").read()
    fn = next(n for n in ast.walk(ast.parse(sursa))
              if isinstance(n, ast.FunctionDef) and n.name == "curs_pentru")
    intoarse = [n for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]
    assert intoarse, "`curs_pentru` n-are nicio intoarcere — proba ar fi vida"
    for r in intoarse:
        nume = {x.id for x in ast.walk(r) if isinstance(x, ast.Name)}
        assert "_PREDARE" not in nume and "_preluare" not in nume, (
            "o cale de SUCCES a lui `curs_pentru` foloseste predarea (linia %d) — atunci golirea "
            "ei ar putea schimba cursul, nu doar diagnosticul" % r.lineno)


def test_localitatile_anaf_se_reconstruiesc_identic():
    """[lotul 10, C69] Golit, cache-ul se reface din ANAF la fel: aceeasi interogare (simulata, fara retea) da acelasi raspuns.
    Anti-vacuum: raspunsul are localitatea. Plus invalidarea: o intrare peste termen nu mai e intoarsa, iar plafonul tine."""
    from core import anaf_api as A

    def anaf(lista):
        return [{"cui": c, "gasit": True, "localitate": "Loc" + c, "judet": "Jud" + c} for c in lista]

    vechi = dict(A._CACHE_LOCALITATI)
    try:
        A._CACHE_LOCALITATI.clear()
        assert A.aduce_localitati(["2864518"], interogare=anaf) == 1
        intai = A.localitate_din_cache("2864518")
        A._CACHE_LOCALITATI.clear()
        assert A.localitate_din_cache("2864518") is None
        A.aduce_localitati(["2864518"], interogare=anaf)
        assert A.localitate_din_cache("2864518") == intai == {"localitate": "Loc2864518", "judet": "Jud2864518"}

        A._CACHE_LOCALITATI["2864518"] = (-10 ** 9, intai)
        assert A.localitate_din_cache("2864518") is None, "o intrare peste termen e inca intoarsa"

        A._CACHE_LOCALITATI.clear()
        for i in range(A._LOCALITATI_MAX + 10):
            A._pune_localitate(str(i), {"localitate": "x", "judet": "y"})
        assert len(A._CACHE_LOCALITATI) == A._LOCALITATI_MAX, "plafonul nu tine: %d chei" % len(A._CACHE_LOCALITATI)
    finally:
        A._CACHE_LOCALITATI.clear()
        A._CACHE_LOCALITATI.update(vechi)


def test_static_dir_e_pus_de_stratul_HTTP():
    """`_STATIC_DIR` nu se alege in use-case: stratul HTTP il alege la pornire si il PUNE aici.

    Proba cere exact cusatura: dupa ce `main` s-a importat (deci si-a rulat alegerea), valoarea din
    `core/uc_comun` e chiar cea pe care o serveste aplicatia. Daca cineva scoate punerea, ramane
    `None`, iar depozitul privat (`core.fisiere_private.verifica_director`, C36) n-ar mai sti sa refuze
    un director din interiorul celui servit — tacut, pana in productie."""
    import main
    from core import uc_comun as _uc_comun
    assert _uc_comun._STATIC_DIR == main._STATIC_DIR, (
        "stratul HTTP nu mai pune directorul static in use-case: %r vs %r"
        % (_uc_comun._STATIC_DIR, main._STATIC_DIR))
    assert _uc_comun._STATIC_DIR, "directorul static a ramas gol — depozitul privat n-ar mai refuza directorul servit"


def test_sablonul_de_tenant_se_reconstruieste_identic():
    import main
    # [P7 · valul use-case] Sablonul nu mai e o variabila a lui `main`: se ALEGE la pornire, in
    # stratul HTTP, si se PUNE in `core/uc_comun.py`, de unde-l citesc rutele. Proba il citeste de
    # acolo — intrebarea ei („se reconstruieste identic?") e neatinsa.
    from core import uc_comun as _uc_comun
    vechi = _uc_comun._TENANT_TEMPLATE
    try:
        cale = main.TENANT_TEMPLATE_PATH
        if not os.path.exists(cale):
            pytest.skip("tenant_template.sql lipseste in mediul asta")
        intai = io.open(cale, encoding="utf-8").read()
        assert intai.strip(), "sablonul de tenant e GOL"
        assert io.open(cale, encoding="utf-8").read() == intai
        if vechi is not None:
            assert vechi == intai, (
                "sablonul din memorie difera de fisier — cache-ul a ramas in urma sursei")
    finally:
        main._TENANT_TEMPLATE = vechi


def _db_ok():
    try:
        from core import db
        db.init_pool()
        with db.get_conn():
            return True
    except Exception:
        return False


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_sanatatea_se_reconstruieste_identic():
    """Golit, instantaneul se reface din catalogul PostgreSQL — singura autoritate — si da acelasi
    verdict ca o interogare proaspata. Ce NU dovedeste: ca doua procese l-ar avea la fel in aceeasi
    clipa. Nici nu l-ar avea, si e declarat: difera prin VECHIME, nu prin adevar."""
    from core import db, firma_rezumat as fr
    vechi = dict(fr._SANATATE)
    try:
        fr._SANATATE.update({"ok": None, "verificat_la": None, "probleme": [], "detaliu": {}})
        assert fr.stare_infrastructura()["ok"] is None, "golirea n-a prins"
        with db.get_conn() as conn:
            refacut = fr.verifica_drift(conn)
            proaspat = fr.verifica_infrastructura(conn)
        assert refacut["ok"] == bool(proaspat["ok"]), (
            "instantaneul refacut (%r) nu spune acelasi lucru ca o interogare proaspata (%r)"
            % (refacut["ok"], proaspat["ok"]))
        assert refacut["probleme"] == proaspat["probleme"]
        assert refacut["detaliu"], "detaliul e gol — verificarea n-a privit nimic"
    finally:
        fr._SANATATE.clear()
        fr._SANATATE.update(vechi)


# ============================================================
#  CALIBRAREA GARZII, in ambele directii
# ============================================================
def test_o_declaratie_incompleta_e_RESPINSA():
    """Directia a doua: garda trebuie sa cada pe ce e stricat, altfel n-a masurat nimic."""
    schioapa = Declaratie(rol="ceva", sursa="", motiv="x", invalidare="y", dovada="z")
    goale = [c for c in CL.CINCI if not str(getattr(schioapa, c, "")).strip()]
    assert goale == ["sursa"], "garda nu vede un camp gol: %s" % goale


def test_o_dovada_catre_o_proba_inexistenta_e_RESPINSA():
    inventate = _functiile_din_fisierul_asta()
    assert "test_o_proba_care_nu_exista_nicaieri" not in inventate, (
        "chiar exista o functie cu numele asta — schimba numele de calibrare")


def test_o_declaratie_completa_e_ACCEPTATA():
    """Directia intai, pe un exemplar sintetic: garda nu respinge ce e in regula."""
    buna = Declaratie(rol="a", sursa="b", motiv="c", invalidare="d",
                      dovada="core/test_cache_declarat.py::test_o_declaratie_completa_e_ACCEPTATA")
    assert not [c for c in CL.CINCI if not str(getattr(buna, c, "")).strip()]
    assert buna.dovada.split("::", 1)[1] in _functiile_din_fisierul_asta()


# ── [17.5-U757, AC701 / CONFORMITATE R177] clasa pe tot depozitul, calibrarea, familiile ──────────────────────────────────────────────
# (Stă aici, nu în core/test_dependente_masurate.py: acel modul are pe E un nod roșu în afara bazei porții — triggerele lipsă, C416.)
# Instrumentul: scripts/scan_proiectii_U757.py (pasul 1 static, pasul 2 pe copia de test prin scan_dependente). Regula finală NU se
# scrie (decizia din R177); aici se păzesc instrumentul și comparația. Dovezile pasului 2: docs/dovezi/17_5_U757/AC701/.
import scan_proiectii_U757 as SP  # noqa: E402

_RAD = RADACINA


def test_calibrarea_in_ambele_directii():
    rez = SP.calibreaza()
    assert len(rez) == 4 and all(ok for _c, ok in rez), rez


def test_proiectia_intretinuta_de_trigger_si_cititorul_obisnuit_sunt_martori_opusi():
    p = SP.clasa()
    in_clasa = {(fel, f, nume) for fel, f, _l, nume, _s in p}
    assert ("lista_surse", "core/supervizor_cache.py", "TABELE_TENANT") in in_clasa
    assert any(f == "core/firma_rezumat.py" and nume == "ASPECTE" for _fel, f, nume in in_clasa)
    src = open(os.path.join(_RAD, "core", "portal_api.py"), encoding="utf-8").read()
    assert SP.purtatori_din_sursa("core/portal_api.py", src) == []      # cititorul obișnuit: nu-și declară prospețimea
    assert SP.numara(p)["trigger"] >= 1 and SP.numara(p)["cache_declarat"] >= 10


def test_o_sursa_scoasa_si_una_nefolosita_adaugata_nu_trec_pe_acelasi_numar():
    declarate = ["clienti", "facturi", "firma_profil"]
    citite = ["clienti", "facturi", "firma_profil"]
    assert SP.compara(declarate, citite) == ([], [])
    gresite = ["clienti", "firma_profil", "plan_conturi"]             # „facturi” scoasă, „plan_conturi” nefolosită adăugată: tot 3
    assert len(gresite) == len(citite)
    assert SP.compara(gresite, citite) == (["facturi"], ["plan_conturi"])


def test_un_cache_in_afara_listei_initiale_intra_in_numaratoare():
    nou = 'TABELE_CACHE_NOU = ("facturi", "clienti")\n'
    p = SP.purtatori_din_sursa("core/zz_cache_nou.py", nou)
    assert p == [("lista_surse", "core/zz_cache_nou.py", 1, "TABELE_CACHE_NOU", ["clienti", "facturi"])]
    assert SP.numara(SP.clasa() + p)["lista_surse"] == SP.numara(SP.clasa())["lista_surse"] + 1


def test_cele_doua_familii_sunt_masurate_nominal_pe_copia_de_test():
    import json
    cale = os.path.join(_RAD, "docs", "dovezi", "17_5_U757", "AC701", "familii_tenant_004.json")
    d = json.load(open(cale, encoding="utf-8"))
    fam = {f["familie"].split(" ")[0]: f for f in d["familii"]}
    assert set(fam) == {"firma_rezumat", "supervizor_cache"}
    sv = fam["supervizor_cache"]
    assert sv["citite"] and set(sv["lipsa_sub_invalidare"]) <= set(sv["citite"]) and set(sv["in_plus"]) <= set(sv["declarate"])
    asp = fam["firma_rezumat"]["aspecte"]
    assert asp and all("citite" in v or "eroare" in v for v in asp.values())
