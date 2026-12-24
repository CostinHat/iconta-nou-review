# -*- coding: utf-8 -*-
"""
core/d394.py — D394 "Declaratie informativa privind livrarile/prestarile si
achizitiile efectuate pe teritoriul national" (OPANAF 3769/2015, actualizat prin
OPANAF 2194/2025 pentru cotele de TVA de la 01.08.2025).

REFACUT DE LA ZERO 15.07.2026 din sursele oficiale (regula: structura declaratiei
se ia de la ANAF, nu din memorie):
  - d394_struct_anaf.txt  — structD394 (ANAF, 41 pagini): elemente, tip+lungime,
    obligativitate, formule, erori.
  - d394_structura_v5.txt — schema extrasa din D394Validator.jar INSTALAT
    (namespace mfp:anaf:dgti:d394:declaratie:v5).
Cele doua se citesc incrucisat: documentul zice CE inseamna, validatorul zice CE
accepta. Unde difera, validatorul castiga (e mai nou: are cotele 21/11).

Versiunea anterioara nu fusese validata NICIODATA: scria <rezumat> in loc de
<rezumat1>, fara <informatii> (obligatoriu), fara sistemTVA/op_efectuate/caen,
cu totalPlata_A dupa o formula inventata, si excludea partenerii straini (care
intra, ca tip_partener 3/4). Testele treceau pentru ca verificau functia pura cu
date scrise de noi, nu ce cere ANAF.

STRUCTURA (ordinea conteaza):
  <declaratie394 luna an tip_D394 sistemTVA op_efectuate prsAfiliat ...>
    <identificare cui caen den adresa telefon ... totalPlata_A/>
    <informatii nrCui1..4 .../>        <-- INAINTE de rezumat1 (atentionare ANAF)
    <rezumat1 tip_partener cota facturiL bazaL tvaL .../>   <-- calculat din op1
    <op1 tip tip_partener cota cuiP denP nrFact baza tva/>
  </declaratie394>
"""
from __future__ import annotations

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Declarație informativă privind livrările/prestările și achizițiile efectuate pe teritoriul național'

from core.common import text_anaf as _t, LIMITE_TEXT_ANAF as _LIM  # limite text per-camp (03.08.2026)
from core.common import cere_coloane_cursor  # [garda coloane 27.07.2026]
from core.common import cheie_manual
from core.common import Temei as _Tm, ancoreaza as _anc
from core.common import perioada_tva_tip as _ptv, fereastra_tva as _fer  # [fix trim 06.08.2026]
from core import sume_lei as _sl  # [A1] conversia in lei, sursa unica
# [LANT legislatie TURA 3, 10.08.2026] SURSA CANONICA de validare a identitatii fiscale (T1/T3 din
# CATALOG_INVALIDITATE.md). Import READ-ONLY, modul LEAF (fara db) - fara risc de import circular.
from core.identitate import valideaza_cui as _vcui, valideaza_cif as _vcif
_COLOANE_PROFIL = ("nume", "cui", "adresa", "caen", "activitate_exceptata_amef")   # minimul citit de aici

from core.common import cate as _cate   # [Retest 2 pct.14]
from core.pdf_util import serie_nr as _serie_nr   # [lotul 11, 443] seria și numărul separat în avertismente
from core.pdf_util import data_ro as _data_ro   # [lotul 12, C152] data în mesaje, în forma pentru om (DS cap.4)
import re
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from core import repo_d394 as _repo

MODUL = "d394"
REGULI = "2026.1"
NS = "mfp:anaf:dgti:d394:declaratie:v5"

# op1.tip — cele 8 tipuri acceptate de D394Validator INSTALAT (J8, versiunea CURENTA ANAF), aliniate la
# OPANAF 77/2022 (anaf_surse/opanaf_77_2022). ASI ("achizitii regim special catre pers care aplica sistemul
# de TVA la incasare" in pdf-ul 2020/J4) a fost ELIMINAT in versiune post-2020: validatorul il respinge
# ("tip: valoarea ASI nu se afla in lista"). OPANAF 77/2022 defineste AS = "achizitii regim special de la
# persoane care aplica regimul special (agentii turism, second-hand, arta, colectie, antichitati)" - fara
# sub-distinctia dupa sistemul de TVA al partenerului, deci fost-ASI se consolideaza in AS. (03.08.2026,
# greenlight Costin - tool-ul urmeaza validatorul, ca la D101.)
# SURSA (reancorare 25.08.2026): norma, nu validatorul. Norma IN VIGOARE nu e insa OPANAF 77/2022 din
# comentariul de mai sus, ci OPANAF 3769/2015 modificat ultima data de OPANAF 2194/2025 (MO 852/
# 17.09.2025, art.III: se aplica operatiunilor de la 1.08.2025) - act aflat in corpus si necitat nicaieri
# in cod pana azi. Vocabularul e identic in ambele forme ("Tip L/A/LS/AS/AI/V/C/N/I1/I2"), deci
# eliminarea lui ASI - decisa in 08.2026 pe autoritatea validatorului - e sustinuta de NORMA. Nimeni nu
# verificase; validatorul inchisese discutia.
# Dezacord consemnat in core/nomenclatoare.py: norma scrie AI cu diacritica. I1/I2 nu sunt tipuri de op1, ci
# sectiunile op2 (tip_op2): I1 din rapoartele Z (02.10.2026), I2 din chitantele fara factura ale firmei exceptate de la
# AMEF (03.10.2026) — vezi _op2_din_rapoarte_z / _op2_din_chitante.
TIPURI = ("A", "L", "C", "V", "AI", "LS", "AS", "N")

#: [Retest 2 pct.2] numele codurilor pe ECRAN (tabelul „Din ce e făcută declarația”): XML-ul poartă codul, contabilul citește
#: cuvântul. Legenda formularului (OPANAF 2194/2025, anexa 1, nota de subsol a listelor C–F): „Tip operaţiune: L - livrări, A -
#: achiziţii, LS - livrări regim special, AS - achiziţii regim special, AÎ - achiziţii de la persoane impozabile care aplică sistemul
#: de TVA la încasare, V - livrări cu taxare inversă, C - achiziţii cu taxare inversă”; N din instrucțiuni (anexa 2, secțiunea a 2-a
#: pct.2): „achiziţii de bunuri/servicii de la persoane neînregistrate în scopuri de TVA”.
ETICHETE_TIP = {"L": "livrări", "A": "achiziții", "LS": "livrări regim special", "AS": "achiziții regim special",
                "AI": "achiziții cu TVA la încasare", "V": "livrări cu taxare inversă", "C": "achiziții cu taxare inversă",
                "N": "achiziții de la persoane neînregistrate în scopuri de TVA"}
#: tipul partenerului = cartușele C–F ale formularului
ETICHETE_TIP_PARTENER = {1: "înregistrat în scopuri de TVA în România", 2: "neînregistrat în scopuri de TVA",
                         3: "stabilit în alt stat membru UE", 4: "stabilit în afara UE"}
#: tipul seriei (structura ANAF, <serieFacturi> „tip: 1 = alocate, 2 = emise, 3 = emise de beneficiari, 4 = emise de terti”)
ETICHETE_TIP_SERIE = {1: "plajă alocată", 2: "facturi emise", 3: "emise de beneficiari", 4: "emise de terți"}

# tip_partener (pct. 216/36)
P_TVA_RO = 1      # persoana impozabila inregistrata in scopuri de TVA in Romania
P_NEINREG = 2     # persoana neinregistrata in scopuri de TVA
P_UE = 3          # nestabilita in RO, stabilita in alt stat membru
P_NONUE = 4       # nestabilita in RO, in afara UE
# [T3/G-d1 10.08.2026] SENTINEL intern (NU tip ANAF): CUI cu prefix alfabetic care nu e cod de tara
# recunoscut -> CUI RO gresit tastat, NU partener strain. Vezi clasifica_partener + calcul_d394 (blocaj).
P_INVALID = -1

# cote ACCEPTATE in XML (nu cota aplicata unei operatiuni): instructiunile D394 in vigoare (OPANAF 2194/2025,
# anexa 2, cartusul I pct.4.1) enumera 24/21/20/19/11/9/5 - inclusiv cotele istorice, pt corectii pe perioade
# anterioare. Validatorul v5 le are pe toate. 0 = doar pt tipurile din TIP_COTA_ZERO (pct. 217).
COTE = _anc("d394.COTE", (0, 5, 9, 11, 19, 20, 21, 24), _Tm(
    "OPANAF", 2194, 2025, data_in="2025-08-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO",
    url="anaf_surse/opanaf_2194_2025_d394.txt",
    text_citat=("4.1. valoarea totală a TVA deductibilă aferentă facturilor achitate în perioada de raportare, "
                "indiferent de data în care acestea au fost primite de la persoane impozabile care aplică sistemul "
                "de TVA la încasare defalcată pe fiecare cotă de TVA (24%, 21%, 20%, 19%, 11%, 9%, 5%)"),
    lant_acte="anexa nr.2 (instructiuni de completare D394), cartusul I pct.4.1; art.III: de la operatiunile din 01.08.2025"))
# cota=0 permisa DOAR pentru aceste tipuri (pct. 217)
TIP_COTA_ZERO = ("LS", "AS", "N", "V")

# Campurile pe care le accepta <rezumat1> in v5 - lista EXACTA din validator
# (strings pe Rezumat1.class). Nu se deduc din numele tipului: setul e asimetric.
# rezumat1 cere campurile COMPLETE pe (tip_partener, cota), nu doar cele cu valori:
# validatorul da R38.1/R41.1/R42.1/R49.1/R50.1/R53.1 "trebuie sa existe" pe campuri
# lipsa. Deci se scriu toate, cu 0 unde nu exista operatiuni.
#   cota <> 0 -> facturi/baza/tva pentru L, A (+ AI, AS la tip_partener=1)
#   cota  = 0 -> LS, AS, V, N
# LECTIE 15.07.2026: lista dedusa din `strings` pe Rezumat1.class era INCOMPLETA -
# numele scurte (facturiL) se construiesc dinamic in validator ("facturi" + tip), nu
# apar ca siruri in constant pool. Absenta dintr-un extras NU e absenta.
# Sursa fiabila pentru reguli = validatorul RULAT, care le spune numerotat.
# Cele doua surse se COMPLETEAZA (nu se contrazic):
#  - strings pe Rezumat1.class -> atributele declarate STATIC: tva* exista doar
#    pentru L/A/C/AI. tvaV/tvaLS/tvaAS/tvaN = "atribut necunoscut" (dovedit prin
#    rulare): la taxare inversa TVA e la beneficiar, iar LS/AS sunt regim special.
#  - validatorul RULAT -> campurile construite dinamic ("facturi"+tip), care nu apar
#    ca siruri in constant pool: facturi* exista pentru toate tipurile.
REZ1_FARA_TVA = frozenset(("V", "LS", "AS", "N"))
# R232.2 (validator): "daca tip nu este in lista (A, L, C, AI) atunci tva nu trebuie
# sa fie completat" - la taxare inversa TVA-ul e la beneficiar, la neinregistrati nu exista.
OP1_CU_TVA = frozenset(("A", "L", "C", "AI"))

# op11.codPR — nomenclatorul OFICIAL ANAF (Ghid_D394_2016.pdf pag. 26; copie in
# d394_nomenclator_codpr.txt). Mapare din categoriile art. 331 folosite de
# core/taxare_inversa.py (CATEGORII) in codurile D394.
# ATENTIE: codul 21 (cereale) e CENTRALIZATOR - la nivel de op11 se pune SUBCODUL NC
# (1001 grau, 1005 porumb, 120600 floarea-soarelui...), nu 21. De aceea cerealele cer
# codul bunului pe factura, nu doar categoria. Validatorul: "codPR eronat in dictionar".
CODPR = {
    "cereale": "21",              # centralizator; necesita subcod NC pe factura
    "deseuri": "22",
    "masa_lemnoasa": "23",
    "certificate_emisii": "24",
    "energie_electrica": "25",
    "certificate_verzi": "26",
    "cladiri_terenuri": "27",
    "aur_investitii": "28",
    "telefoane": "29",
    "circuite_integrate": "30",   # microprocesoare
    "console_tablete": "31",
    "gaze_naturale": "36",
}
# Subcodurile NC valide pentru cereale/plante tehnice (Ghid pag. 26).
CODPR_CEREALE = frozenset(("1001", "1002", "1003", "1004", "1005", "1201", "1205",
                           "120600", "121291", "10086000", "120400"))


# judP — cod SIRUTA de judet, 2 cifre cu zero in fata. DOVEDIT pe validator
# (15.07.2026): "B"/"BU"/"BUC"/"IF"/"PH" respinse ("nu se afla in lista"), 40 acceptat.
# Nomenclatorul e compilat in validator, nu exista ca fisier in pachet; codurile 42/43/46
# sunt respinse (goluri reale in nomenclatorul SIRUTA).
JUDETE_SIRUTA = {
    "AB": "01", "AR": "02", "AG": "03", "BC": "04", "BH": "05", "BN": "06", "BT": "07",
    "BV": "08", "BR": "09", "BZ": "10", "CS": "11", "CL": "51", "CJ": "12", "CT": "13",
    "CV": "14", "DB": "15", "DJ": "16", "GL": "17", "GR": "52", "GJ": "18", "HR": "19",
    "HD": "20", "IL": "21", "IS": "22", "IF": "23", "MM": "24", "MH": "25", "MS": "26",
    "NT": "27", "OT": "28", "PH": "29", "SM": "30", "SJ": "31", "SB": "32", "SV": "33",
    "TR": "34", "TM": "35", "TL": "36", "VS": "37", "VL": "38", "VN": "39", "B": "40",
}


def jud_siruta(judet):
    """Codul SIRUTA pentru judP. Accepta abrevierea (PH), numele (Prahova) sau codul."""
    if not judet:
        return None
    j = str(judet).strip().upper()
    if j.isdigit():
        return j.zfill(2)
    if j in JUDETE_SIRUTA:
        return JUDETE_SIRUTA[j]
    nume = {"ALBA": "AB", "ARAD": "AR", "ARGES": "AG", "ARGEȘ": "AG", "BACAU": "BC",
            "BACĂU": "BC", "BIHOR": "BH", "BISTRITA-NASAUD": "BN", "BOTOSANI": "BT",
            "BRASOV": "BV", "BRAȘOV": "BV", "BRAILA": "BR", "BRĂILA": "BR",
            "BUZAU": "BZ", "BUZĂU": "BZ", "CARAS-SEVERIN": "CS", "CALARASI": "CL",
            "CĂLĂRAȘI": "CL", "CLUJ": "CJ", "CONSTANTA": "CT", "CONSTANȚA": "CT",
            "COVASNA": "CV", "DAMBOVITA": "DB", "DÂMBOVIȚA": "DB", "DOLJ": "DJ",
            "GALATI": "GL", "GALAȚI": "GL", "GIURGIU": "GR", "GORJ": "GJ",
            "HARGHITA": "HR", "HUNEDOARA": "HD", "IALOMITA": "IL", "IASI": "IS",
            "IAȘI": "IS", "ILFOV": "IF", "MARAMURES": "MM", "MEHEDINTI": "MH",
            "MURES": "MS", "MUREȘ": "MS", "NEAMT": "NT", "NEAMȚ": "NT", "OLT": "OT",
            "PRAHOVA": "PH", "SATU MARE": "SM", "SALAJ": "SJ", "SĂLAJ": "SJ",
            "SIBIU": "SB", "SUCEAVA": "SV", "TELEORMAN": "TR", "TIMIS": "TM",
            "TIMIȘ": "TM", "TULCEA": "TL", "VASLUI": "VS", "VALCEA": "VL",
            "VÂLCEA": "VL", "VRANCEA": "VN", "BUCURESTI": "B", "BUCUREȘTI": "B"}
    return JUDETE_SIRUTA.get(nume.get(j, ""))


# Nomenclatorul pentru operatiuni N (lit. D, OPANAF 77/2022 pct.10): "natura bunurilor/serviciilor
# achizitionate de la persoane fizice - tip N - cereale si plante tehnice, deseuri, masa lemnoasa, terenuri,
# constructii, ALTE bunuri si servicii". Codurile de categorie 22/23/32-35 sunt valide direct la op11
# (2 cifre). EXCEPTIE cereale (21): centralizator - la op11 codul 21 NU e valid (DUKIntegrator D394_31,
# reguli 2026.1: "valoarea '21' nu se afla in lista" + R63; spec anaf_surse/d394_struct_anaf.txt poz.68-70:
# "op11(codPR)=bun pt bun<>21 SAU lung(op11(codPR))>2 pt bun=21"), se cere subcodul NC (lung>2), ca la art.331.
# NOTA 10.08.2026: comentariul anterior sustinea ca validatorul accepta 21 pt tip_partener=2 - CREDINTA
# NECORFRUNTATA, infirmata la confruntarea cu DUK (verificare circulara: cod+test scrise pe aceeasi presupunere).
CODPR_N = {
    "cereale": "21",         # centralizator - cere subcod NC pe factura (ca la art.331)
    "deseuri": "22",
    "masa_lemnoasa": "23",
    "terenuri": "32",
    "constructii": "33",
    "alte_bunuri": "34",
    "alte_servicii": "35",
}


def codpr_N_din_categorie(categorie):
    """codPR pentru o operatiune N (lit.D). None daca necunoscuta.
    Pentru cereale accepta direct subcodul NC (1001, 1005...) - la op11 codul 21 (centralizator) NU e
    valid (spec poz.68-70: pt bun=21 lung(op11(codPR))>2); subcodul e obligatoriu, ca pe calea art.331."""
    if not categorie:
        return None
    c = str(categorie).strip()
    if c in CODPR_CEREALE:
        return c
    return CODPR_N.get(c.lower())


