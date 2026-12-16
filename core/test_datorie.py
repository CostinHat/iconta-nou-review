# -*- coding: utf-8 -*-
"""REGISTRUL DE DATORIE — ce e amanat, ca test care ruleaza.

DE CE (27.07.2026, cerut de Costin): "mereu lasam cate ceva in urma de care nu mai stim si
de care nu ne mai amintim decat cand crapa ceva". DE_FACUT.md are 80.000 de caractere;
fiecare item pare rezonabil singur, impreuna sunt o datorie pe care nimeni n-o tine minte.
Iar un registru care nu e verificat mecanic se DESINCRONIZEAZA: LANSARE.md declara
"Un singur deployment activ - REZOLVAT (25.07)", dar pe 27.07 /opt/iconta era viu, cu chiar
venv-ul din care rula aplicatia.

CUM: fiecare lucru amanat = un test care afirma comportamentul CORECT, marcat
`xfail(strict=True)` cu motivul si data. Consecinte:
  - rularea suitei ARATA datoria (xfailed in raport), nu o ascunde;
  - cand cineva repara defectul, testul TRECE, iar `strict=True` il face sa PICE - te
    anunta ca e timpul sa inchizi itemul din DE_FACUT. Datoria devine zgomotoasa.

Un item intra aici DOAR daca e verificabil mecanic. Deciziile de produs, verificarile
vizuale si sarcinile juridice raman in DE_FACUT/LANSARE - dar atunci stii ca acolo e doar
ce NU se poate automatiza, nu un depozit.
"""
import datetime
import pathlib
import re

import pytest

from core import db
from core import agenda

_AZI = datetime.date(2026, 7, 27)


def _db_ok():
    try:
        db.init_pool()
        with db.get_conn():
            return True
    except Exception:
        return False


# ============================================================
#  DATORIE FISCALA
# ============================================================

# [INCHISA 07.08.2026] upgrade la MO a INCEPUT: primul temei MO+text_citat verbatim in COTE = plafon_facilitate_salariu_minim @2025 (OUG 156/2024 art.LXVI). Coada REDARE ramasa se stinge pe masura ce se capteaza verbatim. Vezi DECIZII.md.
def test_datorie_temeiuri_toate_redare_niciun_mo_verbatim():
    """Cand macar UN Temei din COTE e MO cu text_citat verbatim, datoria incepe sa se stinga."""
    from core.common import COTE
    mo_cu_text = [(n, str(d)) for n, intr in COTE.items() for d, v, t in intr
                  if getattr(t, "nivel_sursa", None) == "MO" and getattr(t, "text_citat", None)]
    assert mo_cu_text, "niciun temei MO cu verbatim inca - registrul sta pe REDARE"


# ============================================================
#  DATORIE TEHNICA
# ============================================================
# ============================================================
#  IGIENA REGISTRULUI
# ============================================================
def test_fiecare_datorie_are_data_si_motiv():
    """Un item fara data devine invizibil in timp - exact problema pe care o rezolvam."""
    import inspect, sys
    mod = sys.modules[__name__]
    itemi = []
    for nume, fn in inspect.getmembers(mod, inspect.isfunction):
        for marca in getattr(fn, "pytestmark", []):
            if marca.name != "xfail":
                continue
            motiv = marca.kwargs.get("reason", "")
            itemi.append((nume, motiv))
    # Registrul GOL e starea DORITA, nu o eroare: inseamna ca tot ce era amanat s-a inchis
    # (reparat sau respins cu motiv). 27.07.2026 - prima zi cand s-a intamplat.
    for nume, motiv in itemi:
        assert not _lipsuri_motiv(motiv), "%s: %s" % (nume, "; ".join(_lipsuri_motiv(motiv)))


def _lipsuri_motiv(motiv):
    """Ce-i lipseste motivului unui xfail: eticheta DATORIE ca PRIM cuvant (pozitia ei, nu „apare undeva” — core/test_garzi_pe_text.py),
    data ZZ.LL.AAAA, lungimea care il face util peste 3 luni."""
    lipsa = []
    if motiv.split(" ", 1)[0] != "DATORIE":
        lipsa.append("motiv fara eticheta DATORIE")
    if not re.search(r"\d{2}\.\d{2}\.\d{4}", motiv):
        lipsa.append("motiv fara data")
    if len(motiv) <= 60:
        lipsa.append("motiv prea scurt ca sa fie util peste 3 luni")
    return lipsa


def test_CALIBRARE_igiena_motivului_prinde_fiecare_lipsa():
    """Anti-vacuu: registrul gol e starea dorita, deci bucla de mai sus poate sa nu compare nimic; verificarea insasi se probeaza aici."""
    bun = "DATORIE 22.10.2026: un motiv destul de lung ca sa spuna peste trei luni ce anume s-a amanat si de ce."
    assert _lipsuri_motiv(bun) == []
    assert _lipsuri_motiv(bun.replace("DATORIE", "NOTA", 1)) == ["motiv fara eticheta DATORIE"]
    assert _lipsuri_motiv(bun.replace("22.10.2026", "azi")) == ["motiv fara data"]
    assert _lipsuri_motiv("DATORIE 22.10.2026: scurt") == ["motiv prea scurt ca sa fie util peste 3 luni"]


