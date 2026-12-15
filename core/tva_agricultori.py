# -*- coding: utf-8 -*-
"""Regim special agricultori (art. 315^1 CF) - motor PUR.
- alin. 2: procent compensare forfetara 8% (din 2019, neschimbat de Legea 141/2025);
- compensatia = procent x pret/tarif EXCLUSIV taxa (alin. 1 lit. h);
- agricultorul nu colecteaza TVA, nu deduce (alin. 4);
- cumparatorul PJ deduce compensatia ca TVA (alin. 17) DOAR daca agricultorul
  figureaza in Registrul agricultorilor la data livrarii (norme);
- evidenta separata achizitii la cumparator (alin. 5)."""
from decimal import Decimal, ROUND_HALF_UP

B = Decimal("0.01")

def compensatie(pret_fara_taxa, procent=8):
    """Compensatia forfetara = procent x pret exclusiv taxa."""
    p = Decimal(str(pret_fara_taxa))
    pr = Decimal(str(procent))
    if p <= 0 or pr < 0:
        raise ValueError("Prețul achiziției și procentul de compensare trebuie să fie numere "
                         "pozitive — o achiziție consemnează o operațiune efectuată.")
    c = (p * pr / 100).quantize(B, rounding=ROUND_HALF_UP)
    return {"pret": p.quantize(B, rounding=ROUND_HALF_UP), "compensatie": c, "total": (p + c).quantize(B, rounding=ROUND_HALF_UP)}

#: [17.5-A4, AC720] felul livrării agricultorului -> contul de venit (OMFP 1802/2014: 701 „Venituri din vânzarea produselor finite, produselor
#: agricole …”, 704 „Venituri din servicii prestate”); compensația în cotă forfetară se încasează de la cumpărător odată cu prețul (art.315^1
#: alin.(1) lit.h)) și stă pe același cont, pe rândul ei
CONT_LIVRARE_AGRICULTOR = {"produse": "701", "servicii": "704"}


def motiv_vanzator_neeligibil(tip_firma, platitor_tva):
    """[17.5-A4, AC720] Motivul pentru care firma nu poate livra în regimul special pentru agricultori, sau None. CF art.315^1 alin.(1) lit.b):
    agricultorul e „persoana fizică, persoana fizică autorizată, întreprinderea individuală sau întreprinderea familială” — o societate
    (SRL, SA) nu e agricultor; o persoană înregistrată în scopuri de TVA (art.316) aplică regimul normal, nu pe cel special."""
    if (tip_firma or "").lower() != "pfa":
        return ("Regimul special pentru agricultori (Codul fiscal art. 315^1) se aplică numai agricultorului persoană fizică, PFA, întreprindere "
                "individuală sau familială. Firma e o societate, deci nu livrează ca agricultor în regim special și nu încasează compensația "
                "de 8%: vânzarea se facturează ca livrare obișnuită (Facturi emise). Nimic nu s-a înregistrat.")
    if platitor_tva:
        return ("Firma e înregistrată în scopuri de TVA, deci aplică regimul normal, nu regimul special pentru agricultori (Codul fiscal art. 315^1): "
                "livrarea se facturează cu TVA (Facturi emise), fără compensația de 8%. Nimic nu s-a înregistrat.")
    return None


def livrare_agricultor(pret_fara_taxa, fel, procent=8):
    """[17.5-A4, AC720] Livrarea agricultorului în regim special: prețul (fără taxă), compensația forfetară (procent × preț, art.315^1 alin.(1)
    lit.h), alin.(2)) și contul de venit după fel. Refuzul vorbește despre vânzare (nu despre achiziție)."""
    try:
        p = Decimal(str(pret_fara_taxa))
    except Exception:
        p = Decimal(0)
    if p <= 0:
        raise ValueError("Prețul vânzării trebuie să fie un număr pozitiv: livrarea consemnează produsele sau serviciile vândute de agricultor.")
    if fel not in CONT_LIVRARE_AGRICULTOR:
        raise ValueError("Alege ce livrează agricultorul: produse agricole (contul 701) sau servicii agricole (contul 704).")
    r = compensatie(p, procent)
    return dict(r, cont=CONT_LIVRARE_AGRICULTOR[fel], fel=fel)


def achizitie_de_la_agricultor(valoare, in_registru, procent=8):
    """Achizitie de la agricultor cu regim special. Compensatia se plateste si se deduce
    (alin. 17) doar daca agricultorul e in Registrul ANAF la data livrarii.
    [lotul 13, deficiența 549] „Cu agricultorul neînscris în registru, aplicația refuză toată achiziția; cumpărarea e legală, doar compensația
    nu se deduce. Corect: 301 = 401 10.000 fără 4426, cu mențiunea că nu se aplică compensația.” -> neînscris: compensația 0 + mențiunea."""
    if not in_registru:
        p = Decimal(str(valoare))
        if p <= 0:
            raise ValueError("Prețul achiziției trebuie să fie un număr pozitiv — o achiziție consemnează o operațiune efectuată.")
        p = p.quantize(B, rounding=ROUND_HALF_UP)
        return {"pret": p, "compensatie": Decimal("0.00"), "total": p,
                "mentiune": "agricultor neînscris în Registrul agricultorilor la data livrării: fără compensație (art. 315^1 alin.(17))"}
    return compensatie(valoare, procent)
