"""
Modul D406 — Fișierul Standard de Control Fiscal (SAF-T) pentru România.
ANAF Schema v2.4.9 (Ro_SAFT_Schema_v249_2025.xsd), OPANAF 1783/2021.

CONSTRUIT din schema XSD OFICIALĂ descărcată de la ANAF (nu din memorie).
Namespace, valori enumerate, ierarhia și câmpurile sunt citite din XSD.

Structura AuditFile (OECD SAF-T 2.0 adaptat RO):
  Header                  — versiune, țară, companie, perioadă, monedă, TaxAccountingBasis
  MasterFiles             — GeneralLedgerAccounts, Customers, Suppliers, TaxTable, Products, Assets
  GeneralLedgerEntries    — Journal → Transaction → TransactionLine (note contabile)
  SourceDocuments         — SalesInvoices, PurchaseInvoices, Payments, MovementOfGoods

⚠️ STADIU (actualizat 03.08.2026): Header + MasterFiles + GeneralLedgerEntries complet din XSD.
   SourceDocuments: SalesInvoices/PurchaseInvoices se emit cu LINII REALE pe produs din factura_linii
   (cantitate/UM/pret/descriere/cota), reconciliate OBLIGATORIU cu antetul; DUK-validate structural
   (reparat 27.07). TaxCode livrari PERIOD-AWARE pe data facturii (03.08: coduri pre/post 01.08.2025,
   Legea 141/2025). Payments = gol (zero date de plati in model - datorie blocata pe DATE, se reia la
   prima plata reala; codul de emitere e scris). MovementOfGoods gol (self-closed); AssetTransactions
   absent (XSD minOccurs=0, optional). De rafinat (observatii DECIZII 03.08, necesita input/date):
   TaxCode achizitii pe deductibilitate reala (acum grosier 300501); adresa partener din nomenclator
   (acum placeholder). Validare finala: DUKIntegrator_AnLunaUI.jar (-v D406 fisier.xml $ $ an=AAAA luna=LL).

CORECȚII față de prima schiță (confirmate din XSD):
  - namespace = mfp:anaf:dgti:d406:declaratie:v1
    CORECTIE 15.07.2026: aici scria "d406t (NU d406)" - gresit. Validatorul
    oficial (DUKIntegrator_AnLunaUI -v D406) spune literal: "namespace
    ('mfp:anaf:dgti:d406t:declaratie:v1') lipsa sau incorect la sectiunea
    AuditFile. Valoarea corecta este xmlns='mfp:anaf:dgti:d406:declaratie:v1'".
    Greseala a supravietuit pentru ca "validarea" D406 era teatru: se chema cu
    jar-ul si cheia altei declaratii, iesea tacit si orice XML parea valid.
  - AccountType = Activ/Pasiv/Bifunctional (NU "GL")
  - TaxAccountingBasis enumerat: A/I/IFRS/BANK/INSURANCE/NORMA39/IFN/NORMA36/NORMA14/ONG
  - SelectionCriteria cere SelectionStartDate/EndDate + Period*
  - Header cere Company (CompanyHeaderStructure)

Separare strictă: construcție pură / validare / XML / DB / orchestrare.
"""

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Fișierul Standard de Control Fiscal (SAF-T) pentru România'
import re
from core import common as c
from core.pdf_util import data_ro as _data_ro   # DS cap.4: data pentru om, sursa unică
from core.common import text_anaf as _t, LIMITE_TEXT_ANAF as _LIM, Temei as _Tm  # limite text SAF-T din XSD (03.08.2026)
from core.identitate import valideaza_cui as _vcui, valideaza_cif as _vcif  # T1/E3 (CATALOG_INVALIDITATE.md): checksum CUI/CNP + tip 03 CNP pre-DUK, sursa canonica read-only (LEAF, fara db)
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

# namespace REAL din XSD (targetNamespace)
NS = "mfp:anaf:dgti:d406:declaratie:v1"   # verificat la validatorul oficial 15.07.2026
REGULI = "2026.1"
SAFT_VERSION = "2.4.9"
# TaxAccountingBasis = NORMA CONTABILA aplicata de firma, nu "contabilitate de
# angajamente" cum zicea comentariul de aici. Determina si PLANUL DE CONTURI pe care
# ANAF il accepta: validatorul respinge orice cont care nu e in planul normei declarate
# (dovedit 15.07.2026: conturile 731-738 - venituri ONG, OMFP 3103/2017 - erau in
# planul implicit al TUTUROR firmelor, desi nu exista in plan_conturi_bal_soc_com).
# Nomenclatorul oficial: d406_nomenclatoare_anaf.properties (extras din D406TValidator).
TAB_IMPLICIT = "A"   # societati comerciale, OMFP 1802/2014 - cazul majoritatii
# norma (firma_profil.baza_contabila) -> cheia din nomenclatorul ANAF
PLAN_NOMENCLATOR = {
    "A": "plan_conturi_bal_soc_com",
    "IFRS": "plan_conturi_ifrs",
    "BANK": "plan_conturi_banci",
    "INSURANCE": "plan_conturi_soc_asigurari",
    "ONG": "plan_conturi_ONG",
    "NORMA39": "plan_conturi_n39",
    "NORMA36": "plan_conturi_n36",
    "NORMA14": "plan_conturi_norma14",
    "IFN": "plan_conturi_ifn",
}


# UnitOfMeasure: nomenclatorul e UN/ECE Recommendation 20, NU unitatile romanesti.
# Dovedit 15.07.2026 pe validatorul oficial: "BUC" -> "valoarea 'BUC' nu se afla in
# lista"; H87/KGM/LTR/MTR/... exista toate. iConta tinea "BUC" hardcodat in SAF-T.
UOM_UNECE = {
    "buc": "H87", "bucata": "H87", "bucati": "H87", "buc.": "H87", "pcs": "H87",
    "kg": "KGM", "kgm": "KGM", "kilogram": "KGM",
    "g": "GRM", "gr": "GRM", "gram": "GRM",
    "t": "TNE", "to": "TNE", "tona": "TNE",
    "l": "LTR", "litru": "LTR", "litri": "LTR",
    "ml": "MLT",
    "m": "MTR", "metru": "MTR", "ml.": "MTR",
    "cm": "CMT", "km": "KMT",
    "mp": "MTK", "m2": "MTK", "mc": "MTQ", "m3": "MTQ",
    "ora": "HUR", "ore": "HUR", "h": "HUR",
    "zi": "DAY", "zile": "DAY", "luna": "MON", "luni": "MON", "an": "ANN", "ani": "ANN",
    "set": "SET", "per": "PR", "pereche": "PR",
    "kwh": "KWH", "mwh": "MWH",
    # [deficiența 331, 18.10.2026] serviciul: E48 („service unit”) — prezent în lista validatorului D406 (D406Validator.jar,
    # `parameters/Parameters_v3.class`, alături de H87 / MTQ / C62; extras 18.10.2026)
    "serv": "E48", "serv.": "E48", "serviciu": "E48", "servicii": "E48",
}
UOM_IMPLICIT = "H87"

# HeaderComment: obligatoriu, maximum 2 caractere (dovedit pe validatorul oficial).
# Nomenclator OFICIAL (`anaf_surse/d406_schema_anaf.xlsx`, foaia de modificari, 27.10.2021):
#   L - declaratii lunare · T - trimestriale · A - anuale · C - la cerere
#   NL / NT - nerezidenti, lunar / trimestrial
# [R166b, 05.09.2026] Codul se DERIVA din intinderea perioadei declarate, nu se alege: pana
# azi era constanta "L", iar dupa R165 (fereastra = perioada fiscala TVA) o declaratie
# trimestriala se prezenta ca lunara. Validatorul oficial ANAF o numeste asa: „Tipul
# declaratiei L nu corespunde cu perioada declarata: 7.2026 - 9.2026".
# `C`, `NL` si `NT` NU se emit: depunerea la cerere nu e o proprietate a perioadei, iar
# rezidenta nu e modelata in `firma_profil` (antetul scrie `<Country>RO</Country>` fix).
HEADER_COMMENT_PER = {1: "L", 3: "T", 12: "A"}
HEADER_COMMENT = "L"   # depunere lunara — folosit doar ca eticheta a cazului 1 luna
TEMEI_HEADER_COMMENT = ("OPANAF 1783/2021, structura D406 (`d406_schema_anaf.xlsx`, S.H.11 "
                        "HeaderComment, modificarea din 27.10.2021): tipurile de depunere sunt "
                        "L (lunar), T (trimestrial), A (anual), C (la cerere), NL/NT "
                        "(nerezidenti)")


class IntinderNerecunoscuta(ValueError):
    """Refuzul de a ghici tipul depunerii — ca OBIECT cu atribute, nu ca propozitie.

    Propozitia se compune din campuri (`__str__`); cine vrea sa verifice refuzul citeste
    `luni`/`di`/`ds`/`coduri`, nu cauta un sir in el. *O afirmatie despre datele firmei e un
    obiect cu atribute, nu un sir* (DESIGN_SYSTEM cap. 25) — iar o garda care asertaza pe
    propozitie pazeste motivul strain de langa lucru, nu lucrul (METODA §23).
    """

    def __init__(self, luni, di, ds, coduri, temei=TEMEI_HEADER_COMMENT):
        self.luni, self.di, self.ds = luni, di, ds
        self.coduri, self.temei = tuple(coduri), temei
        super().__init__(str(self))

    def __str__(self):
        return ("D406: perioada raportată se întinde pe %s (%s – %s), iar nomenclatorul "
                "ANAF are tipuri de depunere doar pentru %s. Verifică perioada fiscală TVA a "
                "firmei, la Date firmă → Vector fiscal. Temei: %s."
                % (c.cate(self.luni, "lună", "luni"), _data_ro(self.di), _data_ro(self.ds),
                   ", ".join("%s (%s)" % (c.cate(k, "lună", "luni"), v)
                             for k, v in sorted(HEADER_COMMENT_PER.items())),
                   self.temei))


def header_comment(di, ds):
    """Tipul depunerii, derivat din perioada ACOPERITA (`di`..`ds`, inclusiv).

    Aceleasi doua date care produc `SelectionCriteria` — validatorul ANAF compara exact
    perechea asta, deci cele doua nu pot diverge decat daca vin din surse diferite.
    O intindere neasteptata OPRESTE generarea; nu cade tacut pe „L".
    """
    luni = (ds.year - di.year) * 12 + (ds.month - di.month) + 1
    cod = HEADER_COMMENT_PER.get(luni)
    if not cod:
        raise IntinderNerecunoscuta(luni, di, ds, sorted(HEADER_COMMENT_PER.values()),
                                    temei=TEMEI_HEADER_COMMENT)
    return cod

# MovementType / StockMovementType: nomenclatorul OFICIAL ANAF de miscari de produse in stocuri
# (anaf_surse/d406_schema_anaf.xlsx, foaia "Nomenclator stocuri" - 19 coduri). Completeaza campul
# MovementType (MasterFiles/2.8 MovementTypeTable) si "Movement subtype" (SourceDocuments/
# StockMovement), AMBELE obligatorii DOAR in raportarea de STOCURI (ceruta separat, nu lunar; lunar
# sectiunile se emit GOALE - <MovementTypeTable/>, <MovementOfGoods/>). Nota 5 a foii: o valoare din
# AFARA listei -> eroare FATALA, D406 respins (trimiteam candva "1", care nu exista). Coduri dormante
# pana se cableaza raportarea de stocuri, dar nomenclatorul COMPLET e pazit
# (test_movementtype_nomenclator_oficial) ca sa fie corect din prima cand se activeaza.
MISCARI_STOC = {
    "10": "Achizitie", "20": "Productie", "30": "Vanzare",
    "40": "Retur produse vandute", "50": "Retur produse achizitionate",
    "60": "Reduceri comerciale primite", "70": "Consum", "80": "Transfer intern",
    "90": "Cheltuieli ulterioare incluse în valoarea de intrare",
    "100": "Diferente de preț pozitive", "101": "Diferente de preț negative",
    "110": "Plus de inventar", "120": "Minus de inventar",
    "130": "Ajustari pentru deprecierea stocurilor",
    "140": "Reluari de ajustari pentru deprecierea stocurilor",
    "150": "Bunuri acordate cu titlu gratuit", "160": "Bunuri degradate",
    "170": "Bunuri expirate", "180": "Alte tranzacții",
}
MOVEMENT_IMPLICIT = "10"

# BaseRate (MF.TT.11) = pro-rata de DEDUCERE per cod de taxa, encodata ca FRACTIE in [0.0000, 1.0000]
# unde 1.0000 = 100.00% (tip SAFBaseRate = decimal totalDigits 5, fractionDigits 4). ATENTIE, foaia
# "2. MasterFiles" e intern CONTRADICTORIE: proza spune "Standard is 100 (whole amount) / 60 if 60%"
# (text OECD-legacy pe procente), DAR restrictia OBLIGATORIE din aceeasi celula e "[0,0000 - 1,0000]
# (unde 1,0000 = 100,00%)". Restrictia CASTIGA: o valoare 100 sau 60 ar viola [0-1] -> D406 respins.
# Intreaga suma deductibila = 1 (=1.0000), NU 100. Livrarile (singurele coduri emise azi) n-au pro-rata
# de deducere -> 1. Un cod achizitie ded. 50% ar cere 0.5 (datorie: cote_tva emite doar livrari azi).
# NU schimba in 100 (comentariul vechi cita GRESIT doc-ul ca "standard 1" - concluzia corecta, dar din
# restrictie, nu din proza). Pazit de test_baserate_encoding_pro_rata_fractie.
BASE_RATE = 1

# PaymentMethod (SD Payment) = cod de DOUA CIFRE din nomenclatorul oficial ANAF
# (d406_schema_anaf.xlsx, foaia "Nom_Mecanisme_plati", coloana "Code used for Payment
# Method"). Valorile permise sunt DOAR: 01 Numerar, 02 Compensare, 03 Fara numerar,
# 98 Definit de comun acord, 99 Instrument nedefinit. Literalii "VIR"/"NUM" NU exista in
# lista - respinsi de validatorul oficial ("valoarea VIR nu se afla in lista", probat pe
# DUK 09.08.2026 pe Payments injectate). Mapam tokenii interni la codul ANAF; necunoscut -> 03.
METODE_PLATA_ANAF = {"01", "02", "03", "98", "99"}
_METODA_PLATA_MAP = {
    "num": "01", "numerar": "01", "cash": "01", "casa": "01", "chitanta": "01",
    "comp": "02", "compensare": "02", "offset": "02", "netting": "02",
    "vir": "03", "virament": "03", "transfer": "03", "op": "03", "banca": "03",
    "card": "03", "cec": "03", "ob": "03", "mobilpay": "03", "pos": "03",
}
PAYMENT_METHOD_IMPLICIT = "03"   # fara numerar (virament/card) - cazul majoritatii platilor


def payment_method_anaf(m):
    """Metoda noastra de plata -> cod ANAF de 2 cifre (Nom_Mecanisme_plati). Un cod deja
    valid (01/02/03/98/99) trece neschimbat; necunoscut -> 03 (fara numerar), niciodata
    literalul brut (respins de validator: valoarea ... nu se afla in lista)."""
    if not m:
        return PAYMENT_METHOD_IMPLICIT
    k = str(m).strip()
    if k in METODE_PLATA_ANAF:
        return k
    return _METODA_PLATA_MAP.get(k.lower(), PAYMENT_METHOD_IMPLICIT)


def _payment_method_anaf_stiut(m):
    """Ca payment_method_anaf, dar intoarce (cod, cunoscut): cunoscut=False cand valoarea a fost
    inlocuita TACIT cu implicitul 03 pentru ca nu e in nomenclator (T3). Gol -> (03, True): nu s-a
    dat nimic, nu e o coercitie a unei valori gresite."""
    if not m:
        return PAYMENT_METHOD_IMPLICIT, True
    k = str(m).strip()
    if k in METODE_PLATA_ANAF:
        return k, True
    kl = k.lower()
    if kl in _METODA_PLATA_MAP:
        return _METODA_PLATA_MAP[kl], True
    return PAYMENT_METHOD_IMPLICIT, False


def uom_unece(um):
    """Unitatea noastra -> cod UN/ECE Rec.20. Necunoscut -> H87 (bucata), cu semnalare
    la apelant: mai bine o unitate implicita declarata decat un XML respins."""
    if not um:
        return UOM_IMPLICIT, False
    k = str(um).strip().lower()
    if k.upper() in set(UOM_UNECE.values()):
        return k.upper(), True          # deja e cod UN/ECE
    c = UOM_UNECE.get(k)
    return (c, True) if c else (UOM_IMPLICIT, False)


# Prefixe VAT/VIES ale statelor UE (fara RO), asa cum apar pe codul partenerului de pe factura.
# ATENTIE Grecia: prefixul VAT/VIES e "EL", NU ISO "GR" - schema ANAF (5. Structures) exemplifica
# LITERAL "01EL123456789". Setul tine deci "EL", nu "GR".
_UE_NON_RO = {"AT","BE","BG","HR","CY","CZ","DK","EE","FI","FR","DE","EL",
              "HU","IE","IT","LV","LT","LU","MT","NL","PL","PT","SK","SI","ES","SE"}
# Un cod ISO 3166 venit din surse (Grecia "GR") -> prefixul VAT cerut de ANAF ("EL").
_ISO_TO_VAT = {"GR": "EL"}