def test_datoria_nu_imbatraneste_nelimitat():
    """Semnal, nu blocaj: un item mai vechi de 90 de zile se re-decide (reparat sau RESPINS
    explicit), nu se cara la nesfarsit. Pica DOAR daca a fost ignorat un trimestru."""
    import inspect, sys
    mod = sys.modules[__name__]
    text = " ".join(m.kwargs.get("reason", "")
                    for _n, fn in inspect.getmembers(mod, inspect.isfunction)
                    for m in getattr(fn, "pytestmark", []) if m.name == "xfail")
    vechi = []
    for d in set(re.findall(r"(\d{2})\.(\d{2})\.(\d{4})", text)):
        data = datetime.date(int(d[2]), int(d[1]), int(d[0]))
        if (_AZI - data).days > 90:
            vechi.append(data.isoformat())
    assert not vechi, (
        "datorie mai veche de 90 de zile: %s -> repar-o sau RESPINGE-O explicit in DECIZII.md. "
        "(Daca data e A UNUI ACT NORMATIV, nu vechimea datoriei, scrie-o cu luna in litere - "
        "ex. '1 august 2025' - ca garda sa n-o citeasca; vezi conventia in TESTE.md.)"
        % sorted(vechi))


# ── [INCHISE 15.09.2026, E4] Cele trei datorii de trunchiere (d205, d390, d710) ─────────────
#
# CE SPUNEA DATORIA (29.07.2026): fix-ul de trunchiere e aplicat in generatoare, dar NEEXERCITAT —
# d205 sare „nu se datoreaza" pe o firma fara dividende, d390 la fel fara operatiuni IC, iar d710
# nu era deloc in lista garzii. Se astepta „o firma Faza 1".
#
# CE ERA DE FAPT. Doua lucruri, amandoua aflate sapand:
#   1. Nu lipsea o FIRMA, lipseau DATELE. Se seamana in schema efemera a probei: un asociat + o
#      distribuire SI o plata de dividende (credit/debit 457) pentru d205; o operatiune
#      intracomunitara pentru d390; nimic pentru d710, care e rectificativa si-si primeste
#      obligatiile din corpul cererii.
#   2. Pragul „75" din datorie era VECHI. Din 03.08.2026 fiecare camp are limita LUI oficiala
#      (`LIMITE_TEXT_ANAF`): la D390 `denO` e C(200), deci o denumire de 129 de caractere e corecta
#      acolo. Garda care conteaza e cea per-camp — si exact ea SAREA pe declaratiile din datorie.
#      *Un test care sare nu e o verificare, e o intentie.*
#
# Reparatia traieste acum in `core/test_limita_text_anaf.py`: fixtura seamana datele, iar „nu se
# datoreaza" e ESEC pentru tipurile din `DATORATE_DE_FIXTURA`. Ce ramane aici sunt gardurile care
# opresc intoarcerea: tipurile nu pot iesi din lista garzii, si nu pot recadea in sarire.


def test_d205_d390_d710_sunt_CERUTE_de_garda_de_limite():
    """Datoria a fost inchisa prin exercitare. Daca un tip iese din lista, ea se redeschide tacit."""
    from core.test_limita_text_anaf import CERERI
    ceruti = {tip for tip, _ in CERERI}
    lipsa = {"d205", "d390", "d710"} - ceruti
    assert not lipsa, "tipuri scoase din garda de limite (se redeschide datoria 29.07): %s" % sorted(lipsa)


def test_d205_d390_nu_pot_recadea_in_SARIRE():
    """A doua jumatate: sa fie in lista NU ajunge — garda le sarea, cu motiv scris, si totusi trecea
    verde. Ce le tine exercitate e `DATORATE_DE_FIXTURA`, adica datele semanate de fixtura."""
    from core.test_limita_text_anaf import DATORATE_DE_FIXTURA
    lipsa = {"d205", "d390", "d710"} - set(DATORATE_DE_FIXTURA)
    assert not lipsa, ("tipuri scoase dintre cele DATORATE de fixtura — garda le va sari din nou, "
                       "iar trunchierea lor redevine neexercitata: %s" % sorted(lipsa))


# INCHISA 21.08.2026 - datoria state_plata. Statul se PERSISTA la emitere, cu amprenta
# (core/stat_plata_emis.py); corectia e al doilea exemplar, care il refera pe primul. Gardul viu NU
# mai e aici: cel de fata cauta `INSERT INTO state_plata` in sursa, adica ar fi trecut in clipa in
# care apare ORICE insert, orice ar scrie el. Comportamentul e pazit de core/test_stat_plata_emis.py
# (documentul emis nu se schimba cand se schimba datele sub el; divergenta se semnaleaza; verificarea
# nu scrie si nu emite singura corectia).


# [INCHISA 20.09.2026] Faza 1 a inceput: F1 etapele 1-2 au bifa (√ 20.09 in TESTE.md) + proba cap-coada
# `frontend_test/proba_f1_etape12.py` (register->firma->vector->preluare prin interfata, invarianti
# verificati in DB: Sdebit=Scredit, plan, parteneri, stoc, 3 salariati). Datoria „nu exista teste N3" e
# stinsa. Markerul xfail(strict) scos; asertiunea ramane ca gard: Sesiunea B are progres urmarit mecanic.
def test_datorie_staleness_sesiune_b_content():
    b = agenda.stare_sesiune_b()
    assert b is not None and b["etape_facute"] > 0


