# -*- coding: utf-8 -*-
"""Contracte de munca speciale: zilieri, cenzori, mandat administrator - motor PUR.
Surse: Legea 52/2011 (zilieri) + CF art.76 alin.(2) lit.f) (directori cu contract de mandat), lit.i) (cenzori), lit.o)
(administratori) = venituri asimilate salariilor.
- ZILIERI: impozit 10% + CAS 25%, FARA CASS, FARA CAM (art. 9^1 L52/2011);
  impozit = 10% x (brut - CAS); declarare D112; remuneratia orara minima =
  salariul minim orar; max 90 zile/an la acelasi beneficiar (120 agricultura);
  nota: 641.zilieri = 421; CAS 421=4315; impozit 421=444; plata 421=5311/5121;
- CENZORI / MANDAT ADMINISTRATOR (fara CIM): CAS 25% + CASS 10% + impozit 10%
  aplicat la (brut - CAS - CASS); CAM 2,25% NUMAI la administratori si directori cu contract de mandat
  (CF art.220^4 alin.(1) lit.d), e) — vezi `calcul_mandat`), cenzorii fara CAM; [13.10.2026: textul vechi spunea „FARA CAM”
  pentru toti, contrazis de `calcul_mandat` si de core/test_mandat_cam.py — proza falsa despre cod, gasita la ghidul public]
  nota: 621 = 421 (colaboratori) + retineri + plata."""
from decimal import Decimal, ROUND_HALF_UP

from core import common as c
from core.common import nomenclator_cerut

B = Decimal("0.01")

def _d(x):
    return Decimal(str(x or 0)).quantize(B, rounding=ROUND_HALF_UP)

def _p(baza, pct, unitate=Decimal(1)):
    return (_d(baza) * Decimal(str(pct)) / 100).quantize(unitate, rounding=ROUND_HALF_UP)

def _calcul_zilier_2018(brut):
    """2018-01-01 .. 2019-04-30: DOAR impozit 10%% pe brut integral. Zilierii NU datorau CAS
    (exceptati explicit prin CF art.142 lit.t) si NU datoreaza CASS (nu-s in art.157). CAS pe zilieri
    a fost introdus abia de OUG 26/2019 (CF art.139(1) lit.s), in vigoare 01.05.2019."""
    b = _d(brut)
    if b <= 0:
        raise ValueError("Salariul brut trebuie să fie un număr pozitiv.")
    impozit = _p(b, 10)
    return {"brut": b, "cas": Decimal("0.00"), "cass": Decimal("0.00"),
            "impozit": impozit, "net": b - impozit}


def _calcul_zilier_2019(brut):
    """De la 01.05.2019 (OUG 26/2019): impozit 10%% pe (brut - CAS) + CAS 25%%, fara CASS/CAM. Zilierii
    intra in baza CAS (CF art.139(1) lit.s + Legea 52/2011 art.9^1); exceptarea art.142 lit.t abrogata,
    ambele de OUG 26/2019 la 01.05.2019."""
    b = _d(brut)
    if b <= 0:
        raise ValueError("Salariul brut trebuie să fie un număr pozitiv.")
    cas = _p(b, 25)
    impozit = _p(b - cas, 10)
    return {"brut": b, "cas": cas, "cass": Decimal("0.00"),
            "impozit": impozit, "net": b - cas - impozit}


# PERIOD-AWARE (verificat la sursa 03.08.2026, /tmp/cf.txt): CAS pe zilieri exista doar de la 01.05.2019
# (OUG 26/2019). Pana atunci = doar impozit 10%%. Aplicarea CAS retroactiv la 2018 era neconformitate.
_VARIANTE_CALCUL_ZILIER = [
    ("2019-05-01", _calcul_zilier_2019,
     c.Temei("OUG", 26, 2019, art="139", alin="1", lit="s", data_in="2019-05-01", nivel_sursa="REDARE",
             de_cine="Code+cercetare", verificat_la="2026-08-03",
             lant_acte="OUG 26/2019 (in vigoare 01.05.2019): zilieri in baza CAS (CF art.139(1) lit.s + Legea 52/2011 art.9^1); impozit 10% pe brut-CAS, fara CASS/CAM")),
    ("2018-01-01", _calcul_zilier_2018,
     c.Temei("Legea", 227, 2015, art="76", alin="2", lit="r", data_in="2018-01-01", nivel_sursa="REDARE",
             de_cine="Code+cercetare", verificat_la="2026-08-03",
             lant_acte="pana la 01.05.2019: zilier = doar impozit 10% (venit asimilat salariilor CF art.76(2) lit.r); exceptat de CAS prin CF art.142 lit.t (abrogat de OUG 26/2019)")),
]


def calcul_zilier(brut, la_data=None):
    """Taxe zilier (impozit 10% + CAS 25%, fara CASS/CAM), DISPECER pe la_data.
    TEMEI: Legea 52/2011 art.9^1 (zilieri: impozit 10% + CAS 25%, fara CASS/CAM); impozit pe (brut-CAS).
    nivel_sursa: REDARE. Versionata in timp: o schimbare de regim -> varianta datata noua, nu 'if data'."""
    from datetime import date as _dt
    fn, _ = c.alege_varianta(_VARIANTE_CALCUL_ZILIER, la_data or _dt.today())
    return fn(brut)