def codpr_din_categorie(categorie):
    """Codul D394 pentru categoria art.331 de pe factura. Pentru cereale se accepta
    direct subcodul NC (10 05, 1201...); codul 21 nu e valid la nivel de op11."""
    if not categorie:
        return None
    c = str(categorie).strip()
    if c in CODPR_CEREALE:
        return c
    return CODPR.get(c)


def _op11_necesita(tip, tp):
    """op11 e OBLIGATORIU pt: R233.5 (tip_partener=1 si tip in C/V) sau R233.6 (tip_partener=2 si tip N).
    Un op1 din aceste cazuri emis FARA op11 e respins de DUK -> nu-l expediem (blocaj/excludere)."""
    return (tp == P_TVA_RO and tip in ("V", "C")) or (tp == P_NEINREG and tip == "N")


def _op11_cod(k, categorii):
    """(codPR, bun, motiv_lipsa) pentru un op1 care necesita op11. PUR (foloseste nomenclatorul
    modulului). codPR=None + motiv cand nu se poate obtine un cod valid (fara categorie art.331, sau
    cereale fara subcodul NC pe factura - centralizatorul '21' nu e valid la op11, poz.68-70)."""
    tip = k[0]
    cats = categorii.get(k) or set()
    cod = None
    for c in cats:
        cod = codpr_N_din_categorie(c) if tip == "N" else codpr_din_categorie(c)
        if cod:
            break
    if not cod:
        return None, None, "fără categoria art.331 a bunului"
    bun = "21" if cod in CODPR_CEREALE else cod
    if bun == "21" and len(cod) <= 2:
        return None, None, "cereale fără subcodul NC pe factură (ex. 1001 grâu / 1005 porumb)"
    return cod, bun, None

# <rezumat2>: TOATE campurile sunt obligatorii, si cele de facturi simplificate/bonuri,
# chiar daca sunt 0 (dovedit prin rulare: "atributul trebuie sa existe").
# FSLcod = facturi simplificate cu CUI-ul beneficiarului; FSL = fara CUI; FSA/FSAI =
# achizitii pe factura simplificata (sistem normal / TVA la incasare); BFAI = bonuri.
# iConta nu are inca facturi simplificate si AMEF -> raman 0 pana se construiesc.
REZ2_GOL = {
    "nrFacturiL": 0, "bazaL": Decimal(0), "tvaL": Decimal(0),
    "nrFacturiA": 0, "bazaA": Decimal(0), "tvaA": Decimal(0),
    "nrFacturiAI": 0, "bazaAI": Decimal(0), "tvaAI": Decimal(0),
    "bazaFSLcod": Decimal(0), "TVAFSLcod": Decimal(0),
    "bazaFSL": Decimal(0), "TVAFSL": Decimal(0),
    "bazaFSA": Decimal(0), "TVAFSA": Decimal(0),
    "bazaFSAI": Decimal(0), "TVAFSAI": Decimal(0),
    "bazaBFAI": Decimal(0), "TVABFAI": Decimal(0),
    "baza_incasari_i1": Decimal(0), "tva_incasari_i1": Decimal(0),
    "baza_incasari_i2": Decimal(0), "tva_incasari_i2": Decimal(0),
    "bazaL_PF": Decimal(0), "tvaL_PF": Decimal(0),
}


def rez1_tipuri(tip_partener, cota):
    """Tipurile care TREBUIE sa apara in <rezumat1> pentru (tip_partener, cota).
    Conditiile sunt cele din validatorul v5, citate exact (rulat 15.07.2026):
      R38/R39/R40 : cota <> 0 -> facturiL/bazaL/tvaL
      R49.1/R50.1 : tip_partener = 1 si cota = 0 -> facturiAS/bazaAS
      R49.2/R50.2 : tip_partener <> 1 sau cota <> 0 -> AS nu trebuie sa existe
      R53.1       : tip_partener = 1 si cota = 0 -> facturiV
      R56.1       : tip_partener in (1,3,4) si cota <> 0 -> facturiC
      R591.2/R62.2: tip_partener <> 2 sau cota <> 0 -> N nu trebuie sa existe
      R41.x/R42.x : tip_partener = 2, cota = 0, document_N = 1 -> facturiLS/bazaLS
    Un camp in plus e la fel de respins ca unul lipsa."""
    t = []
    if cota != 0:
        t.append("L")               # R38.1/R38.2: L doar la cota <> 0
        if tip_partener == P_TVA_RO:
            t += ["A", "AI"]        # R43.2/R46.2: A si AI doar la tip_partener = 1
        if tip_partener in (P_TVA_RO, P_UE, P_NONUE):
            t.append("C")           # R56.1
    else:
        t.append("LS")              # R41.1: cota = 0 -> facturiLS, indiferent de partener
        if tip_partener == P_TVA_RO:
            t += ["AS", "V"]        # R49.1/R53.1
        if tip_partener == P_NEINREG:
            t.append("N")           # R591.2: N doar la tip_partener = 2
    return tuple(t)

_NEDIGIT = re.compile(r"\D")
_TARI_UE = {"AT","BE","BG","CY","CZ","DE","DK","EE","EL","ES","FI","FR","HR","HU",
            "IE","IT","LT","LU","LV","MT","NL","PL","PT","SE","SI","SK"}
# [T3/G-d1] coduri de tara NON-UE recunoscute (ISO 3166-1 alpha-2, set generos de parteneri comerciali
# reali). Rol: a distinge un partener STRAIN GENUIN (prefix = cod de tara real) de un CUI RO gresit
# tastat cu litere (prefix care NU e cod de tara -> nu-l facem tacit partener strain, vezi P_INVALID).
# Erand spre BLOCAJ: un cod NON-UE lipsa aici e o eroare vizibila (contabilul o vede), pe cand un CUI RO
# garbage clasificat tacit strain e cea mai grava neconformitate D394 (date gresite acceptate de DUK).
_TARI_NONUE = {
    "GB","CH","NO","IS","LI","MC","SM","VA","AD","GI",
    "AL","BA","ME","MK","RS","XK","MD","UA","BY","RU","TR","GE","AM","AZ",
    "US","CA","MX","BR","AR","CL","CO","PE","UY","VE","EC","BO","PY","CR","PA","DO","GT",
    "CN","JP","KR","HK","TW","SG","MY","TH","VN","ID","PH","IN","PK","BD","LK","KZ","UZ",
    "IL","AE","SA","QA","KW","BH","OM","JO","LB","IQ","IR","EG","MA","TN","DZ","LY",
    "ZA","NG","KE","GH","ET","TZ","AU","NZ",
}