# [INCHISA 14.09.2026] Cele 8 coduri verificate la sursa - jarurile validatoarelor + RULARE pe XML
# mutat deliberat (D100/D119/D710) + validatorul public ANAF pentru BR-RO-100/110. Trei din opt erau
# gresite (A91b citat sub D300/D390, R17 sub D710, R15 sub D119) - corectate. Vezi DECIZII.md (42).
# Ce a ramas e o clasa NOUA, cu datoria ei mai jos: `test_datorie_coduri_d402_d301_necorelate`.
def test_datorie_reguli_validator_verificate_la_sursa():
    # Se inchide cand verificarea la sursa e consemnata in DECIZII.md (marker stabil, case-insensitive).
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "reguli validator verificate la sursa" in dz.lower()


# [INCHISA 16.09.2026] Cele 8 s-au lamurit PRIN RULARE — XML mutat deliberat, cu mutatia DOVEDITA
# in fisier inainte de a crede raspunsul. Ce a iesit: `R50` era de fapt `R29` (validatorul o spune
# verbatim); `R34` nu e o regula cu cod, e intervalul atributului, adica XSD; iar `R14`, `R39` si
# `R43` NU SUNT VERIFICATE DE VALIDATOR — trec `valid` cu valoarea rea in fisier —, dar sunt reguli
# reale, confruntate verbatim in `anaf_surse/structuraXML_D402_2022.pdf`. `R24.1` era CORECT, ii
# lipsea marca de formular `(D390)`. Deci verificarile noastre raman; ce era fals era ATRIBUIREA.
# Tabelul complet e in `core/test_coduri_validator.py`, langa clichetul devenit CRITERIU.
def test_datorie_coduri_d402_d301_necorelate():
    # Ramane ca proba: daca vreo citare noua necorelata ar reaparea, clichetul urca si asta cade.
    from core import test_coduri_validator as _tcv
    assert _tcv.PLAFON_NECORELATE == 0


# [17.5-A5] marcajul xfail(strict) scos: datoria e platita, cu proba; vezi DECIZII.md (17.5-A5). Motivul vechi: DATORIE 30.07.2026: R17/R28/R32 din D300/D394 au fost lasate bare ca RANDURI de declaratie, dedus din CONTEXT, nu verificat in structura oficiala a formularului
def test_datorie_d300_d394_randuri_vs_reguli_verificate():
    # [17.5-A5, AC643] INCHISA: inventarul celor 177 de citari R17/R28/R32 (docs/dovezi/17_5_A5/AC643_inventar_R17_R28_R32.tsv) le leaga de
    # formular / regula: in D300 sunt ATRIBUTE XML (randuri), in D394 / D398 / D301 / D101 / D119 / D208 / D710 sunt REGULI de validator.
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "d300/d394 randuri-vs-reguli verificate in structura oficiala" in dz.lower()
    # regresie activa: atributele D300 au randul formularului OPANAF 174/2026 (structura A10.0.0: R17 rd.17/19, R28 rd.30/32, R32 rd.34/36)
    from core.d300_randuri import rand_formular
    assert rand_formular("R17_2").startswith("rândul 19") and rand_formular("R28_2").startswith("rândul 31") \
        and rand_formular("R32_2").startswith("rândul 35"), (rand_formular("R17_2"), rand_formular("R28_2"), rand_formular("R32_2"))


# [17.5-A5] marcajul xfail(strict) scos: datoria e platita, cu proba; vezi DECIZII.md (17.5-A5). Motivul vechi: DATORIE 30.07.2026: formatul structura ANAF <formular> <versiune> nu e pazit mecanic. Fraza 'structura oficiala D300' apare identic in proza explicativa si in c
def test_datorie_gard_structura_absent():
    # [17.5-A5, AC644] INCHISA: gardul exista si lucreaza (core.temeiuri.incalcari_structura, core/test_temeiuri.py::test_citari_structura_anaf_canonice).
    tt = (pathlib.Path(__file__).resolve().parent / "test_temeiuri.py").read_text(encoding="utf-8")
    assert re.search(r"def test_\w*structura\w*\(", tt)
    # un nume de functie singur nu inchide datoria: gardul trebuie sa prinda citarea marcata fara versiune si sa admita forma canonica
    from core.temeiuri import incalcari_structura
    marcaj = "ANAF " + "structura"
    assert incalcari_structura("# %s D300 (anaf_surse/d300_struct_anaf.txt)" % marcaj)
    assert not incalcari_structura("# %s D300 A10.0.0 (anaf_surse/d300_struct_anaf.txt)" % marcaj)
    assert not incalcari_structura("# de verificat in structura oficiala D300")


