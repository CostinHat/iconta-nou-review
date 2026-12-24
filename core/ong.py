# -*- coding: utf-8 -*-
"""ONG contabilitate specifica - motor PUR (OMFP 3103/2017 anexa 1, partida
dubla + art. 15 alin. 2-3 CF).
- venituri fara scop patrimonial (grupa 73): 731 cotizatii/contributii
  membri si simpatizanti/cote-parti statutare; 733 donatii si sume primite
  prin sponsorizare/ajutoare; 734 venituri financiare AFSP (dobanzi,
  dividende, dif. curs); 736 resurse fonduri publice/finantari nerambursabile;
  738 actiuni ocazionale (evenimente, tombole, conferinte); 739 alte;
- evidenta DISTINCTA pe activitati: fara scop patrimonial (73x/6xx analitic
  AFSP, rezultat 121.AFSP) vs economice (70x-76x conform OMFP 1802,
  rezultat 121.EC);
- fiscal art. 15(2)-(3): veniturile AFSP = neimpozabile; veniturile
  ECONOMICE scutite pana la min(15.000 EUR/an fiscal la cursul de la
  finele anului; 10% din veniturile neimpozabile); excedentul = impozit
  pe profit 16% (D101)."""
from decimal import Decimal, ROUND_HALF_UP
from core.common import nomenclator_cerut

B = Decimal("0.01")
# [AC860] conturile din planul OMFP 3103/2017 (anaf_surse/omfp_3103_2017.txt, grupa 73): 737 acțiunile ocazionale, 7388 alte venituri
# fără scop patrimonial — și sumele redirecționate prin formularul 230 (CF art. 15 alin. (2) lit. o)); 739 nu există în plan.
CONT_VENIT = {"cotizatie": "731", "contributie": "731", "donatie": "733",
              "sponsorizare": "733", "financiar": "734", "fonduri": "736",
              "ocazional": "737", "alte": "7388", "redirectionare_230": "7388"}
#: [17.5-Z17, AC860.1] denumirea venitului în explicația notei, ca în lista «Fel venit» din Operațiuni ONG (static/js/ecrane/operatiuni_ecran.js),
#: nu cheia internă; felurile din afara listei poartă numele contului lor din OMFP 3103/2017 (anaf_surse/omfp_3103_2017.txt, grupa 73)
DENUMIRE_VENIT = {"cotizatie": "Cotizație", "contributie": "Contribuție", "donatie": "Donație", "sponsorizare": "Sponsorizare primită",
                  "financiar": "Financiar", "redirectionare_230": "Sume redirecționate prin formularul 230",
                  "fonduri": "Subvenții de exploatare", "ocazional": "Acțiuni ocazionale", "alte": "Alte venituri"}
#: [AC860] temeiul venitului afișat lângă notă (sumele 230 sunt neimpozabile)
TEMEI_VENIT = {"redirectionare_230": ("Sumele redirecționate prin formularul 230 din impozitul pe venit al persoanelor fizice sunt venituri "
                                      "neimpozabile (CF art. 15 alin. (2) lit. o)); se înregistrează în 7388 «Alte venituri din activitățile "
                                      "fără scop patrimonial» (OMFP 3103/2017).")}
COTA_IMPOZIT = Decimal("0.16")
PLAFON_EUR = Decimal("15000")

def _d(x):
    return Decimal(str(x or 0)).quantize(B, rounding=ROUND_HALF_UP)

def nota_venit(suma, fel="cotizatie", sursa="casa"):
    """Incasare venit AFSP: 5311/5121 = 73x."""
    s = _d(suma)
    if s <= 0:
        raise ValueError("Suma trebuie să fie un număr pozitiv.")
    cont = CONT_VENIT.get(fel)
    if not cont:
        raise ValueError(nomenclator_cerut("fel", CONT_VENIT))
    bani = "5311" if sursa == "casa" else "5121"
    rez = {"linii": [(bani, cont, s)], "cont_venit": cont}
    if fel in TEMEI_VENIT:
        rez["temei_venit"] = TEMEI_VENIT[fel]
    return rez

def scutire_economica(venituri_economice_an, venituri_neimpozabile_an, curs_eur, cheltuieli_aferente=None):
    """Art. 15(3): scutit = min(15.000 EUR x curs; 10% x venituri neimpozabile). Excedentul de venit economic NU e baza impozitului:
    [AC862] profitul impozabil = excedentul minus cheltuielile aferente lui (declarate de contabil, inclusiv zero), iar impozitul estimat =
    16% din profit. Fără cheltuieli declarate (None) calculul e incomplet: nicio estimare de impozit (`impozit_estimat` None)."""
    ve, vn = _d(venituri_economice_an), _d(venituri_neimpozabile_an)
    c = Decimal(str(curs_eur))
    ch = None if cheltuieli_aferente is None or str(cheltuieli_aferente).strip() == "" else _d(cheltuieli_aferente)
    if ve < 0 or vn < 0 or c <= 0 or (ch is not None and ch < 0):
        raise ValueError("Una sau mai multe valori sunt invalide. Verifică sumele și cantitățile introduse.")
    p1 = (PLAFON_EUR * c).quantize(B, rounding=ROUND_HALF_UP)
    p2 = (vn * Decimal("0.10")).quantize(B, rounding=ROUND_HALF_UP)
    plafon = min(p1, p2)
    scutit = min(ve, plafon)
    impozabil = ve - scutit
    profit = None if ch is None else max(Decimal("0.00"), impozabil - ch)
    return {"plafon_15000_eur": p1, "plafon_10pct": p2, "plafon": plafon,
            "scutit": scutit, "impozabil": impozabil, "cheltuieli_aferente": ch, "profit_impozabil": profit,
            "impozit_estimat": None if profit is None else (profit * COTA_IMPOZIT).quantize(B, rounding=ROUND_HALF_UP)}
