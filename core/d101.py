# -*- coding: utf-8 -*-
"""core/d101.py — D101 (Declaratie privind impozitul pe profit).

REFACUT A DOUA OARA, COMPLET, 16.07.2026, direct din D101Validator.jar (v8,
namespace mfp:anaf:dgti:d101:declaratie:v10), atribute + mesaje de eroare
extrase din constant pool-ul clasei Identificare.

PRIMA REFACERE (aceeasi zi) fusese gresita in executie, nu in decizie: structura
veche (P1-P53) ERA cea corecta (confirmata acum in validator), dar fusese
inlocuita cu P1-P16 inventat din cap, crezand gresit ca era formularul de grup
fiscal (D101G). Namespace-ul v10 si Data_I/Data_S erau deja corecte in prima
refacere - pastrate aici.

Structura reala <declaratie101>:
  Flag-uri pe radacina (toate "0" implicit, fara conditii suplimentare):
    d_rec, d_recN, d_reg, d_reglem, d_anulare, d_succ, d_grup, d_prof, d_alte
  Date obligatorii: Data_I (inceput exercitiu), Data_S (sfarsit exercitiu),
    an_i, luna_i (derivate din Data_I), an, luna (derivate din Data_S)
  Identificare: cif, den, adresa, telefon, email, caen
  Declarant: nume_declar, prenume_declar, functie_declar
  temei (daca d_anulare=1), Stat_rezid, nr_evid, totalPlata_A

  Corpul real = P1..P53, conform OPANAF (anaf_surse/d101_struct_anaf.txt); formulele
  (sume pe grupe, checksums, comparatia P46/P47/P48, P52/P53 mutual-exclusive etc.) sunt
  implementate si VERIFICATE field-by-field la sursa in calcul_d101 (audit tura 25, DUK + gard).
  NU se duplica mapping-ul aici: un "P1-P16 din cap", divergent de cod, scris candva in acest
  docstring, a fost exact hazardul infirmat la d394 (comentariu-credinta). Sursa e autoritatea.
"""
from __future__ import annotations

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Declarație privind impozitul pe profit'

from core.common import text_anaf as _t, alege_varianta as _av, Temei as _Tm, LIMITE_TEXT_ANAF as _LIM  # +versionare +limite text
from core.common import ancoreaza as _anc
from core.identitate import valideaza_cui as _valideaza_cui  # T1 (10.08.2026): checksum CUI firma, sursa canonica (read-only)
from datetime import date as _date_v
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
import re
from core import repo_d101 as _repo

NS = "mfp:anaf:dgti:d101:declaratie:v10"



def _cota_profit(an):
    """Cota impozitului pe profit (procent întreg) pentru anul declarației: registrul unic (`common.COTE["impozit_profit"]`, CF art.17),
    la 1 ianuarie a anului — data după care `_scadenta` alege și ea regula anului. [R3a, 11.10.2026] Până atunci, `COTA_STANDARD = 16`
    ancorat aici dubla intrarea din registru (și `d101g` o mai scria o dată)."""
    from core import common as _c
    return _c.cota("impozit_profit", _date_v(an, 1, 1))[0] * 100

# ============================================================
#  IMCA - impozit minim pe cifra de afaceri (CF art.18^1). Verificat VERBATIM la sursa:
#  anaf_surse/cod_fiscal_227_2015_consolidat.html, art.18^1. VT/Vs/I/A sunt determinate de contabil
#  si primite ca intrari (I=investitii, A=amortizarea acestora). d101 avea deja comparatia P46/P47/P48
#  (alin.5); aici se ADAUGA CALCULUL IMCA (P47) + eligibilitatea, care lipseau (graf_temei: obligatie noua).
# ============================================================
PRAG_IMCA_EUR = _anc("d101.PRAG_IMCA_EUR", Decimal("50000000"), _Tm(   # cifra de afaceri an precedent
    "CF", art="18^1", alin="1", data_in="2024-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html",
    text_citat="care înregistrează în anul precedent o cifră de afaceri de peste 50.000.000 euro",
    lant_acte="art.18^1 introdus de Legea 296/2023 art.III pct.2; alin.(17): se aplică până la 31.12.2026 inclusiv"))


def datoreaza_imca(vt, vs, curs_eur):
    """True daca firma datoreaza IMCA: cifra de afaceri a anului precedent (= VT - Vs, art.18^1 alin.(1))
    depaseste 50.000.000 euro, la cursul de la inchiderea exercitiului financiar. TEMEI: CF art.18^1 alin.(1)."""
    c = Decimal(str(curs_eur))
    if c <= 0:
        raise ValueError("cursul euro trebuie să fie mai mare decât zero")
    cifra_afaceri_lei = Decimal(str(vt)) - Decimal(str(vs))
    return (cifra_afaceri_lei / c) > PRAG_IMCA_EUR


# Cota IMCA, versionata pe anul fiscal (tiparul cota() pe cod, ca _VARIANTE_SCADENTA): Temei INLINE pe fiecare
# valoare -> sursat pt scanul de constante. 1% de la anul fiscal 2024 (Legea 296/2023 introduce art.18^1);
# 0,5% pentru anul fiscal 2026 (OUG 89/2025, MO 1203/24.12.2025 - reducerea de la 1% la 0,5%; aplicare pana la
# 31.12.2026). Verificat la sursa: anaf_surse/cod_fiscal_227_2015_consolidat.txt art.18^1 + ghid imca-2026-cota-05-la-suta.md.
_VARIANTE_COTA_IMCA = [
    ("2024-01-01", Decimal("0.01"), _Tm("Legea", 296, 2023, art="18^1", alin="3", nivel_sursa="MO", de_cine="Code/Costin", verificat_la="2026-09-23")),
    ("2026-01-01", Decimal("0.005"), _Tm("OUG", 89, 2025, art="18^1", alin="16", nivel_sursa="MO", de_cine="Code/FiscalOS", verificat_la="2026-10-01")),
    # [FiscalOS §3] art.18^1 alin.(17): IMCA se aplica PANA LA 31.12.2026 inclusiv (sau ultima zi a
    # anului fiscal modificat care se incheie in 2027); de la 2027 INCETEAZA (cota 0), nu continua implicit.
    ("2027-01-01", Decimal("0"), _Tm("OUG", 89, 2025, art="18^1", alin="17", nivel_sursa="MO", de_cine="Code/FiscalOS", verificat_la="2026-10-01")),
]


def impozit_minim_cifra_afaceri(vt, vs, i, a, an):
    """IMCA = cota x (VT - Vs - I - A); daca formula da valoare negativa -> 0 (art.18^1 alin.(3)-(4)).
    COTA e versionata pe anul fiscal (_VARIANTE_COTA_IMCA): 1% pana in 2025 (art.18^1 alin.3), 0,5% pentru
    anul fiscal 2026 (OUG 89/2025, MO 1203/24.12.2025). VT=venituri totale; Vs=venituri care se scad (alin.3);
    I=investitii; A=amortizarea acestora. TEMEI: CF art.18^1 alin.(3)-(4) + OUG 89/2025."""
    baza = Decimal(str(vt)) - Decimal(str(vs)) - Decimal(str(i)) - Decimal(str(a))
    cota, _ = _av(_VARIANTE_COTA_IMCA, _date_v(int(an), 1, 1))   # 1% / 0,5% (2026), versionata pe an
    imca = cota * baza
    return _i(imca) if imca > 0 else 0


def _esc(v):
    from xml.sax.saxutils import quoteattr
    return quoteattr(str(v if v is not None else ""))