# [INCHISA 06.08.2026] scara deducerii 20/25/30/35/45% (art.77 alin.4, 4+ = 45%) confirmata VERBATIM la MO in anaf_surse/cod_fiscal_227_2015_consolidat.html; codul foloseste 45%; nivel_sursa ridicat REDARE->MO. Vezi DECIZII.md.
def test_datorie_deducere_45pct_4plus_neconfirmat_la_mo():
    # Se inchide cand reverificarea la MO e consemnata in DECIZII.md (marker stabil, case-insensitive).
    # strict=True: cand devine adevarat, xpass -> pica -> semnaleaza sa scoti xfail-ul.
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "deducere 45% 4+ verificat in monitorul oficial" in dz.lower()


# [17.5-A5] marcajul xfail(strict) scos: datoria e platita, cu proba; vezi DECIZII.md (17.5-A5). Motivul vechi: DATORIE 02.08.2026 (art.77 alin.(12)-(13)): deducerea de 100 lei/copil e NECABLATA - copii_scoala nu e coloana pe salariati, niciun apelant real n-o trece >0, d
def test_datorie_deducere_copil_parinte_multi_angajatori():
    # [17.5-A5, AC645] INCHISA (fondul): CF art.77 alin.(10) lit.b), (12), (13) — 100 lei/copil inscris, unui singur parinte, pe documentul
    # de inscriere + declaratia parintelui beneficiar (la mai multi angajatori: si ca nu beneficiaza la altul); fara declaratie, nimic.
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "deducere copil parinte unic multi angajatori tratat" in dz.lower()
    import datetime as _dt
    from core import salarizare as _s
    zi = _dt.date(2026, 11, 1)
    cu = _s.deducere_personala(6000, copii_scoala=2, declaratie_copii=True, la_data=zi)
    fara = _s.deducere_personala(6000, copii_scoala=0, la_data=zi)
    assert cu["copii"] - fara["copii"] == 200, (cu, fara)
    with pytest.raises(ValueError, match="alin"):
        _s.deducere_personala(6000, copii_scoala=2, declaratie_copii=False, la_data=zi)
    assert _s.deducere_personala(6000, copii_scoala=2, declaratie_copii=True, functie_baza=False, la_data=zi)["copii"] == 0


# [INCHISA 06.08.2026] salariu_minim_luna() aplica art.77(3) (cea mai mica valoare din luna), verificat verbatim la MO + proba no-op D112 (byte-identic) - vezi DECIZII.md.
def test_datorie_cota_cea_mai_mica_valoare_din_luna():
    # Se inchide cand regula 'cea mai mica valoare in luna' e consemnata in DECIZII.md (marker stabil).
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "salariu minim cea mai mica valoare din luna tratat" in dz.lower()


def test_datorie_tichete_masa_zile_efectiv_lucrate():
    # Se inchide cand numarul de tichete = zile efectiv lucrate (CO/delegare/absente scad) e implementat
    # si consemnat in DECIZII.md (marker stabil, case-insensitive).
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "tichete masa zile efectiv lucrate din pontaj implementat" in dz.lower()


def test_datorie_cas_peste_plafon_vacanta():
    # Se inchide cand CAS pe excesul de vacanta e declarat corect in D112 si validat pe DUK, consemnat
    # in DECIZII.md (marker stabil, case-insensitive).
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "cas peste plafon vacanta declarat in d112 validat duk" in dz.lower()


# [17.5-A5] marcajul xfail(strict) scos: datoria e platita, cu proba; vezi DECIZII.md (17.5-A5). Motivul vechi: DATORIE 31.07.2026: doua citate literale la clusterul tichete confirmate din sursa SECUNDARA (noulcodfiscal.ro), NEreverificat verbatim pe legislatie.just.ro (p
def test_datorie_citate_literale_tichete_portal():
    # [17.5-A5, AC646] INCHISA: reconfirmate literal in forma consolidata a Portalului Legislativ din corpus (cod_fiscal_227_2015_consolidat.txt).
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "citate literale tichete reconfirmate verbatim pe portal" in dz.lower()
    from core import salarizare as _s
    cf = (pathlib.Path(__file__).resolve().parent.parent / "anaf_surse" / "cod_fiscal_227_2015_consolidat.txt").read_text(encoding="utf-8")
    assert "c) cheltuielile reprezentând tichetele de masă și vouchere de vacanță acordate de angajatori, potrivit legii" in cf
    assert "tichete culturale și tichete de creșă acordate de angajator" in cf   # lit.b) pct.3 (cheltuielile sociale)
    assert "prin deducerea din venitul brut a contribuțiilor sociale obligatorii aferente unei luni" in cf   # art.78 alin.(2) lit.a)
    for tip in ("masa", "vacanta"):
        assert "art.25(3)c" in _s.BILETE_VALOARE_TRATAMENT[tip]["temei"] and "art.78(2)a" in _s.BILETE_VALOARE_TRATAMENT[tip]["temei"], tip
    assert "art.25(3)b pct.3" in _s.BILETE_VALOARE_TRATAMENT["cultural"]["temei"]