def calcul_mandat(brut, cu_cam=False):
    """Cenzor (cu_cam=False) / administrator sau director cu contract de mandat (cu_cam=True).

    CAM 2,25% (CF art.220^3 alin.(1)) se datorează de SOCIETATE pentru remunerația administratorilor
    (CF art.220^4 alin.(1) lit.d) și a directorilor cu contract de mandat (lit.e) — cenzorii NU sunt în
    baza CAM. CAM e contribuție a angajatorului (cont 646=436), NU se reține din remunerație, deci nu
    schimbă netul."""
    b = _d(brut)
    if b <= 0:
        raise ValueError("Salariul brut trebuie să fie un număr pozitiv.")
    cas = _p(b, 25)
    cass = _p(b, 10)
    impozit = _p(b - cas - cass, 10)
    cam = _p(b, Decimal("2.25"), B) if cu_cam else Decimal("0.00")
    return {"brut": b, "cas": cas, "cass": cass, "cam": cam,
            "impozit": impozit, "net": b - cas - cass - impozit}

def nota(brut, fel="zilier", sursa="casa", la_data=None):
    """Nota completa: cheltuiala + retineri + plata net.

    `la_data` = DATA NOTEI. Fara ea, `calcul_zilier` cadea pe `date.today()`, deci o nota inregistrata
    azi pentru o luna trecuta primea varianta de formula de AZI — o cifra valida si falsa (interdictia
    **3**). Ruta care cheama functia avea deja data in cerere (`corp["data"]`, folosita pentru
    „luna deschisa") si n-o trimitea mai departe.

    Variabila locala s-a redenumit `rez`: se numea `c` si umbrea aliasul modulului `common`, deci
    normalizarea datei n-ar fi avut de unde sa fie chemata.
    """
    _ld = c._ca_data(la_data) if la_data else None
    if fel == "zilier":
        rez = calcul_zilier(brut, _ld)
        cont_ch = "641"
    elif fel in ("cenzor", "mandat", "director"):
        rez = calcul_mandat(brut, cu_cam=(fel in ("mandat", "director")))   # administrator/director cu mandat -> CAM 2,25%; cenzor -> fara
        cont_ch = "621"
    else:
        raise ValueError(nomenclator_cerut("fel", "zilier|cenzor|mandat|director"))
    cont_bani = "5311" if sursa == "casa" else "5121"
    linii = [(cont_ch, "421", rez["brut"]), ("421", "4315", rez["cas"])]
    if rez["cass"] > 0:
        linii.append(("421", "4316", rez["cass"]))
    linii.append(("421", "444", rez["impozit"]))
    linii.append(("421", cont_bani, rez["net"]))
    if rez.get("cam", 0) > 0:
        linii.append(("646", "436", rez["cam"]))
    return {"linii": linii, **rez}


TIP_D112 = {"mandat": 6, "director": 12, "cenzor": 4, "zilier": 3}


def persoana(corp):
    from datetime import date
    from core import d112, identitate
    fel = corp.get("fel", "zilier")
    if fel not in TIP_D112:
        raise ValueError("Alege felul contractului special.")
    cnp = str(corp.get("cnp") or "").strip()
    ok, motiv = identitate.valideaza_cnp(cnp)
    if not ok:
        raise ValueError(f"CNP invalid: {motiv}.")
    nume, prenume = (str(corp.get(k) or "").strip() for k in ("nume", "prenume"))
    if not nume or not prenume or max(len(nume), len(prenume)) > 75:
        raise ValueError("Scrie numele și prenumele din actul persoanei (maximum 75 de caractere fiecare).")
    casa = "_N" if fel == "zilier" else str(corp.get("casa_sn") or "").strip().upper()
    if casa == "B":
        casa = "_B"
    if fel != "zilier" and casa not in d112._enum_xsd("Str_casaAngListSType"):
        raise ValueError("Scrie codul casei de sănătate a persoanei, de exemplu B sau CJ.")
    data = date.fromisoformat(str(corp["data"]))
    try:
        intrare = date.fromisoformat(str(corp.get("data_intrare")))
    except ValueError:
        raise ValueError("Scrie data intrării în categoria de asigurat.") from None
    if intrare > data:
        raise ValueError("Data intrării în categoria de asigurat este după nota de plată.")
    try:
        zile, ore, norma = (int(str(corp[k])) for k in ("zile", "ore", "norma"))
    except (ValueError, KeyError):
        raise ValueError("Scrie zilele, orele lucrate și norma întreagă (6, 7 sau 8 ore).") from None
    maxim = 25 if fel == "zilier" else d112._nzl(data.year, data.month)   # zilier: 0 < A_8 <= 25 zile, structura D112 din 07/2026 (OPANAF 605/2026), anaf_surse/d112_struct_anaf.txt:3395
    if not 0 <= zile <= maxim or (fel == "zilier" and zile == 0) or not 0 <= ore <= 24*zile or norma not in (6, 7, 8):
        raise ValueError("Verifică numărul de zile și ore efective din document și norma zilnică.")
    pensionar = str(corp.get("pensionar", "")).lower()
    if pensionar not in ("0", "1", "true", "false"):
        raise ValueError("Indică dacă persoana este pensionară.")
    return dict(cnp=cnp, nume=nume, prenume=prenume, fel=fel, casa_sn=casa, data_intrare=intrare,
                zile=zile, ore=ore, norma=norma, pensionar=pensionar in ("1","true"))