#: Prefixul avertismentului „cheltuiala cu impozitul ramasa nededusa" (rd.23). E o CONSTANTA a
#: modulului, nu o bucata de proza repetata in gard: asa aserttiunea se ancoreaza pe ceva ce
#: modulul DECLARA, iar reformularea mesajului nu strica gardul si nici nu-l face sa treaca degeaba
#: (METODA §23 — structura, nu text).
PREFIX_AVERT_691 = "D101 rd.23: "
#: [17.5-Z4, AC882] urma rândului 23 completat de contabil (nu e un semnal de corectat: ajustarea făcută nu se mai cere o dată)
PREFIX_TRASABILITATE_691 = "D101 rd.23 (urma calculului): "


def _i(x):
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass
class RezultatD101:
    an: int
    prof: dict = field(default_factory=dict)
    P: dict = field(default_factory=dict)
    total_plata_a: int = 0
    cod_obligatie: str = "103"
    d_grup: int = 0
    avertismente: list = field(default_factory=list)
    # [lotul 11, C77] rectificativa: `core.rectificativa.aplica` (d_rec în XML, textul de pe ecran, depunerea pe care s-a sprijinit)
    d_rec: int = 0
    rectificativa: object = None
    depunere_anterioara_nr: object = None
    # [17.5-K59, AC439] rezumatul pasului 2: din ce e făcută cifra (rd.1–5, ajustări, rd.40, rd.41, rd.50, rd.52 / rd.53), cu sursa fiecăreia
    sinteza: list = field(default_factory=list)
    chelt_impozit_691: int = 0
    d177: dict = field(default_factory=dict)   # [17.5-K59, AC444] suma maximă redirecționabilă prin D177, cu sursa și scăderile


def sinteza_d101(res):
    """[17.5-K59, AC439] Rezumatul D101 pe rândurile formularului (OPANAF 206/2025), în lei, cu sursa fiecărei cifre. PURĂ."""
    from core.pdf_util import bani as _b
    P = res.P
    g = lambda k: int(P.get(k, 0) or 0)
    venituri, cheltuieli = g("P1") + g("P4"), g("P2") + g("P5")
    linii = ["Venituri %s, cheltuieli %s (rd.1 + rd.4, rd.2 + rd.5; din notele validate ale anului %d): rezultat contabil %s."
             % (_b(venituri, "lei"), _b(cheltuieli, "lei"), res.an, _b(venituri - cheltuieli, "lei")),
             "Profit impozabil (rd.40): %s, după ajustările fiscale ale anului (Registrul de evidență fiscală și formularul)." % _b(g("P40"), "lei"),
             "Impozit pe profit (rd.41): %s; impozit datorat după credite și scutiri (rd.48): %s." % (_b(g("P41"), "lei"), _b(g("P48"), "lei")),
             "Impozit declarat pentru anul %d prin D100 (rd.50): %s." % (res.an, _b(g("P50"), "lei"))]
    if g("P53"):
        linii.append("Diferență de recuperat (rd.53): %s." % _b(g("P53"), "lei"))
    else:
        linii.append("Diferență de plată (rd.52): %s." % _b(g("P52"), "lei"))
    return linii


def plafon_d177(res, cifra_afaceri, la_data):
    """[17.5-K59, AC444] Suma maximă redirecționabilă prin D177 din D101 (CF art.25 alin.(4) lit.i), OPANAF 3562/2024): plafonul =
    min(0,75% din cifra de afaceri; 20% din impozitul pe profit, rd.41), minus creditul de sponsorizare scăzut deja în D101 (rd.43.1),
    niciodată sub zero. -> {cifra_afaceri, impozit, limita_ca, limita_impozit, plafon, credit_folosit, ramas} (lei, întregi)."""
    from core import sponsorizari as _sp
    imp = _i(res.P.get("P41", 0) or 0)
    p = _sp.plafon_credit(cifra_afaceri or 0, imp, la_data=la_data)
    credit = _i(res.P.get("P431", 0) or 0)
    return {"cifra_afaceri": str(cifra_afaceri or 0), "impozit": imp, "limita_ca": str(p["limita_ca"]), "limita_impozit": str(p["limita_impozit"]),
            "plafon": str(p["plafon"]), "credit_folosit": credit, "ramas": str(max(Decimal(str(p["plafon"])) - credit, Decimal("0")))}


# Campurile P de INTRARE: baza contabila (P1,P2,P4,P5 - din pull) + ajustari fiscale (restul,
# introduse de contabil prin `manual`, default 0). Campurile derivate NU sunt intrari - se
# CALCULEAZA din formulele oficiale (OPANAF 206/2025). Un typo intr-o cheie manual e respins.
_P_INTRARI = {
    "P1", "P2", "P4", "P5",
    "P8", "P081", "P082", "P083", "P084", "P9", "P91",
    "P11", "P111", "P112", "P113", "P12", "P121", "P122", "P13", "P14", "P141", "P15", "P151",
    "P17", "P171", "P172", "P173", "P18", "P19", "P20",
    "P23", "P24", "P25", "P26", "P27", "P28", "P29", "P30", "P31", "P32", "P33",
    "P36", "P37", "P38", "P39", "P39a",
    "P412", "P421", "P4221", "P4222", "P423", "P4231", "P431", "P432", "P43a",
    "P44", "P45", "P46", "P47", "P49", "P50", "P51",
}
# Randurile PRINCIPALE P1..P53 (numar intreg) - checksum totalPlata_A le insumeaza pe TOATE,
# NU si sub-randurile 'din care' (P081, P411, P421...) sau cele cu litera (P38a, P39a, P40a, P43a).
# OPANAF 206/2025 poz.20: "totalPlata_A = suma(P1 la P53) (nu se insumeaza rd. de sub rd. 'din care')".
_P_MAIN = ["P%d" % n for n in range(1, 54)]

# Nomenclator tip impozit pe profit (anaf_surse/d101_struct_anaf.txt poz.e; OPANAF 206/2025):
# cod_obligatie=(102,103,104,105); orice alta valoare -> DUK "nu se afla in lista".
_COD_OBLIGATIE_D101 = {"102", "103", "104", "105"}

# Randuri de INTRARE cu regula explicita "Pn>=0" in sursa (col. Validari). NU includem P23..P33
# (cheltuieli nedeductibile: N(15) FARA constrangere de semn in validator) - le-am respinge desi
# DUK le accepta; nici derivatele (P3,P7,P22...), care se calculeaza, nu se introduc.
_NENEG_D101 = ("P1", "P2", "P4", "P5", "P081", "P082", "P083", "P084", "P91",
               "P111", "P112", "P113", "P121", "P122", "P13", "P151",
               "P171", "P172", "P173", "P18", "P19", "P20",
               "P36", "P37", "P38", "P39", "P39a", "P412", "P421",
               "P4221", "P4222", "P4231", "P43a", "P46", "P47", "P49")

# Rand parinte "din care" >= suma sub-randurilor furnizate. Doar parintii care sunt INTRARI
# (P422/P423 se DERIVA ca suma sub-randurilor -> egalitate mereu, nu se verifica).
_SUBTOTAL_D101 = {
    "P8": ("P081", "P082", "P083", "P084"),
    "P9": ("P91",),
    "P11": ("P111", "P112", "P113"),
    "P12": ("P121", "P122"),
    "P14": ("P141",),
    "P15": ("P151",),
    "P17": ("P171", "P172", "P173"),
}