def _esc(v):
    return (str(v or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _int(x):
    """D394 raporteaza in LEI intregi (N(15))."""
    return int(Decimal(str(x or 0)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _d(x):
    return Decimal(str(x or 0))


def cui_ro(v):
    """CUI romanesc normalizat (fara RO, fara separatori) sau None."""
    raw = (v or "").strip().upper().replace(" ", "")
    if not raw:
        return None
    if raw.startswith("RO"):
        raw = raw[2:]
    cif = _NEDIGIT.sub("", raw)
    return cif or None


def clasifica_partener(cui_brut, platitor_tva=None):
    """(tip_partener, cui_normalizat) — pct. 216. `platitor_tva` = statutul TVA INGHETAT pe factura (fapt
    contabil), consultat pentru RO cu CUI valid: True -> tip 1 (inregistrat); False -> tip 2 (NEinregistrat in
    scop TVA, chiar cu CUI valid: PJ neplatitor / PF) -> pe achizitie devine N. NULL = necunoscut (factura
    legacy, inainte de camp) -> EURISTICA de forma (un CUI valid e PRESUPUS platitor). Limita legacy + trigger
    de backfill via perioade_TVA: GARZI. Corectitudine ISTORICA: flag-ul inghetat da statutul de ATUNCI (acelasi
    CUI, 2 facturi -> 2 raspunsuri).
    Fara CUI -> 2. Prefix de stat membru UE -> 3; prefix de tara NON-UE recunoscut -> 4.
    [T3/G-d1 10.08.2026] Prefix ALFABETIC care NU e cod de tara (UE sau non-UE) recunoscut -> P_INVALID:
    e un CUI RO gresit tastat (ex. 'ABC...'), NU un partener strain. ANTERIOR: orice prefix alfa != RO
    devenea TACIT tip 4 (strain, LS cota 0) si DUK trecea cu date GRESITE - cea mai grava neconformitate
    D394. Acum sentinelul urca la calcul_d394 care BLOCHEAZA cu motivul exact (nu-l facem tacit strain)."""
    raw = (cui_brut or "").strip().upper().replace(" ", "")
    if not raw:
        return P_NEINREG, None
    prefix = raw[:2]
    if prefix.isalpha() and prefix != "RO":
        if prefix in _TARI_UE:
            return P_UE, raw
        if prefix in _TARI_NONUE:
            return P_NONUE, raw
        return P_INVALID, raw   # prefix alfa necunoscut: CUI RO invalid, nu partener strain
    cif = cui_ro(raw)
    if not cif:
        return P_NEINREG, None
    if platitor_tva is False:          # RO cu CUI valid DAR neinregistrat in scop TVA -> tip 2 (achizitie N)
        return P_NEINREG, None
    return P_TVA_RO, cif                # True sau NULL (fallback euristica: CUI valid presupus platitor)


def tip_operatiune(directie, taxare_inversa, tip_partener, furnizor_incasare=False):
    """op1.tip din datele facturii, cu regulile de compatibilitate (pct. 215).
    tip_partener=1 -> tip<>N ; =2 -> tip in (L,LS,N) ; in (3,4) -> tip in (L,LS,C).
    [A9 art.297 alin.2 CF] achizitie de la furnizor RO cu TVA la incasare -> AI (deducere amanata
    la plata). art.297 alin.3: NU se aplica taxarii inverse / IC / importului -> AI doar pe
    achizitia interna normala de la un platitor RO care aplica sistemul."""
    emisa = (directie == "emisa")
    if tip_partener == P_NEINREG:
        return "L" if emisa else "N"
    if tip_partener in (P_UE, P_NONUE):
        return "L" if emisa else "C"
    if emisa:
        return "V" if taxare_inversa else "L"
    if taxare_inversa:
        return "C"
    return "AI" if furnizor_incasare else "A"


def cota_standard(an, luna):
    """Cota standard de TVA a perioadei, din SURSA UNICA core/common (tva_standard).
    NU se redefineste aici: o a doua sursa pentru aceeasi valoare fiscala e exact
    tiparul care produce doua cifre diferite pentru acelasi lucru."""
    from core import common as _c
    from datetime import date as _dt
    v, _temei = _c.cota("tva_standard", _dt(an, luna, 1))
    # common tine cotele ca FRACTII (0.21), D394 le cere ca PROCENTE intregi (21).
    # int(0.21) = 0 -> cota 0 in declaratie, adica exact bugul pe care il reparam.
    return int((_d(v) * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def tip_d394(prof):
    """Perioada fiscala din decontul de TVA (pct. 4) = VECTORUL FISCAL al firmei
    (firma_profil.tip_decont): L/T/S/A. [06.08.2026] Citit din vector, NU presupus lunar;
    lipsa -> eroare (perioada_tva_tip), fara default tacit 'L'."""
    return _ptv(prof)


@dataclass
class Rezultat:
    an: int
    luna: int
    prof: dict
    op1: dict = field(default_factory=dict)       # (tip,tip_partener,cota,cuiP,denP) -> [nrFact,baza,tva]
    rezumat1: dict = field(default_factory=dict)  # (tip_partener,cota) -> {facturiL,bazaL,...}
    rezumat2: dict = field(default_factory=dict)  # cota -> {nrFacturiL,bazaL,tvaL,...}
    op11: dict = field(default_factory=dict)      # cheie op1 -> {codPR,nrFactPR,bazaPR,tvaPR}
    detaliu: dict = field(default_factory=dict)   # (tip_partener,cota,bun) -> {nrLivV,...}
    serii: list = field(default_factory=list)     # [{tip,serieI,nrI,nrF}]
    informatii: dict = field(default_factory=dict)
    total_plata_a: int = 0
    op_efectuate: int = 0
    sinteza: list = field(default_factory=list)   # [08.10.2026, decizia Costin V5] un rezumat nu e avertisment
    # [R119, 02.09.2026] Ce facturi a inclus declaratia, pe cheia operatiunii. Exista ca sa se poata
    # confrunta cu ce s-a transmis prin e-Factura FARA a reimplementa eligibilitatea: cine decide ce
    # intra ramane generatorul, iar cine confrunta doar citeste.
    facturi_incluse: dict = field(default_factory=dict)
    # [17.5-Q10, F034] facturile operațiunilor scoase din declarație, pe cauză: [{cauza, facturi: [{factura_id, eticheta}]}]
    documente_excluse: list = field(default_factory=list)
    # [17.5-K59, AC440] același CUI cu mai multe denumiri, fără fișă univocă (R218.4): [{cauza, facturi: [{factura_id, eticheta}]}];
    # facturile rămân în declarație, dar depunerea se oprește până la alegerea denumirii în fișa partenerului
    identitati_ambigue: list = field(default_factory=list)
    # Cate operatiuni din declaratie NU au factura in spate (manuale: bonuri, borderouri). Se expune
    # fiindca fara ea confruntarea n-ar sti ca nu vede tot — v. regula "unde nu poti stabili ca vezi
    # tot, spui gri".
    manuale_fara_factura: int = 0
    # [D394 op2 Î1, decizia B] o secțiune op2 pe lună (tip_op2=I1) + rapoartele Z care NU pot intra (numite)
    op2: list = field(default_factory=list)
    z_incomplete: list = field(default_factory=list)
    # [D394 Î2, decizia Costin 03.10] chitanțele fără factură și fără cotă ale firmei exceptate (refuz NUMIT)
    i2_neclasificate: list = field(default_factory=list)
    # [D394 Î2] încasările din casă fără chitanță la firma exceptată — semnal (și în avertismente), nu blocaj
    casa_nelegate: list = field(default_factory=list)
    # [lotul 10, C69] judP al fiecărei op1 cu partener neînregistrat fără cuiP (cheia op1 -> cod SIRUTA), din `judete_partener`
    judP: dict = field(default_factory=dict)
    avertismente: list = field(default_factory=list)
    # [lotul 11, C77] D394 n-are marcaj de rectificativă în XML (OPANAF 2194/2025 anexa 2 pct.3: „declaraţie care înlocuieşte
    # declaraţia informativă depusă iniţial”) — numai mențiunea pe ecran, din depunerile înregistrate pe perioadă
    rectificativa: object = None
    depunere_anterioara_nr: object = None


#: [D394 op2 Î1] NOMENCLATORUL rubricilor `op2` (D394Validator v5, clasa Op2: baza21/20/19/11/9/5, TVA21/…/5) —
#: cota -> sufixul numelui de atribut. Nu sunt cote aplicate: cotele vin din rapoartele Z (COTE la data raportului).
OP2_RUBRICI_NOMENCL = {21: "21", 20: "20", 19: "19", 11: "11", 9: "9", 5: "5"}


def _total_op2(m):
    """Totalul lunii în lei întregi = rubricile de cotă ROTUNJITE + restul (încasările la 0%, fără rubrică) rotunjit.
    DUK R246 (atenționare): „total <> baza21 + … + TVA5” — un total rotunjit separat de rubrici diferă de suma lor cu
    1 leu pe rotunjiri (1100,41 + 231,09 + 300 + 33 = 1664,50 -> total 1665, rubricile 1664) și atenționa fals."""
    rub = sum(m["baza"][c] + m["tva"][c] for c in OP2_RUBRICI_NOMENCL)
    return sum(_int(m["baza"][c]) + _int(m["tva"][c]) for c in OP2_RUBRICI_NOMENCL) + _int(m["total"] - rub)


def _op2_din_rapoarte_z(rapoarte, din_bon=()):
    """Rapoartele Z -> secțiunile op2 Î1, una pe lună (OPANAF 2194/2025, anexa D394 lit.G + instrucțiunile pct.13–17):
    nrAMEF = „numărul aparatelor de marcat electronice fiscale ce sunt utilizate în fiecare lună” (case DISTINCTE),
    nrBF = „numărul total al bonurilor fiscale emise în fiecare lună”, total = încasările lunii (valoarea cu TVA a
    tuturor cotelor, inclusiv 0%), baze/TVA pe cote. Sume în lei întregi, rotunjite o dată pe lună (half-up).
    Întoarce (op2, incomplete): un raport fără casă/bonuri, fără defalcare pe cote sau cu o cotă fără rubrică în op2 NU
    intră — se numește (decizia Costin 02.10: „refuz cu mesaj numit … nu să emită zero”)."""
    luni, incomplete = {}, []
    for z in rapoarte:
        lipsa = []
        if not z.get("nui") or not z.get("nr_bonuri"):
            lipsa.append("NUI-ul casei și numărul de bonuri fiscale")
        if not z.get("cote"):
            lipsa.append("defalcarea pe cote de TVA")
        straine = sorted({int(Decimal(str(c))) for c, b, t in z.get("cote") or []
                          if Decimal(str(c)) and int(Decimal(str(c))) not in OP2_RUBRICI_NOMENCL})
        if straine:
            lipsa.append("rubrica op2 pentru cota %s%%" % "/".join(map(str, straine)))
        if lipsa:
            incomplete.append({"numar": z.get("numar"), "data": str(z.get("data")), "lipsa": lipsa})
            continue
        luna = int(str(z["data"])[5:7])
        m = luni.setdefault(luna, {"case": set(), "nrBF": 0, "total": Decimal(0),
                                   "baza": {c: Decimal(0) for c in OP2_RUBRICI_NOMENCL},
                                   "tva": {c: Decimal(0) for c in OP2_RUBRICI_NOMENCL}})
        m["case"].add(str(z["nui"]).strip())
        m["nrBF"] += int(z["nr_bonuri"])
        for c, b, t in z["cote"]:
            b, t = _d(b), _d(t)
            m["total"] += b + t
            ci = int(Decimal(str(c)))
            if ci in OP2_RUBRICI_NOMENCL:
                m["baza"][ci] += b
                m["tva"][ci] += t
    # [decizia A 02.10] Î1 = încasările prin AMEF „cu excepția celor pentru care s-au emis facturi” (OPANAF 2194/2025
    # lit.G): suma facturii emise pe baza bonului se scade din luna bonului; factura rămâne în op1 (are partener).
    # nrBF rămâne numărul bonurilor emise (pct.14: „numărul total al bonurilor fiscale emise în fiecare lună”).
    for f in din_bon:
        luna = int(str(f["data"])[5:7])
        if f.get("fara_curs") or luna not in luni:
            incomplete.append({"numar": f["numar"], "data": str(f["data"]),
                               "lipsa": ["factura emisă pe baza bonului %s nu are %s" % (
                                   f["bon"], "cursul în lei" if f.get("fara_curs")
                                   else "un raport Z validat în luna bonului din care să se scadă")]})
            continue
        m = luni[luna]
        for ci, (b, t) in f["cote"].items():
            m["total"] -= b + t
            if ci in m["baza"]:
                m["baza"][ci] -= b
                m["tva"][ci] -= t
    for luna, m in luni.items():
        if m["total"] < 0 or any(v < 0 for v in m["baza"].values()):
            incomplete.append({"numar": "luna %02d" % luna, "data": "",
                               "lipsa": ["facturile emise pe baza bonurilor depășesc încasările din rapoartele Z ale lunii"]})
    op2 = []
    for luna in sorted(luni):
        m = luni[luna]
        o = {"tip_op2": "I1", "luna": luna, "nrAMEF": len(m["case"]), "nrBF": m["nrBF"], "total": _total_op2(m)}
        for c, camp in OP2_RUBRICI_NOMENCL.items():
            o["baza" + camp] = _int(m["baza"][c])
            o["TVA" + camp] = _int(m["tva"][c])
        op2.append(o)
    return op2, incomplete


def _op2_din_chitante(chitante):
    """[D394 Î2, decizia Costin 03.10.2026 „cotă pe chitanță”] Chitanțele fără factură ale firmei exceptate de la AMEF
    -> secțiunile op2 Î2, una pe lună (OPANAF 2194/2025 anexa 2 pct.13, 15–17): total = încasările lunii, baze/TVA pe
    cote — defalcarea chitanței e `activitati_amef.defalcare` (aceeași cu nota contabilă și cu D300), însumată pe lună și
    rotunjită o dată (lei întregi, half-up). Fără nrAMEF/nrBF: D394Validator v5 („daca tip_op2 = 'I2' atunci nrAMEF /
    nrBF nu trebuie sa fie completat”). Întoarce (op2, neclasificate): chitanța fără cotă NU intră — se numește."""
    from core.activitati_amef import defalcare
    luni, neclasificate = {}, []
    for ch in chitante:
        if ch.get("cota_tva") is None:
            neclasificate.append({"numar": "%s-%s" % (ch["serie"], ch["numar"]), "data": str(ch["data"])})
            continue
        luna = int(str(ch["data"])[5:7])
        m = luni.setdefault(luna, {"total": Decimal(0), "baza": {c: Decimal(0) for c in OP2_RUBRICI_NOMENCL},
                                   "tva": {c: Decimal(0) for c in OP2_RUBRICI_NOMENCL}})
        ci = int(Decimal(str(ch["cota_tva"])))
        b, t = defalcare(ch["suma"], ci)
        m["total"] += b + t
        if ci in OP2_RUBRICI_NOMENCL:      # cota 0 (scutit) intră doar în total; alta nu se poate emite (cote_permise)
            m["baza"][ci] += b
            m["tva"][ci] += t
    op2 = []
    for luna in sorted(luni):
        m = luni[luna]
        o = {"tip_op2": "I2", "luna": luna, "total": _total_op2(m)}
        for c, camp in OP2_RUBRICI_NOMENCL.items():
            o["baza" + camp] = _int(m["baza"][c])
            o["TVA" + camp] = _int(m["tva"][c])
        op2.append(o)
    return op2, neclasificate


def judete_partener(op1, judete_p, cuiuri_p):
    """[lotul 10, deficiența C69 — „valoare inventată pe documentul ANAF în loc de blocaj”] judP pentru fiecare op1 cu partener
    neînregistrat fără cuiP. Structura ANAF D394 (anaf_surse/d394_struct_anaf.txt, pct.222): „judP Judet beneficiar/ furnizor/ prestator
    C(2) Nomenclator … Obligatoriu pt tip_partener=2 și cuiP=null și taraP=RO”. Până azi se scria județul FIRMEI (proxy, „partenerul
    neinregistrat n-are adresa stocata”) și, fără el, „40” (București). Acum, prin analogie cu decizia Costin C69 pct.1 („Completez din
    ANAF … se blochează numai ce rămâne necompletat”, verbatim în DECIZII): județul PARTENERULUI — cel scris pe factură / pe operațiunea
    manuală, altfel cel din ANAF pentru codul lui fiscal (domiciliul fiscal, adus înaintea tranzacției; aici numai cache-ul) — iar ce
    rămâne fără județ oprește D394, cu partenerii numiți. {cheie op1: cod SIRUTA}."""
    from core import anaf_api as _anaf
    out, lipsa = {}, []
    for k in op1:
        tip, tp, _cota, cuiP, denP = k
        if tp != P_NEINREG or cuiP:
            continue
        coduri = judete_p.get(k) or set()
        if not coduri:
            for cb in sorted(cuiuri_p.get(k) or ()):
                cod = jud_siruta((_anaf.localitate_din_cache(cb) or {}).get("judet"))
                if cod:
                    coduri = {cod}
                    break
        if len(coduri) == 1:
            out[k] = next(iter(coduri))
        else:
            lipsa.append((denP or "?", tip, sorted(coduri)))
    if lipsa:
        # [lotul 11, decizia Costin 10.3 pct.4: „Localitatea și județul la PF și la firmele neînregistrate se completează în fișa
        # partenerului; refuzul declarației trimite direct acolo.”] refuzul trimite la fișa primului partener numit (ca D406,
        # `d406.tinta_fisa_partener`); județul se citește din fișă când factura nu-l are (`repo_d394.select_facturi`)
        from core.clienti_api import cheie_partener
        from core.erori import RefuzGenerare
        _n0, _t0, _c0 = lipsa[0]
        raise RefuzGenerare(
            "D394 nu se poate genera: lipsește județul pe factură la %s fără cod de TVA (persoane fizice sau firme neînregistrate) — D394 îl "
            "cere pentru fiecare partener fără cod (structura ANAF a declarației îl face obligatoriu): %s. Completează județul în fișa "
            "partenerului (Clienți / Furnizori) sau pe factura lui (ori la operațiunea adăugată manual) și generează din nou." % (
                _cate(len(lipsa), "partener", "parteneri"),
                "; ".join("%s (operațiunea %s%s)" % (n, t, (", pe facturi cu județe diferite: %s" % ", ".join(c)) if c else "")
                          for n, t, c in lipsa)),
            ecran="clienti" if _t0 in ("L", "LS", "V") else "furnizori", camp_ecran="partener:%s:judet" % cheie_partener(None, _n0))
    return out



def _eticheta_categorie_casa(categorie):
    """[lotul 12, C152] Felul operațiunii de casă, în cuvinte (`casa_api.ETICHETE_CATEGORIE`), nu codul intern."""
    from core.casa_api import ETICHETE_CATEGORIE as _ET
    return _ET.get(categorie, categorie).lower()

def calcul_d394(prof, perioada, date, manual=None):
    """PUR. facturi: [{cui, nume, directie, taxare_inversa, cota, baza, tva, tip_N?}].
    manual: [{tip, tip_partener, cota, cuiP, denP, nrFact, baza, tva}] pentru
    operatiuni pe care evidenta nu le poate deduce (bonuri, borderouri, art.331 pe cod).
    """
    an, luna = perioada.an, perioada.luna
    facturi = date.get("facturi") or []
    serii_emise = date.get("serii") or {}
    ops = (manual or {}).get("operatiuni") or []
    intracom = 0
    # [C19] secțiunile E / F: ce nu se declară în D394 (OPANAF 2194/2025, anexa 2, lit.E / F pct.10) — numit, nu tăcut
    excluse_import = []   # facturi primite din afara UE care nu sunt servicii (import de bunuri) sau fără axa bunuri / servicii
    excluse_ef_emise = []   # (document, tip_partener) facturi emise cu cota 0 către UE / din afara UE: livrări intracomunitare, export
    op1 = {}
    categorii = {}     # cheie op1 -> {categorii art.331} pentru op11
    # [R119, 02.09.2026] cheie op1 -> {id-uri de facturi}. Se curata la aceleasi `del op1[k]` ca
    # `categorii`: o operatiune scoasa din declaratie isi ia si facturile cu ea, deci nimeni nu poate
    # crede ca o factura a intrat cand de fapt a fost exclusa.
    incluse = {}
    avert = []
    nefacturabile = []   # [lotul 11, 440] documentele facturilor excluse (cota nedeclarabilă), ca avertismentul de la capăt să le numească
    excluse_N = []   # (nume, cui, baza) operatiuni N excluse - decizie Costin 04.08 (approach b)
    fara_cod = {}   # [17.5-Q10, F034] (motiv, regula) -> [(tip, partener, facturi)] operațiunile scoase fiindcă le lipsește codul art.331
    excluse_documente = []   # [17.5-Q10, F034] {cauza, facturi: [id]} — facturile de corectat, pe cauză (ecranul le leagă)

    # [lotul 10, C69] judP al partenerului neînregistrat fără cuiP (structura D394 pct.222: „Obligatoriu pt tip_partener=2 și cuiP=null și
    # taraP=RO”): județul scris pe factură / pe operațiunea manuală, sau codul lui fiscal (pentru ANAF), pe cheia op1
    judete_p, cuiuri_p = {}, {}
    # [17.5-K5, AC440] numai CUI-urile scrise cu mai multe denumiri pe documentele perioadei primesc denumirea fișei (cealaltă cale, o singură
    # denumire, rămâne exact ca înainte)
    nume_pe_cui = {}
    ultima_factura = {}
    for factura in facturi:
        tip_partener, cui = clasifica_partener(factura.get("cui"), factura.get("platitor_tva"))
        nume = str(factura.get("nume") or "").strip()
        if not cui or tip_partener == P_INVALID:
            continue
        nume_pe_cui.setdefault(cui, set()).add(nume)
        if nume:
            ordine = (str(factura.get("data_emitere") or ""), factura.get("factura_id") or 0)
            if cui not in ultima_factura or ordine > ultima_factura[cui][0]:
                ultima_factura[cui] = (ordine, nume)
    nume_manual = {}
    for op in ops:
        _, cui = clasifica_partener(str(op.get("cuiP") or ""))
        nume = str(op.get("denP") or "").strip()
        if cui:
            nume_pe_cui.setdefault(cui, set()).add(nume)
            if nume:
                nume_manual[cui] = nume
    _canon_cui = {}
    for cui, denumiri in sorted(nume_pe_cui.items()):
        if len(denumiri) > 1:
            fisa = (date.get("denumiri_fise") or {}).get(cui)
            if fisa:
                ales, sursa = fisa, "fișa partenerului"
            elif cui in ultima_factura:
                ales, sursa = ultima_factura[cui][1], "ultima factură"
            else:
                ales, sursa = nume_manual[cui], "ultima operațiune manuală"
            _canon_cui[cui] = ales
            avert.append("Partener %s: denumiri pe documente: %s. Denumirea folosită în D394: %s (%s)."
                         % (cui, ", ".join(sorted(denumiri)), ales, sursa))

    def _adauga(tip, tp, cota, cuiP, denP, nrFact, baza, tva, cat=None, fid=None, judet=None, cui_brut=None):
        # [V_cota0 10.08.2026] R217.2 (validator, PROBAT pe date populate + DUK): tip in
        # (LS,AS,N,V) => cota TREBUIE sa fie 0. V (livrare cu taxare inversa) nu declara TVA
        # (reverse charge la beneficiar); cota bunului sta in op11/detaliu (bazaLivV la
        # tip_partener=1, cota=0), NU pe op1. Fara asta, o livrare taxare inversa cu linii pe
        # cota bunului (ex.21) e respinsa: R217.2 + R68.2/R69.2 (nrLivV/bazaLivV nu au voie la
        # cota<>0) + R35. LS/AS/N sunt deja emise cu cota 0; V era singurul care purta cota
        # bunului. Centralizat aici ca sa acopere ambele cai (facturi + manual).
        # [17.5-K5, AC440] același CUI cu denumiri diferite pe documente: în declarație intră denumirea din fișa partenerului, când fișa e
        # identificată univoc (o singură denumire pe acel CUI); facturile se cumulează în grupul legal (tip, tip_partener, cotă, CUI) cerut
        # de R218.4; documentele-sursă își păstrează denumirea lor. În lipsa fișei folosim denumirea ultimului document identificat.
        if cuiP:
            _, cuiP = clasifica_partener(str(cuiP))
        _canon = _canon_cui.get(cuiP)
        if cuiP and _canon:
            denP = _canon
        k = (tip, tp, (0 if tip == "V" else int(cota)), cuiP or "", (denP or "")[:200])
        if tp == P_NEINREG and not cuiP:
            if jud_siruta(judet):
                judete_p.setdefault(k, set()).add(jud_siruta(judet))
            if str(cui_brut or "").strip():
                cuiuri_p.setdefault(k, set()).add(str(cui_brut).strip())
        if cat:
            categorii.setdefault(k, set()).add(cat)
        # [R119] Ce factura a produs randul. Pe aceeasi cheie ca `categorii`, deci se curata prin
        # aceleasi `del op1[k]` — o operatiune scoasa din declaratie isi ia si facturile cu ea.
        # O factura multi-cota apare pe mai multe chei: `set` dedupe.
        if fid is not None:
            incluse.setdefault(k, set()).add(fid)
        c = op1.setdefault(k, [0, Decimal(0), Decimal(0)])
        c[0] += int(nrFact)
        c[1] += _d(baza)
        c[2] += _d(tva)

    for f in facturi:
        tp, cui = clasifica_partener(f.get("cui"), f.get("platitor_tva"))
        if tp == P_INVALID:
            # [T3/G-d1 10.08.2026] BLOCAJ pre-DUK: un CUI cu prefix alfabetic care NU e cod de tara
            # recunoscut e un CUI RO gresit tastat, NU un partener strain. ANTERIOR devenea TACIT tip
            # 3/4 -> livrare scutita cota 0 (LS) -> DUK trecea cu DATE GRESITE (cea mai grava
            # neconformitate D394). Nu-l emitem tacit: numim partenerul si motivul exact.
            raise ValueError(
                "D394: partenerul \"%s\" are CUI \"%s\" cu prefix alfabetic care nu e cod de țară valid: e "
                "un CUI românesc greșit, nu partener străin. Un CUI românesc scris greșit (cu litere) nu se "
                "raportează ca partener străin. Corectează CUI-ul pe factură."
                % (f.get("nume") or "?", f.get("cui") or ""))
        # ACHIZITIILE INTRACOMUNITARE NU INTRA IN D394 - se declara in D390 (VIES).
        # Ghid ANAF: "Nu se inscriu achizitiile intracomunitare de bunuri si servicii
        # pentru care exista obligativitatea inscrierii in declaratia 390."
        # D394 e declaratie NATIONALA: partenerii 3/4 apar doar la LIVRARI (si la
        # achizitii cu taxare inversa efectuate pe teritoriul national de nestabiliti).
        if tp in (P_UE, P_NONUE):
            # [C19] OPANAF 2194/2025, anexa 2, lit.E / F pct.10: „se vor declara numai operaţiunile taxabile pentru care locul
            # livrării/prestării este în România conform art. 275, respectiv art. 278 din Codul fiscal şi, în cazul achiziţiilor de
            # bunuri/servicii, beneficiarul este obligat la plata TVA conform art. 307 alin. (2), (3), (5) şi (6) din Codul fiscal”; la F:
            # „Nu vor fi declarate operaţiunile de export şi import de bunuri […], precum şi operaţiunile care se înscriu în declaraţia
            # recapitulativă […] (formular 390)”. Până azi: emisele cu cota 0 intrau ca LS, iar serviciile primite din afara UE lipseau.
            doc = f.get("document") or "factura fără număr"
            if f.get("directie") == "primita":
                if tp == P_UE:
                    intracom += 1   # achiziția intracomunitară de bunuri / servicii: D390
                    continue
                if f.get("axa") != "servicii":
                    excluse_import.append(doc)   # importul de bunuri (TVA în vamă) sau factura fără axa bunuri / servicii
                    continue
                # serviciul primit din afara UE: beneficiarul plătește TVA (CF art.307 alin.(2)), la cota standard (ca D300 rd.7 / rd.20)
                cota_c = cota_standard(an, luna)
                baza_c = _d(f.get("baza"))
                from core.tva_calcul import tva_din_baza as _tva_din_baza   # regula unică a TVA-ului din cotă (core/tva_calcul.py)
                _adauga("C", tp, cota_c, cui, f.get("nume"), f.get("nrFact", 1), baza_c, _tva_din_baza(baza_c, cota_c),
                        f.get("categorie_331"), fid=f.get("factura_id"))
                continue
            if not int(f.get("cota") or 0):
                excluse_ef_emise.append((doc, tp))   # livrare intracomunitară (D390) / export, prestare cu locul în afara României
                continue
        tip = tip_operatiune(f.get("directie"), f.get("taxare_inversa"), tp, f.get("furnizor_tva_incasare"))
        if tip == "N":
            # [approach a, 04.08.2026] N (achizitii de la parteneri NEINREGISTRATI, tip_partener=2). DESCOPERIRE
            # (proba jar v5 + DUK): validatorul INSTALAT v5 NU are atributul op1.tip_N (bunuri/servicii) - "tip_N
            # atribut necunoscut". Premisa approach b (tip_N = continut declarat) se baza pe un camp din pdf-ul de
            # structura INEXISTENT in v5 (tiparul ASI). N SE EMITE (tip_document=1, document_N=1), DAR pentru
            # persoana fizica (achizitie fara CUI) R233.6 CERE op11 cu codPR (categoria art.331 a bunurilor) +
            # detaliu(nrN/valN). codPR = CONTINUT DECLARAT, dar reutilizeaza categoria art.331 EXISTENTA pe factura.
            # Fara categorie -> N nu poate fi declarat valid -> ramane EXCLUS cu avertisment (contabilul o adauga).
            if codpr_N_din_categorie(f.get("categorie_331")):
                _adauga("N", P_NEINREG, 0, cui, f.get("nume"), f.get("nrFact", 1), f.get("baza"), 0,
                        f.get("categorie_331"), fid=f.get("factura_id"), judet=f.get("judet"), cui_brut=f.get("cui"))
            else:
                excluse_N.append((f.get("nume"), f.get("cui"), f.get("baza")))
            continue
        cota = int(f.get("cota") or 0)
        if cota not in COTE:
            avert.append("Cotă TVA %s nedeclarabilă (acceptate: %s) — factură ignorată."
                         % (cota, ", ".join(str(c) for c in COTE)))
            nefacturabile.append(f.get("document") or "factura fără număr")   # [440] numită la capăt, nu „(vezi mai sus)”
            continue
        # pct. 217: cota=0 permisa doar pentru LS/AS/N/V (ASI eliminat - vezi TIPURI)
        if cota == 0 and tip not in TIP_COTA_ZERO:
            # [A6 06.08.2026] o LIVRARE (L) cu cota 0 catre partener RO cu CUI e o livrare SCUTITA (LS),
            # nu o operatiune de aruncat: pct.215 interzice N la tip_partener=1, V=taxare inversa (deja
            # rutata), iar rezumat1 R41.1 cere "cota 0 -> facturiLS indiferent de partener". Reclasificam
            # L->LS in loc s-o pierdem tacut. Reconcilierea (d394_reconciliere) acopera doar cota>0 ->
            # neafectata. Alte tipuri (A/C) cu cota 0 raman semnalate vizibil.
            if tip == "L":
                tip = "LS"
            else:
                avert.append("Operațiune tip %s cu cotă 0 (partener %s) — ANAF acceptă cota 0 "
                             "doar pentru %s. Verifică factura." % (tip, cui or "fără CUI",
                                                                    "/".join(TIP_COTA_ZERO)))
                nefacturabile.append(f.get("document") or "factura fără număr")
                continue
        _adauga(tip, tp, cota, cui, f.get("nume"), f.get("nrFact", 1), f.get("baza"), f.get("tva"),
                f.get("categorie_331"), fid=f.get("factura_id"), judet=f.get("judet"), cui_brut=f.get("cui"))

    for op in ops:
        if op.get("tip") not in TIPURI:
            # [GARD CLASA] operatiune manuala a contabilului cu tip gresit -> eroare vizibila, nu drop tacit.
            raise ValueError("D394: operațiune manuală cu tip necunoscut %r (acceptate: %s). Un tip introdus "
                             "de contabil care nu e în lista trebuie să producă eroare vizibilă, nu să dispară "
                             "tacut din declarație." % (op.get("tip"), ", ".join(map(str, TIPURI))))
        if op.get("tip") == "N":
            # [approach a] N inclus cu tip_document=1 + document_N + op11(codPR) DOAR daca are categorie art.331
            # (R233.6 persoana fizica). Fara categorie -> exclus cu avertisment (vezi calea auto).
            if codpr_N_din_categorie(op.get("categorie_331")):
                _adauga("N", P_NEINREG, 0, op.get("cuiP"), op.get("denP"), op.get("nrFact") or 1,
                        op.get("baza"), 0, op.get("categorie_331"), judet=op.get("judP"))
            else:
                excluse_N.append((op.get("denP"), op.get("cuiP"), op.get("baza")))
            continue
        # [manual_codPR 10.08.2026] SPEC OFICIAL anaf_surse/d394_struct_anaf.txt poz.233:
        # "Pt ((tip in (V,C) si tip_partener=1) sau (tip=N si ...)) sectiunea <op11> este
        # OBLIGATORIE". O operatiune manuala C (achizitie art.331) / V (livrare cu taxare
        # inversa) catre partener TVA RO (tip_partener=1) trebuie sa poarte codPR in <op11>,
        # altfel op1 se emite FARA op11 -> DUKIntegrator R233.5 respinge. Contractul manual
        # duce categoria art.331 in campul categorie_331 (numele categoriei "deseuri"/"cereale"
        # ... SAU subcodul NC direct, exact ca pe calea facturilor); build op11 (mai jos) o
        # transforma in codPR prin acelasi nomenclator. Fara acest argument C/V manual emitea
        # op1 fara op11 (neconformitate confirmata).
        _adauga(op["tip"], int(op.get("tip_partener") or P_TVA_RO), op.get("cota") or 0,
                op.get("cuiP"), op.get("denP"), op.get("nrFact") or 1,
                op.get("baza"), op.get("tva"), op.get("categorie_331"), judet=op.get("judP"))

    if excluse_N:
        lista = "; ".join("%s (baza %s lei)" % (n or (c or "fără CUI"), _int(b)) for n, c, b in excluse_N)
        avert.append(
            "Atenție: EXCLUSE din D394 — %s (achiziții de la parteneri neînregistrați, persoane fizice), "
            "fiindcă lipsește categoria art.331 a bunurilor (codul produsului e obligatoriu la persoana "
            "fizică, regula DUK R233.6). Adaugă categoria produsului pe factură, ca să fie declarate. Furnizori și sume: "
            "%s. Restul declarației rămâne valid." % (_cate(len(excluse_N), "operațiune N", "operațiuni N"), lista))

    # [T1/G-c1 10.08.2026] CHECKSUM cuiP partener, PRE-DUK (altfel DUK il prinde brut: R218.2/R218.3).
    # Sursa canonica core.identitate (import read-only). Un CUI/CIF cu cifra de control gresita / lungime /
    # non-numeric era emis TACIT -> DUK il respingea la depunere. Acum: avertisment care NUMESTE partenerul
    # + motivul exact, PE FIECARE partener distinct (dedup pe (tip, cuiP)). NU exclude (clasificarea e
    # aceeasi ca in a doua cale -> reconciliere neafectata); DUK tot il respinge, dar userul stie motivul.
    # tip 1 = CUI RO (valideaza_cui); tip 2 = poate fi CUI/CNP/NIF (valideaza_cif); 3/4 = strain (RO N/A).
    _cuip_vazute = set()
    for (tip, tp, cota, cuiP, denP) in op1:
        if not cuiP or (tp, cuiP) in _cuip_vazute:
            continue
        _cuip_vazute.add((tp, cuiP))
        if tp == P_TVA_RO:
            ok, motiv = _vcui(cuiP)
            if not ok:
                avert.append("Partener \"%s\": CUI \"%s\" invalid (%s) - DUK regula R218.2 îl respinge. "
                             "Corectează CUI-ul pe factura." % (denP or "?", cuiP, motiv))
        elif tp == P_NEINREG:
            ok, _tid, motiv = _vcif(cuiP)
            if not ok:
                avert.append("Partener \"%s\": cod fiscal \"%s\" invalid (%s) - DUK regula R218.3 îl "
                             "respinge. Corectează codul pe factura." % (denP or "?", cuiP, motiv))

    # [R188, etapa 2 lotul G, 15.09.2026] ACELASI PARTENER CU DOUA ORTOGRAFII face declaratia de
    # NEDEPUS, si pana azi nimic n-o spunea. Cheia de grupare a generatorului e
    # `(tip, tip_partener, cota, cuiP, denP)` — denumirea INTRA in ea —, dar regula ANAF R218.4 cere
    # ca `(tip_partener, cota, tip, cuiP)` sa fie UNICA pe declaratie. Doua facturi catre acelasi
    # CUI, scrise cu nume usor diferite, produc doua `op1` si DUK respinge tot documentul.
    # Masurat pe `tenant_003`: trei `op1` cu `cuiP=95275466` si trei denumiri.
    #
    # NU se contopesc automat: *care denumire castiga* e o decizie, iar factura e autoritatea
    # (decizia 47) — corectura se face pe factura, nu in generator. Se face ce fac si R218.2/R218.3
    # de deasupra: se NUMESTE problema, cu partenerul si toate ortografiile lui.
    _ortografii = {}
    identitati_ambigue = []
    for (tip, tp, cota, cuiP, denP) in op1:
        if not cuiP:
            continue
        _ortografii.setdefault((tip, tp, cota, cuiP), set()).add(denP or "")
    for (tip, tp, cota, cuiP), _nume in sorted(_ortografii.items()):
        if len(_nume) < 2:
            continue
        # [17.5-K59, AC440] facturile grupului ambiguu, ca depunerea să se oprească lângă ele (nicio denumire impusă de aplicație)
        _fids = sorted({i for k, v in incluse.items() if k[:4] == (tip, tp, cota, cuiP) for i in v})
        identitati_ambigue.append({"cuiP": cuiP, "cauza": "Partenerul cu CUI %s apare cu %s (%s), fără o fișă care să stabilească denumirea; "
                                   "alege denumirea în fișa partenerului" % (cuiP, _cate(len(_nume), "denumire", "denumiri"),
                                                                             ", ".join("„%s”" % n for n in sorted(_nume))),
                                   "facturi": _fids})
        avert.append(
            "Partenerul cu CUI \"%s\" apare în declarație cu %s (%s) pe aceeași "
            "operațiune (tip %s, cota %s) — regula DUK R218.4 cere ca perechea (tip_partener, cotă, "
            "tip, CUI) să fie UNICĂ, deci respinge ÎNTREAGA declarație. Fișa partenerului cu acest CUI nu e identificată "
            "univoc (lipsește sau are mai multe denumiri): alege sau corectează fișa partenerului, apoi regenerează."
            % (cuiP, _cate(len(_nume), "denumire diferită", "denumiri diferite"), ", ".join('"%s"' % n for n in sorted(_nume)), tip, cota))

    # [T4/G-bc1 + G-bc2 10.08.2026] op1 care NECESITA op11 dar NU-l poate obtine -> EXCLUS aici, INAINTE de
    # rezumat1/rezumat2 (totalurile raman coerente) si de reconciliere. ANTERIOR (T4): op1 C/V (tip_partener=1)
    # fara categorie art.331 se emitea FARA op11 -> DUK R233.5 respingea, iar avertismentul NU bloca (avertiza-
    # dar-emite-invalid). Acum nu expediem XML pe care DUK il respinge - consistent cu excluderea N-fara-subcod.
    # G-bc2: un N (tip_partener=2) cu cuiP = CUI de FIRMA (nu CNP de persoana fizica) contrazice op11-ul de
    # persoana fizica -> DUK R233.4; il detectam (valideaza_cif: tip 'cui') si-l excludem cu motivul exact.
    for k in list(op1):
        tip, tp, cota, cuiP, denP = k
        if not _op11_necesita(tip, tp):
            continue
        if tp == P_NEINREG and tip == "N" and cuiP:
            _ok, _tid, _m = _vcif(cuiP)
            if _ok and _tid == "cui":
                avert.append(
                    "Operațiune N către partenerul „%s” (cod „%s”): codul e CUI de firmă, nu CNP de "
                    "persoană fizică. Categoria art.331 se cere la persoane fizice, iar un partener cu "
                    "CUI de firmă declarat ca persoană fizică e respins de DUK (DUK regula R233.4). Operațiunea "
                    "e în afara declarației; declar-o corect (persoană fizică fără CUI sau alt tip de "
                    "operațiune)." % (denP or "?", cuiP))
                del op1[k]
                categorii.pop(k, None)
                incluse.pop(k, None)
                continue
        cod, _bun, motiv = _op11_cod(k, categorii)
        if cod is None:
            # [17.5-Q10, F034] aceeași cauză, un singur avertisment (mai jos): partenerii și facturile de corectat, numite și legate pe ecran
            _regula = "R233.6" if tip == "N" else "R233.5"
            _ident = (denP or "?") + ((" (CUI %s)" % cuiP) if cuiP else "")
            fara_cod.setdefault((motiv, _regula), []).append((tip, _ident, sorted(incluse.get(k) or [])))
            del op1[k]
            categorii.pop(k, None)
            incluse.pop(k, None)
    for (motiv, _regula), ops in fara_cod.items():
        avert.append(
            # [17.5-Q12, F034 Design] literalul protejat „EXCLUSE” rămâne la începutul rezumatului (prima propoziție, la vedere); corectarea se face
            # în fișa documentului (subcodul NC, județul: `facturi_api.corecteaza_operatiune_n`), apoi D394 se generează din nou
            "EXCLUSE din D394: %s, %s: %s. Ar intra fără codul produsului art.331, pe care DUK (regula %s) îl respinge. Deschide documentul și "
            "completează categoria art.331 / subcodul NC, apoi generează din nou. Restul declarației rămâne valid." % (
                _cate(len(ops), "operațiune", "operațiuni"), motiv, "; ".join("%s (%s) — %s" % (ETICHETE_TIP[t], t, i) for t, i, _f in ops), _regula))
        excluse_documente.append({"cauza": "Operațiuni în afara declarației: %s" % motiv,
                                  "facturi": [fid for _t, _i, fs in ops for fid in fs]})

    # rezumat1: unic pe (tip_partener, cota), CALCULAT din op1 (pct. 38-40).
    # ATENTIE: setul de atribute e ASIMETRIC si e cel din validatorul v5, nu unul
    # dedus din numele tipului (dovedit pe Rezumat1.class 15.07.2026):
    #   are baza+tva pt L/A/C/AI ; bazaV FARA tvaV (la taxare inversa TVA e la
    #   beneficiar) ; facturi* DOAR pt AI/AS/LS ; bazaN+document_N pt tip N.
    # facturiL/A/C/V nu exista: numarul de facturi se citeste din op1.nrFact.
    rez1 = {}
    for (tip, tp, cota, cuiP, denP), (nr, baza, tva) in op1.items():
        r = rez1.setdefault((tp, cota), {})
        r["baza" + tip] = r.get("baza" + tip, Decimal(0)) + baza
        r["facturi" + tip] = r.get("facturi" + tip, 0) + nr
        if tip not in REZ1_FARA_TVA:
            r["tva" + tip] = r.get("tva" + tip, Decimal(0)) + tva
        if tip == "N":
            r["document_N"] = 1   # pct.60 = tip_document (facturi=1); conditioneaza facturiLS (R41.2)

    # Setul de campuri e EXACT: ce lipseste da eroare, ce e in plus la fel.
    for (tp, cota), r in rez1.items():
        ceruta = rez1_tipuri(tp, cota)
        for tip in ceruta:
            r.setdefault("facturi" + tip, 0)
            r.setdefault("baza" + tip, Decimal(0))
            if tip not in REZ1_FARA_TVA:
                r.setdefault("tva" + tip, Decimal(0))
        for k in list(r):
            if k == "document_N":
                continue   # document_N nu e un camp per-tip (nu se sterge la curatarea seturilor)
            tip = k.replace("facturi", "").replace("baza", "").replace("tva", "")
            if tip and tip not in ceruta:
                del r[k]

    # rezumat2: 0-4 aparitii, pe COTA, agregat din op1 pentru L/A/AI (dovedit prin
    # rulare: R84 "Nu exista sectiune Rezumat2 pentru cota = X pentru agregarea
    # valorilor din Op1" -> e obligatoriu pentru fiecare cota nenula din op1).
    # Restul campurilor (facturi simplificate FSL*/FSA*, bonuri BFAI, incasari) = 0:
    # iConta nu are inca facturi simplificate/AMEF. Se completeaza doar la op_efectuate=1.
    rez2 = {}
    # R99 (validator, dovedit 15.07.2026): "in sectiunea Rezumat2 corespunzatoare
    # cota=21 atributul nrFacturiA trebuie sa fie egal cu valoarea calculata (2)" -
    # rezumat2 centralizeaza pe FIRMA, iar achizitia cu taxare inversa (C) e tot o
    # ACHIZITIE: intra in nrFacturiA/bazaA/tvaA, nu are camp propriu. La fel, livrarea
    # cu taxare inversa (V) e tot o livrare, dar are cota 0 -> nu ajunge aici.
    REZ2_MAPARE = {"L": "L", "A": "A", "C": "A", "AI": "AI"}
    for (tip, tp, cota, cuiP, denP), (nr, baza, tva) in op1.items():
        camp = REZ2_MAPARE.get(tip)
        if cota == 0 or not camp:
            continue
        r = rez2.setdefault(cota, dict(REZ2_GOL))
        r["nrFacturi" + camp] += nr
        r["baza" + camp] += baza
        r["tva" + camp] += tva

    # informatii (pct. 122-125): nrCui2 = NR INREGISTRARI op1, restul = distinct cuiP
    cuis = {P_TVA_RO: set(), P_UE: set(), P_NONUE: set()}
    nr_op1_p2 = 0
    for (tip, tp, cota, cuiP, denP) in op1:
        if tp == P_NEINREG:
            nr_op1_p2 += 1
        else:
            cuis[tp].add(cuiP)
    inf = {
        "nrCui1": len(cuis[P_TVA_RO]), "nrCui2": nr_op1_p2,
        "nrCui3": len(cuis[P_UE]), "nrCui4": len(cuis[P_NONUE]),
        "nr_BF_i1": 0, "incasari_i1": 0, "incasari_i2": 0,
        "nrFacturi_terti": 0, "nrFacturi_benef": 0,
        # R131: nrFacturi > 0 <=> exista serieFacturi tip 2. Numarul REAL (din DB, pull) cand
        # e disponibil; apelantii puri (fara nr_facturi) cad pe spanul seriei (aproximatie).
        "nrFacturi": (date.get("nr_facturi") if date.get("nr_facturi") is not None
                      else (sum(1 + (b - a) for a, b in serii_emise.values()) if serii_emise else 0)),
        # R132 (validator): "Incepand cu perioada 1.2017 atributul nrFacturiL_PF
        # trebuie sa fie egal cu 0". Camp mort - livrarile catre persoane fizice
        # se declara ca op1 tip N/LS, nu aici.
        "nrFacturiL_PF": 0,
        "nrFacturiLS_PF": 0, "val_LS_PF": 0,
        "solicit": 0, "efectuat": 0,
    }
    # R135.1 (validator): "daca atributul sistemTVA = 0 atunci atributul tvaDed24 nu
    # trebuie sa fie completat". Campurile tvaDed*/tvaDedAI*/tvaCol* apartin sistemului
    # de TVA LA INCASARE - la sistem normal se OMIT, nu se pun pe 0.
    # Distinctia (dovedita prin rulare 15.07.2026):
    #  - tvaDed* / tvaCol* : TVA exigibila prin PROPRIUL sistem de TVA la incasare
    #    -> R135.1: la sistemTVA = 0 NU se completeaza.
    #  - tvaDedAI*         : TVA dedusa din facturi primite de la FURNIZORI cu TVA la
    #    incasare -> obligatorii MEREU (orice firma poate cumpara de la un astfel de
    #    furnizor, indiferent de sistemul propriu).
    # [A9 part 2 art.297 alin.2] tvaDedAI = TVA pe facturile AI (furnizor cu TVA la incasare) ACHITATE
    # in perioada (d394_struct:1909 „facturi achitate"), per cota. Calculat in pull() din decontari
    # (DB), pasat aici prin date - calcul_d394 ramane PUR. Absent (apelant pur / nicio plata AI) -> 0.
    # [lotul 10, deficiența 428] la sistemTVA = 1, tvaCol / tvaDed poartă cifrele (OPANAF 2194/2025, D394 pct.5.1 „TVA colectată aferentă
    # facturilor încasate în perioada de raportare indiferent de data la care acestea au fost emise [...], defalcată pe fiecare cotă”;
    # pct.5.2 „TVA deductibilă aferentă facturilor achitate în perioada de raportare [...] de la persoane impozabile care aplică sistemul
    # normal de TVA”). Până azi: 0 fix, deși decontările existau.
    _tva_ded_ai = date.get("tva_ded_ai") or {}
    _tva_ded = date.get("tva_ded") or {}
    _tva_col = date.get("tva_col") or {}
    for c in COTE:
        if not c:
            continue
        inf["tvaDedAI%d" % c] = _int(_tva_ded_ai.get(c, 0))
        if prof.get("tva_la_incasare"):
            inf["tvaDed%d" % c] = _int(_tva_ded.get(c, 0))
            inf["tvaCol%d" % c] = _int(_tva_col.get(c, 0))

    # [D394 op2 Î1, decizia B 02.10.2026] încasările prin casa de marcat, pe lună, din rapoartele Z (o singură sursă).
    op2, z_incomplete = _op2_din_rapoarte_z(date.get("rapoarte_z") or [], date.get("facturi_din_bon") or [])
    # [D394 Î2, decizia Costin 03.10] încasările din activitățile exceptate de la AMEF, din chitanțele fără factură
    op2_i2, i2_neclasificate = _op2_din_chitante(date.get("chitante_i2") or [])
    op2 += op2_i2
    for o in op2:
        sufix = o["tip_op2"].lower()   # i1 / i2 — rubricile rezumat2 baza_incasari_<tip> / tva_incasari_<tip>
        for c, camp in OP2_RUBRICI_NOMENCL.items():
            # DUK regulile R246–R255: fiecare rubrică op2 (obligatorie, deci prezentă și la 0) se agregă într-un
            # rezumat2 al cotei ei — „Nu exista sectiune Rezumat2 pentru cota = X pentru agregarea valorilor din Op2”
            r = rez2.setdefault(c, dict(REZ2_GOL))
            r["baza_incasari_" + sufix] += o["baza" + camp]
            r["tva_incasari_" + sufix] += o["TVA" + camp]
    inf["nr_BF_i1"] = sum(o["nrBF"] for o in op2 if o["tip_op2"] == "I1")
    inf["incasari_i1"] = sum(o["total"] for o in op2 if o["tip_op2"] == "I1")
    inf["incasari_i2"] = sum(o["total"] for o in op2 if o["tip_op2"] == "I2")
    for o in date.get("casa_nelegate") or []:
        # [D394 Î2, decizia Costin 03.10] semnal NUMIT, nu blocaj: la firma exceptată, o încasare fără chitanță (deci fără
        # factură) și fără caracter cunoscut de non-vânzare poate fi o vânzare nedeclarată la Î2
        avert.append("Încasare din registrul de casă fără chitanță și fără factură: %s, %s lei%s%s (%s). Firma e "
                     "exceptată de la casa de marcat — dacă e o vânzare, emite pentru ea o chitanță fără factură, cu "
                     "cota, ca să intre în D394 la încasările din activități exceptate (Î2)." % (
                         _data_ro(o["data"]), o["suma"], (", doc " + o["document"]) if o.get("document") else "",
                         (", " + o["partener"]) if o.get("partener") else "",
                         _eticheta_categorie_casa(o["categorie"])))

    # pct. 17 / validator: totalPlata_A = Suma(informatii.nrCui<i>) + Suma(rezumat2.baza[L+A+AI])
    total_plata = (inf["nrCui1"] + inf["nrCui2"] + inf["nrCui3"] + inf["nrCui4"]
                   + sum(_int(r["bazaL"]) + _int(r["bazaA"]) + _int(r["bazaAI"])
                         for r in rez2.values()))

    # D394Validator v5 (mesaj din jar, verificat pe DUK 02.10.2026): „daca atributul op_efectuate = 0 atunci sectiunea
    # Rezumat2 nu trebuie sa apara” — op2 aduce
    # rezumat2 (încasările Î1 pe cotă), deci încasările prin casa de marcat sunt operațiuni efectuate
    op_efectuate = 1 if (op1 or op2) else 0
    inf["efectuat"] = 0 if op1 else 1   # pct. 191: "nu a efectuat livrari..."

    op1_int = {k: [v[0], _int(v[1]), _int(v[2])] for k, v in op1.items()}
    rez1_int = {k: {kk: (_int(vv) if not kk.startswith("facturi") else int(vv))
                    for kk, vv in v.items()} for k, v in rez1.items()}
    # op11 — R233.5: "daca tip_partener = 1 si tip este in lista (C, V) atunci trebuie
    # completata cel putin o sectiune op11". codPR din nomenclatorul ANAF.
    # tvaPR nu se pune la (tip_partener=1 si tip=V) — regula din validator.
    # op11 — R233.5 (tp=1, tip C/V) si R233.6 (tp=2, tip N): codPR din nomenclatorul ANAF, obtinut prin
    # _op11_cod (sursa unica; cereale cer subcodul NC, nu centralizatorul '21' - poz.68-70). op1-urile care
    # NU pot obtine un cod valid au fost DEJA excluse mai sus (T4/G-bc1), inainte de rezumat1/rezumat2 si de
    # reconciliere, deci aici gasim mereu un cod pentru cele care necesita op11 (safety-continue pastrat).
    # tvaPR nu se pune la (tip_partener=1 si tip=V) si nici la N — regula din validator.
    op11 = {}
    for k, (nr, baza, tva) in op1.items():
        tip, tp, cota, cuiP, denP = k
        if not _op11_necesita(tip, tp):
            continue
        cod, bun, _motiv = _op11_cod(k, categorii)
        if cod is None:
            continue   # exclus deja mai sus; nu emitem niciodata op1 fara op11 cerut
        op11[k] = {"codPR": cod, "bun": bun, "nrFactPR": nr, "bazaPR": _int(baza),
                   "tvaPR": (None if tip in ("V", "N") else _int(tva))}

    # <detaliu> — R35: "Nu exista sectiune Detaliu pentru (tip_partener, cota,
    # document_N, codPR)". Centralizeaza op11 pe (tip_partener, cota, bun):
    #   tip V -> nrLivV / bazaLivV ; tip C -> nrAchizC / bazaAchizC / tvaAchizC
    # Formulele din validator (v1): bazaVc = Suma(op11.bazaPR pt op1.tip='V').
    detaliu = {}
    for k, o in op11.items():
        tip, tp, cota, cuiP, denP = k
        # detaliu.bun = CATEGORIA art.331 (21 = cereale), nu subcodul NC.
        # ANAF: "Codul 21 (cereale) e utilizat numai in cadrul centralizatorului si NU
        # la nivel de Detaliu" -> invers: op11.codPR = subcod NC (1005 porumb),
        # detaliu.bun = categoria (21). Dovedit: bun='1005' -> "nu se afla in lista".
        bun = o.get("bun") or o["codPR"]
        d = detaliu.setdefault((tp, cota, bun),
                               {"nrLivV": 0, "bazaLivV": 0, "nrAchizC": 0,
                                "bazaAchizC": 0, "tvaAchizC": 0, "nrN": 0, "valN": 0})
        if tip == "V":
            d["nrLivV"] += o["nrFactPR"]
            d["bazaLivV"] += o["bazaPR"]
        elif tip == "N":
            # Detaliu pt N (achizitii de la persoane fizice, tip_partener=2): nrN + valN (v5 Detaliu.class).
            d["nrN"] += o["nrFactPR"]
            d["valN"] += o["bazaPR"]
        else:
            d["nrAchizC"] += o["nrFactPR"]
            d["bazaAchizC"] += o["bazaPR"]
            d["tvaAchizC"] += (o["tvaPR"] or 0)

    # <serieFacturi> — R131: "nrFacturi > 0 daca si numai daca exista serieFacturi cu
    # tip 2"; R130: "daca exista serieFacturi cu tip 2 atunci trebuie sa existe cel
    # putin una cu tip 1". tip 1 = plaja ALOCATA (decizie interna), 2 = emise,
    # 3 = emise de beneficiari, 4 = emise de terti (acestea cer cui/den).
    # Seriile se deduc din facturile emise ale lunii; plaja alocata = cea folosita
    # (iConta nu tine inca decizii interne de alocare - vezi LIMITE).
    serii = []
    if serii_emise:
        for serie, (nmin, nmax) in sorted(serii_emise.items()):
            serii.append({"tip": 1, "serieI": serie, "nrI": nmin, "nrF": nmax})
            serii.append({"tip": 2, "serieI": serie, "nrI": nmin, "nrF": nmax})

    rez2_int = {c: {k: (int(v) if k.startswith("nrFacturi") else _int(v))
                    for k, v in r.items()} for c, r in rez2.items()}
    # [R119] Ce facturi au intrat efectiv in declaratie, pe cheia operatiunii. Sortate, ca
    # rezultatul sa fie determinist (aceleasi intrari -> acelasi obiect, deci si aceeasi amprenta).
    incluse_int = {k: sorted(v) for k, v in incluse.items()}
    # Operatiunile MANUALE n-au factura in spate (bonuri, borderouri, art.331 pe cod). Cine
    # confrunta cu e-Factura trebuie sa STIE cate sunt: fara cifra asta, o factura acoperita de o
    # operatiune manuala ar aparea ca "transmisa si nedeclarata", adica un rosu fals.
    manuale_fara_factura = sum(1 for k, v in op1.items() if k not in incluse)
    judp = judete_partener(op1, judete_p, cuiuri_p)
    res = Rezultat(an=an, luna=luna, prof=prof, op1=op1_int, rezumat1=rez1_int, judP=judp,
                   rezumat2=rez2_int, op11=op11, detaliu=detaliu, serii=serii,
                   informatii=inf, total_plata_a=total_plata, op_efectuate=op_efectuate,
                   facturi_incluse=incluse_int, manuale_fara_factura=manuale_fara_factura,
                   documente_excluse=[{"cauza": g["cauza"], "facturi": [{"factura_id": i, "eticheta": "factura"} for i in g["facturi"]]}
                                      for g in excluse_documente if g["facturi"]],
                   identitati_ambigue=[dict(g, facturi=[{"factura_id": i, "eticheta": "factura"} for i in g["facturi"]])
                                       for g in identitati_ambigue],
                   op2=op2, z_incomplete=z_incomplete, i2_neclasificate=i2_neclasificate,
                   casa_nelegate=[{"id": o["id"], "data": str(o["data"]), "document": o.get("document"),
                                   "suma": o["suma"], "categorie": o["categorie"]}
                                  for o in date.get("casa_nelegate") or []])
    res.avertismente = avert
    if intracom:
        res.avertismente.append(
            "%s de la parteneri din UE — nu intră în D394 (se declară în D390 - VIES)." % _cate(intracom, "achiziție", "achiziții"))
    if excluse_import:
        # [C19] F pct.10: importul de bunuri nu se declară; serviciul din afara UE se declară (tip C) numai cu axa „servicii” pe document
        _ex = list(dict.fromkeys(excluse_import))
        res.avertismente.append(
            "%s de la parteneri din afara UE nu intră în D394: %s. Importul de bunuri nu se declară aici (OPANAF 2194/2025, anexa 2, lit.F "
            "pct.10); dacă e un serviciu, alege „servicii” pe factură și generează din nou — serviciul intră în D394 la achiziții cu taxare "
            "inversă (CF art.307 alin.(2))." % (_cate(len(_ex), "factură primită", "facturi primite"), ", ".join(_ex)))
    if excluse_ef_emise:
        # [C19] E / F pct.10: livrarea intracomunitară (D390) și exportul nu se declară în D394
        _ue = list(dict.fromkeys(d for d, t in excluse_ef_emise if t == P_UE))
        _nu = list(dict.fromkeys(d for d, t in excluse_ef_emise if t == P_NONUE))
        if _ue:
            res.avertismente.append("%s fără TVA către parteneri din UE nu intră în D394 — livrările și prestările intracomunitare se declară "
                                    "în D390 (OPANAF 2194/2025, anexa 2, lit.E pct.10): %s." % (
                                        _cate(len(_ue), "factură emisă", "facturi emise"), ", ".join(_ue)))
        if _nu:
            res.avertismente.append("%s fără TVA către parteneri din afara UE nu intră în D394 — exportul și prestările cu locul în afara "
                                    "României nu se declară aici (OPANAF 2194/2025, anexa 2, lit.F pct.10): %s." % (
                                        _cate(len(_nu), "factură emisă", "facturi emise"), ", ".join(_nu)))
    if nefacturabile:
        # [lotul 11, 440, comanda Costin 11.1 pct.16] „fiecare cu textul ei” — nu „(vezi mai sus)”: se numesc facturile excluse
        _excl = list(dict.fromkeys(nefacturabile))   # o factură cu două cote nedeclarabile, o dată
        res.avertismente.append("%s din declarație, fiindcă au o cotă de TVA pe care D394 n-o primește: %s." % (
            _cate(len(_excl), "factură exclusă", "facturi excluse"), ", ".join(_excl)))
    if date.get("fara_serie"):
        n = len(date["fara_serie"])
        res.avertismente.append("%s fără serie (%s): în D394 %s cu seria „-”. Seria o stabilește firma la emitere — completeaz-o pe "
                                "factură." % ("O factură emisă" if n == 1 else _cate(n, "factură emisă", "facturi emise"),
                                             ", ".join("nr. %s" % x for x in date["fara_serie"][:10]), "apare" if n == 1 else "apar"))
    # [Retest 2 pct.15, comanda Costin 09.10.2026] „Rândul 11% arată «număr facturi 0», deși factura 2 are o linie de 11%.” E regula
    # ANAF, nu o greșeală — OPANAF 2194/2025, anexa 2, secțiunea a 2-a pct.5: „Prin excepţie, în situaţia în care în cuprinsul unei
    # facturi emise/primite există operaţiuni cu cote de TVA diferite, la rubrica «număr de facturi» se vor înscrie: valoarea 1 în
    # dreptul operaţiunii cu valoarea cea mai mare a TVA şi valoarea 0 pentru restul operaţiunilor”. Se spune pe ecran, ca cifra 0 să
    # nu pară o pierdere.
    _multi = {}
    for f in (date.get("facturi") or []):
        if len(f.get("cote_factura") or []) > 1:
            _multi[f.get("factura_id")] = f
    for f in sorted(_multi.values(), key=lambda x: str(x.get("document"))):
        alte = [c for c in f["cote_factura"] if c != f["cota_numarata"]]
        res.sinteza.append("Factura %s are operațiuni pe cotele %s: se numără o singură dată, la cota cu TVA-ul cel mai mare (%d%%); "
                           "la %s apare cu 0 facturi — OPANAF 2194/2025, instrucțiuni, secțiunea a 2-a pct.5."
                           % (f.get("document"), ", ".join("%d%%" % c for c in f["cote_factura"]), f["cota_numarata"],
                              ", ".join("%d%%" % c for c in alte)))
    # [17.5-K5, AC441] declarantul trimestrial vede trimestrul („D394 T3/2026 (iulie–septembrie) cuprinde …”); luna 09 rămâne numai în XML (cerută
    # tehnic de structură); declarantul lunar vede luna
    try:
        _tip_per = tip_d394(prof)
    except Exception:   # noqa: BLE001 — perioada fiscală necitită: eticheta lunii, ca înainte
        _tip_per = "L"
    _LT = ("ianuarie–martie", "aprilie–iunie", "iulie–septembrie", "octombrie–decembrie")
    _et_per = ("T%d/%d (%s)" % ((luna - 1) // 3 + 1, an, _LT[(luna - 1) // 3]) if _tip_per == "T" else "%02d/%d" % (luna, an))
    res.sinteza.append(   # [08.10, V5] sinteza cifrelor, nu avertisment
        "D394 %s cuprinde: parteneri plătitori de TVA din România — %d; neînregistrați în scopuri de TVA — %d; din UE — %d; "
        "din afara UE — %d; %s." % (_et_per, inf["nrCui1"], inf["nrCui2"], inf["nrCui3"], inf["nrCui4"],
                                    _cate(len(op1), "operațiune", "operațiuni")))
    # [AC865] pasul 2 spune și bonurile fiscale (op2 Î1) din ACEEAȘI generare ca XML-ul: casele, bonurile, încasările și defalcarea lor
    i1 = [o for o in (res.op2 or []) if o.get("tip_op2") == "I1"]
    if i1:
        _lei = lambda x: "{:,}".format(int(Decimal(str(x or 0)))).replace(",", ".")   # noqa: E731 — sumele D394 sunt în lei întregi (nume propriu: nu umbrește _int al modulului)
        baza_i1 = sum((Decimal(str(o.get("baza" + c, 0) or 0)) for o in i1 for c in OP2_RUBRICI_NOMENCL.values()), Decimal(0))
        tva_i1 = sum((Decimal(str(o.get("TVA" + c, 0) or 0)) for o in i1 for c in OP2_RUBRICI_NOMENCL.values()), Decimal(0))
        res.sinteza.append("%s cu parteneri. Bonuri fiscale: %s, %s, încasări %s lei, din care bază %s lei și TVA %s lei."
                           % (_cate(len(op1), "operațiune", "operațiuni"), _cate(sum(o["nrAMEF"] for o in i1), "AMEF", "AMEF"),
                              _cate(sum(o["nrBF"] for o in i1), "bon", "bonuri"), _lei(sum(o["total"] for o in i1)), _lei(baza_i1),
                              _lei(tva_i1)))
    return res


def build_xml(res):
    """Ordinea elementelor e normativa: identificare -> informatii -> rezumat1 -> op1.
    Atentionare explicita in structD394: <informatii> se pozitioneaza in
    <declaratie394> INAINTE de <rezumat1>."""
    prof = res.prof or {}
    inf = res.informatii
    cui = _NEDIGIT.sub("", prof.get("cui") or "")
    adr = " ".join(x for x in [prof.get("adresa"), prof.get("oras"), prof.get("judet")]
                   if x).strip()
    sistem_tva = 1 if prof.get("tva_la_incasare") else 0
    # DOVEDIT 15.07.2026 pe validatorul instalat: <identificare> si <idReprezentant>
    # NU sunt taguri cunoscute de D394Validator v5 (tagurile reale: declaratie394,
    # informatii, rezumat1/2, op1/11/2, facturi, serieFacturi, detaliu, lista).
    # Atributele cui/caen/den/adresa/telefon/totalPlata_A/denR/functie_reprez sunt
    # INLINE pe radacina. structD394 (2020) le arata in <identificare> - documentul
    # e mai vechi decat validatorul, iar validatorul decide ce se depune.
    # ATRIBUTELE RADACINII = exact cele acceptate de D394Validator v5 (dovedit prin
    # strings pe Declaratie394.class, 15.07.2026). nume_declar/prenume_declar/
    # functie_declar NU exista in v5 (erau in structD394 2020) -> "atribut necunoscut".
    # Declarantul e blocul *_intocmit. Reguli incrucisate, citate din validator:
    #   "daca tip_intocmit = 0 atunci cif_intocmit trebuie sa fie CUI"
    #   "daca tip_intocmit = 0 sau (tip_intocmit = 1 si functie_intocmit necompletata)
    #    atunci calitate_intocmit trebuie sa fie completata"
    # Cabinetul/firma depune in nume propriu -> tip_intocmit=0 (persoana juridica),
    # cif_intocmit = CUI-ul firmei, calitate_intocmit completata, functie_intocmit=null.
    # [regula 4; C69, lotul 10] denR / functie_reprez / calitate_intocmit sunt obligatorii la ANAF: reprezentantul din profil, altfel
    # declarantul — pe care `erori_declarant` l-a cerut deja înainte de build_xml (genereaza:1499). Fără implicit „ADMINISTRATOR”.
    rep_den = prof.get("reprezentant_nume") or prof.get("declarant_nume")
    rep_fct = prof.get("reprezentant_functie") or prof.get("declarant_functie")
    calitate = prof.get("declarant_functie") or prof.get("reprezentant_functie")
    # [prsAfiliat 10.08.2026] SPEC OFICIAL anaf_surse/d394_struct_anaf.txt poz.6.a:
    # "prsAfiliat - Au fost efectuate operatiuni cu persoane afiliate in perioada de
    # raportare", N(1), camp OBLIGATORIU: =0 NU, =1 Da. NU e derivabil din datele iConta -
    # confruntat cu schema (tenant_016 DELTA): firma_profil / clienti / furnizori NU au nicio
    # coloana de persoana afiliata / related-party; 'afiliat' apare in provizioane.py si
    # tva_incasare.py doar ca PARAMETRU de calcul, nu ca date stocate despre parteneri. Sursa
    # onesta = un flag EXPLICIT pe profilul firmei. Pana cand coloana exista prof.get(...) e
    # None -> "0" = DECLARAT: fara operatiuni cu persoane afiliate (valoare declarata, NU
    # presupusa verificata). DDL recomandat (a se aplica de owner, nu aici):
    #   ALTER TABLE firma_profil ADD COLUMN are_operatiuni_afiliate boolean NOT NULL DEFAULT false;
    # firma_profil se citeste cu SELECT * -> coloana, odata adaugata, ajunge automat in prof.
    prs_afiliat = 1 if prof.get("are_operatiuni_afiliate") else 0
    A = ['<?xml version="1.0" encoding="UTF-8"?>']
    A.append('<declaratie394 xmlns="%s" luna="%d" an="%d" tip_D394="%s" sistemTVA="%d" '
             'op_efectuate="%d" prsAfiliat="%d" '
             'cui="%s" caen="%s" den="%s" adresa="%s" telefon="%s" '
             'cifR="%s" denR="%s" functie_reprez="%s" adresaR="%s" '
             'tip_intocmit="0" den_intocmit="%s" cif_intocmit="%s" calitate_intocmit="%s" '
             'optiune="0" totalPlata_A="%d">'
             % (NS, res.luna, res.an, tip_d394(res.prof), sistem_tva, res.op_efectuate, prs_afiliat,
                _esc(cui), _esc(prof.get("caen") or ""), _esc(_t(prof.get("nume") or "", _LIM["d394"]["den"])),
                _esc(_t(adr, _LIM["d394"]["adresa"])), _esc(prof.get("telefon") or ""),
                _esc(cui), _esc(_t(rep_den, _LIM["d394"]["denR"])), _esc(_t(rep_fct, _LIM["d394"]["functie_reprez"])), _esc(_t(adr, _LIM["d394"]["adresaR"])),
                _esc(_t(prof.get("nume") or "", _LIM["d394"]["den_intocmit"])), _esc(cui),
                _esc(_t(calitate, _LIM["d394"]["calitate_intocmit"])),
                res.total_plata_a))
    # <informatii> INAINTE de <rezumat1> (atentionare ANAF in structD394)
    ordine_inf = ["nrCui1", "nrCui2", "nrCui3", "nrCui4", "nr_BF_i1", "incasari_i1",
                  "incasari_i2", "nrFacturi_terti", "nrFacturi_benef", "nrFacturi",
                  "nrFacturiL_PF", "nrFacturiLS_PF", "val_LS_PF"]
    at = " ".join('%s="%d"' % (k, inf[k]) for k in ordine_inf if k in inf)
    at += " " + " ".join('%s="%d"' % (k, inf[k]) for k in sorted(inf)
                         if k.startswith(("tvaDed", "tvaCol")))
    # R191.1: "daca atributul solicit = 0 atunci atributul efectuat nu trebuie sa fie
    # completat" — efectuat apartine blocului de rambursare (solicit=1).
    at += ' solicit="%d"' % inf["solicit"]
    if inf["solicit"]:
        at += ' efectuat="%d"' % inf["efectuat"]
    A.append('  <informatii %s/>' % at)
    for (tp, cota) in sorted(res.rezumat1):
        r = res.rezumat1[(tp, cota)]
        camp = " ".join('%s="%d"' % (k, v) for k, v in sorted(r.items()))
        det = [(k, v) for k, v in sorted(res.detaliu.items()) if k[0] == tp and k[1] == cota]
        if not det:
            A.append('  <rezumat1 tip_partener="%d" cota="%d" %s/>' % (tp, cota, camp))
            continue
        A.append('  <rezumat1 tip_partener="%d" cota="%d" %s>' % (tp, cota, camp))
        for (_tp, _c, bun), d in det:
            at_d = ' bun="%s"' % _esc(bun)
            at_d += "".join(' %s="%d"' % (k, v) for k, v in sorted(d.items()) if v)
            A.append('    <detaliu%s/>' % at_d)
        A.append('  </rezumat1>')
    # ORDINEA sectiunilor, dovedita in D394Validator v5 (ValidatorImpl, 15.07.2026):
    #   declaratie394 -> informatii -> rezumat1 (-> detaliu) -> rezumat2 ->
    #   serieFacturi -> lista -> facturi -> op1 (-> op11)
    # Nu e cea din structD394 (2020), unde rezumat1 e primul si informatii la pct.121.
    for cota in sorted(res.rezumat2):
        r = res.rezumat2[cota]
        camp = " ".join('%s="%d"' % (k, v) for k, v in sorted(r.items()))
        A.append('  <rezumat2 cota="%d" %s/>' % (cota, camp))
    for s_ in res.serii:
        A.append('  <serieFacturi tip="%d" serieI="%s" nrI="%d" nrF="%d"/>'
                 % (s_["tip"], _esc(s_["serieI"]), s_["nrI"], s_["nrF"]))
    for k in sorted(res.op1, key=lambda x: (x[0], x[1], x[2], x[3])):
        tip, tp, cota, cuiP, denP = k
        nr, baza, tva = res.op1[k]
        # R220: tip_partener = 2 si cuiP necompletat -> taraP obligatoriu.
        # R232.2: tva se completeaza DOAR pentru tip in (A, L, C, AI); la taxare
        # inversa (V) si la neinregistrati (N/LS) TVA nu se declara aici.
        # R222.3: tip_partener = 2, cuiP necompletat, taraP = 'RO' -> judP obligatoriu.
        if cuiP:
            at = ' cuiP="%s"' % _esc(cuiP)
        else:
            # R222.3: tip_partener=2, cuiP necompletat, taraP='RO' -> judP obligatoriu. [lotul 10, C69] județul PARTENERULUI
            # (`judete_partener`, rezolvat în `calcul_d394`), nu al firmei și nu „40” implicit
            _jud = res.judP.get(k)
            if not _jud:
                raise ValueError("D394: partenerul %s n-are județul (judP) — nu se scrie unul inventat." % (denP or "?"))
            at = ' taraP="RO" judP="%s"' % _jud
        at += ' denP="%s" nrFact="%d" baza="%d"' % (_esc(_t(denP, _LIM["d394"]["denP"])), nr, baza)
        if tip in OP1_CU_TVA:
            at += ' tva="%d"' % tva
        if tip == "N":
            at += ' tip_document="1"'   # pct.228 (v5): OBLIGATORIU pt tip_partener=2 + N; calea auto = facturi=1
        o11 = res.op11.get(k)
        if not o11:
            A.append('  <op1 tip="%s" tip_partener="%d" cota="%d"%s/>' % (tip, tp, cota, at))
            continue
        A.append('  <op1 tip="%s" tip_partener="%d" cota="%d"%s>' % (tip, tp, cota, at))
        a11 = ' codPR="%s" nrFactPR="%d" bazaPR="%d"' % (o11["codPR"], o11["nrFactPR"],
                                                             o11["bazaPR"])
        if o11["tvaPR"] is not None:
            a11 += ' tvaPR="%d"' % o11["tvaPR"]
        A.append('    <op11%s/>' % a11)
        A.append('  </op1>')
    # [D394 op2 Î1] după op1 (structD394 pct.240: <op2> 0-24 apariții, ultima secțiune); rubricile Î1 toate prezente
    for o in res.op2:
        at = ' tip_op2="%s" luna="%d"' % (o["tip_op2"], o["luna"])
        if o["tip_op2"] == "I1":   # Î2: nrAMEF/nrBF „nu trebuie sa fie completat” (D394Validator v5)
            at += ' nrAMEF="%d" nrBF="%d"' % (o["nrAMEF"], o["nrBF"])
        at += ' total="%d"' % o["total"]
        # rubricile tuturor cotelor sunt OBLIGATORII („atributul trebuie sa existe”, D394Validator v5)
        at += "".join(' baza%s="%d" TVA%s="%d"' % (c, o["baza" + c], c, o["TVA" + c]) for c in OP2_RUBRICI_NOMENCL.values())
        A.append('  <op2%s/>' % at)
    A.append('</declaratie394>')
    return "\n".join(A)


def valideaza(res):
    """Erori care ar fi respinse oricum de ANAF — le spunem inainte."""
    erori = []
    prof = res.prof or {}
    if not (1 <= res.luna <= 12):
        erori.append("Lună invalidă.")
    if not _NEDIGIT.sub("", prof.get("cui") or ""):
        erori.append("Lipsă CUI declarant (obligatoriu).")
    else:
        # [T1/G-c1] CUI-ul PROPRIEI firme prezent-dar-invalid (checksum/lungime) -> DUK regula R6 il
        # respinge la depunere. Il verificam pre-DUK cu sursa canonica (core.identitate), nu doar non-gol.
        _ok, _motiv = _vcui(prof.get("cui"))
        if not _ok:
            erori.append("CUI declarant \"%s\" invalid (%s) - DUK regula R6 îl respinge; corectează CUI-ul "
                         "în profilul firmei." % (prof.get("cui"), _motiv))
    if not prof.get("caen"):
        erori.append("Lipsă cod CAEN în profilul firmei (obligatoriu în D394).")
    if not prof.get("nume"):
        erori.append("Lipsă denumire firmă.")
    if not prof.get("adresa"):
        erori.append("Lipsă adresă domiciliu fiscal (obligatorie).")
    if not prof.get("telefon"):
        erori.append("Lipsă telefon (obligatoriu în D394).")
    # [R102, 30.08.2026] R112.1 a validatorului, prinsa INAINTE de el: daca declaratia are
    # operatiuni de LIVRARE (L / LS / V), atunci cel putin unul din contoarele de facturi emise
    # trebuie sa fie strict pozitiv. Altfel XML-ul spune, in acelasi document, „am livrat" si
    # „n-am emis nicio factura" — iar DUKIntegrator il respinge cu textul lui brut.
    # DE CE SE INTAMPLA, masurat pe `tenant_017` (08/2026): singura factura emisa in perioada e
    # numerotata `FG-ICL`, FARA NICIO CIFRA, iar `nr_facturi_emise` numara doar facturile al caror
    # numar contine cifre (si pe drept: un numar fara cifre nu e o numerotare). Deci contorul iese
    # 0 peste o livrare reala. Aplicatia STIE asta si poate s-o spuna in cuvintele contabilului.
    _TIP_LIVRARE = ("L", "LS", "V")
    _inf = getattr(res, "informatii", None) or {}
    _are_livrari = any(str(k[0]) in _TIP_LIVRARE for k in (getattr(res, "op1", None) or {}) if k)
    if _are_livrari and not (_inf.get("nrFacturi") or _inf.get("nrFacturi_benef")
                             or _inf.get("nrFacturi_terti")):
        erori.append("D394 declară livrări, dar numărul facturilor emise în perioadă e 0 — "
                     "validatorul ANAF respinge (DUK regula R112.1). Se numără doar facturile al căror "
                     "număr conține cifre: verifică numerotarea facturilor emise din perioadă.")
    return erori


def pull(conn, schema, perioada, operatiuni=()):
    """Facturile lunii, cu cota din linii. O factura cu doua cote da doua intrari:
    op1 e unic pe (cuiP, tip, cota) — pct. 218. Intoarce (prof, {facturi, serii})."""
    an, luna = perioada.an, perioada.luna  # [fix NameError 10.08.2026] folosite la cota_standard (taxare inversa primita fara linii)
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        _repo.select_firma_profil(cur)
        cere_coloane_cursor(cur, _COLOANE_PROFIL, "firma_profil")   # [garda 27.07.2026]
        prof = dict(cur.fetchone() or {})
        # [06.08.2026] fereastra pe PERIOADA FISCALA TVA (ca d300.pull); trimestrial -> tot trimestrul.
        _inc, _sf = _fer(perioada, _ptv(prof))
        # [17.5-K61, AC885] facturile emise / primite numai din zilele înregistrării în scopuri de TVA (OPANAF 2194/2025, pct. 1 lit. a) și b):
        # persoanele înregistrate conform art. 316), ca D300 (`vector_fiscal_perioade.fereastra_inregistrata`)
        from core import vector_fiscal_perioade as _vfp
        _inc, _sf = _vfp.fereastra_inregistrata(cur, schema, _inc, _sf)
        inceput = _inc.isoformat()
        sfarsit = _sf.isoformat()
        # [lotul 10, deficiența 428] sistemTVA = firma a aplicat sistemul TVA la încasare în perioadă (perioadele din Date firmă), nu bifa
        # de azi — OPANAF 2194/2025: „e) sistem de TVA la încasare - se completează în cazul în care persoana impozabilă care depune
        # declaraţia a optat pentru aplicarea sistemului de TVA la încasare”
        from core import tva_incasare as _tvi
        prof["tva_la_incasare"] = _tvi.firma_in_sistem_in(cur, None, inceput, sfarsit)
        decontari = _tva_la_decontare(cur, inceput, sfarsit)
        # partener: de pe FACTURA (tert_*), in ambele directii. Vezi decizia de mai jos.
        # proformele nu se raporteaza (nu sunt facturi fiscale).
        rows = _repo.select_facturi(cur, inceput, sfarsit)
        # [lotul 11, C79] TVA-ul de pe factura furnizorului, pe cote (BG-23, `factura_tva_cote`): sursa tvaA a achizițiilor, ca în D300
        from core import repo_efactura as _ref, d300 as _d300f
        tva_facturi = {k: _d300f._tva_pe_cote(v) for k, v in _ref.tva_cote(
            cur, None, sorted({r["id"] for r in rows if r["directie"] == "primita" and not r["ti"]})).items()}
        rapoarte_z = _pull_rapoarte_z(cur, inceput, sfarsit)
        din_bon = _pull_facturi_din_bon(cur, inceput, sfarsit)
        # [D394 Î2, decizia Costin 03.10] chitanțele de vânzare (cu cotă) intră MEREU — o vânzare emisă rămâne vânzare
        # și dacă exceptarea se scoate ulterior (aceeași regulă ca D300); cele fără cotă (refuz numit) și semnalul
        # casei doar la firma marcată exceptată — la celelalte, chitanța fără cotă e o încasare de creanță (5311=4111)
        exceptata = bool(prof.get("activitate_exceptata_amef"))
        _chit = [dict(x) for x in _repo.select_chitante_fara_factura(cur, inceput, sfarsit)]
        # [lotul 07.10 B, comanda Costin A.3] exceptarea AMEF neleasă în Date firmă: o chitanță fără factură și fără cotă e
        # creanță la firma neexceptată și vânzare neclasificată la cea exceptată — aici răspunsul schimbă D394, deci se cere
        if prof.get("activitate_exceptata_amef") is None and any(x["cota_tva"] is None for x in _chit):
            from core import activitati_amef as _amef
            _e = ValueError("D394 nu se poate genera: " + str(_amef.refuz_nedeclarata()).replace(
                "Chitanța fără factură nu s-a emis: ", "în perioadă sunt chitanțe fără factură, iar "))
            _e.cod, _e.ecran = _amef.COD_NEDECLARATA, "date_firma"
            raise _e
        chitante_i2 = [x for x in _chit if exceptata or x["cota_tva"] is not None]
        casa_nelegate = []
        if exceptata:
            from core.casa_api import CATEGORII_FARA_VANZARE as _FV
            casa_nelegate = [dict(x) for x in _repo.select_casa_incasari_nelegate(cur, sorted(_FV), inceput, sfarsit)]
    facturi = []
    for r in rows:
        # [DECIZIA lui Costin, 15.09.2026 — DECIZII 47] Identitatea partenerului se citeste de pe
        # FACTURA (`tert_cui`/`tert_nume`), inghetata la emitere. Pana azi, pe facturile emise
        # castiga FISA CLIENTULUI (`c_cui`), adusa cu `LEFT JOIN clienti` — deci o corectura de CUI
        # in fisa schimba partenerul dintr-un D394 REGENERAT pentru o luna trecuta, desi documentul
        # emis spune altceva. *Factura e autoritatea; istoria se corecteaza prin storno si
        # reemitere, nu prin editarea fisei.*
        #
        # Fisa ramane rezerva: o factura veche fara `tert_cui` (emisa doar pe `client_id`, inainte
        # ca poarta de azi sa ceara codul fiscal) si-ar pierde altfel partenerul cu totul.
        emisa = (r["directie"] == "emisa")
        cui = (r["tert_cui"] or r["c_cui"] or "")
        nume = (r["tert_nume"] or r["c_nume"] or "")
        # [A1, 17.09.2026] Cursul facturii, din SURSA UNICA. O factura in valuta fara curs se EXCLUDE
        # din D394 (nu intra tacit ca lei) — la fel ca in D300, care semnaleaza aceleasi facturi.
        try:
            _curs = _sl.curs_factura(r)
        except _sl.LipsaCurs:
            continue
        comun = {"data_emitere": r.get("data_emitere"), "cui": cui, "nume": nume, "directie": r["directie"],
                 # [lotul 10, C69] județul partenerului de pe factură (judP la partenerul neînregistrat fără cod): `facturi.tert_judet`,
                 # când selecția facturilor îl aduce (`repo_d394.select_facturi`)
                 "judet": (r.get("tert_judet") or "").strip(),
                 "taxare_inversa": bool(r["ti"]), "categorie_331": r["categorie_331"],
                 "axa": (r.get("axa_ic") or "").strip().lower() or None,   # [C19] bunuri / servicii (D390, D300), None pe factura veche
                 "platitor_tva": r["tert_platitor_tva"],
                 # [A9 art.297 alin.2] furnizor RO cu TVA la incasare -> op1.tip = AI (deducere amanata)
                 "furnizor_tva_incasare": bool(r["furnizor_tva_incasare"]),
                 # [R119, 02.09.2026] id-ul facturii traverseaza pana la rezultat, ca declaratia
                 # sa poata SPUNE ce a inclus. Era selectat in SQL si se pierdea chiar aici.
                 "factura_id": r["id"],
                 # [Retest 2 pct.15] documentul, ca nota despre factura cu mai multe cote s-o poată numi
                 # [258] fără număr scris: se spune așa, nu se arată id-ul intern; `facturi.numar` conține deja seria
                 "document": (_serie_nr(r.get("serie"), r.get("numar"))
                              if str(r.get("numar") or "").strip() else "factura fără număr")}   # [lotul 11, 443] „FCT nr. 2”
        pe_cota = {}
        for l in (r["linii"] or []):
            if l.get("cota") is None or l.get("baza") is None:
                continue
            c = int(Decimal(str(l["cota"])))
            pe_cota[c] = pe_cota.get(c, Decimal(0)) + _d(l["baza"]) * _curs  # [A1] baza IN LEI
        if pe_cota:
            # [nrFact multi-cota, OPANAF 2194/2025 pct.C.5:1221-1227] Pentru o factura cu operatiuni
            # pe cote DIFERITE, la "numar de facturi" se inscrie valoarea 1 in dreptul operatiunii cu
            # TVA cea mai mare si 0 pentru rest (la TVA egal -> cota cea mai mare). ANTERIOR fiecare
            # split primea nrFact=1 -> o factura 2-cote raporta nrFact=2 (supra-numarare tacuta).
            _tva_cota = {c: b * Decimal(c) / Decimal(100) for c, b in pe_cota.items()}
            _tf = tva_facturi.get(r["id"])
            if _tf:
                # [lotul 11, C79 / C81] achiziția: tvaA = TVA-ul cotei de pe factura furnizorului, în lei (la valută, BT-111 împărțit pe
                # cote) — același ca nota și D300 (`contare_facturi.tva_lei_facturii`); CF art.299 alin.(1) lit.a, art.319 alin.(20) lit.j
                from core import contare_facturi as _cft
                _lei = _cft.tva_lei_facturii(_tf, {Decimal(c) for c in pe_cota}, r)
                if _lei is not None:
                    _tva_cota = {c: _lei[Decimal(c)] for c in pe_cota}
            _cota_nrfact = max(_tva_cota, key=lambda c: (_tva_cota[c], c))
            for cota, baza in sorted(pe_cota.items()):
                facturi.append(dict(comun, cota=cota, baza=baza, tva=_tva_cota[cota],
                                    nrFact=(1 if cota == _cota_nrfact else 0),
                                    cote_factura=sorted(pe_cota), cota_numarata=_cota_nrfact))
        else:
            # Factura fara linii (import / e-Factura fara detaliu): cota se deduce din
            # raportul tva/baza. ATENTIE la TAXARE INVERSA PRIMITA (tip C): documentul
            # are TVA = 0 (beneficiarul aplica 4426=4427, art. 331 + norme pct.109), dar
            # ANAF cere COTA BUNULUI: structD394 pct.217 - "valoarea 0 este permisa daca
            # si numai daca tip in (LS, AS, N, V)". C nu e in lista. (ASI eliminat - vezi TIPURI)
            # Fara asta, orice achizitie cu taxare inversa cadea din declaratie.
            total, tva = _sl.antet_lei(r)   # [A1] antet IN LEI (total_lei/tva_lei, sau total/tva x curs)
            baza = total - tva
            if tva and baza:
                cota = int((tva / baza * Decimal(100)).quantize(
                    Decimal("1"), rounding=ROUND_HALF_UP))
            elif bool(r["ti"]) and r["directie"] == "primita":
                # cota bunului: nu e pe document. Fara linii nu o putem sti -> cota
                # standard a perioadei, semnalata ca presupunere in avertismente.
                cota = cota_standard(an, luna)
            else:
                cota = 0
            facturi.append(dict(comun, cota=cota, baza=baza,
                                tva=(baza * Decimal(cota) / Decimal(100)
                                     if bool(r["ti"]) and r["directie"] == "primita" else tva)))
    # [17.5-K5, AC440] denumirea din fișa partenerului pe fiecare CUI al perioadei, numai când e unică (clienți și furnizori la un loc)
    _cuiuri = {clasifica_partener(f.get("cui"))[1] for f in facturi} - {None, ""}
    _cuiuri.update(cod for op in operatiuni if (cod := clasifica_partener(str(op.get("cuiP") or ""))[1]))
    denumiri_fise = {}
    if _cuiuri:
        with conn.cursor() as cur:
            # Păstrăm prefixele străine. Două coduri cu aceleași cifre în țări diferite sunt două identități.
            cheie = "regexp_replace(replace(upper(btrim(cui)), ' ', ''), '^RO', '')"
            cur.execute(f"SELECT {cheie} AS cod, btrim(nume) AS denumire FROM clienti "
                        f"WHERE {cheie} = ANY(%s) AND coalesce(btrim(nume), '') <> '' "
                        f"UNION SELECT {cheie}, btrim(nume) FROM furnizori "
                        f"WHERE {cheie} = ANY(%s) AND coalesce(btrim(nume), '') <> ''",
                        (sorted(_cuiuri), sorted(_cuiuri)))
            toate = {}
            for rand in cur.fetchall():
                cod, nume = (rand["cod"], rand["denumire"]) if isinstance(rand, dict) else rand
                toate.setdefault(cod, set()).add(nume)
        denumiri_fise = {cod: next(iter(nume)) for cod, nume in toate.items() if len(nume) == 1}
    return prof, {"facturi": facturi, "rapoarte_z": rapoarte_z, "facturi_din_bon": din_bon, "denumiri_fise": denumiri_fise,
                  "chitante_i2": chitante_i2, "casa_nelegate": casa_nelegate,
                  "serii": serii_emise(conn, schema, inceput, sfarsit),
                  "nr_facturi": nr_facturi_emise(conn, inceput, sfarsit),
                  "fara_serie": facturi_fara_serie(conn, inceput, sfarsit),
                  "tva_ded_ai": decontari["ded_ai"], "tva_ded": decontari["ded"], "tva_col": decontari["col"]}


def _pull_rapoarte_z(cur, inceput, sfarsit):
    """[D394 op2 Î1, decizia B] Rapoartele Z validate din perioadă, unul pe raport: {id, numar, data, nui, nr_bonuri,
    cote: [(cota, baza, tva)]}. `nui`/`nr_bonuri` None = raportul n-are rândul AMEF (îl numește `calcul_d394`)."""
    from core.raport_z import SURSE as _SURSE_Z
    out = {}
    for r in _repo.select_rapoarte_z(cur, _SURSE_Z, inceput, sfarsit):
        z = out.setdefault(r["id"], {"id": r["id"], "numar": r["numar"], "data": r["data"], "nui": r["nui"],
                                     "nr_bonuri": r["nr_bonuri"], "cote": []})
        if r["cota"] is not None:
            z["cote"].append((r["cota"], r["baza"], r["tva"]))
    return list(out.values())


def _pull_facturi_din_bon(cur, inceput, sfarsit):
    """[decizia A 02.10] Facturile emise pe baza unui bon fiscal: {numar, bon, data, cote: {cota: (baza, tva)}} în lei."""
    out = {}
    for r in _repo.select_facturi_din_bon(cur, inceput, sfarsit):
        f = out.setdefault(r["id"], {"numar": r["numar"], "bon": r["bon_fiscal_nr"], "data": r["bon_fiscal_data"],
                                     "cote": {}})
        try:
            curs = _sl.curs_factura(r)
        except _sl.LipsaCurs:
            curs = None
        if curs is None or r["cota"] is None:
            f["fara_curs"] = True
            continue
        c = int(Decimal(str(r["cota"])))
        b = _d(r["baza"]) * curs
        ob, ot = f["cote"].get(c, (Decimal(0), Decimal(0)))
        f["cote"][c] = (ob + b, ot + b * Decimal(c) / Decimal(100))
    return list(out.values())


def _tva_la_decontare(cur, inceput, sfarsit):
    """[lotul 10, deficiența 428] TVA-ul devenit exigibil / deductibil prin decontările din perioadă, pe cote: {"col", "ded", "ded_ai"} ->
    {cota: tva}. SURSA UNICĂ cu D300: `d300._pull_la_incasare` (aceleași decontări, același regim al facturii, aceeași alocare pe cote).
      col    — facturile EMISE în sistem încasate în perioadă (D394 pct.5.1, tvaCol);
      ded    — facturile PRIMITE de la furnizori în sistemul NORMAL, cu deducerea amânată pentru că FIRMA e în sistem (art.297 alin.(3)),
               plătite în perioadă (pct.5.2, tvaDed);
      ded_ai — facturile PRIMITE de la furnizori în sistem (art.297 alin.(2)), plătite în perioadă (pct.4.1 / 5.3, tvaDedAI).
    Înlocuiește `_tva_ded_ai_platite` (numai furnizorul în sistem; tvaCol / tvaDed erau 0)."""
    from core import d300 as _d300m, tva_incasare as _tvi
    out = {"col": {}, "ded": {}, "ded_ai": {}}
    for f in _d300m._pull_la_incasare(cur, inceput, sfarsit):
        k = "col" if f["directie"] == "emisa" else ("ded_ai" if f.get("furnizor_tva_incasare") else "ded")
        for d in f["decontari"]:
            ci, g = d["cota"], d["suma"]
            if ci and g:
                t = _tvi.tva_din_incasare(abs(g), ci) * (1 if g > 0 else -1)   # CF art.282 alin.(8): suta mărită, ca D300
                out[k][ci] = out[k].get(ci, Decimal(0)) + t
    return {k: {c: _int(v) for c, v in d.items()} for k, d in out.items()}


def nr_facturi_emise(conn, inceput, sfarsit):
    """Numarul REAL de facturi EMISE cu numar numeric in perioada. Struct D394 (poz.
    nrFacturi, d394_struct_anaf.txt:1797): 'Nr total facturi emise in perioada'. NU spanul
    seriei (min..max): la numerotare necontigua (45,46,50) spanul supra-numara (6 in loc de 3).
    Aceeasi populatie ca serii_emise (facturi emise cu cifre in numar) -> R131 pastrat
    (nrFacturi>0 <=> exista serieFacturi tip 2)."""
    from core.pdf_util import numar_in_serie
    n = 0
    with conn.cursor() as cur:
        for (numar,) in _repo.select_facturi_2(cur, inceput, sfarsit):
            if numar_in_serie(None, numar) is not None:
                n += 1
    return n


def serii_emise(conn, schema, inceput, sfarsit):
    """Plajele de facturi EMISE in PERIOADA [inceput, sfarsit): {serie: (nr_min, nr_max)}.
    R130/R131: nrFacturi > 0 <=> exista serieFacturi tip 2; tip 2 cere tip 1.
    Numarul se extrage din partea numerica a lui facturi.numar.
    [06.08.2026] Fereastra primita din pull (aliniata la perioada fiscala TVA), nu recalculata pe luna."""
    from core.pdf_util import numar_in_serie
    out = {}
    with conn.cursor() as cur:
        for serie, numar in _repo.select_facturi_3(cur, inceput, sfarsit):
            n = numar_in_serie(serie, numar)   # [08.10.2026, retest pct.6] „F1A3” în seria F1A = 3 (forma veche: 13)
            if n is None:
                continue
            if serie in out:
                out[serie] = (min(out[serie][0], n), max(out[serie][1], n))
            else:
                out[serie] = (n, n)
    return out


def facturi_fara_serie(conn, inceput, sfarsit):
    """[08.10.2026, retest pct.6] Numerele facturilor EMISE în perioadă fără serie: la ANAF ies în `serieFacturi` cu seria „-”. Se
    semnalează (avertisment), nu se inventează o serie — seria o stabilește firma la emitere (OMFP 2634/2015 anexa 1 pct.24)."""
    with conn.cursor() as cur:
        return [numar for serie, numar in _repo.select_facturi_3(cur, inceput, sfarsit) if serie == "-"]


def erori_generare(prof):
    """Poarta bazei nule: profil incomplet -> STOP cu mesaj clar, nu XML respins de ANAF."""
    erori = []
    if not str(prof.get("cui") or "").strip():
        erori.append("Lipsă CUI firma.")
    if not str(prof.get("nume") or "").strip():
        erori.append("Lipsă denumire firma.")
    from core.firma_profil_api import erori_declarant as _ed   # [R101] sursa unica
    erori += _ed(prof)
    return erori


def genereaza(conn, schema, perioada, manual=None):
    manual = cheie_manual(manual, "operatiuni")
    if perioada.luna is None or not (1 <= perioada.luna <= 12):
        raise ValueError("D394 lunar: luna invalidă: %r" % perioada.luna)
    operatiuni = (manual or {}).get("operatiuni") or []
    prof, date = pull(conn, schema, perioada, operatiuni) if operatiuni else pull(conn, schema, perioada)
    _er = erori_generare(prof)
    if _er:
        raise ValueError("D394 nu se poate genera: " + " ".join(_er))
    res = calcul_d394(prof, perioada, date, manual)
    if res.documente_excluse or res.identitati_ambigue:   # [17.5-Q10, F034; 17.5-K59, AC440] facturile de corectat, cu seria și numărul
        _grupuri = res.documente_excluse + res.identitati_ambigue
        with conn.cursor() as _cur_ex:
            _cur_ex.execute(f"SELECT id, serie, numar FROM {schema}.facturi WHERE id = ANY(%s)",
                            ([d["factura_id"] for g in _grupuri for d in g["facturi"]],))
            _nr = {r[0]: _serie_nr(r[1], r[2]) for r in _cur_ex.fetchall()}
        for g in _grupuri:
            for d in g["facturi"]:
                d["eticheta"] = "factura %s" % _nr.get(d["factura_id"], d["factura_id"])
    if res.z_incomplete:
        # [D394 op2 Î1, decizia Costin 02.10] refuz NUMIT, nu op2 pe zero: ce lipsește, pe ce raport
        _e = ValueError("D394 nu se poate genera: încasările prin casa de marcat (secțiunea Î1) cer, pentru fiecare "
                        "raport Z validat din perioadă, NUI-ul casei, numărul de bonuri fiscale și defalcarea pe cote, "
                        "iar facturile emise pe baza bonurilor trebuie să se poată scădea dintr-un raport Z al lunii lor. "
                        "Lipsesc: " + "; ".join("%s%s — %s" % (z["numar"], (" din " + _data_ro(z["data"])) if z["data"] else "",
                                                               ", ".join(z["lipsa"])) for z in res.z_incomplete) + ".")
        # motivul ca DATĂ (cod + rapoartele), ca refuzul să se poată verifica fără a citi fraza
        _e.cod, _e.rapoarte = "D394_Z_INCOMPLET", [z["numar"] for z in res.z_incomplete]
        raise _e
    if res.i2_neclasificate:
        # [D394 Î2, decizia Costin 03.10] firmă exceptată cu încasări neclasificate -> refuz NUMIT, nu Î2 pe zero
        _e = ValueError("D394 nu se poate genera: firma e marcată exceptată de la casa de marcat, iar încasările din "
                        "activitatea exceptată (secțiunea Î2) se declară pe cote de TVA. Chitanțele fără factură de mai "
                        "jos nu au cota: " + "; ".join("%s din %s" % (x["numar"], _data_ro(x["data"]))
                                                        for x in res.i2_neclasificate)
                        + ". Stabilește cota fiecăreia în Casă (chitanța rămâne aceeași, nota ei se reface pe venit și "
                          "TVA) și generează din nou.")
        _e.cod, _e.chitante = "D394_I2_NECLASIFICAT", [x["numar"] for x in res.i2_neclasificate]
        raise _e
    # POARTA A DOUA CALE (gard de continut, 05.08.2026, pas 2/6): reconciliere pe totalurile
    # rezumat2 dintr-un recalcul INDEPENDENT al liniilor brute. Divergenta = HARD-BLOCK care
    # numeste ambele valori; NU repara tacit (tipar DECIZII 05.08). Vezi core/d394_reconciliere.py.
    from core.d394_reconciliere import verifica_reconciliere
    verifica_reconciliere(conn, perioada, res, manual)
    # [R93, 30.08.2026] BLOCANT, nu avertisment — si asta e chiar reparatia.
    # `valideaza(res)` contine exact aceleasi cerinte pe care D100/D101/D205 le opresc CURAT, cu
    # mesaj in clar (adresa domiciliului fiscal, telefon, CAEN, CUI valid). Aici erau impinse in
    # `avertismente`, deci generarea continua si XML-ul pleca incomplet. Masurat pe `tenant_001`,
    # 29.08.2026, prin arbitrul oficial: DUKIntegrator il respinge cu „eroare atribut: adresa:
    # atribut prezent dar vid nepermis" (plus `telefon` si `adresaR`). Contabilul primea eroarea
    # BRUTA a validatorului ANAF in locul propozitiei pe care aplicatia o avea deja scrisa.
    # O obligatie declarata intr-un singur loc (`firma_profil_api.OBLIGATORII`) nu are voie sa fie
    # poarta in trei module si avertisment in al patrulea.
    _er_camp = valideaza(res)
    if _er_camp:
        raise ValueError("D394 nu se poate genera: " + " ".join(_er_camp))
    res.modul, res.reguli = MODUL, REGULI
    # [17.5-W, AC184] rapoartele Z cu nota în ciornă NU intră în decont (numai Z validat); decontul spune ce îi lipsește, ca PRIM avertisment
    # (textul și fereastra: `coada_api`, aceleași ca la D300 și la refuzul depunerii)
    from core import coada_api as _coada
    _av_z = _coada.avertisment_rapoarte_z_decont(conn, schema, perioada, tip="d394")
    if _av_z:
        res.avertismente.insert(0, _av_z)
    _xml = build_xml(res)
    from core.reconciliere_emis import verifica_total_plata_a as _vte
    _vte("d394", _xml, res.total_plata_a)   # poarta pe ARTEFACT: totalPlata_A parsat din emis == res
    from core import rectificativa as _rect   # [lotul 11, C77]
    _st = _rect.stabileste(conn, schema, "d394", perioada.an, perioada.luna)
    res.rectificativa, res.depunere_anterioara_nr = _st.mentiune, _st.nr
    return _xml, res


# ============================================================
#  [lotul 12, C19 — comanda Costin 12.3 pct.6, verbatim în DECIZII] „rectificativa D394 pentru o perioadă deja depusă se generează
#  doar la cererea contabilului, cu diferențele față de cea depusă arătate înainte; niciodată automat.”
#
#  TEMEI: OPANAF 2194/2025 anexa nr.2 pct.3: „În cazul în care, după depunerea declaraţiei, persoana impozabilă constată existenţa unor
#  omisiuni/erori în datele declarate, aceasta trebuie să depună o nouă declaraţie corect completată cu operaţiunile care necesită
#  modificarea şi/sau operaţiunile care nu au fost declarate, declaraţie care înlocuieşte declaraţia informativă depusă iniţial.”
#  MARCAJUL: D394 nu are bifă de rectificativă în XML — atributele rădăcinii din D394Validator v5 (Declaratie394.class, constant pool:
#  luna, an, tip_D394, sistemTVA, op_efectuate, prsAfiliat, cui, caen, den, adresa, …, optiune, schimb_optiune, totalPlata_A) n-au
#  `d_rec`; `optiune` e acordul de consultare a datelor partenerilor, nu rectificarea. A doua declarație pe perioadă ÎNLOCUIEȘTE prima
#  (`rectificativa.FARA_MARCAJ_IN_XML`), deci XML-ul rectificativei e o declarație completă, iar ce o deosebește e DOAR conținutul —
#  exact ce contabilul vede înainte, ca diferențe față de XML-ul depus păstrat (`public.declaratii_depuse.xml`).
#
#  AICI: numai citirea XML-ului și diferențele (fără bază). POARTA (depunerile, confirmarea) e `rectificativa.poarta_d394`, chemată de
#  `uc_declaratii.poarta_cererii` pe fiecare drum al cererilor; NU în `genereaza`: scripturile de citire (cifrele de referință,
#  amprentele) generează D394 pe perioade depuse fără să producă ceva de depus.
# ============================================================
#: cartușele formularului pe tipul partenerului (OPANAF 2194/2025 anexa nr.2 secțiunea 1 lit.C–F; lista lor de detaliu, secțiunea a 2-a)
LITERA_TIP_PARTENER = {1: "C", 2: "D", 3: "E", 4: "F"}

#: numele rubricilor XML pe care le vede contabilul în diferențe — coloana „Denumire câmp” din structD394 (anaf_surse/d394_struct_anaf.txt);
#: o rubrică nenumită aici își păstrează numele din XML (numele pe care îl dă și validatorul ANAF în erori)
ETICHETE_CAMP = {
    "luna": "luna", "an": "anul", "tip_D394": "tip D394 (lunar / trimestrial / semestrial / anual)",
    "sistemTVA": "sistemul de TVA (0 normal, 1 la încasare)", "op_efectuate": "operațiuni efectuate (1 da, 0 nu)",
    "prsAfiliat": "operațiuni cu persoane afiliate (1 da, 0 nu)", "cui": "cod de înregistrare în scopuri de TVA", "caen": "cod CAEN",
    "den": "denumire", "adresa": "domiciliul fiscal", "telefon": "telefon", "cifR": "codul fiscal al reprezentantului",
    "denR": "denumirea reprezentantului", "functie_reprez": "funcția reprezentantului", "adresaR": "adresa reprezentantului",
    "den_intocmit": "întocmit de — denumire", "cif_intocmit": "întocmit de — cod fiscal", "calitate_intocmit": "întocmit de — calitatea",
    "totalPlata_A": "suma de control", "nrCui1": "nr. persoane, tip partener 1", "nrCui2": "nr. persoane, tip partener 2",
    "nrCui3": "nr. persoane, tip partener 3", "nrCui4": "nr. persoane, tip partener 4",
    "nrFacturi": "nr. total facturi emise în perioadă", "nrFact": "nr. facturi", "baza": "baza impozabilă", "tva": "TVA",
    "denP": "denumirea partenerului", "taraP": "țara partenerului", "judP": "județul partenerului", "codPR": "cod produs",
    "nrFactPR": "nr. facturi", "bazaPR": "baza impozabilă", "tvaPR": "TVA", "nrAMEF": "nr. de aparate de marcat",
    "nrBF": "nr. bonuri fiscale", "total": "total încasări",
}

#: ordinea secțiunilor în lista diferențelor = ordinea formularului (antet, I, rezumatele C–F, H, seriile, listele, G)
_ORDINE_SECTIUNE = {"antet": 0, "informatii": 1, "rezumat1": 2, "rezumat2": 3, "serieFacturi": 4, "op1": 5, "op2": 6}


def _fara_ns(nume):
    return str(nume).rsplit("}", 1)[-1]


def _nr_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


#: rubricile rezumatelor pe tipul operațiunii: structD394 „facturiL = Σ op1(nrFact) pentru op1(tip)=L”, „bazaL = Σ op1(baza)”, „tvaL =
#: Σ op1(tva)” (la fel facturiA / bazaAI / tvaLS …) — numărul facturilor, baza și TVA-ul operațiunilor de tipul acela
_RE_RUBRICA_TIP = re.compile(r"^(facturi|baza|tva)(%s)$" % "|".join(sorted(TIPURI, key=len, reverse=True)))
_RUBRICA_TIP = {"facturi": "nr. facturi", "baza": "baza impozabilă", "tva": "TVA"}


def eticheta_camp(atribut):
    """„baza impozabilă (baza)” — numele din structD394 plus rubrica XML (o recunoaște din erorile validatorului); necunoscută -> rubrica."""
    e = ETICHETE_CAMP.get(atribut)
    m = None if e else _RE_RUBRICA_TIP.match(atribut)
    if m:
        e = "%s — %s" % (_RUBRICA_TIP[m.group(1)], ETICHETE_TIP[m.group(2)])
    return "%s (%s)" % (e, atribut) if e else atribut


def _rand_op1(a):
    part = a.get("denP") or ""
    if a.get("cuiP"):
        part = "%s (%s)" % (part, a["cuiP"]) if part else a["cuiP"]
    return "%s · %s · cota %s%%" % (a.get("tip") or "?", part or "partener fără nume", a.get("cota") or "?")


def randuri_xml(xml):
    """Rândurile unei D394 citite din XML: {cheie: (rând, {rubrică: valoare})}, cheia = (ordine, secțiune, identitatea rândului, a câta
    apariție). Identitatea: rezumatul pe (tip partener, cotă), lista pe (tip, tip partener, cotă, cod partener — sau numele, fără cod),
    produsul de taxare inversă pe cod, seria pe (tip, serie), Î1/Î2 pe lună. None = XML lipsă sau ilizibil (diferențele nu se pot calcula)."""
    import xml.etree.ElementTree as _ET
    if not xml or not str(xml).strip():
        return None
    try:
        rad = _ET.fromstring(str(xml).encode("utf-8"))
    except _ET.ParseError:
        return None
    if _fara_ns(rad.tag) != "declaratie394":
        return None
    out, vazute = {}, {}

    def pune(fel, sect, ident, rand, campuri):
        baza = (_ORDINE_SECTIUNE.get(fel, len(_ORDINE_SECTIUNE)), sect, tuple(str(x if x is not None else "") for x in ident))
        i = vazute[baza] = vazute.get(baza, 0) + 1   # doi parteneri fără cod cu același nume: al doilea e alt rând
        out[baza + (i,)] = (rand if i == 1 else "%s (al %d-lea)" % (rand, i), {_fara_ns(k): v for k, v in campuri.items()})

    def fara(a, *chei):
        return {k: v for k, v in a.items() if _fara_ns(k) not in chei}

    def tp_eticheta(a):
        tp = _nr_int(a.get("tip_partener"))
        return LITERA_TIP_PARTENER.get(tp, "?"), ETICHETE_TIP_PARTENER.get(tp, "tip %s" % a.get("tip_partener"))

    pune("antet", "Antet; A–B. Date de identificare", (), "—", dict(rad.attrib))
    for poz, el in enumerate(rad):
        fel, a = _fara_ns(el.tag), {_fara_ns(k): v for k, v in el.attrib.items()}
        if fel == "informatii":
            pune(fel, "I. Alte informații", (), "—", a)
        elif fel == "rezumat1":
            lit, et = tp_eticheta(a)
            sect, rand = "%s. Rezumat — partener %s" % (lit, et), "cota %s%%" % a.get("cota")
            pune(fel, sect, (a.get("tip_partener"), a.get("cota")), rand, fara(a, "tip_partener", "cota"))
            for d in el:
                if _fara_ns(d.tag) == "detaliu":
                    pune(fel, sect, (a.get("tip_partener"), a.get("cota"), d.get("bun")), "%s · bunul %s" % (rand, d.get("bun")),
                         fara(dict(d.attrib), "bun"))
        elif fel == "rezumat2":
            pune(fel, "H. Rezumatul declarației", (a.get("cota"),), "cota %s%%" % a.get("cota"), fara(a, "cota"))
        elif fel == "serieFacturi":
            pune(fel, "Seriile facturilor", (a.get("tip"), a.get("serieI")),
                 "seria %s · %s" % (a.get("serieI"), ETICHETE_TIP_SERIE.get(_nr_int(a.get("tip")), "tip %s" % a.get("tip"))),
                 fara(a, "tip", "serieI"))
        elif fel == "op1":
            lit, et = tp_eticheta(a)
            sect, rand = "Secțiunea a 2-a, lista %s — partener %s" % (lit, et), _rand_op1(a)
            cod = a.get("cuiP") or ""
            ident = (a.get("tip"), a.get("tip_partener"), a.get("cota"), cod, "" if cod else a.get("denP"))
            pune(fel, sect, ident, rand, fara(a, "tip", "tip_partener", "cota", "cuiP", *(() if cod else ("denP",))))
            for o in el:
                if _fara_ns(o.tag) == "op11":
                    pune(fel, sect, ident + (o.get("codPR"),), "%s · cod %s" % (rand, o.get("codPR")), fara(dict(o.attrib), "codPR"))
        elif fel == "op2":
            t = a.get("tip_op2")
            pune(fel, "G. Încasări prin casa de marcat și din activități exceptate", (t, a.get("luna")),
                 "%s · luna %s" % ({"I1": "Î1", "I2": "Î2"}.get(t, t), a.get("luna")), fara(a, "tip_op2", "luna"))
        else:   # o secțiune pe care iConta.eu n-o scrie (venită în XML-ul depus): comparată pe poziție, cu numele ei din XML
            pune(fel, fel, (poz,), "poziția %d" % (poz + 1), a)
            for j, c in enumerate(el):
                pune(fel, fel, (poz, _fara_ns(c.tag), j), "poziția %d · %s %d" % (poz + 1, _fara_ns(c.tag), j + 1), dict(c.attrib))
    return out


_RE_NUMAR_RUBRICA = re.compile(r"-?\d+(?:\.\d+)?")


def _egale(a, b):
    """Aceeași valoare: numerele după valoare („09” = „9”), restul ca text."""
    if a == b:
        return True
    if a is None or b is None:
        return False
    sa, sb = str(a).strip(), str(b).strip()
    if _RE_NUMAR_RUBRICA.fullmatch(sa) and _RE_NUMAR_RUBRICA.fullmatch(sb):
        return Decimal(sa) == Decimal(sb)
    return False   # cel puțin unul nu e număr: textele, deja diferite, diferă


def diferente(xml_depus, xml_nou, lipsa_depus="—"):
    """[{sectiune, rand, camp, depus, nou}] — fiecare rubrică a D394 care se schimbă de la declarația depusă la cea generată acum, în
    ordinea formularului; un rând care apare / dispare are toate rubricile lui, cu „—” pe partea unde lipsește. `xml_depus` lipsă /
    ilizibil -> None (nu se poate compara)."""
    dep = randuri_xml(xml_depus)
    if dep is None:
        return None
    nou = randuri_xml(xml_nou) or {}
    out = []
    for k in sorted(set(dep) | set(nou)):
        rd, cd = dep.get(k, (None, {}))
        rn, cn = nou.get(k, (None, {}))
        for camp in list(cn) + [c for c in cd if c not in cn]:
            vd, vn = cd.get(camp), cn.get(camp)
            if not _egale(vd, vn):
                out.append({"sectiune": k[1], "rand": rn or rd, "camp": eticheta_camp(camp),
                            "depus": lipsa_depus if vd is None else vd, "nou": "—" if vn is None else vn})
    return out


#: XML-ul declarației depuse nu e păstrat (depusă în afara iConta.eu, de contabilul anterior, preluată din istoric): rectificativa se
#: arată întreagă, cu „necunoscut” pe partea depusă — nu se poate spune ce se schimbă, deci contabilul compară cu recipisa din SPV
NECUNOSCUT = "necunoscut"
_XML_GOL = '<declaratie394 xmlns="%s"/>' % NS


def continut(xml_nou):
    """Tot conținutul declarației, în forma diferențelor, cu „necunoscut” pe partea depusă (XML-ul depus nu e păstrat)."""
    return diferente(_XML_GOL, xml_nou, lipsa_depus=NECUNOSCUT)