def _partener_registration_number(cui_brut, eticheta=None):
    """RegistrationNumber pt. PARTENERI (Customer/Supplier, S.C.1 CompanyStructure) -
    diferit de registration_number() de mai jos, care e pt. firma proprie (S.CMH.1).
    Format oficial (d406_schema_anaf.xlsx, "5. Structures", citat integral):
      00+CUI (operator RO, FARA prefix RO - "Atentie! Nu se trece atributul fiscal
              RO pentru platitorii de TVA")
      01+tara+CUI (operator UE, alta decat RO, verificat VIES)
      02+tara+CUI (operator din afara UE)
    Mutata la nivel de modul (16.07.2026) din pull(), unde era definita DUPA locul
    unde acum trebuie folosita (la construirea notelor, care au nevoie de partener
    real per tranzactie, nu "primul din lista" - bug dovedit prin migrare reala).
    """
    c = (cui_brut or "").strip().upper()
    tara = c[:2] if len(c) >= 2 and c[:2].isalpha() else ""
    tara = _ISO_TO_VAT.get(tara, tara)          # Grecia ISO "GR" -> prefix VAT "EL" (cerut de ANAF)
    rest = _NEDIGIT.sub("", c[2:] if tara else c)
    if not rest:
        return None
    if tara == "RO" or not tara:
        # RO / fara prefix: cod fiscal romanesc = CUI (persoana juridica) SAU CNP (persoana
        # fizica). Cifra de control se verifica OFFLINE, PRE-DUK (T1, CATALOG_INVALIDITATE.md):
        # un cod cu checksum/lungime gresita era emis TACIT "00"+cod -> DUK
        # "RegistrationNumber/SupplierID format invalid" (userul afla abia la depunere). Un CNP
        # VALID -> tipul 03 (E3/E4: d406_schema_anaf.xlsx "5. Structures", regula sintactica
        # S.I.26 pct.1.4 "03 urmat de CNP ... 13 caractere numerice, prima cifra diferita de 0"),
        # NU 00+CNP (respins de DUK indiferent de validitate - tipul gresit, calea 03 inexistenta).
        _valid, _tip, _motiv = _vcif(rest)
        if not _valid:
            _cine = (" (%s)" % eticheta) if eticheta else ""
            raise ValueError(
                "D406: cod fiscal partener invalid%s: %r - %s. Corectează codul fiscal al "
                "partenerului înainte de generare (DUK regula S.I.26/S.C.1)."
                % (_cine, cui_brut, _motiv))
        return ("03" + rest) if _tip == "cnp" else ("00" + rest)
    if tara in _UE_NON_RO:
        return "01" + tara + rest
    return "02" + tara + rest


def _partener_id_saft(cui_brut, nume, eticheta=None):
    """CustomerID/SupplierID pt. un partener de pe FACTURA/master, cf. codificarii
    oficiale ANAF (d406_schema_anaf.xlsx, '5. Structures', tip 00-11 + regula
    sintactica S.I.23/S.I.26/SD.P.22/SD.P.23). Un furnizor/client de pe o factura are
    mereu identitate cunoscuta -> ID-ul NU poate fi '0' (validatorul oficial: '2.
    Altfel daca ... egal cu 0 se semnaleaza eroare sintactica - SupplierID nu poate fi
    0'; codul 08 'neidentificat' e interzis EXPLICIT pe SupplierID). Reguli:
      - cu cod fiscal   -> 00/01/02 (via _partener_registration_number)
      - persoana fizica -> tipul 04 = 'cod client asociat in mod unic de catre
        FARA cod fiscal    operatorul economic ... pentru pers. fizice care nu isi
                           declara CNP-ul' (regula sintactica 1.5: doar alfanumeric,
                           fara caractere speciale; max 33 = 35 SAFmiddle1textType - 2).
                           Codul intern e derivat determinist din numele partenerului.
    NU inventeaza un CUI: 04 e placeholder-ul PREVAZUT de norma pentru PF fara cod
    fiscal declarat. Daca sistemul ar captura CNP-ul, tipul corect ar fi 03+CNP -
    facturile nu poarta inca CNP, deci 04 e singura optiune valida. Fara cod fiscal SI
    fara nume -> None: apelantul raporteaza (nu cade pe '0', nu inventeaza)."""
    rid = _partener_registration_number(cui_brut, eticheta=eticheta)
    if rid:
        return rid
    cod = _NEALNUM.sub("", (nume or "").upper())[:33]
    return ("04" + cod) if cod else None


# ── [lotul 10, deficiența C69, decizia Costin 20.10.2026 „Completez din ANAF”, verbatim în DECIZII] Localitatea partenerului. Schema
# ANAF („5. Structures”): S.C.3 Address „Address of the company … Mandatory … 1..*”, S.AD.5 City „Numele orașului/districtului poștal …
# Mandatory … 1”, iar factura are BillingAddress „Mandatory … 1” (S.I.25 / S.I.28). Până azi `oras or "-"` (Customers / Suppliers) și
# „-” fix pe orice factură. Acum, în ordine: localitatea scrisă de contabil (nomenclatorul partenerului, factura), apoi ANAF pentru
# partenerii cu CUI românesc (adusă înaintea tranzacției, `uc_declaratii.aduce_localitati_parteneri` -> `anaf_api.aduce_localitati`;
# aici numai cache-ul), iar ce rămâne necompletat OPREȘTE D406 cu lista partenerilor (`parteneri_fara_localitate`).
_VAT_TO_ISO = {"EL": "GR"}
#: temeiul refuzului pe localitatea lipsă (schema ANAF, citată mai sus)
TEMEI_ADRESA_PARTENER = ("structura ANAF a D406, „5. Structures”: S.C.3 Address „Mandatory”, S.AD.5 City „Mandatory … 1”, S.I.25 / S.I.28 "
                         "BillingAddress „Mandatory … 1”")   # prefixul de TVA al Greciei e EL; țara (S.AD.8, ISO 3166) e GR


def tara_partener(pid, tara_factura=None):
    """Country (S.AD.8, ISO 3166; „Valoare implicită ”RO” pentru România”): 01 / 02 + țară + cod -> țara din identitatea SAF-T; altfel
    țara scrisă pe factură, altfel RO (valoarea implicită a schemei)."""
    if pid and pid[:2] in ("01", "02") and len(pid) >= 4:
        return _VAT_TO_ISO.get(pid[2:4], pid[2:4])
    return (str(tara_factura or "").strip().upper() or "RO")[:2]


def _pid_sau_none(cui, nume):
    """Identitatea SAF-T a unui rând-sursă de localitate; None când codul rândului e invalid (un cod greșit nu identifică partenerul,
    deci nu poate fi sursa localității lui — refuzul codului greșit e al liniei / facturii pe care apare)."""
    try:
        return _partener_id_saft(cui, nume)
    except ValueError:
        return None


def localitati_locale(randuri):
    """{pid: localitate} din rândurile `repo_d406.parteneri_si_localitati` (nomenclatorul întâi, apoi facturile, cea mai nouă întâi)."""
    out = {}
    for r in randuri:
        oras = str(r["oras"] or "").strip()
        if oras:
            pid = _pid_sau_none(r["cui"], r["nume"])
            if pid and pid not in out:
                out[pid] = oras
    return out


def cuiuri_de_cerut_anaf(randuri):
    """CUI-urile românești (identitatea 00 + CUI) fără nicio localitate scrisă de contabil — cele pe care ANAF le poate completa."""
    locale = localitati_locale(randuri)
    out = []
    for r in randuri:
        pid = _pid_sau_none(r["cui"], r["nume"])
        if pid and pid.startswith("00") and pid not in locale and pid[2:] not in out:
            out.append(pid[2:])
    return out


def _localitate_anaf(pid):
    if not (pid or "").startswith("00"):
        return ""
    from core import anaf_api as _anaf   # numai cache-ul (adus înaintea tranzacției); fără rețea în generator
    return ((_anaf.localitate_din_cache(pid[2:]) or {}).get("localitate") or "").strip()


def completeaza_localitati(clienti, furnizori, facturi, locale):
    """Localitatea (și țara) fiecărui partener din MasterFiles și a fiecărei facturi: scrisă de contabil, apoi ANAF; nimic inventat."""
    master = {}
    for p in list(clienti) + list(furnizori):
        p.tara = tara_partener(p.id, p.tara)
        p.oras = str(p.oras or "").strip() or locale.get(p.id) or _localitate_anaf(p.id)
        if p.oras:
            master.setdefault(p.id, p.oras)
    for f in facturi:
        f.oras = str(f.oras or "").strip() or locale.get(f.partener_id) or master.get(f.partener_id) or _localitate_anaf(f.partener_id)


def parteneri_fara_localitate(clienti, furnizori, facturi):
    """[(nume, pid, [facturi])] — partenerii (MasterFiles sau facturi) rămași fără localitate, cu facturile perioadei pe care apar."""
    lipsa = {}
    for p in list(clienti) + list(furnizori):
        if not str(p.oras or "").strip():
            lipsa.setdefault(p.id, [p.nume, []])
    for f in facturi:
        if not str(f.oras or "").strip():
            lipsa.setdefault(f.partener_id, [f.partener_nume, []])
    for f in facturi:
        if f.partener_id in lipsa and f.nr not in lipsa[f.partener_id][1]:
            lipsa[f.partener_id][1].append(f.nr)
    return [(v[0], pid, v[1]) for pid, v in lipsa.items()]


def parteneri_perioadei_master(nomenclator, ai_perioadei):
    """[deficiența 486] Customers / Suppliers din MasterFiles = partenerii care apar în datele PERIOADEI declarate (facturile ei, liniile
    notelor ei pe 4111 / 401), cu datele lor din nomenclator (ordinea nomenclatorului, apoi cei care lipsesc din el, luați de pe document).
    Până azi: TOT nomenclatorul, deci un partener adăugat în octombrie, fără localitate, oprea D406 pe septembrie.
    Temei: OPANAF 1783/2021 anexa 3 pct.11 („până când toate informaţiile aferente perioadei de raportat sunt transmise”) și pct.27
    („în cazul în care într-o perioadă de raportare, pentru o anumită secţiune sau subsecţiune, contribuabilul/plătitorul nu are date noi
    de raportat, prin comparaţie cu ce a raportat deja în perioada anterioară, secţiunea sau subsecţiunea respectivă poate fi lăsată
    vidă”); d406_schema_anaf.xlsx, „2. MasterFiles”, MF.C.1 / MF.S.1 Customer / Supplier cardinalitate 0..*."""
    din_nom = [p for p in nomenclator if p.id in ai_perioadei]
    avem = {p.id for p in din_nom}
    return din_nom + [Partener(id=pid, nume=nume, cui=cui, oras="") for pid, (nume, cui) in ai_perioadei.items() if pid not in avem]


def tinta_fisa_partener(fara_loc, clienti, furnizori, facturi_vanzare):
    """[lotul 11, decizia Costin 10.3 pct.4, verbatim în DECIZII „Comanda 10.3”: „Localitatea și județul la PF și la firmele neînregistrate
    se completează în fișa partenerului; refuzul declarației trimite direct acolo.”] (ecran, câmp) pentru refuzul pe localitatea lipsă:
    fișa primului partener numit — „clienti” când e client (MasterFiles Customers sau o factură de vânzare), altfel „furnizori” —, cu
    câmpul „partener:<cheie>:oras” (cheia `clienti_api.cheie_partener`, aceeași pe ecranul fișelor). (None, None) fără parteneri."""
    if not fara_loc:
        return None, None
    from core.clienti_api import cheie_partener
    nume, pid, _fs = fara_loc[0]
    ai_clientilor = {p.id for p in clienti} | {f.partener_id for f in facturi_vanzare}
    cui = {p.id: p.cui for p in list(clienti) + list(furnizori)}.get(pid) or (pid[2:] if pid.startswith("00") else None)
    return ("clienti" if pid in ai_clientilor else "furnizori"), "partener:%s:oras" % cheie_partener(cui, nume)


def registration_number(prof):
    """RegistrationNumber conform schemei oficiale ANAF (d406_schema_anaf.xlsx,
    foaia "5. Structures", S.CMH.1 CompanyHeaderStructure), citat integral:

      "Pentru nerezidentii cu inregistrare fiscala in Romania: Cod de inregistrare
       fiscala (CIF). Pentru rezidenti: daca este inregistrata in scopuri de TVA,
       setati numarul de inregistrare VAT cu prefixul RO; in caz contrar, setati
       Codul unic de inregistrare (CUI)"

    Deci prefixul RO NU e optional: e obligatoriu pentru platitorii de TVA si
    interzis pentru neplatitori. Codul scria _NEDIGIT.sub("", cui), adica stergea
    exact prefixul cerut -> "formatul este invalid" pentru orice platitor de TVA.
    """
    cif = _NEDIGIT.sub("", prof.get("cui") or "")
    if not cif:
        return ""
    platitor = prof.get("platitor_tva")
    if platitor is None:
        platitor = True     # implicit: platitor (cazul majoritatii firmelor D406)
    return ("RO" + cif) if platitor else cif


def plan_oficial(norma):
    """Conturile pe care ANAF le accepta pentru norma data. Sursa: nomenclatorul
    din validatorul oficial (d406_nomenclatoare_anaf.properties). Intoarce set gol
    daca nomenclatorul lipseste - atunci NU filtram (nu inventam un plan al nostru)."""
    import os as _os
    cheie = PLAN_NOMENCLATOR.get((norma or TAB_IMPLICIT).upper())
    if not cheie:
        return set()
    cale = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "anaf_surse",
                         "d406_nomenclatoare_anaf.properties")
    if not _os.path.exists(cale):
        return set()
    with open(cale, encoding="utf-8", errors="replace") as fh:
        for l in fh:
            if l.startswith(cheie + "="):
                return {x.strip() for x in l.split("=", 1)[1].strip().split(",") if x.strip()}
    return set()
_NEDIGIT = re.compile(r"\D")
_NEALNUM = re.compile(r"[^A-Z0-9]")  # tip 04: doar alfanumeric, fara caractere speciale

# valori enumerate confirmate din XSD
TAB_VALORI = {"A", "I", "IFRS", "BANK", "INSURANCE", "NORMA39", "IFN", "NORMA36", "NORMA14", "ONG"}
ACCOUNT_TYPE = {"Activ", "Pasiv", "Bifunctional"}


def _esc(v):
    s = "" if v is None else str(v)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&apos;"))