def _erori_valori_p(g, P, cifra_afaceri=None):
    """Verificari PRE-DUK pe VALORILE fiscale furnizate de contabil (manual). Sursa reguli:
    anaf_surse/d101_struct_anaf.txt (col. Validari). Prinde INAINTE de DUK, cu motivul exact:
      (1) non-negativitate pe randurile cu regula "Pn>=0" (ex. P36<0 -> DUK regula P36>=0);
      (2) rand parinte "din care" >= suma sub-randurilor (ex. P8 < P081.. -> DUK regula R41);
      (3) V1-V7: plafoane pe credite fiscale / sponsorizare / reduceri de impozit.
    NU reimplementeaza checksum-urile de calcul (P3,P7,P16... sunt CALCULATE de app, nu introduse),
    nici V8 (P48 e derivat, mereu = P481 sau P482). g = citire intrare; P = randuri calculate."""
    erori = []
    for k in _NENEG_D101:
        if g(k) < 0:
            erori.append("D101: %s = %d < 0 (DUK regula %s>=0). Corectează valoarea în declarație." % (k, g(k), k))
    for parinte, copii in _SUBTOTAL_D101.items():
        suma = sum(g(c) for c in copii)
        if g(parinte) < suma:
            erori.append("D101: %s = %d < suma sub-rândurilor %s = %d (DUK regula %s>=%s)." % (
                parinte, g(parinte), "+".join(copii), suma, parinte, "+".join(copii)))
    P41, P42, P43 = P["P41"], P["P42"], P["P43"]
    P422, P423 = P["P422"], P["P423"]
    _plaf_v5 = _i(Decimal(P41 - P42) * Decimal("0.20"))
    verif = [
        ("V1", "P39a", g("P39a"), g("P39"), "P39a<=P39"),
        ("V2", "P421", g("P421"), P41, "P421<=P41"),
        ("V3", "P422", P422, P41 - g("P421"), "P422<=P41-P421"),
        ("V4", "P423", P423, P41 - g("P421") - P422, "P423<=P41-P421-P422"),
        ("V5", "P43", P43, _plaf_v5, "P43<=20%*(P41-P42)"),
        ("V6", "P44", g("P44"), P41 - (P42 + P43), "P44<=P41-(P42+P43)"),
        ("V7", "P45", g("P45"), P41 - (P42 + P43 + g("P44")), "P45<=P41-(P42+P43+P44)"),
    ]
    for cod, camp, val, plafon, expr in verif:
        if val > plafon:
            erori.append("D101: %s = %d > plafon %d (DUK regula %s: %s)." % (camp, val, plafon, cod, expr))
    # [V5-bis sponsorizare 16.08] Creditul de sponsorizare (CF art.25 alin.(4) lit.i) = limita DUBLA:
    # min(0.75%% x cifra de afaceri; 20%% x impozit). DUK verifica DOAR 20%% (V5); adaugam 0.75%% CA.
    # CA = SUM(cont 70x) = cifra de afaceri neta (>= CA reala, care scade reducerile 709) -> gard SOLID
    # (fara fals-pozitive). Activ doar cand CA e cunoscuta din balanta (calea pull).
    if cifra_afaceri is not None:
        _plaf_v5b = _i(Decimal(str(cifra_afaceri)) * Decimal("0.0075"))
        if P43 > _plaf_v5b:
            erori.append("D101: P43 (sponsorizare) = %d > plafon %d (V5-bis: limita 0.75%% din cifra de "
                         "afaceri %d, CF art.25 alin.(4) lit.i - limita dublă min(0.75%% CA; 20%% impozit); "
                         "DUK verifică doar 20%%)." % (P43, _plaf_v5b, _i(Decimal(str(cifra_afaceri)))))
    return erori



# Scadenta platii D101 = regula de STRUCTURA versionata pe an (tiparul cota() pe cod, PAS 2). Valorile urmeaza
# validatorul OFICIAL DUKIntegrator (R17) SI sunt legal corecte pe 2022-2025 - temeiul real (verificat 03.08.2026):
#   2022-2025 -> 25 iunie (LL+6): OUG 153/2020 art.I alin.(13) lit.a) "prin derogare de la art.41 si 42 din Codul
#     fiscal, termenul pentru depunerea declaratiei anuale privind impozitul pe profit... este pana la data de 25
#     iunie inclusiv a anului urmator", aplicabil pentru anii fiscali 2021-2025 (art.VI). MO 817/04.09.2020.
#   2026+ -> 25 martie (LL+3): art.42(1) CF baza (Legea 227/2015), dupa incheierea schemei OUG 153/2020. E si ce
#     cere jar-ul DUK instalat azi. NOTA (decizie Costin 03.08.2026): OUG 8/2026 art.6 pct.12 (MO 147/25 feb 2026)
#     muta termenul de baza la 25 iunie PERMANENT de la anul fiscal 2026; jar-ul instalat inca cere martie, iar
#     D101 pt fiscal 2026 se depune in 2027 - ANAF actualizeaza validatorul pana atunci (nu e conflict de fond).
#     Cand jar-ul trece la iunie, probele DUK pe an=2026 (test_imca_d101_duk_valid) vor pica -> semnal sa treci
#     _scadenta_2026 la LL+6. Vezi DECIZII.md 03.08.2026.
def _scadenta_2022(an):
    """an Data_S 2021-2025 -> 25 IUNIE (LL+6): OUG 153/2020 art.I alin.(13) lit.a), derogare de la art.41-42 CF,
    aplicabil 2021-2025 (art.VI). Legal corect SI DUK-valid. Confirmat 03.08.2026 la sursa (MO 817/04.09.2020)."""
    ll, scad_an = 12 + 6, an + 1
    if ll > 12:
        ll -= 12
    return ll, scad_an


def _scadenta_2026(an):
    """an Data_S >= 2026 -> 25 IUNIE (LL+6). [07.10.2026] Semnalul anunțat mai sus a venit: validatorul D101 PUBLICAT (instalat
    07.10.2026, `anaf_surse/duk_instalat.json`) cere iunie pe 2026 (martie = „Err R17 Scadenta platii”), iar temeiul e în MO:
    OUG 8/2026 art.6 pct.12 (MO 147/25.02.2026) modifică CF art.42 alin.(1): „Contribuabilii au obligația să depună o
    declarație anuală privind impozitul pe profit până la data de 25 iunie inclusiv a anului următor” (anaf_surse/oug_8_2026.txt).
    Același termen ca `core/scadente.py` (d101). Era LL+3 (martie), pe validatorul vechi — DECIZII.md 03.08.2026 / 07.10.2026."""
    ll, scad_an = 12 + 6, an + 1
    if ll > 12:
        ll -= 12
    return ll, scad_an


_VARIANTE_SCADENTA = [
    ("2022-01-01", _scadenta_2022, _Tm("OUG", 153, 2020, art="I", alin="13", lit="a", nivel_sursa="MO", de_cine="Costin", verificat_la="2026-08-03")),
    ("2026-01-01", _scadenta_2026, _Tm("OUG", 8, 2026, art="6", nivel_sursa="MO", de_cine="Code", verificat_la="2026-10-07")),
]


def _scadenta(an):
    """Scadenta platii (luna, an), DISPECER pe an - varianta de regula valabila pentru anul declaratiei."""
    fn, _ = _av(_VARIANTE_SCADENTA, _date_v(an, 1, 1))
    return fn(an)


def plafon_rezerva(profit, rezerva):
    baza = Decimal(str(profit)) + Decimal(str(rezerva.get("chelt_impozit") or 0))
    disponibil = Decimal(str(rezerva.get("capital") or 0)) * Decimal(".20") - Decimal(str(rezerva.get("rezerva_existenta") or 0))
    return max(0, min(_i(baza * Decimal(".05")), _i(disponibil)))


