# -*- coding: utf-8 -*-
"""SGR sistem garantie-returnare - motor PUR (HG 1074/2021, garantie 0,50
lei/ambalaj, administrator RetuRO). Tratament MFP/CECCAR:
- garantia NU intra in sfera TVA; tariful de gestionare primit de la RetuRO
  este purtator de TVA (autofactura emisa de RetuRO in numele comerciantului);
- COMERCIANT: achizitie marfa 371+4426=401 + garantia platita furnizorului
  461.SGR=401 (fara TVA); vanzare: garantia incasata de la client distinct pe
  bon 5311/5121=462.SGR; restituire garantie consumatorului care returneaza
  ambalajul: 461.SGR=5311 (devine creanta asupra RetuRO); autofactura lunara
  RetuRO: incasare garantii returnate 5121=461.SGR + tarif gestionare
  4111=708+4427; virarea garantiilor incasate si neretinute catre amonte:
  462.SGR=401/5121."""
from core.pdf_util import bani
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

B = Decimal("0.01")
GARANTIE_UNITARA = Decimal("0.50")

def _d(x):
    return Decimal(str(x or 0)).quantize(B, rounding=ROUND_HALF_UP)

def _suma(nr_ambalaje=None, suma=None):
    if nr_ambalaje is None and suma is None:
        raise ValueError("Completează numărul de ambalaje sau suma garanției.")
    try:
        numar = Decimal(str(nr_ambalaje)) if nr_ambalaje is not None else None
        valoare = Decimal(str(suma)) if suma is not None else None
    except InvalidOperation as exc:
        raise ValueError("Numărul de ambalaje și suma garanției trebuie să fie numerice.") from exc
    if numar is not None and (not numar.is_finite() or numar <= 0 or numar != numar.to_integral_value()):
        raise ValueError("Numărul de ambalaje trebuie să fie întreg și pozitiv.")
    asteptata = GARANTIE_UNITARA * numar if numar is not None else None
    if valoare is None:
        return asteptata
    if not valoare.is_finite() or valoare <= 0:
        raise ValueError("Suma trebuie să fie un număr pozitiv.")
    if asteptata is not None and valoare != asteptata:
        raise ValueError("Garanția pentru %s ambalaje este %s. Ai introdus %s." % (numar, bani(asteptata, "lei"), bani(valoare, "lei")))
    if valoare % GARANTIE_UNITARA:
        raise ValueError("Suma garanției trebuie să fie multiplu de 0,50 lei.")
    return valoare.quantize(B, rounding=ROUND_HALF_UP)


def nota_garantie_achizitie(nr_ambalaje=None, suma=None):
    """Garantia platita furnizorului la achizitia marfii: 461.SGR=401, fara TVA."""
    return {"linii": [("461", "401", _suma(nr_ambalaje, suma))]}

def nota_garantie_vanzare(nr_ambalaje=None, suma=None, sursa="casa"):
    """Garantia incasata de la client (distinct pe bon): 5311/5121=462.SGR."""
    cont = "5311" if sursa == "casa" else "5121"
    return {"linii": [(cont, "462", _suma(nr_ambalaje, suma))]}

def nota_restituire_consumator(nr_ambalaje=None, suma=None, sursa="casa"):
    """Restituire garantie la returnarea ambalajului: 461.SGR = 5311/5121
    (creanta asupra RetuRO pentru ambalajele colectate)."""
    cont = "5311" if sursa == "casa" else "5121"
    return {"linii": [("461", cont, _suma(nr_ambalaje, suma))]}

def nota_autofactura_returo(garantii_returnate, tarif_gestionare=0, cota_tva=None):
    """Autofactura lunara RetuRO: incasare garantii 5121=461.SGR (fara TVA) +
    tarif gestionare 4111=708+4427 (cu TVA)."""
    if cota_tva is None:
        raise ValueError("Cota de TVA nu s-a dat. Nu se folosește o valoare implicită: o cotă scrisă în cod se rupe tăcut de lege la prima schimbare, iar o operațiune veche are altă cotă decât una de azi. Declară cota operațiunii.")
    g = _d(garantii_returnate)
    t = _d(tarif_gestionare)
    if g < 0 or t < 0 or (g + t) <= 0:
        raise ValueError("Una sau mai multe valori sunt invalide. Verifică sumele și cantitățile introduse.")
    linii = []
    if g > 0:
        linii.append(("5121", "461", g))
    if t > 0:
        tva = (t * Decimal(str(cota_tva)) / 100).quantize(B, rounding=ROUND_HALF_UP)
        linii.append(("4111", "708", t))
        if tva > 0:
            linii.append(("4111", "4427", tva))
    return {"linii": linii}

def nota_virare_garantii(suma, catre="furnizor"):
    """Virarea garantiilor incasate: 462.SGR = 401 (furnizor) / 5121 (plata directa)."""
    s = _d(suma)
    if s <= 0:
        raise ValueError("Suma trebuie să fie un număr pozitiv.")
    cont = "401" if catre == "furnizor" else "5121"
    return {"linii": [("462", cont, s)]}