def _dec(x):
    return str(Decimal(str(x or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _d(x):
    if isinstance(x, date):
        return x.isoformat()
    return str(x or "")


# [R165] Fereastra STA IN `common`, nu aici: o folosesc si generatorul, si oglinda de
# reconciliere, iar aceea nu are voie sa importe generatorul. Se re-exporta ca sa ramana
# `d406.fereastra_d406` pentru cine o cheama pe drumul generatorului.
from core.common import fereastra_d406        # noqa: E402  (re-export deliberat)
from core.common import sintetic_saft         # noqa: E402  (analiticul pe sinteticul lui: generator + a doua cale)
from core import repo_d406 as _repo
from core import sume_lei as _sl  # [A1] conversia in lei, sursa unica


def _ultima_zi(an, luna):
    if luna == 12:
        return date(an, 12, 31)
    return date(an, luna + 1, 1) - timedelta(days=1)


# ---------- structuri de date ----------

@dataclass
class Cont:
    id: str
    descriere: str
    cont_standard: str
    tip: str = "Bifunctional"          # Activ/Pasiv/Bifunctional
    sold_deschidere_d: Decimal = Decimal(0)
    sold_deschidere_c: Decimal = Decimal(0)
    sold_inchidere_d: Decimal = Decimal(0)
    sold_inchidere_c: Decimal = Decimal(0)


@dataclass
class Partener:
    id: str
    nume: str
    cui: str
    tara: str = "RO"
    oras: str = ""
    adresa: str = ""
    sold_d: Decimal = Decimal(0)
    sold_c: Decimal = Decimal(0)


@dataclass
class CotaTVA:
    cod: str
    procent: Decimal
    descriere: str = ""


@dataclass
class LinieNota:
    record_id: str
    cont: str
    descriere: str
    debit: Decimal = Decimal(0)
    credit: Decimal = Decimal(0)
    cont_partener_id: str = ""


# ──────────────────────────────────────────────── JURNALUL DE ORIGINE (R22, prag 1)
# NORMA: OMFP 2634/2015, Anexa 1, pct. 58 lit. i) - programul trebuie sa asigure, printre
# elementele constitutive ale FIECAREI inregistrari contabile, "jurnalul de origine in care se
# regasesc inregistrarile contabile". Pana la 23.08.2026 aici se scria literalul "GENERAL" pe
# tot: elementul exista si nu purta nicio informatie, deci pleca la ANAF o valoare inventata.
#
# SCHEMA, citita la sursa (anaf_surse/d406_schema_anaf.xlsx, foaia "3. GeneralLedgerEntries"):
#   GL.4 Journal    - cardinalitate 0..*  -> MAI MULTE jurnale sunt permise;
#   GL.5 JournalID  - SAFshorttextType = xs:string, maxLength 18 -> TEXT LIBER, NU nomenclator
#                     inchis. Deci sursa NU trebuie mapata pentru ca ar cere-o schema;
#   GL.7 Type       - SAFcodeType, maxLength 9.
# Se mapeaza TOTUSI, din doua motive proprii: `inregistrari.sursa` poarta NUME INTERNE (un nume
# intern intr-un document citit de autoritate = interdictia 13), iar unele valori care exista in
# coloana (`migrare`, `iconta`) nu sunt jurnale deloc, ci provenienta unui import.
#
# FELURILE de jurnal auxiliar sunt numite de norma insasi, Anexa 1 pct. 45: "operatiunile de casa
# si banca, decontarile cu furnizorii, situatia incasarii-achitarii facturilor, operatiuni privind
# salariile si contributia pentru asigurari sociale".
# FELURILE de jurnal auxiliar sunt ALE NORMEI, nu ale noastre - altfel ar fi o denumire de
# nomenclator oficial scrisa ca literal (interdictia 28). Textele de mai jos sunt VERBATIM din
# OMFP 2634/2015, Anexa 1, pct. 52 ("Entitatile pot utiliza jurnale auxiliare pe feluri de
# operatiuni, cum sunt: ..."), aceleasi feluri fiind numite pe scurt si la pct. 45. Lista e
# ILUSTRATIVA ("cum sunt"), nu inchisa: un fel in plus e permis, dar felurile NUMITE se iau de
# acolo, nu se reformuleaza. Gardat: `test_d406_jurnal_origine` cere ca fiecare text sa se
# regaseasca LITERAL in corpus.
TEMEI_JURNALE = _Tm("OMFP", 2634, 2015, art="Anexa 1 pct. 52", nivel_sursa="MO",
                    de_cine="Code", verificat_la="2026-08-23",
                    url="anaf_surse/omfp_2634_2015_anexa1_norme_generale.txt",
                    text_citat="Entitățile pot utiliza jurnale auxiliare pe feluri de operațiuni, "
                               "cum sunt: operațiuni de casă și bancă, operațiuni privind "
                               "decontările cu furnizorii, situația încasării-achitării facturilor, "
                               "operațiuni privind salariile și contribuția pentru asigurări "
                               "sociale, protecția socială a șomerilor și asigurările de sănătate, "
                               "alte operațiuni")
_FELURI = {
    "casa_banca": "operațiuni de casă și bancă",
    "furnizori":  "operațiuni privind decontările cu furnizorii",
    "facturi":    "situația încasării-achitării facturilor",
    "salarii":    "operațiuni privind salariile și contribuția pentru asigurări sociale, "
                  "protecția socială a șomerilor și asigurările de sănătate",
    "alte":       "alte operațiuni",
}
# MAPAREA `inregistrari.sursa` -> (JournalID, fel). `JournalID` e text liber in schema
# (SAFshorttextType, 18) si e DECIZIE DE PRODUS; FELUL, care ajunge in <Description>, e AL NORMEI.
# Doua abateri de la lista normei, declarate aici fiindca sunt ale noastre:
#   1. CASA si BANCA sunt DOUA identificatoare pentru UN SINGUR fel ("operatiuni de casa si banca").
#      Norma le grupeaza; aplicatia le tine in registre distincte, iar un jurnal mai fin e mai
#      informativ, nu mai putin conform - lista fiind ilustrativa.
#   2. AMORTIZARE si STOCURI nu sunt feluri numite de norma: intra la "alte operatiuni".
_JURNALE = {
    "casa":       ("CASA",       "casa_banca"),
    "banca":      ("BANCA",      "casa_banca"),
    "facturi":    ("FACTURI",    "facturi"),
    "salarii":    ("SALARII",    "salarii"),
    "amortizare": ("AMORTIZARE", "alte"),
    # [08.10.2026, decizia Costin V2] „Notele cu sursa «stocuri» ajung în jurnalul DIVERSE. Se mapează la un jurnal propriu.”
    # NIR-uri, ieșiri, descărcarea lunii, inventarul. Norma nu numește un fel pentru stocuri -> „alte operațiuni”, ca AMORTIZARE
    # (abaterea 2 de mai sus); JournalID-ul e al nostru.
    "stocuri":    ("STOCURI",    "alte"),
    # [17.5-Q8, FISC.4 / F035] „Raportul Z merge în jurnalul lui, nu în «Diverse»”: notele rapoartelor Z (introduse sau citite din casa de marcat) au
    # jurnalul lor; norma nu numește un fel pentru ele -> „alte operațiuni”, ca STOCURI; JournalID-ul e al nostru
    "horeca_z":   ("RAPOARTE_Z", "alte"),
    "amef":       ("RAPOARTE_Z", "alte"),
}
# `furnizori` sta in nomenclator FARA mapare: niciun `inregistrari.sursa` nu-l produce azi.
# Se scrie asa, nu se sterge - nomenclatorul e complet, maparea e partiala, si diferenta se vede.
# O nota fara jurnal auxiliar declarat NU primeste un jurnal inventat: intra in jurnalul de
# operatiuni diverse, care e o notiune reala (Nota de contabilitate, cod 14-6-2/A, Anexa 1 pct. 52
# - "pentru operatiunile care nu au la baza documente justificative se intocmeste Nota de
# contabilitate"). Default DECLARAT, nu tacit: cate note au intrat asa dintr-o sursa NECUNOSCUTA
# se spune in avertisment, cu valoarea numita (acelasi tipar ca UM necunoscute, [B17]).
_JURNAL_DIVERSE = ("DIVERSE", "alte")
#: [390, retestul 19.10.2026: al doilea avertisment „cere o corectură pentru o notă manuală normală”] sursele pe care aplicația le
#: SCRIE (`jurnal_api.ETICHETE_SURSA`, păzit de core/test_jurnal_sursa_eticheta.py) și care nu au jurnal auxiliar propriu intră în
#: „Diverse” fiindcă ACOLO le e locul (nota manuală, închiderea anului, bonul, Z-ul, soldurile preluate) — nu sunt surse necunoscute
#: și nu se semnalează; avertismentul rămâne pentru un cod pe care aplicația nu-l scrie
def _sursa_cunoscuta(sursa):
    from core.jurnal_api import ETICHETE_SURSA
    s = (sursa or "").strip().lower()
    return not s or s in _JURNALE or s in ETICHETE_SURSA or s == "migrare"
_ANTET_JURNAL = dict([(v[0], v[1]) for v in _JURNALE.values()] + [_JURNAL_DIVERSE])
#: [Retest 2 pct.14] numele jurnalului pe ECRAN: JournalID-ul („FACTURI”) e al fișierului, contabilul citește „Facturi”
ETICHETE_JURNAL = {"CASA": "Casă", "BANCA": "Bancă", "FACTURI": "Facturi", "SALARII": "Salarii", "AMORTIZARE": "Amortizare",
                   "STOCURI": "Stocuri", "RAPOARTE_Z": "Rapoarte Z", "DIVERSE": "Diverse"}
TIP_JURNAL = "GL"   # GL.7 Type, SAFcodeType(9): mecanismul de grupare; unul singur, nu se inventeaza


def jurnal_din_sursa(sursa):
    """`inregistrari.sursa` -> (JournalID, Description, Type). Necunoscut sau NULL -> DIVERSE.
    Description e FELUL, verbatim din norma; JournalID e al nostru."""
    jid, fel = _JURNALE.get((sursa or "").strip().lower(), _JURNAL_DIVERSE)
    return jid, _FELURI[fel], TIP_JURNAL


def _antet_jurnal(jid):
    """(Description, Type) pentru un JournalID emis."""
    return _FELURI[_ANTET_JURNAL.get(jid, _JURNAL_DIVERSE[1])], TIP_JURNAL


@dataclass
class Nota:
    id: str               # TransactionID
    data: date
    descriere: str
    jurnal: str = ""      # JournalID; gol -> DIVERSE la emitere (vezi _gl_entries)
    linii: list = field(default_factory=list)


@dataclass
class LinieFactura:
    nr: int
    cont: str                # AccountID
    descriere: str
    cantitate: Decimal = Decimal(1)
    um: str = UOM_IMPLICIT   # InvoiceUOM - cod UN/ECE Rec.20 (H87 = bucata)
    pret_unitar: Decimal = Decimal(0)
    valoare: Decimal = Decimal(0)        # InvoiceLineAmount (baza, fără TVA)
    sens: str = "C"          # DebitCreditIndicator (C credit pt vânzare, D debit pt cumpărare)
    tva_cod: str = "310"     # TaxCode
    tva_procent: Decimal = Decimal(21)
    tva_suma: Decimal = Decimal(0)       # TaxAmount


@dataclass
class Factura:
    nr: str                  # InvoiceNo
    data: date               # InvoiceDate
    partener_id: str         # CustomerID / SupplierID
    partener_nume: str
    tip: str = "FT"          # InvoiceType (FT factură, FS factură simplificată, etc.)
    cont: str = "4111"       # AccountID
    self_billing: str = "0"  # SelfBillingIndicator
    linii: list = field(default_factory=list)
    oras: str = ""           # [lotul 10, C69] BillingAddress/City (S.I.25 / S.I.28 „Mandatory”): factura, altfel partenerul
    tara: str = "RO"         # BillingAddress/Country (S.AD.8: „Valoare implicită ”RO” pentru România”); partenerul străin: țara lui

    @property
    def net(self):
        return sum(l.valoare for l in self.linii)

    @property
    def tva(self):
        return sum(l.tva_suma for l in self.linii)

    @property
    def brut(self):
        return self.net + self.tva


@dataclass
class LiniePlata:
    nr: int
    cont: str
    descriere: str
    suma: Decimal = Decimal(0)
    sens: str = "D"          # DebitCreditIndicator
    doc_sursa: str = ""      # SourceDocumentID (factura achitată)
    partener_id: str = ""    # [381] CustomerID / SupplierID al liniei (al partenerului plătit / care a plătit)


@dataclass
class Plata:
    ref: str                 # PaymentRefNo
    data: date               # TransactionDate
    metoda: str = "03"       # PaymentMethod cod ANAF (01 numerar/02 compensare/03 fara numerar)
    partener_id: str = ""
    descriere: str = ""
    linii: list = field(default_factory=list)

    @property
    def total(self):
        return sum(l.suma for l in self.linii)


@dataclass
class Rezultat:
    an: int
    luna: int
    prof: dict
    conturi: list = field(default_factory=list)
    clienti: list = field(default_factory=list)
    furnizori: list = field(default_factory=list)
    cote_tva: list = field(default_factory=list)
    note: list = field(default_factory=list)        # GeneralLedgerEntries
    facturi_vanzare: list = field(default_factory=list)   # SalesInvoices
    facturi_cumparare: list = field(default_factory=list) # PurchaseInvoices
    plati: list = field(default_factory=list)             # Payments
    avertismente: list = field(default_factory=list)
    sinteza: list = field(default_factory=list)   # [08.10.2026, decizia Costin V5] un rezumat nu e avertisment
    nepotriviri_jurnal: list = field(default_factory=list)   # [380] (factura, conturile din factură, conturile din notă | None, id-ul facturii)
    terti_fara_partener: list = field(default_factory=list)   # [381] (nota, cont, suma)
    note_terti_fara_partener: list = field(default_factory=list)   # [17.5-Q10, F035] notele lor: {nota_id, eticheta, data}
    # [R165] fereastra REALA a raportarii (perioada fiscala TVA). None -> antetul cade pe
    # luna-ancora, ca inainte: apelantii directi (`d406_active`, `d406_stocuri`) n-o dau.
    data_inceput: object = None
    data_sfarsit: object = None
    # [lotul 11, C77] SAF-T n-are bifă de rectificativă: „Declaraţiile ulterioare depuse pentru aceeaşi perioadă […] sunt automat
    # considerate declaraţii rectificative” (OPANAF 1783/2021 anexa 3 pct.18) — ecranul o spune (`core.rectificativa`)
    rectificativa: object = None
    depunere_anterioara_nr: object = None


# TaxCode SAF-T: cod de 6 CIFRE, nu 3. Seria (primele 3) = categoria operatiunii,
# ultimele 3 = pozitia in nomenclator. Codurile de aici sunt cele din schema OFICIALA
# ANAF (d406_schema_anaf.xlsx, foaia "Livrari", versiunea 05.02.2026):
#   310nnn = livrari ; 301nnn-309nnn = achizitii deductibile 100% ;
#   320nnn = achizitii ded. 50% pro-rata ; 380nnn = note contabile fara document sursa.
# Codul depinde de COTA SI DE PERIOADA: pentru 21% si 11% ANAF a adaugat coduri NOI,
# active cu 01.08.2025 (Legea 141/2025); cele vechi raman pentru perioadele anterioare.
# Vechea lista de aici ("310"/"320"/"330"/"300") era inventata - prefixe, nu coduri.
# Fiecare cod corespunde unui RAND din D300 (col. "Corespondent rand D300").
COTE_TVA_STANDARD = [
    CotaTVA("310344", Decimal("21"), "Livrări taxabile cota 21% (rd. 9 D300)"),
    CotaTVA("310351", Decimal("11"), "Livrări taxabile cota 11% (rd. 10 D300)"),
    CotaTVA("310311", Decimal("5"), "Livrări taxabile cota 5% (rd. 11 D300)"),
    CotaTVA("310312", Decimal("0"), "Livrări cu taxare inversa (rd. 13 D300)"),
]
# cota -> TaxCode livrari, dupa 01.08.2025 (Legea 141/2025)
TAXCODE_LIVRARI = {21: "310344", 11: "310351", 9: "310357", 5: "310311", 0: "310312"}
# cotele de dinainte de 01.08.2025 (perioade raportate retroactiv)
TAXCODE_LIVRARI_PRE_2025_08 = {19: "310309", 9: "310310", 5: "310311", 0: "310312"}
# granita codurilor TaxCode livrari (Legea 141/2025). Sub ea = codurile epocii, peste = cele noi.
_TAXCODE_141_DIN = date(2025, 8, 1)

# [punctul 3, 03.10.2026] FACTURA EMISA PE BAZA BONULUI FISCAL. Schema oficiala (d406_schema_anaf.xlsx, nota din
# nomenclatorul Livrari, v4.1.9 05.04.2022): „In cazul in care pentru vanzarile efectuate de comerciati pe baza de bon
# fiscal, se emit facturi la cererea clientului, la raportarea acestor facturi este relevant codul: 310327 - Livrări de
# bunuri și prestări servicii pentru care este evidențiată suma taxei colectate”. In foaia Livrari codul n-are rand D300
# (referinta scoasa in v4.1.9 — vanzarea e deja in raportul Z) si are TaxPercentage 0 („amalgamated in one value”).
# Definitia „din bon”: core.facturi.e_din_bon_fiscal. Pana azi factura din bon iesea cu codul cotei (310344/310351...).
TAXCODE_FACTURA_DIN_BON = CotaTVA("310327", Decimal("0"),
                                  "Livrări pentru care este evidențiată suma taxei colectate (factură pe baza bonului fiscal)")

# TaxCode pentru liniile de NOTA CONTABILA / PLATA fara TVA (banca, casa, creante,
# venituri neimpozabile - TaxAmount 0.00). Nomenclatorul oficial (d406_schema_anaf.xlsx,
# foaia 'TVA_NoteContabile', antet: 'NOMENCLATOR CODURI DE TAXA PENTRU RAPORTAREA
# NOTELOR CONTABILE CARE NU AU CORESPONDENT IN DOCUMENTE SURSA') acopera DOAR familia
# 380xxx; '300' (emis anterior) NU exista in el - era un prefix inventat, nu un cod.
# Singurul cod cu cota 0 / scutit din familie este 380304 (cota 0, 'Livrari/prestari
# pentru care nu exista obligatia emiterii facturii si nu sunt supuse TVA, art. 319
# alin. 10 Cod Fiscal') - valoarea corecta de nomenclator pentru liniile de nota fara TVA.
TAXCODE_NOTA_FARA_TVA = "380304"


def _taxcode_livrari(cota, data_factura):
    """TaxCode SAF-T pentru livrari, PERIOD-AWARE pe data facturii. ANAF a schimbat codurile cu
    01.08.2025 (Legea 141/2025): factura dinainte foloseste codurile epocii (19/9/5), una de dupa
    cele noi (21/11/9/5). Fara asta, o raportare retroactiva emite coduri gresite (ex. 19% negasit
    in tabela noua -> default 310312 taxare inversa). Data lipsa -> tabela curenta (post)."""
    tabela = (TAXCODE_LIVRARI_PRE_2025_08 if (data_factura and data_factura < _TAXCODE_141_DIN)
              else TAXCODE_LIVRARI)
    return tabela.get(int(cota), "310312")


def _cota_livrari_in_tabela(cota, data_factura):
    """True daca cota exista in tabela TaxCode livrari a epocii facturii. False =
    _taxcode_livrari a inlocuit-o TACIT cu 310312 (taxare inversa) - se semnaleaza (T3)."""
    tabela = (TAXCODE_LIVRARI_PRE_2025_08 if (data_factura and data_factura < _TAXCODE_141_DIN)
              else TAXCODE_LIVRARI)
    return int(cota) in tabela


def _cote_cu_folosite(cote, facturi_vanzare):
    """TaxTable + 310327 când o factură din bon îl folosește (codul referit pe linie trebuie regăsit în TaxTable)."""
    cod = TAXCODE_FACTURA_DIN_BON.cod
    folosit = any(l.tva_cod == cod for f in (facturi_vanzare or []) for l in f.linii)
    if folosit and all(c.cod != cod for c in cote):
        return list(cote) + [TAXCODE_FACTURA_DIN_BON]
    return cote


def construieste(prof, an, luna, conturi, clienti, furnizori, note=None,
                 facturi_vanzare=None, facturi_cumparare=None, plati=None, cote_tva=None):
    res = Rezultat(an=an, luna=luna, prof=prof, conturi=conturi, clienti=clienti,
                   furnizori=furnizori, note=note or [],
                   facturi_vanzare=facturi_vanzare or [],
                   facturi_cumparare=facturi_cumparare or [],
                   plati=plati or [],
                   cote_tva=_cote_cu_folosite(cote_tva or COTE_TVA_STANDARD, facturi_vanzare))
    # [08.10, V5] sinteza cifrelor; [Retest 2 pct.2] în cuvintele contabilului, fără prescurtări și fără comanda validatorului
    from core.common import cate
    res.sinteza.append("Fișierul SAF-T (structura %s) cuprinde: %s, %s, %s, %s, %s, %s, %s." % (
        SAFT_VERSION, cate(len(conturi), "cont", "conturi"), cate(len(clienti), "client", "clienți"),
        cate(len(furnizori), "furnizor", "furnizori"), cate(len(res.note), "notă contabilă", "note contabile"),
        cate(len(res.facturi_vanzare), "factură de vânzare", "facturi de vânzare"),
        cate(len(res.facturi_cumparare), "factură de cumpărare", "facturi de cumpărare"), cate(len(res.plati), "plată", "plăți")))
    # T3 (CATALOG_INVALIDITATE.md): o metoda de plata necunoscuta e inlocuita TACIT cu 03 (fara
    # numerar) de payment_method_anaf. Nu tacit: semnalam per plata valoarea exacta inlocuita.
    for _p in (plati or []):
        _pm, _pm_stiut = _payment_method_anaf_stiut(getattr(_p, "metoda", None))
        if not _pm_stiut:
            res.avertismente.append(
                "Atenție (D406): metoda de plată necunoscută %r pe plată %s - înlocuită cu 03 "
                "(fără numerar). Mapează metoda în nomenclatorul de mecanisme de plată "
                "(Nom_Mecanisme_plati: 01/02/03/98/99)." % (_p.metoda, getattr(_p, "ref", "?")))
    return res


def valideaza(res):
    erori = []
    prof = res.prof
    if not _NEDIGIT.sub("", prof.get("cui") or ""):
        erori.append("Lipsă CUI companie (RegistrationNumber).")
    if not prof.get("nume"):
        erori.append("Lipsă denumire companie.")
    if res.luna < 1 or res.luna > 12:
        erori.append("Lună invalidă.")
    if not res.conturi:
        erori.append("Lipsă plan de conturi (GeneralLedgerAccounts).")
    ids = [c.id for c in res.conturi]
    if len(ids) != len(set(ids)):
        erori.append("AccountID duplicat în planul de conturi.")
    for c in res.conturi:
        if c.tip not in ACCOUNT_TYPE:
            erori.append("AccountType invalid pentru cont %s (trebuie Activ/Pasiv/Bifuncțional)." % c.id)
    # echilibru note: debit = credit pe fiecare notă
    for n in res.note:
        td = sum(l.debit for l in n.linii)
        tc = sum(l.credit for l in n.linii)
        if abs(td - tc) > Decimal("0.01"):
            # [390, clasa: nota numită prin id-ul intern] contabilul o găsește după dată și descriere, nu după id
            erori.append("Nota din %s („%s”) nu e echilibrată (debit %s ≠ credit %s)." % (
                n.data.strftime("%d.%m.%Y") if hasattr(n.data, "strftime") else n.data, n.descriere or "fără descriere", _dec(td), _dec(tc)))
    # coerență facturi: brut = net + tva
    for f in (res.facturi_vanzare + res.facturi_cumparare):
        if not f.linii:
            erori.append("Factura %s fără linii." % f.nr)
        for l in f.linii:
            tva_calc = (l.valoare * l.tva_procent / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if abs(l.tva_suma - tva_calc) > Decimal("0.02"):
                erori.append("Factura %s linia %d: TVA %s ≠ %s (%s%% din %s)."
                             % (f.nr, l.nr, _dec(l.tva_suma), _dec(tva_calc), _dec(l.tva_procent), _dec(l.valoare)))
    return erori


def _header(res):
    prof = res.prof
    cui = _NEDIGIT.sub("", prof.get("cui") or "")
    # [R165] antetul poarta fereastra REALA cand o stie; altfel luna-ancora, ca inainte.
    di = getattr(res, "data_inceput", None) or date(res.an, res.luna, 1)
    ds = getattr(res, "data_sfarsit", None) or _ultima_zi(res.an, res.luna)
    H = []
    H.append('  <Header>')
    # HeaderStructure (ordine fixă)
    H.append('    <AuditFileVersion>%s</AuditFileVersion>' % SAFT_VERSION)
    H.append('    <AuditFileCountry>RO</AuditFileCountry>')
    H.append('    <AuditFileDateCreated>%s</AuditFileDateCreated>' % _d(date.today()))
    H.append('    <SoftwareCompanyName>iConta</SoftwareCompanyName>')
    H.append('    <SoftwareID>iConta SaaS</SoftwareID>')
    H.append('    <SoftwareVersion>1.0</SoftwareVersion>')
    # [reg number firma proprie 16.08] registration_number() implementa regula dar era COD MORT (0 apeluri) - headerul emitea CUI
    # brut (fara RO) -> "format invalid" la DUK pt platitorii de TVA. [lotul 10, C69] `<Company>` vine din `antet_firma`.
    H.extend(antet_firma(prof))
    H.append('    <DefaultCurrencyCode>RON</DefaultCurrencyCode>')
    # [R165c, 05.09.2026] Perioada declarata = perioada ACOPERITA de fisier, nu luna-ancora.
    # Schema ANAF (`d406_schema_anaf.xlsx`, 5.12 SelectionCriteriaStructure): PeriodStart =
    # „The first accounting period covered by SAF-T", PeriodEnd = „The last accounting period
    # covered by the SAF-T". Dupa ce R165 a largit fereastra datelor la perioada fiscala TVA,
    # un antet lasat pe `res.luna` ar fi spus „luna 9 - luna 9" despre un fisier cu
    # iulie-septembrie: o LIPSA inlocuita cu o MINCIUNA. `di`/`ds` erau deja calculate aici
    # (din `res.data_inceput`/`data_sfarsit`) si ramasesera NEFOLOSITE.
    # Pe o firma LUNARA di.month == ds.month, deci antetul iese neschimbat.
    H.append('    <SelectionCriteria>')
    H.append('      <PeriodStart>%d</PeriodStart>' % di.month)
    H.append('      <PeriodStartYear>%d</PeriodStartYear>' % di.year)
    H.append('      <PeriodEnd>%d</PeriodEnd>' % ds.month)
    H.append('      <PeriodEndYear>%d</PeriodEndYear>' % ds.year)
    H.append('    </SelectionCriteria>')
    # HeaderComment: OBLIGATORIU (min 1 aparitie) dar MAX 2 CARACTERE - dovedit pe
    # validator, in ambele sensuri. Nu e un comentariu liber, ci un cod scurt; in SAF-T
    # RO marcheaza tipul depunerii. Textul "D406 generat de iConta" facea XML-ul invalid.
    H.append('    <HeaderComment>%s</HeaderComment>' % header_comment(di, ds))
    H.append('    <SegmentIndex>1</SegmentIndex>')
    H.append('    <TotalSegmentsInsequence>1</TotalSegmentsInsequence>')
    # extensie RO: TaxAccountingBasis (după HeaderStructure)
    H.append('    <TaxAccountingBasis>%s</TaxAccountingBasis>'
             % ((res.prof.get("baza_contabila") or TAB_IMPLICIT).upper()))
    H.append('  </Header>')
    return H


def _localitate_master(p):
    """City din Customer / Supplier (S.C.3 Address „Mandatory”, S.AD.5 City „Mandatory … 1”). [lotul 10, C69] era `oras or "-"`."""
    if not str(p.oras or "").strip():
        raise ValueError("D406: partenerul %s (%s) n-are localitate — nu se scrie „-” (%s)." % (p.nume, p.id, TEMEI_ADRESA_PARTENER))
    return p.oras


def _masterfiles(res):
    M = ['  <MasterFiles>']
    M.append('    <GeneralLedgerAccounts>')
    for c in res.conturi:
        # AccountID trebuie NUMERIC INTREG (validator: "numar intreg eronat" pe simboluri cu punct precum '401.05', '4111.01').
        # SAF-T identifica contul dupa sintetic; analiticele sunt adunate in sinteticul lor la citire (`pull`, `sintetic_saft`),
        # iar detalierea pe partener se face prin Customers/Suppliers.
        M.append('      <Account>')
        M.append('        <AccountID>%s</AccountID>' % _esc(c.id))
        M.append('        <AccountDescription>%s</AccountDescription>' % _esc(_t(c.descriere, _LIM["d406"]["AccountDescription"])))
        M.append('        <StandardAccountID>%s</StandardAccountID>' % _esc(c.cont_standard or c.id))
        M.append('        <AccountType>%s</AccountType>' % _esc(c.tip))
        # choice: debit XOR credit (nu ambele)
        if c.sold_deschidere_c and not c.sold_deschidere_d:
            M.append('        <OpeningCreditBalance>%s</OpeningCreditBalance>' % _dec(c.sold_deschidere_c))
        else:
            M.append('        <OpeningDebitBalance>%s</OpeningDebitBalance>' % _dec(c.sold_deschidere_d))
        if c.sold_inchidere_c and not c.sold_inchidere_d:
            M.append('        <ClosingCreditBalance>%s</ClosingCreditBalance>' % _dec(c.sold_inchidere_c))
        else:
            M.append('        <ClosingDebitBalance>%s</ClosingDebitBalance>' % _dec(c.sold_inchidere_d))
        M.append('      </Account>')
    M.append('    </GeneralLedgerAccounts>')
    # Customers (Customer: CompanyStructure wrapper + CustomerID/AccountID/solduri)
    M.append('    <Customers>')
    for c in res.clienti:
        M.append('      <Customer>')
        M.append('        <CompanyStructure>')
        # Bug vechi la RegistrationNumber: _esc('') + _esc(cui) + _esc('') era
        # string Python concatenat IN AFARA formatului %s (deci "%s" primea
        # doar primul _esc('') = "", restul se lipea alaturi in Python, invizibil
        # in atributul XML real) - de-aia era "vid nepermis". Foloseste CUI-ul
        # PARTENERULUI (c.cui), nu al firmei proprii (res.prof) - client gresit
        # legat de CUI-ul firmei. Prefixul RO e obligatoriu pt. platitorii de TVA
        # (aceeasi regula ca registration_number(), aplicata aici pt. partener).
        # c.id e deja formatul oficial S.C.1 (00/01/02 + cod), calculat o singura
        # data la sursa (_registration_number() in pull()) - RegistrationNumber si
        # CustomerID trebuie sa fie IDENTICE intre ele si cu ce refera TransactionLine.
        M.append('          <RegistrationNumber>%s</RegistrationNumber>' % _esc(c.id))
        M.append('          <Name>%s</Name>' % _esc(_t(c.nume, _LIM["d406"]["PartnerName"])))
        M.append('          <Address>')
        M.append('            <City>%s</City>' % _esc(_t(_localitate_master(c), _LIM["d406"]["City"])))   # [C69] nu „-”
        M.append('            <Country>%s</Country>' % _esc(c.tara or "RO"))
        M.append('          </Address>')
        M.append('        </CompanyStructure>')
        M.append('        <CustomerID>%s</CustomerID>' % _esc(c.id))
        M.append('        <AccountID>4111</AccountID>')
        M.append('        <OpeningDebitBalance>%s</OpeningDebitBalance>' % _dec(c.sold_d))
        M.append('        <ClosingDebitBalance>%s</ClosingDebitBalance>' % _dec(c.sold_d))
        M.append('      </Customer>')
    M.append('    </Customers>')
    # Suppliers
    M.append('    <Suppliers>')
    for f in res.furnizori:
        M.append('      <Supplier>')
        M.append('        <CompanyStructure>')
        # Acelasi format ca la Customer: prefix RO obligatoriu pt. CUI romanesc.
        # Acelasi principiu ca la Customer: f.id e deja formatul S.C.1 corect.
        M.append('          <RegistrationNumber>%s</RegistrationNumber>' % _esc(f.id))
        M.append('          <Name>%s</Name>' % _esc(_t(f.nume, _LIM["d406"]["PartnerName"])))
        M.append('          <Address>')
        M.append('            <City>%s</City>' % _esc(_t(_localitate_master(f), _LIM["d406"]["City"])))   # [C69] nu „-”
        M.append('            <Country>%s</Country>' % _esc(f.tara or "RO"))
        M.append('          </Address>')
        M.append('        </CompanyStructure>')
        M.append('        <SupplierID>%s</SupplierID>' % _esc(f.id))
        M.append('        <AccountID>401</AccountID>')
        M.append('        <OpeningCreditBalance>%s</OpeningCreditBalance>' % _dec(f.sold_c))
        M.append('        <ClosingCreditBalance>%s</ClosingCreditBalance>' % _dec(f.sold_c))
        M.append('      </Supplier>')
    M.append('    </Suppliers>')
    # TaxTable (TaxCodeDetails: TaxCode/Description/TaxPercentage/Country)
    M.append('    <TaxTable>')
    M.append('      <TaxTableEntry>')
    M.append('        <TaxType>300</TaxType>')
    M.append('        <Description>TVA</Description>')
    for ct in res.cote_tva:
        M.append('        <TaxCodeDetails>')
        M.append('          <TaxCode>%s</TaxCode>' % _esc(ct.cod))
        M.append('          <Description>%s</Description>' % _esc(_t(ct.descriere, _LIM["d406"]["Description"])))
        M.append('          <TaxPercentage>%s</TaxPercentage>' % _dec(ct.procent))
        M.append('          <BaseRate>%s</BaseRate>' % BASE_RATE)
        M.append('          <Country>RO</Country>')
        M.append('        </TaxCodeDetails>')
    # 380304 e referit pe liniile GL/Payment fara TVA -> il declaram si in TaxTable
    # (cod valid din nomenclatorul TVA_NoteContabile), ca sa fie regasit la lookup.
    M.append('        <TaxCodeDetails>')
    M.append('          <TaxCode>%s</TaxCode>' % TAXCODE_NOTA_FARA_TVA)
    M.append('          <Description>Nota contabila fara TVA (art. 319 alin. 10 CF)</Description>')
    M.append('          <TaxPercentage>0</TaxPercentage>')
    M.append('          <BaseRate>%s</BaseRate>' % BASE_RATE)
    M.append('          <Country>RO</Country>')
    M.append('        </TaxCodeDetails>')
    M.append('      </TaxTableEntry>')
    M.append('    </TaxTable>')
    # containere obligatorii
    M.append('    <UOMTable>')
    M.append('      <UOMTableEntry>')
    M.append('        <UnitOfMeasure>%s</UnitOfMeasure>' % UOM_IMPLICIT)
    M.append('        <Description>Bucata</Description>')
    M.append('      </UOMTableEntry>')
    M.append('    </UOMTable>')
    M.append('    <AnalysisTypeTable>')
    M.append('      <AnalysisTypeTableEntry>')
    M.append('        <AnalysisType>1</AnalysisType>')
    M.append('        <AnalysisTypeDescription>General</AnalysisTypeDescription>')
    M.append('        <AnalysisID>1</AnalysisID>')
    M.append('        <AnalysisIDDescription>General</AnalysisIDDescription>')
    M.append('      </AnalysisTypeTableEntry>')
    M.append('    </AnalysisTypeTable>')
    # MovementTypeTable: sectiunea e OBLIGATORIE structural, dar GOALA in raportarea
    # lunara. Schema ANAF (d406_schema_anaf.xlsx, "2. MasterFiles"): pct. 2.8 tabela =
    # "Mandatory - by request", iar MF.MT.1 (MovementTypeTableEntry) = 0..*.
    # Validatorul confirma in ambele sensuri (15.07.2026): fara tabela -> "ar fi trebuit
    # sa apara de minimum 1 ori"; cu o intrare -> "MovementType a depasit numarul maxim
    # de aparitii (0)". Deci tabela da, continut nu - continutul apare doar la
    # raportarea de STOCURI, ceruta separat. Codurile: MISCARI_STOC (nomenclatorul oficial, 19 coduri).
    M.append('    <MovementTypeTable/>')
    M.append('    <Products>')
    M.append('      <Product>')
    M.append('        <ProductCode>GENERIC</ProductCode>')
    M.append('        <Description>Produs generic</Description>')
    M.append('        <ProductCommodityCode>0</ProductCommodityCode>')
    M.append('        <ProductNumberCode>GENERIC</ProductNumberCode>')
    M.append('        <UOMBase>%s</UOMBase>' % UOM_IMPLICIT)
    M.append('        <UOMStandard>%s</UOMStandard>' % UOM_IMPLICIT)
    M.append('        <UOMToUOMBaseConversionFactor>1</UOMToUOMBaseConversionFactor>')
    M.append('      </Product>')
    M.append('    </Products>')
    # Owners: sectiune GOALA in raportarea lunara, ca MovementTypeTable.
    # Schema ANAF (d406_schema_anaf.xlsx): pct. 2.11 Owners = "Mandatory - by request";
    # MF.O.2 Owner/CompanyStructure = "TBD" (to be determined - nu se completeaza);
    # S.C.1 CompanyStructure/RegistrationNumber = "TBD". In XSD toate sunt minOccurs=0.
    # Validatorul confirma: "elementul 'RegistrationNumber' a depasit numarul maxim de
    # aparitii (0)" - adica in Owners nu are voie sa existe deloc; eroarea de format era
    # doar efectul validarii unui camp care nu trebuia sa fie acolo.
    # ATENTIE la doua structuri DIFERITE cu reguli diferite (greseala mea 15.07.2026):
    #   S.CMH.1 CompanyHeaderStructure (Header/Company) -> RegistrationNumber cu prefix
    #     RO pentru platitorii de TVA (vezi registration_number()); ACOLO se valideaza.
    #   S.C.1  CompanyStructure (Owners)                -> TBD, nu se completeaza.
    # Cand se vor raporta asociatii: OwnerID cu formatul "00" + CUI (MF.O.3).
    M.append('    <Owners/>')
    # Assets: GOALA in raportarea LUNARA. Schema ANAF (d406_schema_anaf.xlsx,
    # "2. MasterFiles", pct. 2.12): "Mandatory - once per year" - mijloacele fixe se
    # raporteaza o data pe an, in declaratia anuala (tip raportare A), nu lunar.
    # Validatorul: "elementul 'AssetID' a depasit numarul maxim de aparitii (0)".
    # Al treilea caz de acelasi fel, dupa MovementTypeTable (2.8) si Owners (2.11):
    # sectiunea exista, continutul apare doar la raportarea in care e ceruta.
    # PhysicalStock (2.10, "by request", 0..1) - nu o generam deloc.
    M.append('    <Assets/>')
    M.append('  </MasterFiles>')
    return M


def _cod_propriu(prof):
    """Codul contribuabilului RAPORTOR in formatul CustomerID/SupplierID (00 + CUI,
    fara prefixul RO - regula sintactica GL.28/GL.29 pct. 2.1: "The substring RO is
    not accepted"). Folosit pe liniile care NU sunt de client/furnizor: regula oficiala
    (nota GL.28/GL.29 [17]) cere ca acolo AMBELE campuri sa poarte codul propriu al
    firmei, nu "0" - "0" pe ambele e interzis (rd. sintactic 1: daca unul e "0",
    celalalt trebuie sa fie diferit de "0")."""
    cui = _NEDIGIT.sub("", prof.get("cui") or "")
    return ("00" + cui) if cui else "0"


def _cust_supp_linie(cont, partener_id, cod_propriu):
    """(CustomerID, SupplierID) pentru o TransactionLine, dupa regula oficiala ANAF
    (d406_schema_anaf.xlsx, "3. GeneralLedgerEntries", GL.28/GL.29). AMBELE sunt
    obligatorii in XSD (minOccurs=1) pe FIECARE linie:
      - cont client (4111): CustomerID=partener (sau cod propriu daca lipseste), SupplierID="0"
      - cont furnizor (401): SupplierID=partener (sau cod propriu daca lipseste), CustomerID="0"
      - orice alt cont: AMBELE = codul propriu al raportorului (linia nu tine evidenta
        pe partener - venituri, TVA, banca, etc.)."""
    radacina = cont.split(".")[0] if "." in cont else cont
    if radacina == "4111":
        return (partener_id or cod_propriu, "0")
    if radacina == "401":
        return ("0", partener_id or cod_propriu)
    return (cod_propriu, cod_propriu)


def _gl_entries(res):
    """GeneralLedgerEntries: Journal -> Transaction -> TransactionLine.

    Sectiunea e OBLIGATORIE chiar si pe o luna fara miscari (schema ANAF, "3.
    GeneralLedgerEntries" = Mandatory).

    LUNA FARA MISCARI: firma activa cu o luna fara nicio nota contabila depune "pe
    zero" - sectiunea GOALA, self-closed <GeneralLedgerEntries/>, fara a fabrica nicio
    tranzactie. Confirmat din surse ANAF si dovedit pe validatorul oficial (16.07.2026,
    experimente directe): <GeneralLedgerEntries/> = VALID. Orice forma partiala e
    respinsa - DUK cere lantul complet daca sectiunea are continut (fara Transaction:
    "Transaction ... minimum 1 ori"; Journal self-closed: "JournalID ... minimum 1 ori";
    fara Journal: "Journal ... minimum 1 ori"). Deci: ori lant complet cu date reale,
    ori sectiune complet goala - niciodata partiala.
    """
    if not res.note:
        return ['  <GeneralLedgerEntries/>']
    nr = len(res.note)
    td = sum(sum(l.debit for l in n.linii) for n in res.note)
    tc = sum(sum(l.credit for l in n.linii) for n in res.note)
    G = ['  <GeneralLedgerEntries>']
    G.append('    <NumberOfEntries>%d</NumberOfEntries>' % nr)
    G.append('    <TotalDebit>%s</TotalDebit>' % _dec(td))
    G.append('    <TotalCredit>%s</TotalCredit>' % _dec(tc))
    cod_propriu = _cod_propriu(res.prof)
    # Un <Journal> per jurnal de ORIGINE (GL.4 e 0..*). Sortare STABILA doar pe jurnal: in
    # interiorul unui jurnal ordinea notelor ramane cea din `pull` (ORDER BY i.id), deci
    # gruparea nu rescrie ordinea tranzactiilor.
    _jact = None
    for n in sorted(res.note, key=lambda x: (x.jurnal or _JURNAL_DIVERSE[0])):
        _jid = n.jurnal or _JURNAL_DIVERSE[0]
        if _jid != _jact:
            if _jact is not None:
                G.append('    </Journal>')
            _jdesc, _jtip = _antet_jurnal(_jid)
            G.append('    <Journal>')
            G.append('      <JournalID>%s</JournalID>' % _esc(_jid))
            G.append('      <Description>%s</Description>' % _esc(_jdesc))
            G.append('      <Type>%s</Type>' % _esc(_jtip))
            _jact = _jid
        G.append('      <Transaction>')
        G.append('        <TransactionID>%s</TransactionID>' % _esc(n.id))
        # [C1, 10.10.2026] GL.10 `Period` = „Perioada contabilă” a TRANZACȚIEI — luna datei ei (= GLPostingDate), nu luna cerută:
        # fișierul trimestrial acoperă perioadele contabile PeriodStart..PeriodEnd (S.SC.5/S.SC.7, luni), iar nota din 28.11 e în 11.
        # INTERPRETARE CU TEMEI (`d406_schema_anaf.xlsx`: aceeași „perioadă contabilă” în antet și în GL.10; DUK nu le confruntă);
        # alternativa respinsă: luna cerută (pe T4 cerut pe 10, nota din decembrie ieșea în perioada 10). De reconfirmat la o normă ANAF.
        G.append('        <Period>%d</Period>' % n.data.month)
        G.append('        <PeriodYear>%d</PeriodYear>' % n.data.year)
        G.append('        <TransactionDate>%s</TransactionDate>' % _d(n.data))
        G.append('        <Description>%s</Description>' % _esc(_t(n.descriere, _LIM["d406"]["Description"])))
        G.append('        <SystemEntryDate>%s</SystemEntryDate>' % _d(n.data))
        G.append('        <GLPostingDate>%s</GLPostingDate>' % _d(n.data))
        # CustomerID/SupplierID la nivel Transaction: OBLIGATORII in XSD (minOccurs=1,
        # dupa GLPostingDate, INAINTE de TransactionLine). Lipsa lor era prima
        # discrepanta structurala reala din document - validatorul o raporta insa pe
        # TransactionLine(1) (sectiunea urmatoare parsata), nu aici. Sensul tranzactiei
        # (client vs furnizor) se ia din prima linie de partener; altfel cod propriu
        # pe ambele (regula GL.19/GL.20, aceeasi ca la linii).
        t_cust, t_supp = cod_propriu, cod_propriu
        for l in n.linii:
            radacina = l.cont.split(".")[0] if "." in l.cont else l.cont
            if radacina == "4111" and l.cont_partener_id:
                t_cust, t_supp = l.cont_partener_id, "0"
                break
            if radacina == "401" and l.cont_partener_id:
                t_cust, t_supp = "0", l.cont_partener_id
                break
        G.append('        <CustomerID>%s</CustomerID>' % _esc(t_cust))
        G.append('        <SupplierID>%s</SupplierID>' % _esc(t_supp))
        for l in n.linii:
            G.append('        <TransactionLine>')
            G.append('          <RecordID>%s</RecordID>' % _esc(l.record_id))
            G.append('          <AccountID>%s</AccountID>' % _esc(l.cont))
            # CustomerID SI SupplierID: AMBELE OBLIGATORII in XSD pe FIECARE linie
            # (minOccurs=1, dupa AccountID, inainte de Description). Vechiul cod emitea
            # doar unul, conditionat -> pe liniile 707/4427/banca nu aparea niciunul ->
            # "elementul 'CustomerID' ar fi trebuit sa apara de minimum 1 ori".
            # Valorile: partenerul REAL pe linia de client/furnizor (l.cont_partener_id
            # = JOIN inregistrari.factura_id -> facturi.tert_cui), "0" pe partea opusa,
            # iar pe liniile fara evidenta pe partener AMBELE = codul propriu (regula
            # oficiala GL.28/GL.29 nota [17]). NICIODATA ambele "0" (regula sintactica).
            l_cust, l_supp = _cust_supp_linie(l.cont, l.cont_partener_id, cod_propriu)
            G.append('          <CustomerID>%s</CustomerID>' % _esc(l_cust))
            G.append('          <SupplierID>%s</SupplierID>' % _esc(l_supp))
            # Description: obligatoriu, nevid. Daca linia n-are descriere proprie,
            # folosim descrierea notei (era "" fix, respins ca "atribut vid nepermis").
            desc_linie = l.descriere or n.descriere or ("Nota %s" % n.id)
            G.append('          <Description>%s</Description>' % _esc(desc_linie))
            if l.debit and not l.credit:
                G.append('          <DebitAmount>')
                G.append('            <Amount>%s</Amount>' % _dec(l.debit))
                G.append('            <CurrencyCode>RON</CurrencyCode>')
                G.append('            <CurrencyAmount>%s</CurrencyAmount>' % _dec(l.debit))
                G.append('          </DebitAmount>')
            else:
                G.append('          <CreditAmount>')
                G.append('            <Amount>%s</Amount>' % _dec(l.credit))
                G.append('            <CurrencyCode>RON</CurrencyCode>')
                G.append('            <CurrencyAmount>%s</CurrencyAmount>' % _dec(l.credit))
                G.append('          </CreditAmount>')
            G.append('          <TaxInformation>')
            G.append('            <TaxType>300</TaxType>')
            G.append('            <TaxCode>%s</TaxCode>' % TAXCODE_NOTA_FARA_TVA)
            G.append('            <TaxAmount>')
            G.append('              <Amount>0.00</Amount>')
            G.append('              <CurrencyCode>RON</CurrencyCode>')
            G.append('              <CurrencyAmount>0.00</CurrencyAmount>')
            G.append('            </TaxAmount>')
            G.append('          </TaxInformation>')
            G.append('        </TransactionLine>')
        G.append('      </Transaction>')
    if _jact is not None:
        G.append('    </Journal>')
    G.append('  </GeneralLedgerEntries>')
    return G


def _adresa_facturare(f, sp):
    """BillingAddress (S.I.25 / S.I.28 „AddressStructure … Mandatory … 1”): City „Mandatory” (S.AD.5). [lotul 10, C69] Până azi „-” pe
    orice factură; acum localitatea facturii sau a partenerului (`completeaza_localitati`) — lipsa ei a oprit deja generarea, iar aici
    nu se mai scrie nimic inventat."""
    if not str(f.oras or "").strip():
        raise ValueError("D406: factura %s n-are localitatea partenerului (%s) — nu se scrie „-” (%s)." % (
            f.nr, f.partener_nume, TEMEI_ADRESA_PARTENER))
    return ['%s    <BillingAddress>' % sp,
            '%s      <City>%s</City>' % (sp, _esc(_t(f.oras, _LIM["d406"]["City"]))),
            '%s      <Country>%s</Country>' % (sp, _esc(f.tara or "RO")),
            '%s    </BillingAddress>' % sp]


def _factura_xml(f, este_vanzare, indent):
    """Generează un element <Invoice> conform InvoiceStructure din XSD."""
    sp = " " * indent
    X = []
    X.append('%s<Invoice>' % sp)
    X.append('%s  <InvoiceNo>%s</InvoiceNo>' % (sp, _esc(f.nr)))
    if este_vanzare:
        X.append('%s  <CustomerInfo>' % sp)
        X.append('%s    <CustomerID>%s</CustomerID>' % (sp, _esc(f.partener_id)))
        X.extend(_adresa_facturare(f, sp))
        X.append('%s  </CustomerInfo>' % sp)
    else:
        X.append('%s  <SupplierInfo>' % sp)
        X.append('%s    <SupplierID>%s</SupplierID>' % (sp, _esc(f.partener_id)))
        X.extend(_adresa_facturare(f, sp))
        X.append('%s  </SupplierInfo>' % sp)
    X.append('%s  <AccountID>%s</AccountID>' % (sp, _esc(f.cont)))
    X.append('%s  <InvoiceDate>%s</InvoiceDate>' % (sp, _d(f.data)))
    X.append('%s  <InvoiceType>%s</InvoiceType>' % (sp, _esc(f.tip)))
    X.append('%s  <SelfBillingIndicator>%s</SelfBillingIndicator>' % (sp, _esc(f.self_billing)))
    for l in f.linii:
        X.append('%s  <InvoiceLine>' % sp)
        X.append('%s    <LineNumber>%d</LineNumber>' % (sp, l.nr))
        X.append('%s    <AccountID>%s</AccountID>' % (sp, _esc(l.cont)))
        X.append('%s    <Quantity>%s</Quantity>' % (sp, _dec(l.cantitate)))
        X.append('%s    <InvoiceUOM>%s</InvoiceUOM>' % (sp, _esc(l.um)))
        X.append('%s    <UnitPrice>%s</UnitPrice>' % (sp, _dec(l.pret_unitar)))
        X.append('%s    <TaxPointDate>%s</TaxPointDate>' % (sp, _d(f.data)))
        X.append('%s    <Description>%s</Description>' % (sp, _esc(_t(l.descriere, _LIM["d406"]["Description"]))))
        X.append('%s    <InvoiceLineAmount>' % sp)
        X.append('%s      <Amount>%s</Amount>' % (sp, _dec(l.valoare)))
        X.append('%s      <CurrencyCode>RON</CurrencyCode>' % sp)
        X.append('%s      <CurrencyAmount>%s</CurrencyAmount>' % (sp, _dec(l.valoare)))
        X.append('%s    </InvoiceLineAmount>' % sp)
        X.append('%s    <DebitCreditIndicator>%s</DebitCreditIndicator>' % (sp, _esc(l.sens)))
        X.append('%s    <TaxInformation>' % sp)
        X.append('%s      <TaxType>300</TaxType>' % sp)
        X.append('%s      <TaxCode>%s</TaxCode>' % (sp, _esc(l.tva_cod)))
        X.append('%s      <TaxPercentage>%s</TaxPercentage>' % (sp, _dec(l.tva_procent)))
        X.append('%s      <TaxBase>%s</TaxBase>' % (sp, _dec(l.valoare)))
        X.append('%s      <TaxAmount>' % sp)
        X.append('%s        <Amount>%s</Amount>' % (sp, _dec(l.tva_suma)))
        X.append('%s        <CurrencyCode>RON</CurrencyCode>' % sp)
        X.append('%s        <CurrencyAmount>%s</CurrencyAmount>' % (sp, _dec(l.tva_suma)))
        X.append('%s      </TaxAmount>' % sp)
        X.append('%s    </TaxInformation>' % sp)
        X.append('%s  </InvoiceLine>' % sp)
    X.append('%s  <InvoiceDocumentTotals>' % sp)
    # [08.10.2026, retest pct.5] CÂTE UN `TaxInformationTotals` PE COTĂ (cod TVA + procent), în ordinea liniilor. Forma veche lua codul
    # și procentul PRIMEI linii pentru toată factura: F1 nr. 2 (5.000 la 21% + 800 la 11%) ieșea „bază 5.800, TVA 1.138 la 21%”.
    # XSD (/opt/duk/saft/saft.xsd, InvoiceDocumentTotals): `TaxInformationTotals … minOccurs="0" maxOccurs="unbounded"`.
    for (tcod, tperc), (baza, tva) in totaluri_pe_cota(f).items():
        X.append('%s    <TaxInformationTotals>' % sp)
        X.append('%s      <TaxType>300</TaxType>' % sp)
        X.append('%s      <TaxCode>%s</TaxCode>' % (sp, _esc(tcod)))
        X.append('%s      <TaxPercentage>%s</TaxPercentage>' % (sp, _dec(tperc)))
        X.append('%s      <TaxBase>%s</TaxBase>' % (sp, _dec(baza)))
        X.append('%s      <TaxAmount>' % sp)
        X.append('%s        <Amount>%s</Amount>' % (sp, _dec(tva)))
        X.append('%s        <CurrencyCode>RON</CurrencyCode>' % sp)
        X.append('%s        <CurrencyAmount>%s</CurrencyAmount>' % (sp, _dec(tva)))
        X.append('%s      </TaxAmount>' % sp)
        X.append('%s    </TaxInformationTotals>' % sp)
    X.append('%s    <NetTotal>%s</NetTotal>' % (sp, _dec(f.net)))
    X.append('%s    <GrossTotal>%s</GrossTotal>' % (sp, _dec(f.brut)))
    X.append('%s  </InvoiceDocumentTotals>' % sp)
    X.append('%s</Invoice>' % sp)
    return X


def totaluri_pe_cota(f):
    """{(cod TVA, procent): (bază, TVA)} ale unei facturi, în ordinea liniilor. O factură fără linii păstrează un total zero pe codul
    implicit de dinainte (310312, 0%) — ca XML-ul să rămână complet."""
    out = {}
    for l in f.linii:
        b, t = out.get((l.tva_cod, l.tva_procent), (Decimal(0), Decimal(0)))
        out[(l.tva_cod, l.tva_procent)] = (b + l.valoare, t + l.tva_suma)
    return out or {("310312", Decimal(0)): (Decimal(0), Decimal(0))}


def _source_documents(res):
    """SourceDocuments: SalesInvoices, PurchaseInvoices, Payments, MovementOfGoods.

    REGULA SECTIUNILOR GOALE (dovedita pe validatorul oficial 16.07.2026, experimente
    directe pe XML): sub-sectiunile cu liste (SalesInvoices/PurchaseInvoices/Payments)
    NU se emit cand sunt goale - se OMIT complet. Emise vide (cu NumberOfEntries=0, fara
    Invoice/Payment) validatorul le respinge: "elementul 'Payment' ar fi trebuit sa
    apara de minimum 1 ori" / "elementul '' ... minimum 1 ori". Desi XSD da Invoice si
    Payment cu minOccurs=0, DUK cere continut cand sectiunea e prezenta si accepta
    absenta ei. MovementOfGoods e OBLIGATORIU (nu se poate omite: "MovementOfGoods ...
    minimum 1 ori") DAR trebuie GOL - self-closed, fara NumberOfMovementLines/totaluri
    ("NumberOfMovementLines a depasit numarul maxim de aparitii (0)"), exact ca
    MovementTypeTable/Owners/Assets: stocurile se raporteaza doar la cerere, nu lunar.
    """
    fv, fc, pl = res.facturi_vanzare, res.facturi_cumparare, res.plati
    S = ['  <SourceDocuments>']
    # SalesInvoices - doar daca exista facturi de vanzare
    if fv:
        net_v = sum(f.net for f in fv)
        S.append('    <SalesInvoices>')
        S.append('      <NumberOfEntries>%d</NumberOfEntries>' % len(fv))
        S.append('      <TotalDebit>0.00</TotalDebit>')
        S.append('      <TotalCredit>%s</TotalCredit>' % _dec(net_v))
        for f in fv:
            S.extend(_factura_xml(f, True, 6))
        S.append('    </SalesInvoices>')
    # PurchaseInvoices - doar daca exista facturi de cumparare
    if fc:
        net_c = sum(f.net for f in fc)
        S.append('    <PurchaseInvoices>')
        S.append('      <NumberOfEntries>%d</NumberOfEntries>' % len(fc))
        S.append('      <TotalDebit>%s</TotalDebit>' % _dec(net_c))
        S.append('      <TotalCredit>0.00</TotalCredit>')
        for f in fc:
            S.extend(_factura_xml(f, False, 6))
        S.append('    </PurchaseInvoices>')
    # Payments - doar daca exista plati
    if pl:
        cod_propriu = _cod_propriu(res.prof)
        td = sum(sum(l.suma for l in p.linii if l.sens == "D") for p in pl)
        tc = sum(sum(l.suma for l in p.linii if l.sens == "C") for p in pl)
        S.append('    <Payments>')
        S.append('      <NumberOfEntries>%d</NumberOfEntries>' % len(pl))
        S.append('      <TotalDebit>%s</TotalDebit>' % _dec(td))
        S.append('      <TotalCredit>%s</TotalCredit>' % _dec(tc))
        for p in pl:
            S.append('      <Payment>')
            S.append('        <PaymentRefNo>%s</PaymentRefNo>' % _esc(p.ref))
            S.append('        <TransactionID>%s</TransactionID>' % _esc(p.ref))
            S.append('        <TransactionDate>%s</TransactionDate>' % _d(p.data))
            S.append('        <PaymentMethod>%s</PaymentMethod>' % _esc(payment_method_anaf(p.metoda)))
            S.append('        <Description>%s</Description>' % _esc(_t(p.descriere or "Plata", _LIM["d406"]["Description"])))
            for l in p.linii:
                # CustomerID/SupplierID pe PaymentLine: aceeasi regula ca la GL
                # (AMBELE obligatorii, niciodata ambele "0") - cod propriu pe partea
                # neaplicabila, partenerul real pe partea de client/furnizor.
                pl_cust, pl_supp = _cust_supp_linie(l.cont, l.partener_id, cod_propriu)   # [381] partenerul real, nu codul firmei
                S.append('        <PaymentLine>')
                S.append('          <LineNumber>%d</LineNumber>' % l.nr)
                if l.doc_sursa:
                    S.append('          <SourceDocumentID>%s</SourceDocumentID>' % _esc(l.doc_sursa))
                S.append('          <AccountID>%s</AccountID>' % _esc(l.cont))
                S.append('          <CustomerID>%s</CustomerID>' % _esc(pl_cust))
                S.append('          <SupplierID>%s</SupplierID>' % _esc(pl_supp))
                S.append('          <Description>%s</Description>' % _esc(_t(l.descriere, _LIM["d406"]["Description"])))
                S.append('          <DebitCreditIndicator>%s</DebitCreditIndicator>' % _esc(l.sens))
                S.append('          <PaymentLineAmount>')
                S.append('            <Amount>%s</Amount>' % _dec(l.suma))
                S.append('            <CurrencyCode>RON</CurrencyCode>')
                S.append('            <CurrencyAmount>%s</CurrencyAmount>' % _dec(l.suma))
                S.append('          </PaymentLineAmount>')
                S.append('          <TaxInformation>')
                S.append('            <TaxType>300</TaxType>')
                S.append('            <TaxCode>%s</TaxCode>' % TAXCODE_NOTA_FARA_TVA)
                S.append('            <TaxAmount>')
                S.append('              <Amount>0.00</Amount>')
                S.append('              <CurrencyCode>RON</CurrencyCode>')
                S.append('              <CurrencyAmount>0.00</CurrencyAmount>')
                S.append('            </TaxAmount>')
                S.append('          </TaxInformation>')
                S.append('        </PaymentLine>')
            S.append('      </Payment>')
        S.append('    </Payments>')
    # MovementOfGoods: OBLIGATORIU dar GOL (self-closed) in raportarea lunara.
    S.append('    <MovementOfGoods/>')
    S.append('  </SourceDocuments>')
    return S


def build_xml(res):
    H = ['<?xml version="1.0" encoding="UTF-8"?>']
    H.append('<AuditFile xmlns="%s">' % NS)
    H.extend(_header(res))
    H.extend(_masterfiles(res))
    H.extend(_gl_entries(res))
    H.extend(_source_documents(res))
    H.append('</AuditFile>')
    return "\n".join(H)


def pull(conn, schema, an, luna):
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        prof = _repo.select_firma_profil(cur) or {}
        # [R165, 05.09.2026] FEREASTRA URMEAZA PERIOADA FISCALA TVA, nu luna-ancora. Pana azi
        # era `[luna, luna+1)`, deci SAF-T-ul unei firme TRIMESTRIALE continea o singura luna
        # din trei — in timp ce D300 si D394 pe acelasi trimestru le contineau pe toate.
        # Temeiul e in `fereastra_d406`, citat verbatim din OPANAF 1783/2021 Anexa 4.
        _di, _ds = fereastra_d406(prof, an, luna)
        di, ds = _di.isoformat(), _ds.isoformat()
        conturi, clienti, furnizori, note = [], [], [], []
        strain = []   # conturi din plan care nu apartin normei declarate
        strain_cu_sold = set()
        try:
            _repo.select_plan_conturi(cur)
            # Declaram DOAR conturile din planul normei firmei: ANAF respinge restul
            # ("ID-ul contului [731] trebuie sa se gaseasca in planul de conturi").
            # Filtram dupa nomenclatorul OFICIAL, nu dupa o lista scrisa de noi.
            oficial = plan_oficial(prof.get("baza_contabila"))
            pe_sintetic, net_sintetic = {}, {}
            for r in cur.fetchall():
                # [08.10.2026, §6 pct.3] ANALITICUL CU PUNCT ('4428.01', '401.05') se declară pe SINTETICUL lui: nomenclatorul
                # oficial (d406_nomenclatoare_anaf.properties) are numai sintetice, iar AccountID cu punct e respins („numar intreg
                # eronat”). Apartenența la normă se judecă pe sintetic; soldurile analiticelor se adună în el, iar liniile notelor
                # poartă tot sinteticul (`sintetic_saft`) — altfel analiticul ar fi exclus din plan și citat pe linii.
                simb = r["simbol"]
                sintetic = sintetic_saft(simb)
                net = Decimal(str(r["sd"])) - Decimal(str(r["sc"]))
                if oficial and sintetic not in oficial:
                    strain.append(simb)
                    if net:
                        strain_cu_sold.add(simb)
                    continue
                c = pe_sintetic.get(sintetic)
                if c is None:
                    c = pe_sintetic[sintetic] = Cont(id=sintetic, descriere=r["denumire"], cont_standard=sintetic, tip=r["tip"])
                    conturi.append(c)
                elif simb == sintetic:   # denumirea și tipul sunt ale sinteticului, nu ale primului analitic citit
                    c.descriere, c.tip = r["denumire"], r["tip"]
                net_sintetic[sintetic] = net_sintetic.get(sintetic, Decimal(0)) + net
            for c in conturi:
                v = net_sintetic[c.id]
                c.sold_inchidere_d, c.sold_inchidere_c = (v, Decimal(0)) if v >= 0 else (Decimal(0), -v)
        except Exception as e:
            # MASCA SCOASA (27.07.2026, al doilea val). In PostgreSQL un query esuat
            # OTRAVESTE tranzactia: masca ascundea cauza, iar eroarea aparea abia in
            # blocul urmator, cu mesaj gresit ('citirea notelor a esuat' cand de fapt
            # picase planul de conturi). Dovedit pe tenant_002 prin redenumirea tabelei.
            raise RuntimeError("D406: citirea planului de conturi a eșuat - %s" % e) from e
        try:
            # SAF-T: identitatea partenerului (RegistrationNumber/CustomerID/SupplierID) = format
            # oficial via _partener_id_saft (00/01/02+cod, 03+CNP, 04+nume) - ACEEASI logica ca
            # fallback-ul (derivare din facturi) si ca liniile de tranzactie. NU id-ul brut de
            # nomenclator: bug PROD (11.08) -> DUK "RegistrationNumber/CustomerID format invalid"
            # pe orice tenant cu nomenclator POPULAT; mascat de nomenclator gol (-> calea fallback).
            # Gard anti-regresie: core/test_d406_partener_id_neconform.py.
            _repo.select_clienti(cur)
            vazut_cl = set()
            for r in cur.fetchall():
                try:
                    pid = _partener_id_saft(r["cui"], r["nume"], eticheta=r["nume"])
                except ValueError:
                    continue   # [486] un cod greșit în nomenclator nu identifică niciun partener al perioadei; documentul cu el e refuzat
                if pid and pid not in vazut_cl:
                    vazut_cl.add(pid)
                    clienti.append(Partener(id=pid, nume=r["nume"] or "", cui=r["cui"] or "", oras=r["oras"] or ""))
        except ValueError:
            raise  # eroare de CONTINUT (CUI/CNP partener invalid) - nu se mascheaza in RuntimeError
        except Exception as e:
            # MASCA SCOASA (27.07.2026, al doilea val). In PostgreSQL un query esuat
            # OTRAVESTE tranzactia: masca ascundea cauza, iar eroarea aparea abia in
            # blocul urmator, cu mesaj gresit ('citirea notelor a esuat' cand de fapt
            # picase nomenclatorul de clienti). Dovedit pe tenant_002 prin redenumirea tabelei.
            raise RuntimeError("D406: citirea nomenclatorului de clienți a eșuat - %s" % e) from e
        try:
            # SAF-T: identitatea partenerului (RegistrationNumber/CustomerID/SupplierID) = format
            # oficial via _partener_id_saft (00/01/02+cod, 03+CNP, 04+nume) - ACEEASI logica ca
            # fallback-ul (derivare din facturi) si ca liniile de tranzactie. NU id-ul brut de
            # nomenclator: bug PROD (11.08) -> DUK "RegistrationNumber/CustomerID format invalid"
            # pe orice tenant cu nomenclator POPULAT; mascat de nomenclator gol (-> calea fallback).
            # Gard anti-regresie: core/test_d406_partener_id_neconform.py.
            _repo.select_furnizori(cur)
            vazut_fu = set()
            for r in cur.fetchall():
                try:
                    pid = _partener_id_saft(r["cui"], r["nume"], eticheta=r["nume"])
                except ValueError:
                    continue   # [486] un cod greșit în nomenclator nu identifică niciun partener al perioadei; documentul cu el e refuzat
                if pid and pid not in vazut_fu:
                    vazut_fu.add(pid)
                    furnizori.append(Partener(id=pid, nume=r["nume"] or "", cui=r["cui"] or "", oras=r["oras"] or ""))
        except ValueError:
            raise  # eroare de CONTINUT (CUI/CNP partener invalid) - nu se mascheaza in RuntimeError
        except Exception as e:
            # MASCA SCOASA (27.07.2026, al doilea val). In PostgreSQL un query esuat
            # OTRAVESTE tranzactia: masca ascundea cauza, iar eroarea aparea abia in
            # blocul urmator, cu mesaj gresit ('citirea notelor a esuat' cand de fapt
            # picase nomenclatorul de furnizori). Dovedit pe tenant_002 prin redenumirea tabelei.
            raise RuntimeError("D406: citirea nomenclatorului de furnizori a eșuat - %s" % e) from e
        try:
            # COLOANE REALE (dovedit 16.07.2026 prin \d tenant_002.inregistrari_linii):
            # cont_debit, cont_credit, suma - NU cont/debit/credit cum interoga codul
            # vechi. Interogarea gresita CRAPA mereu, dar era prinsa de un except: pass
            # tacut - <GeneralLedgerEntries> ramanea mereu GOL, pentru ORICE firma,
            # indiferent cate note validate existau. Bug universal, nu specific unei
            # firme - descoperit abia acum, prin auditul pe date reale ale lui DANTE.
            # O linie din inregistrari_linii (cont_debit + cont_credit + suma) e o
            # singura miscare contabila; in SAF-T devine DOUA TransactionLine (una pe
            # contul debitor cu debit=suma, alta pe contul creditor cu credit=suma) -
            # asta e conventia LinieNota deja existenta (un cont, debit SAU credit).
            # Doar notele VALIDATE (regula EVIDENTEI: ciorna nu e evidenta).
            # JOIN cu facturi prin i.factura_id: fiecare nota poate purta partenerul
            # REAL al facturii care a generat-o - nu se mai ghiceste "primul client
            # din lista" (bug dovedit 16.07.2026: 5 tranzactii cu 5 parteneri diferiti
            # primeau toate CustomerID-ul aceluiasi client, fiscal incorect - Auchan
            # Italia aparea pe factura ALTEX). Notele fara factura_id (dividende,
            # inregistrari manuale) raman fara partener - nu se aplica.
            _repo.select_inregistrari(cur, di, ds)
            nmap = {}
            contare = {}   # [380] factura_id -> {"debit": set, "credit": set} din nota ei de CONTARE (sursa „facturi”), validată
            # [381] "4111"/"401" -> {pid: (nume, cui)} — partenerii liniilor de terți; [486] și ai facturilor perioadei (mai jos): MasterFiles
            parteneri_perioadei = {"4111": {}, "401": {}}
            plati_map = {}             # [381] nota -> Plata: plata unui furnizor (401 = 512x / 531x) sau încasarea unui client (512x / 531x = 4111)
            terti_fara_partener = []   # [381] (nota, cont, suma) — linie pe 401 / 4111 fără partener: codul firmei în locul lui
            surse_necunoscute = []   # R22: sursa nemapata -> DIVERSE, dar NUMITA in avertisment
            for r in cur.fetchall():
                n = nmap.get(r["id"])
                if n is None:
                    # R22: jurnalul de origine, din i.sursa. O sursa necunoscuta NU devine tacit
                    # DIVERSE: se NUMESTE in avertisment (nota, valoarea).
                    _s = (r["sursa"] or "").strip()
                    if not _sursa_cunoscuta(_s):
                        surse_necunoscute.append((str(r["id"]), _s))
                    n = Nota(id=str(r["id"]), data=r["data"], descriere=r["descriere"] or "",
                             jurnal=jurnal_din_sursa(_s)[0])
                    nmap[r["id"]] = n
                suma = Decimal(str(r["suma"] or 0))
                if r["factura_id"] and (r["sursa"] or "").strip().lower() == "facturi":
                    _c = contare.setdefault(r["factura_id"], {"debit": set(), "credit": set()})
                    _c["debit"].add(sintetic_saft(r["cont_debit"] or ""))
                    _c["credit"].add(sintetic_saft(r["cont_credit"] or ""))
                # [381] aceeași identitate ca pe factură și în MasterFiles (`_partener_id_saft`: cu cod fiscal 00/01/02, persoana fizică
                # fără cod 04 + nume) — până azi `_partener_registration_number`, deci partenerul PF al liniei nu se regăsea în master
                pid = _partener_id_saft(r["tert_cui"], r["tert_nume"], eticheta=r["tert_nume"]) if (r["tert_cui"] or r["tert_nume"]) else ""
                _deb, _cre = sintetic_saft(r["cont_debit"] or ""), sintetic_saft(r["cont_credit"] or "")
                for _ct in (_deb, _cre):
                    if _ct in ("4111", "401"):
                        if pid:
                            parteneri_perioadei[_ct].setdefault(pid, (r["tert_nume"] or "", r["tert_cui"] or ""))
                        else:
                            terti_fara_partener.append((str(r["id"]), _ct, suma))
                # [381] Payments (schema ANAF, „4. SourceDocuments” rd.18: secțiunea 4.3 Payments „Mandatory”, raportare lunară /
                # trimestrială): plățile și încasările prin bancă (512x) sau casă (531x), din aceleași note ca GeneralLedgerEntries
                _pl = (("401", "D", _cre) if _deb == "401" and _cre[:3] in ("512", "531") else
                       ("4111", "C", _deb) if _cre == "4111" and _deb[:3] in ("512", "531") else None)
                if _pl:
                    _p = plati_map.get(r["id"])
                    if _p is None:
                        _p = Plata(ref=str(r["id"]), data=r["data"], metoda="01" if _pl[2].startswith("531") else "03",
                                   partener_id=pid, descriere=(r["descriere"] or "")[:200])
                        plati_map[r["id"]] = _p
                    _p.linii.append(LiniePlata(nr=len(_p.linii) + 1, cont=_pl[0], descriere=(r["descriere"] or "")[:200], suma=suma,
                                               sens=_pl[1], partener_id=pid))
                n.linii.append(LinieNota(record_id=str(len(n.linii) + 1), cont=sintetic_saft(r["cont_debit"] or ""),
                                         descriere="", debit=suma, credit=Decimal("0"),
                                         cont_partener_id=pid))
                n.linii.append(LinieNota(record_id=str(len(n.linii) + 1), cont=sintetic_saft(r["cont_credit"] or ""),
                                         descriere="", debit=Decimal("0"), credit=suma,
                                         cont_partener_id=pid))
            note = list(nmap.values())
        except ValueError:
            # Eroare de CONTINUT (checksum CUI/CNP partener, T1): trece nemodificata,
            # nu se mascheaza in RuntimeError (cauza reala ar fi ascunsa).
            raise
        except Exception as e:
            # MASCA SCOASA (27.07.2026) - vezi nota de la blocul facturi.
            raise RuntimeError("D406: citirea notelor a eșuat - %s" % e) from e
        facturi_vanzare, facturi_cumparare = [], []
        plati = list(plati_map.values())   # [381] până azi mereu goală: „0 plăți” în rezumat, secțiunea Payments niciodată emisă
        um_necunoscute = []  # [B17] UM necunoscute -> H87; (factura, UM) NUMITE in avertisment, nu tacit (T3)
        cote_necunoscute = []  # T3: cota fara cod TaxCode livrari -> 310312 (taxare inversa); (factura, cota) NUMITE
        facturi_fara_curs = []  # [A1] facturi in valuta fara curs -> EXCLUSE (nu se declara valuta drept RON)
        try:
            # COLOANE REALE facturi (dovedit 16.07.2026 prin \d tenant_002.facturi):
            # data_emitere (NU 'data'), tert_cui/tert_nume (NU partener_id/nume),
            # total = BRUT cu TVA (NU 'baza'), tva, taxare_inversa, storno_din_id.
            # Nu exista coloana 'cota_tva' - cota se DEDUCE (tva / net * 100). Query-ul
            # vechi cerea coloane inexistente -> arunca -> except: pass -> 0 facturi in
            # SalesInvoices/PurchaseInvoices, DESI existau 5 facturi reale in iunie
            # (aceeasi clasa de bug ca la note: schema presupusa != schema reala).
            # LINII REALE (27.07.2026). Codul anterior emitea o SINGURA linie sintetica
            # per factura: cantitate=1, pret_unitar=net, um=H87 implicit, descriere=
            # numele partenerului, cota DEDUSA din antet (tva/net*100). Dovedit fals pe
            # date reale (tenant_002, factura 7 "Deseuri fier vechi"): in DB 1000 kg x
            # 5,00 lei/kg; in SAF-T iesea 1 buc x 5000 lei. Cantitate, UM si descriere
            # FALSE catre ANAF. In plus cota dedusa din antet e gresita pe factura cu
            # cote mixte (21% + 11% -> o cota medie care nu corespunde niciunei linii).
            # factura_linii are descriere/um/cantitate/pret_unitar/cota_tva. uom_unece()
            # exista din 16.07 (d406.py:101) si traducea deja 'buc'/'kg' in H87/KGM -
            # era scrisa si NEAPELATA aici.
            # [17.5-Q8, FISC.4 / F035] notele de stoc validate scrise în forma veche (stornarea cu eticheta ruptă de prima rulare a reparației 409:
            # „Stornare: n (…)ota nr. crt. 8 …”; cantitatea „x2.000”) intră în SAF-T cu explicația de azi, aceeași ca în Registrul jurnal
            # (`jurnal_api.explicatii_stoc_vechi`); nota validată rămâne neschimbată în bază (OMFP 1802/2014 pct.69)
            from core import jurnal_api as _jn_d406
            for _nid, _txt in _jn_d406.explicatii_stoc_vechi(cur, None, list(nmap)).items():
                if _nid in nmap:
                    nmap[_nid].descriere = _txt
            from core.contare_facturi import cont_venit_linie as _cont_venit_linie
            from core import facturi as _fc_d406
            _cvi = _repo.cont_venit_implicit(cur)
            nepotriviri_jurnal = []   # [380] (factura, ce spun liniile, ce spune nota) — semnalate înainte de „Pune în De depus”
            _repo.select_factura_linii(cur, di, ds)
            linii_pe_factura = {}
            for lr in cur.fetchall():
                linii_pe_factura.setdefault(lr["factura_id"], []).append(lr)
            # [lotul 11, C79] TVA-ul de pe factura furnizorului, pe cote (BG-23, `factura_tva_cote`): Σ TaxAmount al liniilor unei facturi
            # primite = TVA-ul facturii = 4426 din nota ei (GeneralLedgerEntries), nu recalculul pe linii
            from core import repo_efactura as _ref, d300 as _d300f
            tva_facturi_d406 = {k: _d300f._tva_pe_cote(v) for k, v in _ref.tva_cote(cur, None, sorted(linii_pe_factura)).items()}
            for r in _repo.select_facturi_3(cur, di, ds):
                # [A1, 17.09.2026] SAF-T declara CurrencyCode=RON pe toate sumele -> ele TREBUIE sa fie
                # in lei. Antetul si liniile se exprima in lei prin cursul de pe document (RON->1). O
                # factura in valuta fara curs se EXCLUDE (nu se declara valuta drept RON).
                try:
                    _curs_f = _sl.curs_factura(r)
                    total_lei_h, tva = _sl.antet_lei(r)
                except _sl.LipsaCurs:
                    facturi_fara_curs.append(r["numar"] or str(r["id"]))
                    continue
                total = total_lei_h
                net = total - tva
                este_v = (r["directie"] or "emisa") in ("emisa", "vanzare")
                # InvoiceType = COD SAFcodeType (Nom_Tipuri_facturi): 380 factura
                # comerciala, 381 nota de credit (storno). Valoarea DB 'tip' NU e cod valid.
                itype = "381" if r["storno_din_id"] else "380"
                from core.facturi import e_din_bon_fiscal as _e_din_bon
                din_bon = _e_din_bon(r)   # [punctul 3] -> TaxCode 310327 pe liniile ei
                # SupplierID/CustomerID pe factura NU poate fi "0" (regula oficiala
                # SD.P.22/SD.P.23): furnizorul/clientul de pe o factura are mereu
                # identitate. Fara cod fiscal (PF) -> tipul 04 + cod intern (vezi
                # _partener_id_saft). "0" era respins de DUK SAF-T ("SupplierID nu
                # poate fi 0") pe achizitiile de la persoane fizice.
                pid = _partener_id_saft(r["tert_cui"], r["tert_nume"], eticheta=r["tert_nume"])
                if not pid:
                    raise ValueError(
                        "D406: factura %s nu are nici cod fiscal nici nume de partener - "
                        "nu se poate emite un SupplierID/CustomerID valid (interzis '0'). "
                        "Completează partenerul pe factura." % (r["numar"] or r["id"]))
                # [deficiența 380, 18.10.2026] contul liniei din ACEEAȘI sursă ca nota de contare: la vânzare `cont_venit_linie` (contul
                # liniei / contul de venit implicit / 707; avansul 419), la cumpărare contul debitor al notei facturii (cheltuiala sau stocul
                # ales la validare). Până azi: 707 / 371 fix — factura de servicii era 704 în jurnal și 707 în „Facturi de vânzare”.
                _nota_f = contare.get(r["id"])
                _fara_tva = {"4426", "4427", "4428", "401", "4111", "404", "411"}
                if este_v:
                    cont_l = None
                else:
                    _deb = sorted((_nota_f or {}).get("debit", set()) - _fara_tva)
                    cont_l = _deb[0] if len(_deb) == 1 else sintetic_saft(_fc_d406.ACHIZITIE["marfa"])
                sens = "C" if este_v else "D"
                linii = []
                for idx, lr in enumerate(linii_pe_factura.get(r["id"], []), 1):
                    cant = Decimal(str(lr["cantitate"]))
                    pret = Decimal(str(lr["pret_unitar"])) * _curs_f   # [A1] pretul IN LEI (SAF-T RON)
                    cota_l = Decimal(str(lr["cota_tva"])).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                    # [lotul 11, C82] valoarea liniei = BT-131 de pe factura importată (`valoare_neta`), în lei; altfel cantitate × preț
                    _vn = lr.get("valoare_neta")
                    val = ((Decimal(str(_vn)) * _curs_f) if _vn is not None else cant * pret).quantize(Decimal("0.01"),
                                                                                                     rounding=ROUND_HALF_UP)
                    tva_l = (val * cota_l / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    # TaxCode PE LINIE, dupa cota liniei si sensul operatiunii.
                    if din_bon:
                        tcod_l = TAXCODE_FACTURA_DIN_BON.cod   # [punctul 3] nota nomenclatorului Livrari
                    elif este_v:
                        tcod_l = _taxcode_livrari(cota_l, r["data_emitere"])
                        if not _cota_livrari_in_tabela(cota_l, r["data_emitere"]):
                            cote_necunoscute.append((r["numar"] or str(r["id"]), str(cota_l)))
                    else:
                        tcod_l = "300101" if (r["ti"] or cota_l == 0) else "300501"
                    um_cod, _um_stiut = uom_unece(lr["um"])
                    if not _um_stiut and lr.get("um"):
                        um_necunoscute.append((r["numar"] or str(r["id"]), str(lr["um"]).strip()))
                    linii.append(LinieFactura(nr=idx, cont=(sintetic_saft(_cont_venit_linie(lr["cont_venit"], _cvi, r["tip_operatiune"]))
                                                            if este_v else sintetic_saft(lr.get("cont_cheltuiala") or cont_l)),
                                              descriere=lr["descriere"] or "Produs/serviciu",
                                              cantitate=cant, um=um_cod, pret_unitar=pret,
                                              valoare=val, sens=sens, tva_cod=tcod_l,
                                              tva_procent=cota_l, tva_suma=tva_l))
                _tf406 = tva_facturi_d406.get(r["id"]) if (linii and not este_v and not r["ti"]) else None
                if _tf406:
                    # [lotul 11, C79 / C81] achiziția: Σ TaxAmount pe cotă = TVA-ul cotei de pe factura furnizorului în lei
                    # (`contare_facturi.tva_lei_facturii`, aceeași regulă ca nota, D300 și D394; CF art.299 alin.(1) lit.a, art.319
                    # alin.(20) lit.j); diferența față de TVA-ul calculat pe linii se pune pe ULTIMA linie a cotei
                    from core import contare_facturi as _cft
                    _lei406 = _cft.tva_lei_facturii(_tf406, {lf.tva_procent for lf in linii}, r)
                    if _lei406 is not None:
                        for _c, _t in _lei406.items():
                            _ale = [lf for lf in linii if lf.tva_procent == _c]
                            if _ale:
                                _ale[-1].tva_suma += _t - sum((lf.tva_suma for lf in _ale), Decimal(0))
                if linii:
                    # RECONCILIERE OBLIGATORIE: liniile trebuie sa dea antetul. Divergenta
                    # tacuta intre doua surse ale aceleiasi facturi = eroare, nu detaliu.
                    nl = sum(l.valoare for l in linii)
                    tl = sum(l.tva_suma for l in linii)
                    # [A1] Toleranța ține cont de rotunjirea PE LINIE după conversia în lei: fiecare
                    # din cele n linii poate abate 0,01 față de antetul rotunjit o dată. RON (curs 1)
                    # se comportă ca înainte (n=număr linii, dar diferența e 0).
                    _tol = Decimal("0.01") * max(1, len(linii))
                    if abs(nl - net) > _tol or abs(tl - tva) > _tol:
                        raise ValueError(
                            "D406: factura %s nu se reconciliază - antet net=%s tva=%s, "
                            "linii net=%s tva=%s. Corectează factura înainte de generare."
                            % (r["numar"] or r["id"], net, tva, nl, tl))
                else:
                    # Factura fara linii in DB. NU se inventeaza cantitate: 1 x net, UM
                    # implicita, descriere care SPUNE ca detaliul lipseste (semnal in XML,
                    # nu mimare de detaliu real).
                    cota = (tva / net * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) if net else Decimal(0)
                    if din_bon:
                        tcod_l = TAXCODE_FACTURA_DIN_BON.cod
                    elif este_v:
                        tcod_l = _taxcode_livrari(cota, r["data_emitere"])
                        if not _cota_livrari_in_tabela(cota, r["data_emitere"]):
                            cote_necunoscute.append((r["numar"] or str(r["id"]), str(cota)))
                    else:
                        tcod_l = "300101" if (r["ti"] or cota == 0) else "300501"
                    linii = [LinieFactura(nr=1, cont=(sintetic_saft(_cont_venit_linie(None, _cvi, r["tip_operatiune"])) if este_v else cont_l),
                                          descriere="Factura fără detaliu de linii",
                                          cantitate=Decimal(1), um=UOM_IMPLICIT, pret_unitar=net,
                                          valoare=net, sens=sens, tva_cod=tcod_l,
                                          tva_procent=cota, tva_suma=tva)]
                # [380] factura față de nota ei de contare: aceleași conturi (vânzare: creditul notei; cumpărare: debitul), fără TVA și terț
                _in_linii = sorted({lf.cont for lf in linii})
                _in_nota = sorted((_nota_f or {}).get("credit" if este_v else "debit", set()) - _fara_tva) if _nota_f else None
                # [17.5-Q8, FISC.5 / F254] factura emisă pe baza bonului fiscal n-are notă de vânzare prin construcție (vânzarea e în nota Z):
                # nu e „factură fără notă”
                if _in_nota != _in_linii and not din_bon:
                    nepotriviri_jurnal.append((r["numar"] or str(r["id"]), _in_linii, _in_nota, r["id"]))   # [17.5-Q10, F035] și id-ul facturii (legătura)
                parteneri_perioadei["4111" if este_v else "401"].setdefault(pid, (r["tert_nume"] or "", r["tert_cui"] or ""))   # [486]
                f = Factura(nr=r["numar"] or str(r["id"]), data=r["data_emitere"],
                            partener_id=pid, partener_nume=r["tert_nume"] or "",
                            tip=itype, cont=("4111" if este_v else "401"), linii=linii,
                            oras=(r.get("tert_oras") or "").strip(),
                            tara=tara_partener(pid, r.get("tert_tara")))
                (facturi_vanzare if este_v else facturi_cumparare).append(f)
        except ValueError:
            # Eroare de CONTINUT (reconciliere linii-antet), nu de citire: trece
            # nemodificata. Altfel garda de mai sus ar fi raportata drept "citirea a
            # esuat" - cauza reala ascunsa sub un mesaj tehnic gresit, adica exact
            # invelisul pe care il scoatem aici.
            raise
        except Exception as e:
            # MASCA SCOASA (27.07.2026): `except: pass` facea ca orice query rupt sa
            # produca SalesInvoices/PurchaseInvoices goale intr-un XML valid structural.
            # Clasa de bug din 16.07. Orice garda pusa deasupra ar fi fost inghitita aici.
            raise RuntimeError("D406: citirea facturilor a eșuat - %s" % e) from e
    # [387, 19.10.2026] Planul firmei e acum planul întreg OMFP 1802/2014, iar nomenclatorul D406 al validatorului (Nomen_v3) nu are
    # conturile introduse după el (6121–6123 OMFP 2649/2023, 6351 OMFP 981/2024). Se exclud din MasterFiles ca până acum; avertismentul
    # le NUMEȘTE numai când pierderea contează: contul are sold sau apare pe o notă / factură a perioadei. Un cont neatins al planului
    # n-are ce pierde, iar numit pe fiecare D406 ar fi un avertisment fără acțiune.
    # [486] MasterFiles Customers / Suppliers = partenerii PERIOADEI (facturile și notele ei), cu datele lor din nomenclator
    clienti = parteneri_perioadei_master(clienti, parteneri_perioadei["4111"])
    furnizori = parteneri_perioadei_master(furnizori, parteneri_perioadei["401"])
    # [lotul 10, C69] localitatea partenerilor și a facturilor: scrisă de contabil, apoi ANAF (cache); lipsa o numește `genereaza`
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        _locale = localitati_locale(_repo.parteneri_si_localitati(cur))
    completeaza_localitati(clienti, furnizori, facturi_vanzare + facturi_cumparare, _locale)
    _pe_linii = {ln.cont for n in note for ln in n.linii} | {ln.cont for f in facturi_vanzare + facturi_cumparare for ln in f.linii}
    strain = [s_ for s_ in strain if s_ in strain_cu_sold or sintetic_saft(s_) in _pe_linii]
    return (prof, conturi, clienti, furnizori, note, facturi_vanzare, facturi_cumparare, plati,
            strain, um_necunoscute, cote_necunoscute, surse_necunoscute, facturi_fara_curs, nepotriviri_jurnal, terti_fara_partener)


def erori_generare(prof):
    """Poarta bazei nule: profil incomplet -> STOP cu mesaj clar, nu XML respins de ANAF."""
    erori = []
    _cui = str(prof.get("cui") or "").strip()
    if not _cui:
        erori.append("Lipsă CUI firma.")
    else:
        # T1 (CATALOG_INVALIDITATE.md): cifra de control a CUI-ului firmei, verificata OFFLINE
        # pre-DUK. Un CUI cu checksum gresit era emis tacit in RegistrationNumber -> DUK
        # "formatul este invalid" abia la depunere. Firma proprie e mereu persoana juridica.
        _ok, _motiv = _vcui(_cui)
        if not _ok:
            erori.append("CUI firma invalid (%s) - %s. Corectează CUI-ul în profilul firmei "
                         "(DUK regula S.CMH.1)." % (_cui, _motiv))
    if not str(prof.get("nume") or "").strip():
        erori.append("Lipsă denumire firma.")
    # [lotul 10, deficiența C69 — clasa „valoare inventată pe documentul ANAF în loc de blocaj”] Antetul (Header/Company) cere
    # câmpurile de mai jos; până azi lipsa lor era umplută cu „-” / „RO00BANK0000000000000000” / numele FIRMEI ca persoană, iar
    # DUK le accepta pe toate (proba din raportul C69: „telefon_liniuta stare=valid”, „iban_fals_RO00BANK stare=valid”) — deci
    # nimic nu oprea o declarație cu date fabricate. Fiecare e OBLIGATORIU în schema ANAF (anaf_surse/d406_schema_anaf.xlsx,
    # foaia „5. Structures”) și în XSD (/opt/duk/saft/saft.xsd); lipsa lui OPREȘTE generarea, numită, cu locul de completare:
    #   S.AD.5  City        „Numele orașului/districtului poștal. … Mandatory … 1”   (XSD AddressStructure: City fără minOccurs="0")
    #   S.CTH.2 Telephone   „număr telefonic. … Mandatory … 1”                       (XSD ContactHeaderStructure: Telephone)
    #   S.PN.2  FirstName   „Prenumele persoanei. … Mandatory … 1”                   (XSD PersonNameStructure: FirstName)
    #   S.PN.5  LastName    „Numele de familie al persoanei. … Mandatory … 1”        (XSD PersonNameStructure: LastName)
    #   S.CMH.6 BankAccount „Mandatory … 1..*”; S.BA.1 IBANNumber „Număr de cont bancar internațional, ISO 13616 … Mandatory”
    # Persoana de contact = DECLARANTUL din Date firmă (INTERPRETARE CU TEMEI: schema cere „Numele persoanei de contact” al firmei,
    # iar declarantul e persoana pe care firma o numește în fața ANAF pe celelalte opt declarații; alternativa respinsă:
    # `patron_nume` cu FirstName „NotUsed” — nume nestructurat, câmp opțional al ecranului. De reconfirmat dacă ANAF tranșează).
    # Câmpurile se citesc EXPLICIT, cu numele lor: sonda gardului (`core/scan_camp_blocant.py`) citește `prof.get("X")` literal.
    _cere = "D406 %s cere obligatoriu în antetul fișierului (%s). Completează „%s” în Date firmă."
    if not str(prof.get("oras") or "").strip():
        erori.append("Lipsă localitatea firmei: " + _cere % ("o", "adresa firmei", "Localitatea"))
    if not str(prof.get("telefon") or "").strip():
        erori.append("Lipsă telefonul firmei: " + _cere % ("îl", "datele de contact ale firmei", "Telefon"))
    if not str(prof.get("declarant_prenume") or "").strip():
        erori.append("Lipsă prenumele declarantului: " + _cere % ("îl", "persoana de contact a firmei", "Prenume declarant"))
    if not str(prof.get("declarant_nume") or "").strip():
        erori.append("Lipsă numele declarantului: " + _cere % ("îl", "persoana de contact a firmei", "Nume declarant"))
    # [lotul 10, C69, decizia Costin „Varianta 1”] S.BA.2 BankAccountNumber (anaf_surse/d406_schema_anaf.xlsx, „5. Structures”): „Pentru
    # companiile care nu detin cont bancar se va inscrie in sectiunea Header, subsectiunea CompanyHeaderStructure, la campul
    # BankAccountNumber : "Fara cont bancar"”. Deci: fără bifă -> IBAN-ul e cerut (refuzul de până azi); cu bifă -> „Fara cont bancar”,
    # iar un IBAN completat lângă bifă e o contradicție (firma are cont, după propriile date) — numită, nu aleasă de aplicație.
    _fara_cont = prof.get("fara_cont_bancar") is True
    if not _fara_cont and not str(prof.get("iban") or "").strip():
        erori.append("Lipsă IBAN-ul firmei: " + _cere % ("îl", "contul bancar al firmei", "IBAN") +
                     " Dacă firma nu are cont bancar, alege „Nu are cont bancar: Da”.")
    if _fara_cont and str(prof.get("iban") or "").strip():
        erori.append("Firma e declarată fără cont bancar, dar are IBAN completat în Date firmă (%s). D406 nu poate declara și că firma nu are "
                     "cont bancar, și contul: șterge IBAN-ul sau alege „Nu are cont bancar: Nu”." % prof.get("iban"))
    return erori


#: [lotul 10, C69] elementul cerut de schema ANAF (S.BA.2) firmei fără cont bancar — textul verbatim, fără diacritice, cum îl scrie schema
FARA_CONT_BANCAR_XML = "<BankAccountNumber>Fara cont bancar</BankAccountNumber>"


def contradictie_fara_cont(conn, schema, prof, di, ds):
    """[lotul 10, deficiența C69, decizia Costin 20.10.2026 „Varianta 1, cu o condiție: dacă firma are bifa «nu are cont bancar», dar are
    rulaj sau sold pe 512x în perioadă, D406 se oprește și spune contradicția.”] Conturile 512x cu sold la începutul perioadei, rulaj în
    perioadă sau sold la sfârșit, din balanța de verificare (`documente_api.balanta`: soldurile preluate + notele validate — aceeași
    balanță pe care o vede contabilul), lună cu lună pe fereastra D406 [di, ds). [(cont, sold_inceput, rulaj_d, rulaj_c, sold_sfarsit)]
    în lei (Decimal, sold = debit − credit); listă goală = nicio contradicție. Nu se cheamă fără bifă."""
    from core import documente_api as _doc
    luni, z = [], date(di.year, di.month, 1)
    while z < ds:
        luni.append((z.year, z.month))
        z = date(z.year + (z.month == 12), z.month % 12 + 1, 1)
    D = lambda x: Decimal(str(x or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)   # noqa: E731 — balanța dă float cu bani
    pe_cont = {}
    for i, (an_l, luna_l) in enumerate(luni):
        for r in _doc.balanta(conn, schema, an_l, luna_l):
            if not str(r["cont"]).startswith("512"):
                continue
            v = pe_cont.setdefault(r["cont"], [Decimal(0), Decimal(0), Decimal(0), Decimal(0)])
            if i == 0:   # soldul la începutul ferestrei: soldul inițial al anului + sumele precedente ale primei luni
                v[0] = D(r["si_d"]) + D(r["prec_d"]) - D(r["si_c"]) - D(r["prec_c"])
            v[1] += D(r["rul_d"])
            v[2] += D(r["rul_c"])
            v[3] = D(r["sf_d"]) - D(r["sf_c"])   # soldul final al ultimei luni citite
    return [(cont, v[0], v[1], v[2], v[3]) for cont, v in sorted(pe_cont.items()) if any(v)]


def antet_firma(prof):
    """Elementul `<Company>` al antetului D406 (CompanyHeaderStructure), din Date firmă — SURSA UNICĂ pentru D406 lunar/trimestrial
    (`_header`) și pentru fișierul anual de active (`d406_active.xml_d406_anual_active`), care îl scria a doua oară, cu aceleași
    valori inventate (și cu CUI-ul fără „RO”, S.CMH.1).

    [lotul 10, deficiența C69] Nu inventează nimic: un profil căruia îi lipsește un câmp cerut (`erori_generare`) e REFUZAT aici, nu
    completat — ca nicio cale (nici `build_xml` chemat direct) să nu poată scrie „-” sau un IBAN fals pe un document ANAF. Câmpurile
    OPȚIONALE lipsă se OMIT (XSD le permite absența; DUK: „fara_StreetName stare=valid”, „fara_PostalCode stare=valid”):
      S.AD.1 StreetName „Optional … 0..1” (XSD minOccurs="0") — lipsă -> elementul nu se scrie (era „-”);
      S.AD.6 PostalCode „Optional … 0..1 … Nicio validare pentru Codului poștal” (XSD minOccurs="0") — lipsă -> nu se scrie (era
      „000000”)."""
    _er = erori_generare(prof)
    if _er:
        raise ValueError("D406 nu se poate genera: " + " ".join(_er))
    C = ['    <Company>']
    # S.CMH.1: platitor TVA -> RO+CIF; neplatitor -> CIF.
    C.append('      <RegistrationNumber>%s</RegistrationNumber>' % _esc(registration_number(prof)))
    C.append('      <Name>%s</Name>' % _esc(_t(prof.get("nume"), _LIM["d406"]["CompanyName"])))
    C.append('      <Address>')
    if str(prof.get("adresa") or "").strip():
        C.append('        <StreetName>%s</StreetName>' % _esc(_t(prof.get("adresa"), _LIM["d406"]["StreetName"])))
    C.append('        <City>%s</City>' % _esc(_t(prof.get("oras"), _LIM["d406"]["City"])))
    if str(prof.get("cod_postal") or "").strip():
        C.append('        <PostalCode>%s</PostalCode>' % _esc(_t(prof.get("cod_postal"), _LIM["d406"]["PostalCode"])))
    C.append('        <Country>RO</Country>')
    C.append('      </Address>')
    C.append('      <Contact>')
    C.append('        <ContactPerson>')
    C.append('          <FirstName>%s</FirstName>' % _esc(_t(prof.get("declarant_prenume"), _LIM["d406"]["ContactFirstName"])))
    C.append('          <LastName>%s</LastName>' % _esc(_t(prof.get("declarant_nume"), _LIM["d406"]["ContactLastName"])))
    C.append('        </ContactPerson>')
    C.append('        <Telephone>%s</Telephone>' % _esc(_t(prof.get("telefon"), _LIM["d406"]["Telephone"])))
    C.append('      </Contact>')
    C.append('      <BankAccount>')
    if prof.get("fara_cont_bancar") is True:
        # [lotul 10, C69] S.BA.2: „Pentru companiile care nu detin cont bancar se va inscrie [...] la campul BankAccountNumber : "Fara cont
        # bancar"” — XSD BankAccountStructure: choice IBANNumber | (BankAccountNumber, BankAccountName?, SortCode?)
        C.append('        ' + FARA_CONT_BANCAR_XML)
    else:
        # IBAN-ul se scrie fără spații (ISO 13616: forma electronică n-are separatori; DUK verifică formatul pe țară: „Pentru IBANNumber
        # 'RO12' formatul este invalid pentru codul tarii 'RO'”) — aceeași valoare, nu alta.
        C.append('        <IBANNumber>%s</IBANNumber>' % _esc(_t(re.sub(r"\s", "", str(prof.get("iban"))).upper(), _LIM["d406"]["IBANNumber"])))
    C.append('      </BankAccount>')
    C.append('    </Company>')
    return C


def genereaza(conn, schema, an, luna):
    if luna < 1 or luna > 12:
        raise ValueError("Luna invalidă: %r" % luna)
    (prof, conturi, clienti, furnizori, note, fv, fc, plati, strain, um_necunoscute,
     cote_necunoscute, surse_necunoscute, facturi_fara_curs, nepotriviri_jurnal, terti_fara_partener) = pull(conn, schema, an, luna)
    # [R165] antetul urmeaza aceeasi fereastra ca datele: un fisier care spune „septembrie"
    # purtand iulie-septembrie ar inlocui o lipsa cu o minciuna.
    _fdi, _fds = fereastra_d406(prof, an, luna)
    _er = erori_generare(prof)
    if _er:
        # [lotul 10, C69] refuzul trimite la ecranul unde se repară (butonul „Date firmă”, cu primul câmp lipsă adus în vedere); câmpul
        # se caută în harta canonică `OBLIGATORII` (aceeași care scrie „Profil incomplet — blochează … D406”), nu într-o a doua listă
        from core.erori import RefuzGenerare
        from core.firma_profil_api import OBLIGATORII
        _fara_cont = prof.get("fara_cont_bancar") is True   # [lotul 10, C69] cu bifa, IBAN-ul gol nu e lipsa; IBAN-ul completat e contradicția
        _camp = next((c for c, decl in OBLIGATORII.items() if "D406" in decl and c not in ("nume", "cui")
                      and not (c == "iban" and _fara_cont) and not str(prof.get(c) or "").strip()), None)
        if _camp is None and _fara_cont and str(prof.get("iban") or "").strip():
            _camp = "iban"
        raise RefuzGenerare("D406 nu se poate genera: " + " ".join(_er), ecran="date_firma",
                            camp_ecran=("df-" + _camp) if _camp else None)
    _fara_loc = parteneri_fara_localitate(clienti, furnizori, fv + fc)
    if _fara_loc:
        # [lotul 10, C69, decizia Costin „Completez din ANAF”] „se blochează numai ce rămâne necompletat” — cu lista partenerilor și
        # facturile pe care apar (localitatea se scrie pe factură, la „Localitatea clientului”, sau în nomenclatorul partenerului)
        from core.erori import RefuzGenerare
        _cu_cui = sum(1 for _n, _p, _fs in _fara_loc if _p.startswith("00"))
        # [lotul 11, decizia Costin 10.3 pct.4] „refuzul declarației trimite direct acolo”: butonul deschide fișa primului partener numit
        _ecran, _camp = tinta_fisa_partener(_fara_loc, clienti, furnizori, fv)
        raise RefuzGenerare(
            "D406 nu se poate genera: lipsește localitatea pentru %s — D406 cere adresa fiecărui partener (localitatea e obligatorie). %s. "
            "%sCompletează localitatea în fișa partenerului (Clienți / Furnizori) sau pe factura lui, apoi generează din nou." % (
                c.cate(len(_fara_loc), "partener", "parteneri"),
                "; ".join("%s%s" % (_n or _p, (" (facturile %s)" % ", ".join(_fs[:5]) + (" …" if len(_fs) > 5 else "")) if _fs else "")
                          for _n, _p, _fs in _fara_loc[:30]) + (" … (+%d)" % (len(_fara_loc) - 30) if len(_fara_loc) > 30 else ""),
                ("Pentru cei cu CUI românesc, ANAF n-a dat localitatea (nu a răspuns sau n-are adresa lor). " if _cu_cui else "")),
            ecran=_ecran, camp_ecran=_camp)
    if prof.get("fara_cont_bancar") is True:
        _contr = contradictie_fara_cont(conn, schema, prof, _fdi, _fds)
        if _contr:
            from core.erori import RefuzGenerare
            from core.pdf_util import bani as _bani_b, data_ro as _data_ro_b
            raise RefuzGenerare(
                "D406 nu se poate genera: firma e declarată fără cont bancar (Date firmă), dar balanța arată cont bancar în perioada %s – %s: "
                "%s. D406 ar declara că firma nu are cont bancar, contrazis de propria evidență. Completează IBAN-ul firmei și alege „Nu are cont bancar: Nu”, sau "
                "corectează notele pe 512." % (
                    _data_ro_b(_fdi), _data_ro_b(_fds - timedelta(days=1)),
                    "; ".join("contul %s — sold la început %s lei, rulaj debitor %s lei, rulaj creditor %s lei, sold la sfârșit %s lei" % (
                        ct, _bani_b(si), _bani_b(rd), _bani_b(rc), _bani_b(sf)) for ct, si, rd, rc, sf in _contr)),
                ecran="date_firma", camp_ecran="df-fara_cont_bancar")
    res = construieste(prof, an, luna, conturi, clienti, furnizori, note=note,
                       facturi_vanzare=fv, facturi_cumparare=fc, plati=plati)
    res.data_inceput, res.data_sfarsit = _fdi, _fds - timedelta(days=1)
    # T2 (CATALOG_INVALIDITATE.md): valideaza(res) are o verificare AccountType (Activ/Pasiv/
    # Bifunctional) pe care genereaza() nu o chema (cod mort). O cablam TINTIT aici (nu tot
    # valideaza(res), care ar bloca fixture-le legitime fara plan de conturi): un AccountType in
    # afara nomenclatorului era emis tacit -> DUK il respinge; acum prins pre-DUK cu mesaj clar.
    for _c in res.conturi:
        if _c.tip not in ACCOUNT_TYPE:
            raise ValueError("D406: AccountType invalid pentru contul %s: %r (trebuie Activ/Pasiv/"
                             "Bifuncțional). Corectează tipul contului în planul de conturi." % (_c.id, _c.tip))
    if strain:
        # Conturile din planul firmei care NU sunt in nomenclatorul normei declarate se EXCLUD (ANAF le
        # respinge: "ID-ul contului trebuie sa se gaseasca in planul de conturi"). NU tacit - le NUMIM in
        # avertisment, ca sa nu dispara un cont cu sold fara ca contabilul sa stie (aceeasi regula ca la N
        # in d394 - decizie Costin 04.08: exclus, dar vizibil). Verifica norma firmei / planul de conturi.
        # [390, lotul 12 — clasa „avertismentul D406 în termeni tehnici”] în limba contabilului, cu acordul numărului (`cate`)
        from core.common import cate as _cate_x
        lista = ", ".join(strain[:30]) + (" … (+%d)" % (len(strain) - 30) if len(strain) > 30 else "")
        _unul = len(strain) == 1
        res.avertismente.insert(0, "Atenție (D406): %s din planul firmei %s din D406 — nu %s în planul de conturi al bazei contabile "
                                   "declarate (%s), iar ANAF %s respinge: %s. Verifică planul de conturi sau baza contabilă din Date "
                                   "firmă." % (_cate_x(len(strain), "cont", "conturi"), "e exclus" if _unul else "sunt excluse", "e" if _unul else "sunt",
                                               prof.get("baza_contabila") or "A", "l-ar" if _unul else "le-ar", lista))
    # [390, retestul 19.10.2026: avertismentele trimiteau la „nota 3” și „nota 48” (id-ul intern), nu la Nr. crt. din Registrul jurnal]
    # notele se numesc cum le vede contabilul (`eticheta_nota`: „nr. crt. N din ZZ.LL.AAAA”), o singură dată pentru toate avertismentele
    from core import eticheta_nota as _et
    with conn.cursor() as _cur_et:
        _etic = dict(_et.note(_cur_et, schema, [nid for nid, _ in surse_necunoscute] + [nid for nid, _c, _s in terti_fara_partener]))
    _nume_nota = lambda nid: "nota %s" % _etic.get(int(nid), "din Registrul jurnal")   # noqa: E731
    if surse_necunoscute:
        from core.common import cate as _cate_s
        _dets = "; ".join(_nume_nota(nid) for nid, s in surse_necunoscute)
        # fraza nu depinde de număr după cifră: „N note … — intrate în jurnalul «Diverse»” (acordul îl face `cate`)
        res.avertismente.insert(0, "Atenție (D406): %s fără proveniență cunoscută (nu vin dintr-un registru al aplicației), trecute în "
                                   "jurnalul „Diverse”: %s. Verifică-le în Registrul jurnal." % (
                                       _cate_s(len(surse_necunoscute), "notă", "note"), _dets))
    if um_necunoscute:
        _detu = "; ".join("factura %s: „%s”" % (nrf, um) for nrf, um in um_necunoscute)
        res.avertismente.insert(0, "Atenție (D406): unitatea de măsură nu e una pe care ANAF o cunoaște, deci se declară „bucată”: %s. "
                                   "Corectează unitatea de măsură pe factură (de exemplu kg, l, m, oră), apoi generează din nou." % _detu)
    if cote_necunoscute:
        _detc = "; ".join("factura %s: cota %s%%" % (nrf, ct) for nrf, ct in cote_necunoscute)
        res.avertismente.insert(0, "Atenție (D406): cota de TVA nu există în lista ANAF pentru livrări, deci factura se declară cu codul "
                                   "taxării inverse (310312) — o cifră greșită la ANAF: %s. Verifică cota pe factură." % _detc)
    if facturi_fara_curs:
        from core.common import cate as _cate_c
        _detfc = ", ".join(facturi_fara_curs)
        res.avertismente.insert(0, "Atenție (D406): %s în valută fără cursul BNR nu intră în D406 — D406 declară sumele în lei: %s. "
                                   "Completează cursul pe factură, apoi generează din nou." % (
                                       _cate_c(len(facturi_fara_curs), "factură", "facturi"), _detfc))
    if terti_fara_partener:
        # [deficiența 381: „D406 semnalează liniile de terți fără partener”] fără partener, linia pe 401 / 4111 poartă codul firmei în
        # SupplierID / CustomerID (schema ANAF, GL.28 / GL.29, cere codul partenerului din MasterFiles)
        from core.common import cate as _cate_t
        from core.pdf_util import bani as _bani_t
        res.avertismente.insert(0, "Atenție (D406): %s pe 401 / 4111 fără partener (furnizor / client): %s. În D406 poartă codul firmei, "
                                   "nu al partenerului. Scrie partenerul pe linia notei (Registrul jurnal) sau leag-o de factura ei." % (
                                       _cate_t(len(terti_fara_partener), "linie", "linii"),
                                       "; ".join("%s, %s, %s lei" % (_nume_nota(nid), ct, _bani_t(s)) for nid, ct, s in terti_fara_partener[:20])))
        res.terti_fara_partener = terti_fara_partener
        # [17.5-Q10, F035] notele acestor linii, cu eticheta și data lor (legătura spre Registrul jurnal, în luna notei)
        with conn.cursor() as _cur_tn:
            _cur_tn.execute(f"SELECT id, data FROM {schema}.inregistrari WHERE id = ANY(%s)", ([int(nid) for nid, _c, _s in terti_fara_partener],))
            _date_tn = {int(i): str(d)[:10] for i, d in _cur_tn.fetchall()}
        res.note_terti_fara_partener = [{"nota_id": int(nid), "eticheta": _nume_nota(nid), "data": _date_tn.get(int(nid), "")}
                                        for nid in dict.fromkeys(nid for nid, _c, _s in terti_fara_partener) if _date_tn.get(int(nid))]
    if nepotriviri_jurnal:
        from core.common import cate as _cate
        # [deficiența 380, comanda Costin 8.2: „nepotrivirea jurnal–facturi se semnalează înainte de «Pune în De depus»”] factura din
        # „Facturi de vânzare / cumpărare” și nota ei de contare din jurnal (GeneralLedgerEntries) trebuie să spună același cont
        # [17.5-Q10, F035] grupate după cauză: facturile fără notă de contare validată în perioadă (o singură frază, numerele lor), apoi
        # cele cu alte conturi în notă decât în factură (fiecare cu conturile ei); fiecare factură are legătura ei pe ecran (`documente_avertismente`)
        fara_nota = [nr for nr, _fl, fn, _id in nepotriviri_jurnal if fn is None]
        alte = [(nr, fl, fn) for nr, fl, fn, _id in nepotriviri_jurnal if fn is not None]
        _parti = []
        if fara_nota:
            _parti.append("%s fără notă de contare validată în perioadă (%s)" % (_cate(len(fara_nota), "factură", "facturi"), ", ".join(fara_nota)))
        if alte:
            _parti.append("%s cu alte conturi în notă decât în factură (%s)" % (_cate(len(alte), "factură", "facturi"), "; ".join(
                "%s: în factură %s, în notă %s" % (nr, ", ".join(fl) or "—", ", ".join(fn) or "—") for nr, fl, fn in alte)))
        res.avertismente.insert(0, "Atenție (D406): %s din „Facturi de vânzare / cumpărare” nu se potrivesc cu nota lor din jurnal: %s. "
                                   "Contabilizează factura (sau validează-i nota) și generează din nou." % (
                                       _cate(len(nepotriviri_jurnal), "factură", "facturi"), "; ".join(_parti)))
        res.nepotriviri_jurnal = nepotriviri_jurnal
    # POARTA A DOUA CALE (gard de continut, 05.08.2026, pas 4/6): balanta de rulaje per cont
    # INDEPENDENTA din inregistrari_linii, legata de SAF-T emis + invariant Sdebit=Scredit.
    # Divergenta = HARD-BLOCK. Vezi core/d406_reconciliere.py.
    from core.d406_reconciliere import verifica_reconciliere
    verifica_reconciliere(conn, schema, an, luna, res)
    from core import rectificativa as _rect
    _st = _rect.stabileste(conn, schema, "d406", an, luna)   # [lotul 11, C77] mențiunea; XML-ul cuprinde tot (pct.21)
    res.rectificativa, res.depunere_anterioara_nr = _st.mentiune, _st.nr
    return build_xml(res), res