def calcul_d101(prof, an, intrari=None, cota=None, d_grup=0, cod_obligatie="103", imca=None, rezerva=None,
                cifra_afaceri=None, profit_art18=None):
    """Reconstruit 01.08.2026 pe FORMULARUL OFICIAL (OPANAF 206/2025, D101_A600 v10,
    anaf_surse/d101_struct_anaf.txt). `intrari` = dict cu campurile P de intrare (P1,P2,P4,P5 din
    contabilitate + ajustari fiscale din manual). Numerotarea inventata anterioara (p11=impozit) a
    DISPARUT: fiecare P corespunde randului oficial. Campurile derivate se calculeaza din formule."""
    I = dict(intrari or {})
    necunoscute = [k for k in I if k not in _P_INTRARI]
    if necunoscute:
        raise ValueError("D101 intrări necunoscute: %s (permise: %s)" % (sorted(necunoscute), sorted(_P_INTRARI)))
    cod_obligatie = str(cod_obligatie)
    if cod_obligatie not in _COD_OBLIGATIE_D101:
        raise ValueError("D101: tipul de impozit pe profit (%s) nu e acceptat de validatorul ANAF; tipurile acceptate: %s. "
                         "Corectează tipul de impozit pe profit." % (cod_obligatie, sorted(_COD_OBLIGATIE_D101)))
    cota = Decimal(str(cota if cota is not None else _cota_profit(an)))
    g = lambda k: _i(I.get(k, 0))

    P = {}
    # --- Venituri/cheltuieli, rezultat brut (rd.1-10) ---
    P["P1"] = g("P1")                                   # Venituri din exploatare
    P["P2"] = g("P2")                                   # Cheltuieli de exploatare
    P["P3"] = P["P1"] - P["P2"]                         # P3=P1-P2 (rezultat exploatare)
    P["P4"] = g("P4")                                   # Venituri financiare
    P["P5"] = g("P5")                                   # Cheltuieli financiare
    P["P6"] = P["P4"] - P["P5"]                         # P6=P4-P5 (rezultat financiar)
    P["P7"] = P["P3"] + P["P6"]                         # P7=P3+P6 (rezultat brut)  [R38]
    P["P8"] = g("P8")                                   # Elemente similare veniturilor
    P["P9"] = g("P9")                                   # Elemente similare cheltuielilor
    P["P10"] = P["P7"] + P["P8"] - P["P9"]              # P10=P7+P8-P9
    if rezerva is not None:
        plafon = plafon_rezerva(P["P7"], rezerva)
        justificata = max(0, min(plafon, _i(rezerva.get("constituita", 0))))
        I["P13"] = min(max(0, _i(I.get("P13", justificata))), justificata)
    # --- Deduceri (rd.11-16) ---
    for k in ("P11", "P12", "P13", "P14", "P15"):
        P[k] = g(k)
    P["P16"] = P["P11"] + P["P12"] + P["P13"] + P["P14"] + P["P15"]     # P16 total deduceri
    # --- Venituri neimpozabile (rd.17-21) ---
    for k in ("P17", "P18", "P19", "P20"):
        P[k] = g(k)
    P["P21"] = P["P17"] + P["P18"] + P["P19"] + P["P20"]                # P21
    P["P22"] = P["P10"] - P["P16"] - P["P21"]          # P22 profit/pierdere
    # --- Cheltuieli nedeductibile (rd.23-34) ---
    P["P34"] = 0
    for n in range(23, 34):
        P["P%d" % n] = g("P%d" % n)
        P["P34"] += P["P%d" % n]                        # P34 = P23+..+P33
    P["P35"] = P["P22"] + P["P34"]                     # P35
    for k in ("P36", "P37", "P38"):
        P[k] = g(k)
    P["P38a"] = P["P35"] + P["P36"] + P["P37"] - P["P38"]               # P38a
    P["P39"] = g("P39")
    P["P39a"] = g("P39a")
    # --- Profit impozabil (rd.40) ---
    if P["P38a"] >= 0 and P["P39a"] >= 0 and (P["P38a"] - P["P39a"]) > 0:
        P["P40"] = P["P38a"] - P["P39a"]
    else:
        P["P40"] = 0
    P["P40a"] = -P["P38a"] if P["P38a"] < 0 else 0
    # --- Impozit pe profit (rd.41) ---
    P["P412"] = g("P412")                               # 5% baruri de noapte etc. (art.18)
    if d_grup:
        P["P412"] = 0
    # [3f] rd.41.1 = 16% DOAR pe profitul care se impune cu 16%; profitul activitatilor art.18
    # (baruri/cluburi de noapte, discoteci, cazinouri) se impoziteaza 5% pe venituri la rd.41.2 -
    # impozit MINIM, NU cumulat cu 16% (CF art.18). Fara scaderea profitului art.18 din baza de 16%,
    # profitul barului ar fi impozitat SI cu 16% SI cu 5% = dubla impunere.
    _p40_art18 = _i(profit_art18 or 0)
    _p40_art18 = 0 if _p40_art18 < 0 else min(_p40_art18, P["P40"])
    P["P411"] = _i(Decimal(P["P40"] - _p40_art18) * cota / 100)   # 16% pe profitul care se impune cu 16%
    P["P41"] = P["P411"] + P["P412"]                   # P41=P411+P412  [R41]
    # --- Credit fiscal, sponsorizare, reduceri (rd.42-45) ---
    P["P421"] = g("P421")
    P["P4221"] = g("P4221"); P["P4222"] = g("P4222")
    P["P422"] = g("P422") if False else (P["P4221"] + P["P4222"])
    P["P4231"] = g("P4231")
    P["P423"] = g("P423") if g("P423") else P["P4231"]
    P["P42"] = P["P421"] + P["P422"] + P["P423"]       # P42=P421+P422+P423
    P["P431"] = g("P431"); P["P432"] = g("P432"); P["P43a"] = g("P43a")
    P["P43"] = P["P431"] + P["P432"]                   # P43=P431+P432
    P["P44"] = g("P44"); P["P45"] = g("P45")
    P["P46"] = g("P46"); P["P47"] = g("P47")
    # [IMCA art.18^1] daca se dau componentele (imca={vt,vs,i,a,curs}), P47 se COMPUTA din formula
    # cota x (VT-Vs-I-A) cand firma e peste prag (>50 mil euro); altfel P47=0. Fara componente -> P47 ramane
    # input. Cota depinde de anul fiscal: 1% (alin.3), 0,5% pentru 2026 (OUG 89/2025) - v. impozit_minim_cifra_afaceri.
    if imca is not None:
        if datoreaza_imca(imca.get("vt", 0), imca.get("vs", 0), imca.get("curs", 0)):
            P["P47"] = impozit_minim_cifra_afaceri(imca.get("vt", 0), imca.get("vs", 0),
                                                   imca.get("i", 0), imca.get("a", 0), an)
        else:
            P["P47"] = 0
    # --- Impozit datorat (rd.48) ---
    v481 = P["P41"] - P["P42"] - P["P43"] - P["P44"] - P["P45"]         # P481 var
    v482 = P["P47"] - P["P421"] - P["P431"] - P["P43a"]                 # P482 var
    if P["P46"] == 0 and P["P47"] == 0:
        P["P481"] = max(v481, 0); P["P482"] = 0
    elif P["P46"] >= P["P47"]:
        P["P481"] = max(v481, 0); P["P482"] = 0
    else:
        P["P481"] = 0; P["P482"] = max(v482, 0)
    P["P48"] = P["P481"] + P["P482"]                   # P48=P481+P482
    if d_grup:
        P["P48"] = P["P481"] = P["P482"] = 0
    # --- Diferente (rd.49-53) ---
    P["P49"] = g("P49"); P["P50"] = g("P50"); P["P51"] = g("P51")
    if d_grup:
        P["P50"] = P["P51"] = 0
    dif = (P["P48"] + P["P51"]) - (P["P49"] + P["P50"])
    P["P52"] = dif if dif >= 0 else 0                  # diferenta de plata
    P["P53"] = -dif if dif < 0 else 0                  # diferenta de recuperat
    if d_grup:
        P["P52"] = P["P53"] = 0
    # sub-randuri optionale informative (emise doar daca furnizate)
    for k in ("P081", "P082", "P083", "P084", "P91", "P111", "P112", "P113",
              "P121", "P122", "P141", "P151", "P171", "P172", "P173", "P4221", "P4222", "P4231"):
        if g(k):
            P[k] = g(k)

    # PRE-DUK: valorile fiscale ale contabilului (semn, sub-randuri, plafoane V1-V7) - motiv exact
    _erv = _erori_valori_p(g, P, cifra_afaceri=cifra_afaceri)
    if _erv:
        raise ValueError(" ".join(_erv))
    # totalPlata_A = suma randurilor PRINCIPALE P1..P53 (checksum de structura, nu impozit datorat)
    total = sum(P.get(k, 0) for k in _P_MAIN)
    # emitem doar campurile NENULE (validatorul nu cere randuri = 0 explicit)
    Pnz = {k: v for k, v in P.items() if v}
    return RezultatD101(an=an, prof=prof, P=Pnz, total_plata_a=total,
                        cod_obligatie=str(cod_obligatie), d_grup=int(d_grup))