@pytest.mark.xfail(strict=True, reason="DATORIE 31.07.2026: teste care ASERTEAZA valoarea GRESITA apara bugul si impiedica repararea (a patra aparitie a clasei azi): test_cm_cas_mereu_zero (cas=0 pe CM, REPARAT 31.07 prin unificarea CM -> test_cm_cas_25pct_uniform); test_coduri_75 (aserta carantina 07=75%, reparat 667f46d); precedente - FIX5 (tabelul avea 3700 la 2025, aparat pana la corectie) si gard cat.9 gdpr (test_gdpr_functional, fisier necolectat care parea acoperire). Un test scris pe presupunere nu verifica nimic. AMPLOARE MASURATA (inventar 31.07.2026): 114 teste asertaza o constanta fiscala - 29 CU temei (act+articol pe linie), 85 FARA. Dominant: cota TVA 21% hardcodata fara temei in ~15 module contabile (Legea 141/2025 citata doar in d394/d212); d212 e modelul (temei pe fiecare sectiune). NU e reparabil intr-un tur - plan separat, decis de Costin. DE FACUT: trecere SISTEMATICA peste toate testele care asertaza constante fiscale (cote/procente/valori), sa se verifice ca fiecare are TEMEIUL citat pe linie (act+articol). Se inchide cand trecerea e facuta si consemnata in DECIZII.md.")
def test_datorie_teste_care_apara_buguri():
    # Se inchide cand trecerea sistematica peste testele care asertaza constante fiscale (fiecare cu temei
    # citat) e facuta si consemnata in DECIZII.md (marker stabil, case-insensitive).
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "teste cu constante fiscale trecute sistematic cu temei citat" in dz.lower()


# [17.5-A5] marcajul xfail(strict) scos: datoria e platita, cu proba; vezi DECIZII.md (17.5-A5). Motivul vechi: DATORIE 31.07.2026 (ingustata 02.08): sub-randurile C2 infectocontagioase (cod 05, Rd.1.1-1.4 cu conditii D_12/data) nedefalcate, emise 0 (corect cat timp nu ex
def test_datorie_cm05_subrows_infectocontagioase():
    # [17.5-A5, AC648] INCHISA: Rd.1.1 (C2_111–C2_116) dupa codul bolii (D_12=35) si data acordarii (D_5), cu limitele din structura D112;
    # proba DUK J27.0.8 pe iunie 2026 (1 caz, 5 zile, 5 FNUASS, 1.000 lei) in docs/dovezi/17_5_A5/.
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "cm05 sub-randuri infectocontagioase defalcate duk" in dz.lower()
    from core.d112 import _c2_rd11
    assert _c2_rd11("05", 35, "01.06.2026") and _c2_rd11("05", 35, "24.10.2023") and _c2_rd11("05", 35, "02.11.2020")
    assert not _c2_rd11("05", 35, "23.10.2023") and not _c2_rd11("05", 35, "03.11.2020") and not _c2_rd11("05", 7, "01.06.2026")
    assert _c2_rd11("51", None, "30.10.2020") and not _c2_rd11("51", None, "29.10.2020") and not _c2_rd11("01", 35, "01.06.2026")


# [INCHISA 02.08.2026] CM4 plafon 12 sm implementat in _calcul_cm_core (venituri_lunare) - vezi DECIZII.md.
def test_datorie_cm_plafon_12sm():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "cm plafon 12 salarii minime aplicat in calcul_cm" in dz.lower()


# [INCHISA 07.08.2026] forma pre-141 a art.17(1) (75% uniform) obtinuta verbatim la MO (anaf_surse/oug_158_2005_pre_L141.html) + varianta datata in _VARIANTE_PROCENT_CM selectata pe data certificatului INITIAL (art.XI); probe pe granita 31 iulie / 1 august 2025 - vezi DECIZII.md.
def test_datorie_cm_art_xi_regim_initial():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "cm art xi regim dupa certificat initial verificat la sursa" in dz.lower()


# [INCHISA 13.08.2026] MF/D406 calculeaza amortizarea PE METODA (CF art.28 alin.6/7/8/8^1):
# core/d406_active.py rescris (liniara/degresiva/accelerata/superaccelerata) + golden pe fiecare
# metoda (core/test_d406_amortizare.py) + proba DUK pe tenant_013 - vezi DECIZII.md.
def test_datorie_mf_metode_amortizare():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "mf amortizare degresiva si accelerata calculate dupa metoda activului" in dz.lower()


# [INCHISA 02.08.2026] IMCA implementat in d101 (art.18^1) + probat DUK - vezi DECIZII.md.
def test_datorie_d101_imca():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "d101 imca impozit minim cifra de afaceri implementat si probat duk" in dz.lower()


# [INCHISA 06.08.2026] D394 reclasifica L->LS (nu mai arunca linia scutita catre RO CUI) + proba DUK multi-cota (21+11+scutit) - vezi DECIZII.md.
def test_datorie_d394_scutit_catre_cui_proba_duk():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "d394 linie scutita catre cui proba duk facuta" in dz.lower()