def erori_generare(prof):
    erori = []
    _cui = (prof.get("cui") or "").strip()
    if not _cui:
        erori.append("Lipsă CUI (obligatoriu).")
    else:
        _valid, _motiv = _valideaza_cui(_cui)   # T1: cifra de control CUI, PRE-DUK
        if not _valid:
            erori.append("D101: CUI firmă invalid (%s: %s). Corectează în Profil firmă." % (_cui, _motiv))
    if not (prof.get("nume") or "").strip():
        erori.append("Lipsă denumire firmă (obligatorie).")
    if not (prof.get("adresa") or "").strip():
        erori.append("Lipsă adresă domiciliu fiscal (obligatorie).")
    _caen = (prof.get("caen") or "").strip()
    if not _caen:
        erori.append("Lipsă cod CAEN (obligatoriu în D101).")
    elif not re.fullmatch(r"\d{4}", _caen):
        # N(4): forma. Apartenenta la nomenclatorul CAEN complet NU e verificabila offline
        # (lista de valori nu exista in codebase - vezi raport TURA 3); DUK ramane plasa finala.
        erori.append("D101: cod CAEN invalid (%s): trebuie exact 4 cifre — N(4) (DUK regula caen N(4)). Corectează în Profil firmă." % _caen)
    from core.firma_profil_api import erori_declarant as _ed   # [R101] sursa unica
    erori += _ed(prof)
    return erori


def _nr_evid(cui, an, luna, cod_oblig="103"):
    """23 caractere, format oficial ANAF: poz.1-2 '11', poz.3-5 cod_oblig, poz.6-7 '01',
    poz.8-11 LLAA (sfarsit perioada = 12.AA), poz.12-17 ZZLLAA (scadenta din _scadenta),
    poz.18 '0', poz.19 '0', poz.20-21 '00', poz.22-23 = ultimele 2 cifre din suma primelor 21."""
    scad_luna, scad_an = _scadenta(an)
    p1_21 = ("11" + str(cod_oblig).rjust(3, "0")[-3:] + "01" +
             "%02d%02d" % (12, an % 100) +
             "%02d%02d%02d" % (25, scad_luna, scad_an % 100) + "0" + "0" + "00")
    assert len(p1_21) == 21
    suma = sum(int(c) for c in p1_21)
    return p1_21 + "%02d" % (suma % 100)


def build_xml(res):
    """P-urile se emit ca ATRIBUTE pe <declaratie101> (nu elemente-copil: validatorul respinge
    'sectiune necunoscuta P1'). OPANAF 206/2025: toate campurile (d_rec..P53) sunt atribute ale
    elementului unic <declaratie101>, care se inchide self-fara-copii."""
    prof = res.prof
    an = res.an
    cif_num = "".join(ch for ch in str(prof.get("cui") or "") if ch.isdigit())
    scad_luna, scad_an = _scadenta(an)
    H = ['<?xml version="1.0" encoding="UTF-8"?>']
    a = []
    a.append('an="%d" luna="12" an_i="%d" luna_i="1" cod_obligatie="%s"' % (an, an, res.cod_obligatie))
    # [lotul 11, C77] d_rec: 1 dacă pe an e înregistrată o depunere (core.rectificativa; OPANAF 206/2025 anexa 2 cap.I pct.3)
    a.append('d_rec="%d" d_reg="0" d_reglem="0" d_anulare="0" d_succ="0" d_prof="0" d_alte="0"' % int(getattr(res, "d_rec", 0) or 0))
    if res.d_grup:
        a.append('d_grup="1"')
    a.append('Data_I="01.01.%d" Data_S="31.12.%d"' % (an, an))
    a.append('cod_bug="5503XXXXXX" nr_evid="%s" scadenta="25%02d%02d"' % (
        _nr_evid(cif_num, an, 12, res.cod_obligatie), scad_luna, scad_an % 100))
    a.append('totalPlata_A="%d"' % res.total_plata_a)
    a.append('nume_declar=%s prenume_declar=%s functie_declar=%s' % (
        _esc(_t(prof.get("declarant_nume"), _LIM["d101"]["nume_declar"])),   # [C69] fără implicit: `erori_declarant` a blocat deja lipsa
        _esc(_t(prof.get("declarant_prenume"), _LIM["d101"]["prenume_declar"])),
        _esc(_t(prof.get("declarant_functie"), _LIM["d101"]["functie_declar"]))))
    a.append('cif="%s" denumire=%s adresa=%s' % (
        cif_num, _esc(_t(prof.get("nume"), _LIM["d101"]["denumire"])), _esc(_t(prof.get("adresa"), _LIM["d101"]["adresa"]))))
    caen = (prof.get("caen") or "").strip()
    if caen:
        a.append('caen=%s' % _esc(caen))
    tel = (prof.get("telefon") or "").strip()
    if tel:
        a.append('telefon=%s' % _esc(_t(tel, _LIM["d101"]["telefon"])))
    # campurile P (nenule) ca atribute, in ordinea oficiala a randurilor
    def _ordine(k):
        m = re.match(r"P(\d+)([a-z]?)(\d*)", k)
        return (int(m.group(1)), m.group(2), int(m.group(3) or 0)) if m else (999, "", 0)
    for k in sorted(res.P.keys(), key=_ordine):
        a.append('%s="%d"' % (k, res.P[k]))
    H.append('<declaratie101 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
             'xmlns="%s" xsi:schemaLocation="%s D101.xsd" %s/>' % (NS, NS, " ".join(a)))
    return "\n".join(H)


def baza_contabila(rl):
    """Veniturile și cheltuielile ferestrei, SPLIT pe exploatare (P1/P2) și financiar (P4/P5), din rulajele claselor 6 / 7
    (`bilant_api.rulaje_67`: {cont: (debit, credit)}, note VALIDATE + rulajele preluate, fără închiderea în 121 — [C15], deficiența 425).
    Clasa 76 = venituri financiare, 66 = cheltuieli financiare; restul 7x/6x = exploatare (planul de conturi RO). Fără split, D101 ar pune
    tot în exploatare. Plus cifra de afaceri (70x creditat), amenzile (6581 net — rd.25, deficiența 378) și cheltuiala cu impozitul pe
    profit (691 debitat). O singură regulă pentru D101, D100 pe profit și rândurile „din conturi” ale ajustărilor fiscale."""
    def _s(lat, pref, fara=None):
        i = 0 if lat == "d" else 1
        return sum((v[i] for k, v in rl.items() if str(k).startswith(pref) and not (fara and str(k).startswith(fara))), Decimal("0"))

    def _net(lat, pref, fara=None):
        """[C119, lotul 12] rulajul NET pe latura funcțiunii (venituri: credit − debit; cheltuieli: debit − credit) — închiderea în 121 e
        deja scoasă din `rl`; un debit pe 707 (TVA-ul scos din nota Raportului Z, 707 = 4427) sau pe 709 scade venitul."""
        return _s(lat, pref, fara) - _s("d" if lat == "c" else "c", pref, fara)
    return {"ven_fin": _net("c", "76"), "ven_expl": _net("c", "7", "76"), "cifra_afaceri": _net("c", "70"),
            "chelt_fin": _net("d", "66"), "chelt_expl": _net("d", "6", "66"),
            "protocol": _net("d","6231"), "sponsorizari": _net("d","6584"),
            "amenzi": _net("d", "6581"), "chelt_impozit": _net("d", "691")}


def rulaje_fereastra(cur, schema, _inc, _sf):
    """`baza_contabila` pe fereastra [_inc, _sf) — cursorul trebuie să întoarcă dicționare (RealDictCursor)."""
    from core import bilant_api as _ba
    return baza_contabila(_ba.rulaje_67(cur, schema, _inc, _sf))


def pull(conn, schema, perioada):
    """Profil + venituri/cheltuieli pe fereastra perioadei (`baza_contabila`: note VALIDATE + rulajele preluate din balanța de deschidere,
    [lotul 10, deficiența 425] — „Cifra de afaceri a anului (707 = 180.000 lei) și cheltuielile dispar, deci D101 [...] ies greșite pentru
    o firmă preluată în cursul anului.”)."""
    import psycopg2.extras as _E
    from core import rulaje_preluate as _rp
    _inc, _sf = perioada.interval()
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        prof = _repo.select_firma_profil(cur) or {}
        if prof.get("oras"):
            prof["adresa"] = " ".join(x for x in
                (prof.get("adresa"), prof.get("oras"), prof.get("judet")) if x)
        r = rulaje_fereastra(cur, schema, _inc, _sf)
        # Balante pentru rezerva legala deductibila (CF art.26 alin.(1) lit.a):
        #  capital 1012 (subscris/varsat) = sold cumulat pana la SFARSITUL perioadei (credit-debit);
        #  rezerva 1061 EXISTENTA = sold cumulat pana la INCEPUTUL anului (din anii anteriori);
        #  691 = cheltuiala cu impozitul pe profit pe anul curent (baza rezervei = profit contabil + 691) — în `baza_contabila`.
        # [lotul 10, deficiența 425] soldul PRELUAT al lui 1012 / 1061 (`rulaje_preluate.sold_preluat`) + notele: până acum soldurile de
        # preluare nu intrau deloc, deci la o firmă preluată capitalul era 0, iar plafonul rezervei legale (20% din capital) — 0.
        pd, pc = _rp.sold_preluat(cur, schema, "1012", _sf)
        r["capital"] = (_repo.select_inregistrari_linii_2(cur, _sf) or {}).get("capital", 0) + pc - pd
        pd, pc = _rp.sold_preluat(cur, schema, "1061", _inc)
        r["rezerva_existenta"] = (_repo.select_inregistrari_linii_3(cur, _inc) or {}).get("rez", 0) + pc - pd
        cur.execute("""SELECT coalesce(sum(CASE WHEN l.cont_credit LIKE '1061%%' THEN l.suma ELSE -l.suma END),0) AS suma
                       FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id
                       WHERE i.status='validata' AND i.data >= %s AND i.data < %s AND
                       ((l.cont_debit LIKE '129%%' AND l.cont_credit LIKE '1061%%') OR l.cont_debit LIKE '1061%%')""", (_inc,_sf))
        r["constituita"] = cur.fetchone()["suma"]
        cur.execute("""SELECT coalesce(sum(a.suma),0) AS suma FROM ajustari_fiscale a JOIN inregistrari i ON i.id=a.inregistrare_id
                       WHERE i.status='validata' AND i.data >= %s AND i.data < %s AND a.rand='P33'
                         AND EXISTS(SELECT 1 FROM inregistrari_linii l WHERE l.inregistrare_id=i.id AND l.cont_debit='6584')""", (_inc,_sf))
        r["sponsor_alte_nedeductibile"] = cur.fetchone()["suma"]
    return prof, r


def calcul_cu_ajustari(prof, an, intrari, ajustari, la_data, cota=None, cifra_afaceri=0, rezerva=None, din_conturi=None, **kw):
    """`calcul_d101` cu ajustările fiscale scrise de contabil (`core.ajustari_fiscale`, deficiența 378) — o singură regulă pentru D101 (anul)
    și pentru D100 trimestrial (cumulat de la 01.01): ajustările intră pe rândul lor; pierderea din anii anteriori (rd.39) se recuperează
    la rd.39.1 cel mult 70% din rezultatul dinaintea recuperării (CF art.31 alin.(1)); sponsorizarea (rd.27) se scade din impozit la
    rd.43.1 în plafonul CF art.25 alin.(4) lit.i) (min 0,75% din cifra de afaceri; 20% din impozit). Ce a dat omul explicit în `intrari`
    (P39a, P431) are întâietate. `din_conturi` (`ajustari_fiscale.din_conturi`, 378 lotul 9) = rândurile luate din contabilitate, numai
    unde nici omul, nici registrul nu le-au scris.
    -> (RezultatD101, {"pierdere", "recuperata", "sponsorizare", "credit_sponsorizare", "din_conturi"})."""
    from core import ajustari_fiscale as _aj, sponsorizari as _sp
    I = dict(intrari)
    for k, v in (ajustari or {}).items():
        if k not in I:
            I[k] = _i(v)
    folosite = {}
    for k, v in (din_conturi or {}).items():
        if k not in I and _i(v):
            I[k] = folosite[k] = _i(v)

    def calc():
        return calcul_d101(prof, an, I, cota=cota, cifra_afaceri=cifra_afaceri, rezerva=rezerva, **kw)

    res = calc()
    pierdere, recuperata = _i(I.get("P39", 0)), _i(I.get("P39a", 0))
    if pierdere and "P39a" not in intrari:
        recuperata = _i(_aj.recuperare_pierdere(pierdere, res.P.get("P38a", 0)))
        I["P39a"] = recuperata
        res = calc()
    sponsorizare, credit = _i(I.get("P27", 0)), _i(I.get("P431", 0))
    if sponsorizare and "P27" not in folosite and "P431" not in intrari and res.P.get("P41", 0) > 0:
        credit = min(sponsorizare, _i(_sp.plafon_credit(cifra_afaceri, res.P.get("P41", 0), la_data=la_data)["plafon"]))
        if credit:
            I["P431"] = credit
            res = calc()
    return res, {"pierdere": pierdere, "recuperata": recuperata, "sponsorizare": sponsorizare, "credit_sponsorizare": credit,
                 "din_conturi": folosite}