# [17.5-A5] marcajul xfail(strict) scos: datoria e platita, cu proba; vezi DECIZII.md (17.5-A5). Motivul vechi: DATORIE 31.07.2026: factura_pdf - fix-ul cota_tva None -> eroare (runda 1 B) presupune ca genereaza_pdf atinge linia INAINTE de alte campuri lipsa; testul verif
def test_datorie_factura_pdf_proba_pe_profil_real():
    # [17.5-A5, AC649] INCHISA: proba e regresie permanenta pe copia sintetica — factura reala F1A19 a firmei F1 (tenant_9049), profilul complet
    # al firmei, PDF generat si REDESCHIS (pagini, denumirea firmei, numarul facturii), iar fara cota TVA pe o linie: refuz numit inainte de
    # tiparire. Lungimea exacta a PDF-ului nu e prag.
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "factura_pdf probat pe profil real complet" in dz.lower()
    if not _db_ok():
        pytest.skip("baza de test indisponibila: proba PDF pe profilul real cere copia sintetica")
    from io import BytesIO
    from pypdf import PdfReader
    from core import factura_pdf, facturi_api, firma_profil_api
    with db.get_conn("tenant_9049") as conn:
        try:
            profil = firma_profil_api.citeste_profil(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM facturi WHERE numar=%s AND directie='emisa' ORDER BY id", ("F1A19",))
                gasit = cur.fetchone()
            assert gasit, "precondiție: factura F1A19 în copia sintetică"
            factura = facturi_api.detalii_factura(conn, gasit[0])
            pdf = PdfReader(BytesIO(factura_pdf.genereaza_pdf(profil, factura)))
            text = " ".join(p.extract_text() or "" for p in pdf.pages)
            nr = re.search(r"(\d+)$", str(factura.get("numar") or "F1A19")).group(1)
            assert len(pdf.pages) >= 1 and profil["nume"] in text and re.search(r"nr\.\s*%s\b" % nr, text), text[:300]
            factura["linii"][0]["cota_tva"] = None
            with pytest.raises(ValueError, match="(?i)tva"):
                factura_pdf.genereaza_pdf(profil, factura)
        finally:
            conn.rollback()


def test_datorie_d300_reverse_charge_manual_reconfirmat_mo():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "d300 reverse charge doar manual reconfirmat la sursa oficiala" in dz.lower()


# INCHISA 23.08.2026: analizatorul are acum fixturi known-good/known-bad
# (`core/test_verificator_izolare.py`, 8 fixturi, RED-proof pe bug-ul din 31.07).
# Marcajul xfail a fost SCOS - datoria e platita, nu amanata.
def test_datorie_verificatorul_nu_e_el_insusi_testat():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "analizatorul verificatorului are teste pe clasificare" in dz.lower()


@pytest.mark.xfail(strict=True, reason="DATORIE 03.08.2026 (cluster cote TVA->randuri | d300): achizitiile deductibile cu cota 9% (art.III Legea 141/2025) NU se pot declara AUTOMAT in D300 - structura v12.0.0 le pune la Rd.25.1 (R75), dar validatorul DUKIntegrator INSTALAT respinge R75 ('nu trebuie sa exista aici'); R76 e taxare inversa (Rd.27.4, legat de R72 prin R96.2/R96.3). Reparat in cluster: 11% deductibil mutat de la R74 (=19% legacy, marja 18-20%) la R23 (Rd.25, DUK valid); 9% deductibil scos din auto si semnalat pentru declarare MANUALA (altfel TVA de plata supraevaluata). Vechiul cod emitea R76 la 9% -> respins de DUK + pierdut din totalul R27. RAMAS: cand validatorul DUK instalat accepta R75 (sau se identifica randul deductibil 9% corect la sursa), 9% deductibil trece pe auto cu proba DUK. Se inchide cand 9% deductibil se emite automat pe un rand DUK-valid, cu proba, consemnat in DECIZII.md.")
def test_datorie_d300_9pct_deductibil_auto():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "d300 achizitii deductibile 9% emise automat pe rand duk valid" in dz.lower()


def test_datorie_d300_exigibilitate_tva_la_incasare():
    dz = (pathlib.Path(__file__).resolve().parent.parent / "DECIZII.md").read_text(encoding="utf-8")
    assert "d300 aplica exigibilitatea tva la incasare pentru firme pe regim" in dz.lower()


@pytest.mark.xfail(strict=True, raises=ValueError, reason="DATORIE [EXTERN] 02.10.2026 (D212 Etapa 3): venitul din activitati agricole impus pe NORMA (Subsectiunea a 4-a, CF art.107 alin.(2)) nu are loc in structura validatorului ANAF instalat - D212Validator.jar v9 (J13.0.1) e formularul pentru veniturile 2024: niciun atribut agricol, fara bifa114. d212.genereaza refuza numit (nu emite pe alta subsectiune, nu sare tacut). Se inchide cand ANAF publica validatorul pentru OPANAF 2736/2025 si generatorul emite subsectiunea agricola, DUK valid.")
def test_datorie_d212_venit_agricol_pe_norma():
    from core import d212, duk
    from core.common import Perioada
    xml, _ = d212.genereaza(None, None, Perioada(an=2025), {"cif": "1800101221144", "nume_c": "POPESCU ION",
                                                         "adresa_c": "Bucuresti", "agricol": [{"norma": 5000}]})
    assert duk.valideaza(xml, "d212", an=2025, luna=12, timeout=120).get("stare") == "valid"


@pytest.mark.xfail(strict=True, raises=ValueError, reason="DATORIE [EXTERN] 02.10.2026 (D212 Etapa 4): opțiunea pentru CAS sub 12 salarii minime (instrucțiunile OPANAF 2736/2025 pct.46.2, lit.B „Am realizat venituri sub plafonul minim și optez pentru plata CAS”) nu are căsuță în formularul validatorului ANAF instalat (J13.0.1 = formularul pentru veniturile 2024: D212Pdf Pdf_v8 are doar bifa_cas_real_1 (12-24 sm) și bifa_cas_real_2 (>= 24 sm)). d212.oblig_realizat refuză numit, în loc s-o declare pe A1. Se închide când ANAF publică validatorul pentru OPANAF 2736/2025 și generatorul emite opțiunea, DUK valid.")
def test_datorie_d212_optiune_cas_sub_12_sm():
    from core import d212, duk
    from core.common import Perioada
    xml, _ = d212.genereaza(None, None, Perioada(an=2025), {"cif": "1800101221144", "nume_c": "POPESCU ION",
                                                         "adresa_c": "Bucuresti", "optiune_cas": 1,
                                                         "cap11": d212.cap11_sistem_real(30000, 10000)})
    assert duk.valideaza(xml, "d212", an=2025, luna=12, timeout=120).get("stare") == "valid"


@pytest.mark.xfail(strict=True, raises=ValueError, reason="DATORIE [EXTERN] 03.10.2026 (D212 Etapa 5c-2b): CASS pe pensiile din străinătate datorată în România (de la veniturile lunii august 2025, CF art.155 alin.(1) lit.a^2) se declară în Subsecțiunea a 3-a a Secțiunii 2 (instrucțiunile OPANAF 2736/2025 pct.41), pe care formularul validatorului ANAF instalat (J13.0.1, D212Pdf Pdf_v8) n-o are. d212.cap14_sectiune refuză numit. Se închide când ANAF publică validatorul pentru OPANAF 2736/2025 și generatorul emite secțiunea, DUK valid.")
def test_datorie_d212_cass_pensii_strainatate():
    from core import d212, duk
    from core.common import Perioada
    xml, _ = d212.genereaza(None, None, Perioada(an=2025), {"cif": "1800101221144", "nume_c": "POPESCU ION", "adresa_c": "Bucuresti",
                                                         "strainatate": [{"tara": "DE", "categ_venit": 2020, "venit_brut": 60000,
                                                                          "nr_luni": 12, "luni_cass_ro": 5}]})
    assert duk.valideaza(xml, "d212", an=2025, luna=12, timeout=120).get("stare") == "valid"


@pytest.mark.xfail(strict=True, raises=ValueError, reason="DATORIE [EXTERN] 03.10.2026 (D212 Etapa 5a): CASS reținută de plătitori pe veniturile art.155 alin.(1) lit.c)-h) mai mare decât CASS datorată dă „diferența stabilită în minus” (instrucțiunile OPANAF 2736/2025 pct.52.1.11), dar formularul validatorului instalat (J13.0.1) n-are rândul la Subsecțiunea 2.2. d212.oblig_realizat refuză numit. Se închide când validatorul pentru OPANAF 2736/2025 are rândul și generatorul îl emite, DUK valid.")
def test_datorie_d212_cass22_retinuta_peste_datorata():
    from core import d212, duk
    from core.common import Perioada
    xml, _ = d212.genereaza(None, None, Perioada(an=2025), {"cif": "1800101221144", "nume_c": "POPESCU ION", "adresa_c": "Bucuresti",
                                                         "venituri": [{"categ_venit": 1015, "venit_brut": 40000}],
                                                         "alte_cass": {"cass_retinuta": 3000}})
    assert duk.valideaza(xml, "d212", an=2025, luna=12, timeout=120).get("stare") == "valid"


# ── [06.10.2026] Parcurgerea g11/g08/g09 (comanda Costin: „doar constatări, fără reparații”). Defectele verificabile
# mecanic intră aici, ca afirmație a comportamentului CORECT, nereparate; dovezile (capturi, cereri, jurnale) stau în
# ZIP-ul parcurgerii, iar restul constatărilor în GARZI 06.10.2026 („Parcurgerea g11/g08/g09”).
# [07.10.2026] C1, C2, C7 REPARATE (comanda Costin) — datoriile lor au devenit teste permanente: `core/test_text_structurat.py`,
# `core/test_coada_corp_unic.py`, `core/test_chei_unice.py`. [07.10.2026] C5 și C6 REPARATE (comanda Costin), cu clasa: testele
# permanente `core/test_raspuns_citit.py` și `core/test_formulare_operatiuni_campuri.py::test_bifele_serverului_se_cer_explicit_da_nu`.


# ── [07.10.2026] Termenele de depunere nesursate (găsite la C11: bilanțul în coadă dădea 500 „scadenta: lipsește luna sau trim”).
# Coada nu mai cade — pune perioada de raportare („anul 2025”) în locul unui termen ghicit —, dar termenul lipsește. Ratchetul de
# mai jos oprește CREȘTEREA listei; datoria cere golirea ei, tip cu tip, cu textul legii.
# [deficiența 493, lotul 12] 12 tipuri sursate (core/scadente.py `_ANUALE` + TEMEI_TERMEN); rămân 17, fiecare cu motivul în xfail-ul de jos.
# [26.10.2026, lotul 13, deficiența 660] 17 -> 11: D200, D201, D220, D221, D223, D600 au ieșit din dispecer (formulare înlocuite de Declarația
# unică, `declaratii_api.FORMULARE_INLOCUITE`, CF art.122 alin.(1)) — nu mai sunt tipuri de depus, deci nici datorie de termen
_FARA_TERMEN_07_10 = {"d106", "d130", "d169", "d169n", "d213", "d214", "d216", "d393", "d403", "d407", "d603"}


def _fara_termen():
    from core import declaratii_api, scadente
    # [17.5-A5, AC749] D114 e semestrială (luna 6 / 12, termenul 25 a lunii următoare semestrului): perioada ei se dă ca luna 6
    kw = {"lunar": {"luna": 8}, "trimestrial": {"trim": 3}, "semestrial": {"luna": 6}}
    return {t for t, (p, _f) in declaratii_api.DECLARATII.items() if not scadente.are_termen(t, 2025, **kw.get(p, {}))}


def test_niciun_tip_nou_fara_termen_de_depunere():
    """RATCHET: un tip nou în dispecer vine cu termenul lui sursat (scadente._data_nominala). MUTAȚIE: termenul S1003 scos -> pică."""
    assert sorted(_fara_termen() - _FARA_TERMEN_07_10) == []


@pytest.mark.xfail(strict=True, reason="DATORIE 07.10.2026, redusă la 493 (23.10.2026) de la 29 la 17 tipuri și la 660 (26.10.2026, lotul 13) la 11 (temei neverificat: termenul de depunere): termen pe EVENIMENT, nu pe perioadă — D106 (OPANAF 1292/2014: „până la data de 25 a lunii următoare aprobării repartiției profitului”), D169 (Legea 287/2009 art.780 alin.(1): „în termen de o lună de la data încheierii”), D213 (OPANAF 216/2023: „în maximum 10 zile de la data transferului”); NEGĂSIT în corpus — D169n, D214, D603; [lotul 13, 660] formularele preluate de D212 (D200, D201, D600, D220, D221, D223) au ieșit din dispecer; temei de reconfirmat — D130 (impozitul la țiței nu mai e în CF 227/2015), D393 (CF art.324 alin.(6), suspendat până la 31.12.2026 de OUG 115/2023 art.LXII), D403 (ordinul formularului lipsește), D216 (CF art.500^3 alin.(2): 30 septembrie la clădiri, 31 decembrie la autoturisme — două termene pe un formular), D407 (CPF art.61^2 alin.(2): termenele se aprobă prin ordin comun ANAF–ASF, absent). Coada le etichetează cu perioada de raportare („anul 2025”)")
def test_datorie_toate_tipurile_au_termen_sursat():
    assert sorted(_fara_termen()) == []


@pytest.mark.xfail(strict=True, reason="DATORIE 07.10.2026 (decizia Costin, „Deciziile 07.10” pct.1: „nu acum … tema intră în registrul de restanțe”): stocul cantitativ-valoric la preț de vânzare (371/378/4428 pe articol, descărcarea adaosului și a TVA neexigibile la fiecare ieșire) și evaluarea la cost FIFO nu există; Date firmă le arată „nesuportat încă” și le refuză la salvare (`metoda_stoc.NESUPORTATE`)")
def test_datorie_stoc_cantitativ_la_pret_de_vanzare_si_fifo():
    from core import metoda_stoc
    assert metoda_stoc.NESUPORTATE == {}


# [lotul 11, K] DATORIA 21.10.2026 (subagentul b, găsită la 449) ÎNCHISĂ în același lot: emiterea primește acum subcodurile NC ale
# cerealelor (HG 1/2016 pct.109 alin.(7): 1001 Grâu și meslin ...; `facturi_api` verifică pe `produse_api.coduri_331()`, iar lista `C331`
# a ecranului de emitere vine din aceeași sursă). Testul a trecut din xfail (XPASS strict) în regresie permanentă.
def test_datorie_factura_emisa_cu_cereale_poarta_codul_nc():
    import io as _io
    from core import facturi_api, tenant_provisioning as _tp
    if not _db_ok():
        pytest.skip("DB indisponibil")
    sch = "efemer_datorie_cereale_nc"
    with db.get_conn() as c:
        try:
            with c.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % sch)
                cur.execute(_tp.parametrizeaza_template(_io.open("tenant_template.sql", encoding="utf-8").read(), sch))
                cur.execute("SET LOCAL search_path TO %s, public" % sch)   # pe tranzacție: nu rămâne pe conexiunea din pool (core/test_lot10_search_path_pool.py)
                cur.execute("INSERT INTO firma_profil (id, nume, cui, platitor_tva, forma_juridica, capital_subscris, serie_factura) "
                            "VALUES (1, 'CAT SRL', '14399840', true, 'SRL', 200, 'CAT')")
            r = facturi_api.creeaza_factura(c, "G1", "2026-10-16", "emisa", [{"descriere": "Grâu", "um": "kg", "cantitate": 1000,
                                            "pret_unitar": 1, "cota_tva": 0, "categorie_tva": "taxare_inversa"}],
                                            tert_nume="CLIENT SRL", tert_cui="18547290", categorie_331="1001")
            assert r["factura_id"]
        finally:
            c.rollback()