def genereaza(conn, schema, perioada, manual=None):
    """D101 anual (contract uniform A1 + reconstructie oficiala 01.08.2026 pe OPANAF 206/2025).
    Foloseste perioada.an. `manual` = ajustari fiscale (chei P8..P51 din formular) + cota/d_grup/
    cod_obligatie; o cheie P necunoscuta e respinsa de calcul_d101 (typo != implicit tacut)."""
    manual = dict(manual or {})
    from core import rectificativa as _rect
    _bifata = _rect.bifata({"d_rec": manual.pop("d_rec", 0)})   # [C77] bifa din formular nu e un rând P
    cota = manual.pop("cota", None)
    d_grup = int(manual.pop("d_grup", 0) or 0)
    cod_obligatie = str(manual.pop("cod_obligatie", "103"))
    # [IMCA art.18^1] ca_an_precedent_eur = intrare de ELIGIBILITATE (o injecteaza declaratii_api._d101),
    # NU un rand P. Se SCOATE din `manual` -> altfel calcul_d101 o respinge ca "intrare necunoscuta" si
    # generarea CADE (ValueError). Sub prag (<=50 mil euro) IMCA NU se aplica (cazul comun - firmele reale +
    # setul C-4). Peste prag IMCA e datorata, dar VT/Vs/I/A nu se deriva din balanta pe calea DB -> P47
    # (=1%% x (VT-Vs-I-A)) trebuie furnizat explicit; il CEREM, NU il omitem tacit (ar subevalua impozitul
    # unei firme mari). TEMEI: CF art.18^1 alin.(1).
    ca_prec = manual.pop("ca_an_precedent_eur", None)
    profit_art18 = manual.pop("profit_art18", None)   # [3f] profit impozabil aferent activitatilor art.18 (5% la P412) -> se scade din baza de 16%
    if ca_prec not in (None, "") and Decimal(str(ca_prec)) > PRAG_IMCA_EUR and "P47" not in manual:
        raise ValueError(
            "D101, impozitul minim pe cifra de afaceri (IMCA, art.18^1 alin.(1)): cifra de afaceri din anul precedent, %s EUR, "
            "depășește 50.000.000 EUR, deci IMCA e datorat, dar rândul 47 (cota IMCA × (VT-Vs-I-A); 0,5%% în 2026, 1%% până în "
            "2025) nu e completat. Completează rândul 47 în datele suplimentare ale declarației: VT, Vs, I și A nu se "
            "calculează automat din balanță." % ca_prec)
    prof, r = pull(conn, schema, perioada)
    erori = erori_generare(prof)
    if erori:
        raise ValueError(" ".join(erori))
    # [lotul 14, deficiențele 683 + 695] anul care începe înainte de preluare se refuză, afară de cazul în care balanța de deschidere a adus
    # rulajele anului (`rulaje_preluate.refuza_fereastra`): avertismentul de mai jos nu mai e singurul semn
    import psycopg2.extras as _E
    from core import rulaje_preluate as _rp0
    with conn.cursor(cursor_factory=_E.RealDictCursor) as _cr:
        _rp0.refuza_fereastra(_cr, schema, _date_v(perioada.an, 1, 1), _date_v(perioada.an + 1, 1, 1), "D101 pe %d" % perioada.an)
    intrari = {"P1": r.get("ven_expl", 0), "P2": r.get("chelt_expl", 0),
               "P4": r.get("ven_fin", 0), "P5": r.get("chelt_fin", 0)}
    intrari.update(manual)   # ajustarile fiscale ale contabilului completeaza/suprascriu baza
    # [deficiența 378, 18.10.2026] ajustările scrise în Registrul de evidență fiscală (aceeași sursă ca D100 trimestrial); ce vine în
    # `manual` are întâietate, rând cu rând
    from core import ajustari_fiscale as _aj
    import datetime as _dt
    with conn.cursor() as _c:
        _ajustari = _aj.cumulat(_c, schema, perioada.an, 4)
        _aj_lista = _aj.lista(_c, schema, perioada.an)
    # [17.5-Z4, AC882] cheltuiala cu impozitul pe profit (691, CF art.25 alin.(4) lit.a)) intră singură la rd.23, ca la D100 trimestrial
    # (17.5-K60): o ajustare P23 scrisă de contabil (în `manual` ori în Registrul de evidență fiscală) are întâietate și nu se dublează;
    # la membrul unui grup fiscal impozitul trece prin 694, deci rândul rămâne al contabilului (semnal)
    _din_conturi = dict(_aj.din_conturi(r))
    if d_grup:
        _din_conturi.pop("P23", None)
    res, _x = calcul_cu_ajustari(prof, perioada.an, intrari, _ajustari, _dt.date(perioada.an, 12, 31), cota=cota, d_grup=d_grup,
                                din_conturi=_din_conturi,
                                cod_obligatie=cod_obligatie, cifra_afaceri=r.get("cifra_afaceri", 0), profit_art18=profit_art18,
                                rezerva={"capital": r.get("capital", 0),
                                         "constituita": r.get("constituita",0),
                                         "rezerva_existenta": r.get("rezerva_existenta", 0),
                                         "chelt_impozit": r.get("chelt_impozit", 0)})
    # [02.09.2026, PRAG 1] CHELTUIALA CU IMPOZITUL PE PROFIT RAMASA NEDEDUSA — se SEMNALEAZA.
    #
    # Contul 691 („Cheltuieli cu impozitul pe profit", OMFP 1802/2014) e un cont 6xx, deci intra
    # in P2 si SCADE rezultatul. CF art.25 alin.(4) lit.a) il declara insa NEDEDUCTIBIL, iar
    # formularul are randul lui: rd.23 „Cheltuieli cu impozitul pe profit/impozitul pe profit la
    # nivelul impozitului minim" (verificat la sursa, `anaf_surse/opanaf_206_2025_d101.txt`).
    # Ajustarile fiscale raman ale contabilului — generatorul NU le inventeaza. Dar pana azi nici
    # nu spunea nimic: D101 iesea cu un impozit MAI MIC decat cel datorat, in tacere.
    #
    # **Masurat pe portofoliu, nu dedus** (02.09.2026, `tenant_005`, anul 2025): cu nota de impozit
    # de 15.200 lei validata in evidenta, acelasi D101 a coborat de la 15.200 la 12.768 lei — 2.432
    # lei sub cel datorat, fara niciun semn. *Directia conteaza: omisiunea SUBEVALUEAZA impozitul,
    # adica exact directia care costa la un control.*
    #
    # DE CE SEMNAL SI NU COMPLETARE AUTOMATA: cat din soldul lui 691 merge la rd.23 e o decizie
    # fiscala (la membrii unui grup impozitul trece prin 694, iar regularizarile pot fi de alt an).
    # Rezerva legala (P13) se deriva automat fiindca omisiunea ei SUPRA-declara — acolo implicitul
    # e in favoarea corectitudinii. Aici nu e, deci se cere omul. *Un implicit minte in amandoua
    # directiile; diferenta e cine plateste minciuna.*
    # [deficiența 382, lotul 9] ce e în afara evidenței validate a anului se spune la generare
    res.avertismente.extend(avertismente_evidenta(conn, schema, _dt.date(perioada.an, 1, 1), _dt.date(perioada.an + 1, 1, 1),
                                                  "D101 pe %d" % perioada.an))
    # [lotul 10, deficiența 425] balanța de deschidere fără rulajele anului: se spune ce lipsește (afirmația `rulaje_preluate.avertisment`)
    from core import rulaje_preluate as _rp
    with conn.cursor() as _c:
        _av_rul = _rp.avertisment(_c, schema, perioada.an, "d101")
    if _av_rul:
        res.avertismente.append(_av_rul["motiv"])
    _imp_691 = _i(r.get("chelt_impozit", 0) or 0)
    from core.pdf_util import bani as _bani   # formatorul CANONIC de sume (DS cap.7)
    if _imp_691 > 0 and "P23" in (_x.get("din_conturi") or {}):
        res.avertismente.append(
            PREFIX_AVERT_691 + "preluat din rulajul debitor al contului 691 pe %d: %s lei (cheltuiala cu impozitul pe profit, nedeductibilă — "
            "CF art.25 alin.(4) lit.a)). O ajustare P23 scrisă în Registrul de evidență fiscală o înlocuiește; suma nu se adaugă de două ori."
            % (perioada.an, _bani(_imp_691)))
    elif _imp_691 > 0 and not d_grup and _i(res.P.get("P23", 0)) > 0:
        _scrise = [a for a in _aj_lista if a.get("rand") == "P23"]
        _cine = "; ".join("%s: %s lei" % (a.get("descriere") or "ajustare", _bani(a.get("suma"))) for a in _scrise) or "în formular"
        res.avertismente.append(
            PREFIX_TRASABILITATE_691 + "completat manual (%s), %s lei; contul 691 are %s lei pe %d — rândul scris de contabil are întâietate, suma din "
            "cont nu se mai adaugă (reconciliere: diferența de %s lei rămâne decizia contabilului)."
            % (_cine, _bani(res.P.get("P23", 0)), _bani(_imp_691), perioada.an, _bani(abs(_imp_691 - _i(res.P.get("P23", 0))))))
    if _imp_691 > 0 and not d_grup and _i(res.P.get("P23", 0)) == 0:
        res.avertismente.append(
            PREFIX_AVERT_691 + "contul 691 are rulaj debitor %s lei pe %d (cheltuiala cu impozitul "
            "pe profit), iar rândul 23 e 0. Cheltuiala e nedeductibilă (CF art.25 alin.(4) lit.a) "
            "și se adaugă înapoi la rd.23 — altfel impozitul declarat e mai mic decât cel datorat. "
            "Completează rd.23 dacă suma se referă la anul declarat."
            % (_bani(_imp_691), perioada.an))

    # POARTA A DOUA CALE (gard continut, 05.08.2026, pas 5/6): recalcul INDEPENDENT al bazei
    # CONTABILE (P1/P2/P4/P5 din balanta). NU verifica impozabilul (ajustari manuale + golden).
    from core.d101_reconciliere import verifica_reconciliere as _vr101
    _vr101(conn, schema, perioada, res, manual)
    _rect.aplica(res, _rect.stabileste(conn, schema, "d101", perioada.an, bifata=_bifata))   # [C77]
    res.sinteza = sinteza_d101(res)   # [17.5-K59, AC439] rezumatul pasului 2, lângă rândurile detaliate
    res.d177 = plafon_d177(res, r.get("cifra_afaceri", 0), _dt.date(perioada.an, 12, 31))   # [17.5-K59, AC444] propunerea D177 din D101
    res.chelt_impozit_691 = _imp_691   # [17.5-K59, AC439] pentru «Față de contabilitate»: impozitul înregistrat în 691
    xml = build_xml(res)
    from core.reconciliere_emis import verifica_total_plata_a as _vte
    _vte("d101", xml, res.total_plata_a)   # poarta pe ARTEFACT: totalPlata_A parsat din emis == res
    return xml, res


def avertismente_evidenta(conn, schema, de_la, pana_la, declaratia, cu_amortizare=True, efect="profitul și impozitul ies mai mari"):
    """[deficiența 382, retestul 19.10.2026, verbatim în DECIZII „Comanda 9.1”] „La F2 amortizarea 01–07/2026 (7 x 200 = 1.400 lei) e în
    ciornă. D100 T3/2026 calculează fără ea și nu avertizează nimic (D300 avertizează la note nevalidate; Închidere lună o semnalează:
    «amortizarea lipsă schimbă profitul (D100/D101)»).” Impozitul pe profit se calculează pe notele VALIDATE ale ferestrei CUMULATE
    [de_la, pana_la) (D100: 01.01 – sfârșitul trimestrului; D101: anul) — deci ce e în afara evidenței se SPUNE la generare, nu tace:
    (1) amortizarea lunilor încheiate din fereastră, pe cont: generată și nevalidată („de validat”) sau neînregistrată deloc — aceeași
    regulă ca la Închidere lună (`mf_registru.luni_anterioare_neinregistrate` / `luni_in_ciorna`); (2) celelalte note nevalidate ale
    ferestrei, numite ca în Registrul jurnal (`coada_api.note_nevalidate`). `cu_amortizare=False` la D100 micro: impozitul pe veniturile
    microîntreprinderii nu depinde de cheltuieli, dar notele nevalidate de venit da. -> [mesaj].
    [lotul 10, deficiența 436, generalizarea pe clasă] bilanțul o cheamă și el (`bilant_api.avertismente_evidenta_an`), cu `efect` propriu:
    amortizarea lipsă nu schimbă la el un impozit, ci rezultatul și valoarea netă a imobilizărilor."""
    import datetime as _dt
    from core import coada_api as _coada, inchidere_luna as _il, mf_registru as _mfr, repo_contabilitate as _rc, repo_mijloace_fixe as _rmf
    from core.common import azi_ro, cate as _cate
    from core.pdf_util import bani as _bani, data_ro as _data_ro
    de_la = de_la if isinstance(de_la, _dt.date) else _dt.date.fromisoformat(str(de_la)[:10])
    pana_la = pana_la if isinstance(pana_la, _dt.date) else _dt.date.fromisoformat(str(pana_la)[:10])
    per = "%s – %s" % (_data_ro(de_la), _data_ro(pana_la - _dt.timedelta(days=1)))
    # amortizarea se cere numai pe lunile ÎNCHEIATE (generarea ei e refuzată până la sfârșitul lunii — deficiența 333)
    sf = min(pana_la, _il.ultima_zi_incheiata(azi_ro()) + _dt.timedelta(days=1))
    out = []
    with conn.cursor() as cur:
        _rc.search_path_firma(cur, schema)
        rows = _rmf.toate(cur) if cu_amortizare else []
        for x in _mfr.luni_anterioare_neinregistrate(cur, rows, sf.year, sf.month) if cu_amortizare and sf > de_la else []:
            luni = [m for m in x["luni"] if (de_la.year, de_la.month) <= m]
            if not luni:
                continue
            ciorna = _mfr.luni_in_ciorna(cur, x["cont"])
            for fel, grup in (("generată, dar nevalidată", [m for m in luni if m in ciorna]),
                              ("neînregistrată", [m for m in luni if m not in ciorna])):
                if grup:
                    suma = sum(x["rate"][m] for m in grup)
                    out.append("Amortizarea pe %s (contul %s, %s lei) e %s: %s se calculează fără ea, deci %s. %s, apoi generează "
                               "din nou." % (
                                   _mfr.luni_ca_interval(grup), x["cont"], _bani(suma), fel, declaratia, efect,
                                   "Validează notele de amortizare în Registrul jurnal" if fel.startswith("generată")
                                   else "Generează-o din Închidere lună („Generează amortizarea restantă”) și valideaz-o"))
        note = _coada.note_nevalidate(cur, schema, de_la.isoformat(), pana_la.isoformat())
    if note:
        # fraza nu depinde de număr după cifră (acordul îl face `cate`)
        out.append("%s nu cuprinde %s din %s: %s. Validează în Registrul jurnal înainte de depunere și generează din nou." % (
            declaratia, _cate(len(note), "notă nevalidată", "note nevalidate"), per,
            _coada._numite(["nota %s — %s, %s lei" % (n["eticheta"], n.get("document") or "fără document", _bani(n["suma"]))
                            for n in note])))
    return out
